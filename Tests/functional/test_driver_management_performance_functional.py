"""Driver Management - Performance versioned-policy regression set (staging, ADAS_TEST account).

The profile is a SINGLE shared, non-driver-scoped resource (exactly one per account) - every test that
mutates the draft restores the original body afterward and verifies it via GET; drafts cannot be deleted
through the API (405), so nothing here ever tries to clean one up, only to leave it unchanged.

Defects found during exploratory testing are written to the intended behaviour; the test runs the real
assertion and only calls pytest.xfail(...) when it detects the OLD/BROKEN behaviour, so a fix shows up
as a plain pass on the next run with no file edits needed.
"""
from datetime import date, timedelta

import pytest

from Pages.driver_performance_versions_page import EVENTS
from Utils.driver_api import mask

pytestmark = [pytest.mark.driver_mgmt, pytest.mark.functional]

_DRAFT_FIELDS = ("effective_from", "change_reason", "min_distance_km", "min_driving_hours",
                 "eligibility_logic", "event_rules", "score_bands")


def _body(detail: dict) -> dict:
    return {k: detail[k] for k in _DRAFT_FIELDS}


def _current_draft(driver_api) -> dict:
    versions = driver_api.performance_versions()
    assert versions.status == 200, mask(versions.body)
    draft = next((v for v in versions.data["versions"] if v["status"] == "DRAFT"), None)
    if draft is None:
        created = driver_api.performance_create_version()
        assert created.status == 201, mask(created.body)
        draft = created.data
    return draft


# ------------------------------------------------------------------------------------------- BUGS
_MIN_SCORE_BANDS = [
    {"rating_code": 1, "label": "Poor", "min_score": 0, "max_score": 49.99},
    {"rating_code": 2, "label": "Fair", "min_score": 50, "max_score": 69.99},
]


@pytest.mark.security
def test_duplicate_score_band_rating_code_exposes_raw_sql_error(driver_api):
    draft = _current_draft(driver_api)
    version_id = draft["version_id"]
    detail = driver_api.performance_version(version_id)
    assert detail.status == 200, mask(detail.body)
    original = _body(detail.data)

    # A freshly API-created draft can start with fewer than 2 score bands - need at least 2
    # distinct ones to even construct the "two bands share a rating_code" probe below.
    if len(original["score_bands"]) < 2:
        seeded = driver_api.performance_update_version(version_id, **{**original, "score_bands": _MIN_SCORE_BANDS})
        assert seeded.status == 200, f"could not seed enough score bands to run this probe: {mask(seeded.body)}"
        detail = driver_api.performance_version(version_id)
        original = _body(detail.data)
        assert len(original["score_bands"]) >= 2, "seeding score bands did not take effect"

    broken = {**original, "score_bands": [dict(b) for b in original["score_bands"]]}
    broken["score_bands"][1]["rating_code"] = broken["score_bands"][0]["rating_code"]
    resp = driver_api.performance_update_version(version_id, **broken)

    restored = driver_api.performance_update_version(version_id, **original)
    assert restored.status == 200, mask(restored.body)
    confirm = driver_api.performance_version(version_id)
    assert _body(confirm.data) == original, "the draft was not fully restored after the probe"

    if resp.status == 500 and "SQLSTATE" in str(resp.message):
        pytest.xfail("known defect: saving a draft with two score bands sharing the same rating_code "
                      "returns a raw SQL error (SQLSTATE, DB host/port, table/constraint names) instead "
                      "of a normal validation message")
    assert resp.status == 422, f"expected a clean validation rejection, got {resp.status}: {mask(resp.body)}"


@pytest.mark.functional
def test_performance_draft_save_shows_only_generic_validation_message(driver_performance_versions_page, driver_api):
    page = driver_performance_versions_page
    draft = _current_draft(driver_api)
    before = driver_api.performance_version(draft["version_id"])
    assert before.status == 200, mask(before.body)
    original = _body(before.data)

    if page.draft_row().count() == 0:
        page.open()
    page.open_draft_editor()
    page.set_min_distance(-5)
    inline_errors = page.validation_messages()
    page.save_draft()
    toast_messages = page.validation_messages()

    after = driver_api.performance_version(draft["version_id"])
    if after.data["min_distance_km"] != original["min_distance_km"]:
        driver_api.performance_update_version(draft["version_id"], **original)

    api_check = driver_api.performance_update_version(draft["version_id"], **{**original, "min_distance_km": -5})
    driver_api.performance_update_version(draft["version_id"], **original)  # restore again regardless
    assert driver_api.performance_version(draft["version_id"]).data["min_distance_km"] == original["min_distance_km"]

    assert api_check.status == 422, f"the API itself should reject a negative min_distance_km: {mask(api_check.body)}"
    api_names_the_field = any("distance" in k.lower() for k in api_check.errors) or "distance" in str(api_check.message).lower()
    assert api_names_the_field, f"expected the API's own error to name the field: {mask(api_check.body)}"

    ui_names_the_field = any("distance" in m.lower() for m in inline_errors + toast_messages)
    if not ui_names_the_field:
        pytest.xfail("known defect: the Performance Draft form shows only a generic 'Validation failed.' "
                      "message after Save Draft; the specific field/rule the API already returns is never shown")


@pytest.mark.slow
@pytest.mark.functional
def test_publish_version_blocked_despite_valid_draft(driver_performance_versions_page, driver_api):
    """Marked slow: this test either turns the draft it uses into a real published version (if the bug
    is fixed) or leaves it as a permanent extra draft (drafts can't be deleted via the API) - an accepted,
    one-off cost of testing this feature end-to-end, not something to run on every routine pass."""
    page = driver_performance_versions_page
    draft = _current_draft(driver_api)
    detail = driver_api.performance_version(draft["version_id"])
    assert detail.status == 200, mask(detail.body)

    if detail.data["publish_errors"]:
        # the existing draft isn't valid enough to publish - build a fresh, fully valid one instead
        if page.draft_row().count() == 0:
            page.open()
        page.open_draft_editor()
        page.set_min_distance(1)
        for name in EVENTS:
            page.enable_event(name, weight=25)
        future = (date.today() + timedelta(days=3650)).strftime("%d/%m/%Y")
        page.effective_date_input.fill(future)
        page.change_reason_input.fill("QA regression: valid draft for the publish-block check")
        page.save_draft()
        draft = _current_draft(driver_api)
        detail = driver_api.performance_version(draft["version_id"])
        assert detail.data["publish_errors"] == [], f"could not build a valid draft: {detail.data['publish_errors']}"
    else:
        if page.draft_row().count() == 0:
            page.open()
        page.open_draft_editor()

    requests: list[str] = []
    page.page.on("request", lambda r: requests.append(r.url))
    page.publish()
    page.page.wait_for_timeout(1000)
    made_network_call = any("driver-performance" in u for u in requests)

    after = driver_api.performance_version(draft["version_id"])
    if after.data["status"] == "PUBLISHED":
        return  # bug fixed: Publish Version now works end-to-end through the UI

    if not made_network_call:
        direct = driver_api.performance_publish(draft["version_id"])
        assert direct.status == 200, f"backend rejected a draft with publish_errors == []: {mask(direct.body)}"
        pytest.xfail("known defect: Publish Version is blocked by a broken client-side check once one "
                      "version is already published - clicking it fires no network request and marks no "
                      "field invalid, even though the same draft publishes successfully via a direct API call")

    pytest.fail(f"Publish Version made a network request but the version is still {after.data['status']!r} - "
                "a real failure, not the known client-side-only block")


# --------------------------------------------------------------------------------- FUNCTIONAL COVERAGE
@pytest.mark.functional
@pytest.mark.smoke
def test_effective_version_lookup_matches_profile_today(driver_api):
    today = date.today().isoformat()
    profile = driver_api.performance_profile()
    assert profile.status == 200, mask(profile.body)
    effective_today = profile.data.get("effective_today")

    lookup = driver_api.performance_effective(today)
    assert lookup.status == 200, mask(lookup.body)
    effective = lookup.data.get("effective")

    if effective_today is None:
        assert effective is None, "profile says nothing is effective today but the lookup found a version"
    else:
        assert effective is not None and effective["version_id"] == effective_today["version_id"]


@pytest.mark.functional
def test_published_versions_count_matches_version_history(driver_api):
    profile = driver_api.performance_profile()
    versions = driver_api.performance_versions()
    assert profile.status == 200 and versions.status == 200, (mask(profile.body), mask(versions.body))
    published_in_history = [v for v in versions.data["versions"] if v["status"] == "PUBLISHED"]
    assert profile.data["published_versions"] == len(published_in_history)

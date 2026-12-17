"""Regression suite for defects found exploring the redesigned Route Management
module (Route_Management_claude_chat.md). Follows this engagement's established
xfail convention: each test runs its real assertion, then calls pytest.xfail(...)
only if it detects the OLD, still-broken behavior -- once a bug is fixed, the
same test flips to a plain PASS with no file edits. No numeric bug-ID markers
(reason strings paraphrase the transcript's own wording instead).

Safety: every route this file creates is named "QAAUTO ..." (letters/spaces
only -- see the bracket-stripping test below for why no brackets/hyphens are
used elsewhere) and archived in a `finally`/fixture teardown. Pre-existing
routes are only ever read, never mutated.
"""
import re
import time

import pytest
from playwright.sync_api import expect


def _unique_name(prefix: str) -> str:
    suffix = "".join(chr(ord("A") + int(d)) for d in str(int(time.time() * 1000))[-6:])
    return f"QAAUTO {prefix} {suffix}"


@pytest.fixture
def qa_route(route_page):
    """One disposable QAAUTO route, archived afterward regardless of test outcome."""
    name = _unique_name("Bug")
    route_page.create_route(name, "Noida", "Delhi", vehicle_type="Car/Van", code=f"QA-{int(time.time()) % 100000}")
    yield name
    route_page.archive_route(name)


@pytest.mark.functional
def test_edit_route_does_not_load_vehicle_type_and_save_stays_enabled(route_page):
    """known defect: editing a route opens with Vehicle type blank and Save
    stays enabled, skipping the required-field check Create enforces.
    Read-only: opens Edit on an existing route and inspects state WITHOUT
    ever clicking Save, so the real route is never mutated."""
    row = route_page.table.locator("tbody tr").first
    route_name = row.locator("td").nth(1).inner_text().strip()
    route_page.edit_button(route_name).click()
    route_page.page.wait_for_timeout(1500)

    vehicle_type_text = route_page.vehicle_type_select.inner_text().strip()
    save_disabled = route_page.save_btn.is_disabled()
    route_page.cancel_create_route()

    if vehicle_type_text == "" and not save_disabled:
        pytest.xfail(
            "known defect: Edit route opens with Vehicle type blank and Save is still "
            "enabled, so the required-field check Create enforces is skipped on Edit"
        )
    assert vehicle_type_text != "", f"expected Edit to load the saved Vehicle type, got blank (Save disabled: {save_disabled})"


@pytest.mark.functional
def test_route_details_shows_raw_i18n_keys_instead_of_real_wording(route_page):
    """known defect: Route Details shows raw translation keys (e.g. rm.activity.loading)
    instead of real wording in at least one place. Read-only."""
    row = route_page.table.locator("tbody tr").first
    route_name = row.locator("td").nth(1).inner_text().strip()
    drawer = route_page.open_route_details(route_name)
    text = drawer.all_text()
    drawer.close()

    leak = re.search(r"\brm\.[a-z_.]+", text)
    if leak:
        pytest.xfail(f"known defect: Route Details shows a raw i18n key instead of real wording: {leak.group(0)!r}")
    assert leak is None


@pytest.mark.functional
def test_search_does_not_escape_percent_and_underscore_wildcards(route_page):
    """known defect: search text reaches the backend as an unescaped SQL LIKE
    pattern, so '%' or '_' match every route instead of being treated literally."""
    total_rows = route_page.table.locator("tbody tr").count()
    route_page.search_and_wait("%")
    wildcard_rows = route_page.table.locator("tbody tr").count()
    route_page.clear_search_and_wait()

    if wildcard_rows == total_rows and total_rows > 0:
        pytest.xfail(
            "known defect: searching '%' returns every route (matches total unfiltered count), "
            "indicating the search term reaches the database as an unescaped LIKE wildcard"
        )
    assert wildcard_rows < total_rows, f"expected '%' to act as a literal, non-matching search, got {wildcard_rows} of {total_rows} rows back"


@pytest.mark.functional
def test_assigned_units_are_shown_only_as_imei_with_no_vehicle_name_or_plate(route_page):
    """known defect: the unit selector shows raw IMEI numbers with no vehicle
    name/plate, giving the user no human-readable way to tell vehicles apart.
    Read-only: opens the dialog, reads option text, cancels without saving."""
    row = route_page.table.locator("tbody tr").first
    route_name = row.locator("td").nth(1).inner_text().strip()
    dialog = route_page.open_assign_units(route_name)
    dialog.vehicle_select.click()
    route_page.page.wait_for_timeout(300)
    option_text = route_page.page.get_by_role("option").first.inner_text().strip()
    route_page.page.keyboard.press("Escape")
    dialog.cancel()
    route_page.wait_for_dialog_closed()

    looks_like_bare_imei = bool(re.fullmatch(r"\d{10,20}", option_text.replace(" ", "")))
    if looks_like_bare_imei:
        pytest.xfail(f"known defect: unit selector shows a bare IMEI ({option_text!r}) with no vehicle name or plate")
    assert not looks_like_bare_imei, f"expected a human-readable vehicle label, got what looks like a bare IMEI: {option_text!r}"


@pytest.mark.functional
def test_activity_type_custom_name_is_ignored_in_favor_of_the_code(route_api):
    """known defect: a custom Activity Type's entered Name is ignored -- the
    displayed name is built from the Code instead. Reuses the leftover QA
    activity type from the user's own exploration (code QA_EXPLORE_1,
    displayed as "Qa Explore 1") rather than creating more undeletable junk --
    custom activity types have no delete option in this UI (confirmed live)."""
    resp = route_api.get_activity_types()
    assert resp.status == 200, resp.body
    types = resp.data or []
    leftover = next((t for t in types if t.get("code") == "QA_EXPLORE_1"), None)
    if leftover is None:
        pytest.skip("the QA_EXPLORE_1 leftover activity type is gone - this probe needs a fresh one to reuse")

    expected_from_name = "QA Explore"  # what the user actually typed into the Name field
    expected_from_code = leftover["code"].replace("_", " ").title()  # "Qa Explore 1"
    displayed = leftover.get("name", "")

    if displayed == expected_from_code and displayed != expected_from_name:
        pytest.xfail(
            f"known defect: Activity Type display name {displayed!r} was built from the code "
            f"{leftover['code']!r}, ignoring the Name field the user actually typed"
        )
    assert displayed == expected_from_name, f"expected the entered Name to be preserved, got {displayed!r}"


@pytest.mark.functional
def test_duplicate_route_codes_are_accepted(route_page, route_api, qa_route):
    """known defect: two routes can hold the same Route code at once -- no
    uniqueness check. Edits the disposable QA route's code to collide with
    another QAAUTO route created just for this probe, so no pre-existing
    shared route is ever touched."""
    first_name = qa_route
    second_name = _unique_name("DupCode")
    route_page.create_route(second_name, "Noida", "Delhi", vehicle_type="Car/Van", code="QA-DUPTEST")
    try:
        route_page.edit_button(first_name).click()
        route_page.page.wait_for_timeout(1500)
        route_page.code_input.fill("QA-DUPTEST")
        route_page.save_btn.click()
        route_page.page.wait_for_timeout(1500)
        if not route_page.is_on_path("/settings/route"):
            route_page.reopen()
        route_page.wait_for_loading_to_finish()

        first = route_api.find_by_name(first_name)
        second = route_api.find_by_name(second_name)
        if not (first and second):
            # This shared staging account's route data churns unpredictably
            # from other activity (confirmed independently this session) --
            # inconclusive, not a real failure.
            pytest.skip("one or both QA routes were not found via the API - "
                         "likely swept by this shared account's own data churn, not a real failure")
        codes_collide = first.get("route_code") == second.get("route_code") == "QA-DUPTEST"
    finally:
        route_page.archive_route(second_name)

    if codes_collide:
        pytest.xfail("known defect: two routes can hold the same Route code at once, confirmed via the API")
    assert not codes_collide


@pytest.mark.functional
def test_route_name_silently_drops_brackets_and_hyphens(route_page, route_api):
    """known defect: typing a route name containing brackets/hyphens (e.g.
    "[QA-EXPLORE]") saves with those characters silently stripped and no
    warning to the user. Deliberately uses a bracketed/hyphenated name here
    (unlike every other test in this suite, which avoids them for exactly
    this reason) to probe it directly."""
    typed_name = f"[QA-AUTO] BracketProbe {int(time.time()) % 100000}"
    route_page.create_route(typed_name, "Noida", "Delhi", vehicle_type="Car/Van")
    saved_name = typed_name  # fallback for cleanup if the API lookup below fails
    try:
        saved = next(
            (r for r in (route_api.get_routes().data or []) if "BracketProbe" in r.get("route_name", "")),
            None,
        )
        if not saved:
            pytest.skip("the created route was not found via the API - likely swept by this "
                        "shared account's own data churn, not a real failure")
        saved_name = saved["route_name"]
    finally:
        # Archive via the CONFIRMED real (possibly-stripped) saved name, not
        # by re-scraping the row's text -- confirmed live that re-reading the
        # row after a plain reopen() (no search) could pick up a stale/wrong
        # row once enough other routes exist for this one to no longer be on
        # page 1.
        route_page.archive_route(saved_name)

    if saved_name != typed_name and not any(c in saved_name for c in "[]()-"):
        pytest.xfail(f"known defect: route name {typed_name!r} was saved as {saved_name!r}, silently dropping brackets/hyphens")
    assert saved_name == typed_name, f"expected the exact typed name to be preserved, got {saved_name!r}"


@pytest.mark.functional
def test_revision_history_only_says_edited_with_no_diff(route_page, qa_route):
    """known defect: a route's revision History only records that it was
    "edited", with no record of what field actually changed."""
    name = qa_route
    route_page.edit_button(name).click()
    route_page.page.wait_for_timeout(1500)
    route_page.code_input.fill("QA-HISTTEST")
    route_page.save_btn.click()
    route_page.page.wait_for_timeout(1500)
    if not route_page.is_on_path("/settings/route"):
        route_page.reopen()
    route_page.wait_for_loading_to_finish()
    route_page.page.wait_for_timeout(1000)

    drawer = route_page.open_route_details(name)
    if drawer.history_link.count() == 0:
        drawer.close()
        pytest.skip("no History link present on this route's details drawer")
    drawer.history_link.click()
    route_page.page.wait_for_timeout(1000)
    history_text = route_page.page.locator("body").inner_text()
    drawer.close()

    has_only_generic_entries = "edited" in history_text.lower() and not re.search(r"(changed from|→|->|old value|new value)", history_text, re.I)
    if has_only_generic_entries:
        pytest.xfail("known defect: revision History shows only a generic 'edited' entry with no record of what field changed")
    assert not has_only_generic_entries

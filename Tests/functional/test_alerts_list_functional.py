"""Advanced Alerts > Alert List - UI tests with hybrid UI-vs-API validation.

Read-only checks compare the screen with the alert_rules_list response the page itself received (and with an
independent API call for search and filters). The lifecycle tests (view, edit-open, toggle, delete) run ONLY on a
disabled, App-only QA_AUTO_* rule created for that test on the QA unit B123459 - the page object refuses to toggle or
delete anything else. Pre-existing rules (test-*, test_main) are never changed. CSV ids: LIST-001..028.

Pinned (xfail strict, intended behaviour; not verified by the product owner yet): D8 (status switch has no accessible
name) and D21 (search treats '%' as a wildcard). Edit-and-save belongs to the New Alert / edit-form increment.
"""
import datetime as dt
import re

import pytest
from playwright.sync_api import expect

from Pages.advanced_alerts_list_page import COLUMNS, AlertListPage
from Utils.alerts_list_expectations import expected_list_row

pytestmark = [pytest.mark.alerts, pytest.mark.alerts_ui]

COMPARED = ("Category", "Alert Type", "Alert Name", "Units", "WhatsApp", "Email", "App", "Cooldown", "Alerts / Hour", "Severity", "Status")


def _all_rules(api, **params) -> list[dict]:
    return api.post("alert_rules_list", {"page": 1, "page_size": 100, **params}).data or []


def _api_total(api, **params) -> int:
    return api.post("alert_rules_list", {"page": 1, "page_size": 1, **params}).body["meta"]["total"]


# ------------------------------------------------------------------ LIST-001/002: page, defaults, counters
@pytest.mark.alerts_smoke
def test_page_opens_with_defaults_and_all_controls(alert_list_page: AlertListPage):
    assert alert_list_page.is_on_path(AlertListPage.PATH)
    assert alert_list_page.subtitle.is_visible()
    for control in (alert_list_page.reload_button, alert_list_page.new_alert_button, alert_list_page.search_box, alert_list_page.filter.open_button):
        assert control.is_visible()
    assert alert_list_page.table.headers() == COLUMNS
    assert alert_list_page.pagination.rows_per_page_options() == [5, 10, 20, 50] and alert_list_page.pagination.rows_per_page_value() == 10


@pytest.mark.alerts_smoke
def test_header_count_and_paging_text_match_the_api(alert_list_page: AlertListPage):
    body = alert_list_page.reload()
    total = body["meta"]["total"]
    assert alert_list_page.header_count() == total
    assert alert_list_page.pagination.range() == (1, min(10, total), total)


# ------------------------------------------------------------------ LIST-003..009: every column against the API
@pytest.mark.alerts_smoke
def test_rows_match_the_api(alert_list_page: AlertListPage):
    body = alert_list_page.reload()
    rows, rules = alert_list_page.rows(), body["data"]
    assert len(rows) == len(rules) == min(10, body["meta"]["total"])
    for position, (row, rule) in enumerate(zip(rows, rules), start=1):
        assert row["Sr No"] == str(position)
        expected = expected_list_row(rule)
        for column in COMPARED:
            assert row[column] == expected[column], f"row {position} ({rule['name']}) column {column}: UI '{row[column]}' vs API '{expected[column]}'"


# ------------------------------------------------------------------ LIST-010/011/026: server-side search
@pytest.mark.parametrize("kind", ["rule_name", "alert_type", "upper_case", "no_match"])
def test_search_returns_what_the_api_returns(alert_list_page: AlertListPage, adas_api, qa_fleet_rule, kind):
    rule = qa_fleet_rule()
    alert_list_page.reload()
    term = {"rule_name": rule.body["name"], "alert_type": "speed", "upper_case": "SPEED", "no_match": "zzzz-no-such-rule"}[kind]
    body = alert_list_page.search_for(term)
    expected_total = _api_total(adas_api, search=term)
    assert body["meta"]["total"] == expected_total, f"search '{term}'"
    assert alert_list_page.header_count() == expected_total
    rows = alert_list_page.rows()
    assert len(rows) == min(10, expected_total)
    if kind == "rule_name":
        assert [r["Alert Name"] for r in rows] == [rule.body["name"]]
    if kind in ("alert_type", "upper_case"):
        # the search also matches inside multi-alarm ADAS rules, so compare with the API's own result, not with a substring
        expected_names = [r["name"] for r in _all_rules(adas_api, search=term)][:10]
        assert expected_total >= 1 and [r["Alert Name"] for r in rows] == expected_names
    if kind == "no_match":
        assert rows == [] and alert_list_page.is_empty() and alert_list_page.header_count() == 0
    alert_list_page.clear_search()
    assert alert_list_page.header_count() == _api_total(adas_api)


@pytest.mark.known_defect
@pytest.mark.xfail(strict=True, reason="D21: the search treats '%' as a wildcard, so a literal % matches every rule")
def test_percent_sign_is_searched_literally(alert_list_page: AlertListPage, adas_api):
    body = alert_list_page.search_for("%")
    literal_matches = [r for r in _all_rules(adas_api) if "%" in r["name"] or "%" in r["alert_type_name"]]
    assert body["meta"]["total"] == len(literal_matches)


# ------------------------------------------------------------------ LIST-012: filters
def test_filter_dialog_offers_the_documented_options(alert_list_page: AlertListPage):
    alert_list_page.filter.open()
    assert alert_list_page.filter.options("Severity") == ["All severities", "Critical", "High", "Medium", "Low"]
    assert alert_list_page.filter.options("Status") == ["All statuses", "Active", "Inactive"]
    category = alert_list_page.filter.options("Category")
    assert category[0] == "All categories" and "Fleet" in category
    alert_list_page.filter.close()


FILTERS = [
    ("Category", "Fleet", {"category": "fleet"}, "Category", "Fleet"),
    ("Severity", "Critical", {"severity": "critical"}, "Severity", "Critical"),
    ("Status", "Active", {"is_active": True}, "Status", "Active"),
    ("Status", "Inactive", {"is_active": False}, "Status", "Inactive"),
]


@pytest.mark.parametrize("field, option, api_params, column, shown", FILTERS, ids=[f"{f}={o}" for f, o, *_ in FILTERS])
def test_filter_matches_the_api(alert_list_page: AlertListPage, adas_api, qa_fleet_rule, field, option, api_params, column, shown):
    qa_fleet_rule()                                   # guarantees at least one Inactive, Critical, Fleet rule exists
    alert_list_page.reload()
    body = alert_list_page.apply_filters(**{field: option})
    expected = _api_total(adas_api, **api_params)
    assert body["meta"]["total"] == expected and alert_list_page.header_count() == expected
    assert expected >= 1 and {r[column] for r in alert_list_page.rows()} == {shown}


def test_reset_restores_every_rule(alert_list_page: AlertListPage, adas_api):
    total = _api_total(adas_api)
    alert_list_page.apply_filters(Category="Fleet", Severity="Critical")
    assert alert_list_page.header_count() < total
    alert_list_page.filter.open()
    body = alert_list_page._after(lambda: alert_list_page.filter.reset_and_apply())
    assert body["meta"]["total"] == total == alert_list_page.header_count()


# ------------------------------------------------------------------ LIST-013/014: paging
def test_rows_per_page_and_page_navigation_cover_every_rule_once(alert_list_page: AlertListPage, adas_api):
    total = _api_total(adas_api)
    if total < 6:
        pytest.skip("fewer than 6 rules: nothing to page")
    for size in (5, 10, 20, 50):
        alert_list_page.set_rows_per_page(size)
        assert len(alert_list_page.rows()) == min(size, total)
        assert alert_list_page.pagination.range() == (1, min(size, total), total)
    alert_list_page.set_rows_per_page(5)
    names = [r["Alert Name"] for r in alert_list_page.rows()]
    while alert_list_page.pagination.next.is_enabled():
        alert_list_page.go_next_page()
        names += [r["Alert Name"] for r in alert_list_page.rows()]
    assert len(names) == total and len(set(names)) == total, "every rule exactly once across the pages"
    assert not alert_list_page.pagination.next.is_enabled() and alert_list_page.pagination.first.is_enabled()


def test_reload_reissues_the_request_without_changing_the_count(alert_list_page: AlertListPage):
    before = alert_list_page.header_count()
    body = alert_list_page.reload()
    assert abs(body["meta"]["total"] - before) <= 1 and alert_list_page.header_count() == body["meta"]["total"]


# ------------------------------------------------------------------ LIST-015 (+ view-page fields): QA rule only
def test_view_page_shows_the_rule_exactly_as_saved(alert_list_page: AlertListPage, adas_api, qa_fleet_rule, qa_fleet_unit):
    rule = qa_fleet_rule()
    alert_list_page.reload()
    alert_list_page.search_for(rule.body["name"])
    view = alert_list_page.view(rule.body["name"])
    detail = adas_api.post("alert_rule_detail", {"alert_rule_id": rule.rule_id}).data
    s = view.summary()
    assert view.rule_id() == rule.rule_id
    assert (s["type"], s["name"], s["category"], s["status"]) == ("Speed Alert", rule.body["name"], "Fleet", "Inactive")
    assert s["unit_count"] == "1" and qa_fleet_unit["veh_reg"] in s["units"]
    assert s["conditions"] == ["Speed > 200 km/h"]
    assert (s["severity"], s["hours"].replace("–", "-"), s["days"], s["mode"], s["cooldown"], s["limit"]) == \
        ("Critical", "00:00 - 23:59", "Every day", "Real-time", "15", "—")
    assert (s["channels"], s["emails"], s["mobiles"], s["escalation_enabled"]) == ("App", "—", "—", False)
    shown = dt.datetime.strptime(s["created"], "%b %d, %Y, %I:%M:%S %p")
    saved = dt.datetime.fromisoformat(re.sub(r"(\.\d{6})\d+", r"\1", detail["created_at"]))
    assert abs((shown - saved).total_seconds()) < 2
    view.go_back()
    alert_list_page.wait_loaded()


# ------------------------------------------------------------------ LIST-016 (opening only): edit form is pre-filled
def test_edit_opens_the_prefilled_form_and_cancel_changes_nothing(alert_list_page: AlertListPage, adas_api, qa_fleet_rule):
    rule = qa_fleet_rule()
    before = adas_api.post("alert_rule_detail", {"alert_rule_id": rule.rule_id}).data
    alert_list_page.reload()
    alert_list_page.search_for(rule.body["name"])
    alert_list_page.open_edit(rule.body["name"])
    page = alert_list_page.page
    assert re.search(rf"/rules/{rule.rule_id}/edit/?$", page.url)
    expect(page.get_by_label("Alert Name")).to_have_value(rule.body["name"], timeout=10000)      # the form fills in asynchronously
    page.get_by_role("button", name="Cancel").click()
    alert_list_page.wait_loaded()
    assert adas_api.post("alert_rule_detail", {"alert_rule_id": rule.rule_id}).data["row_version"] == before["row_version"]


# ------------------------------------------------------------------ LIST-018/019: enable and disable from the row
@pytest.mark.alerts_smoke
def test_toggle_enables_and_disables_the_rule(alert_list_page: AlertListPage, adas_api, qa_fleet_rule):
    rule = qa_fleet_rule()
    name = rule.body["name"]
    alert_list_page.reload()
    alert_list_page.search_for(name)
    versions = [adas_api.post("alert_rule_detail", {"alert_rule_id": rule.rule_id}).data["row_version"]]
    for expected_active in (True, False):
        body = alert_list_page.toggle(name)
        assert body["status"] is True and body["data"]["is_active"] is expected_active
        row = alert_list_page.rows()[0]
        assert row["Status"] == ("Active" if expected_active else "Inactive")
        assert alert_list_page.status_switch(name).is_checked() is expected_active
        detail = adas_api.post("alert_rule_detail", {"alert_rule_id": rule.rule_id}).data
        assert detail["is_active"] is expected_active
        versions.append(detail["row_version"])
    assert len(set(versions)) == 3, "row_version must change on every toggle"


# ------------------------------------------------------------------ LIST-020/021/022: delete with confirmation
@pytest.mark.alerts_smoke
def test_delete_asks_for_confirmation_cancel_keeps_confirm_removes(alert_list_page: AlertListPage, adas_api, qa_fleet_rule):
    rule = qa_fleet_rule()
    name = rule.body["name"]
    alert_list_page.reload()
    alert_list_page.search_for(name)
    before_total = _api_total(adas_api)

    assert alert_list_page.delete(name, confirm=False) is None                     # LIST-021 cancel
    assert adas_api.post("alert_rule_detail", {"alert_rule_id": rule.rule_id}).status == 200
    assert alert_list_page.row(name).is_visible()

    alert_list_page.row(name).get_by_role("button", name="Delete alert").click()    # LIST-020 the dialog
    alert_list_page.confirm.wait_open()
    text = alert_list_page.confirm.message()
    assert f'delete the alert "{name}" (Speed Alert)' in text and "This action cannot be undone." in text
    with alert_list_page.page.expect_response(lambda r: "alert_rule_delete.php" in r.url) as info:   # LIST-022 confirm
        alert_list_page.confirm.confirm()
    assert info.value.json()["message"] == "Alert rule deleted"
    adas_api.registry.discard("fleet", rule.rule_id)
    alert_list_page.page.wait_for_timeout(800)
    assert adas_api.post("alert_rule_detail", {"alert_rule_id": rule.rule_id}).status == 404
    assert alert_list_page.rows() == [] or name not in [r["Alert Name"] for r in alert_list_page.rows()]
    assert _api_total(adas_api) == before_total - 1


# ------------------------------------------------------------------ New Alert entry point
def test_new_alert_button_opens_the_create_form(alert_list_page: AlertListPage):
    alert_list_page.new_alert_button.click()
    alert_list_page.page.wait_for_url(re.compile(r"/rules/new/?$"))
    assert alert_list_page.page.get_by_role("button", name="Create Alert").is_visible()


# ------------------------------------------------------------------ pinned defect: D8
@pytest.mark.known_defect
@pytest.mark.xfail(strict=True, reason="D8: the status switch in each row has no accessible name")
def test_status_switch_has_an_accessible_name(alert_list_page: AlertListPage, qa_fleet_rule):
    rule = qa_fleet_rule()
    alert_list_page.reload()
    alert_list_page.search_for(rule.body["name"])
    named = alert_list_page.row(rule.body["name"]).get_by_role("switch", name=re.compile(r".+"))
    assert named.count() == 1

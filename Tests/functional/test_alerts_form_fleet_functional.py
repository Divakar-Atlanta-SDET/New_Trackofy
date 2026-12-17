"""Advanced Alerts > New Alert / Edit Alert form (Fleet, Speed Alert) - UI tests with API validation.

Rules created through the form are QA_AUTO_* only: disabled, App-only, on the QA unit B123459. The browser-level guard
(Utils/alerts_ui_guard.py) aborts anything else, the `fleet_form` fixture deletes whatever a test created (even one a
failing test never saw) and fails the run if a rule is left behind. Invalid submissions are only attempted with a QA
name, so even if the server accepted one it would be a deletable QA rule. CSV ids: CRT-001..CRT-077, LIST-016/017, NF-011.

Pinned (xfail strict, intended behaviour; not verified by the product owner yet): D6 section numbering, D7 default Speed
operator, D12 malformed summary sentence.
"""
import re

import pytest
from playwright.sync_api import expect

from Pages.advanced_alerts_list_page import AlertListPage
from Pages.advanced_alerts_rule_form_page import DAYS, FleetFormPage
from Utils.alerts_fixtures import adopt_run_rules

pytestmark = [pytest.mark.alerts, pytest.mark.alerts_ui]

SPEED_SECTIONS = [(1, "Alert type"), (2, "Select Unit"), (3, "Conditions"), (4, "Severity bands"), (5, "Schedule"),
                  (6, "Delivery"), (7, "Notifications"), (8, "Acknowledgement")]


def _fill_valid_speed(form: FleetFormPage, name: str, unit: str, value: int = 200):
    """A valid, can-never-fire, disabled, App-only Speed rule (speed > 200 km/h)."""
    form.select_type("Speed Alert")
    form.set_name(name)
    form.select_units(unit)
    form.set_speed(">", value)
    form.set_app_only()
    form.set_enabled(False)


# ------------------------------------------------------------------ CRT-001: initial state
@pytest.mark.alerts_smoke
def test_form_starts_with_only_the_alert_type_section(fleet_form: FleetFormPage):
    assert fleet_form.section_titles() == [(1, "Alert type")]
    assert fleet_form.create_button.is_disabled(), "Create Alert must stay disabled until an alert type is chosen"
    assert fleet_form.name.input_value() == "" and fleet_form.severity_text() == "Medium"
    assert not fleet_form.units.count()


# ------------------------------------------------------------------ CRT-002: catalogue
def test_alert_type_options_match_the_catalogue(fleet_form: FleetFormPage, adas_api):
    catalogue = {t["name"] for t in adas_api.post("alert_types", {}).data if t["category"] == "fleet"}
    options = fleet_form.type_options()
    assert catalogue <= set(options) and len(catalogue) == 15
    assert "ADAS Alert Configuration" in options and set(options) - catalogue == {"ADAS Alert Configuration"}


# ------------------------------------------------------------------ CRT-059 / CRT-060: default severity
def test_default_severity_of_every_fleet_type_and_reset_on_change(fleet_form: FleetFormPage, adas_api):
    types = [t for t in adas_api.post("alert_types", {}).data if t["category"] == "fleet"]
    for t in types:
        fleet_form.select_type(t["name"])
        assert fleet_form.severity_text() == t["default_severity"].capitalize(), t["name"]
    fleet_form.select_type("Speed Alert")
    fleet_form.set_severity("Low")
    fleet_form.select_type("Idle Alert")
    assert fleet_form.severity_text() == "Medium", "changing the type must reset the severity to the new type's default"


# ------------------------------------------------------------------ CRT-003 / CRT-017: Speed form and defaults
@pytest.mark.alerts_smoke
def test_speed_form_sections_and_defaults(fleet_form: FleetFormPage):
    fleet_form.select_type("Speed Alert")
    assert fleet_form.section_titles() == SPEED_SECTIONS
    assert fleet_form.severity_text() == "Critical"
    assert fleet_form.speed_value.input_value() == ""
    assert fleet_form.days_pressed() == list(DAYS) and fleet_form.every_day.is_disabled()
    assert fleet_form.schedule_text() == ("00:00", "23:59")
    assert fleet_form.delivery_mode_selected() == "Real-time"
    assert fleet_form.cooldown.input_value() == "15" and fleet_form.alerts_per_hour.input_value() == ""
    assert fleet_form.channels_checked() == ["App"]
    assert not fleet_form.require_ack.is_checked() and fleet_form.enabled.is_checked()
    assert fleet_form.scope.get_by_role("button", name="Specific units").get_attribute("aria-pressed") == "true"


# ------------------------------------------------------------------ CRT-006: validation sends nothing
def test_submitting_an_incomplete_form_shows_errors_and_sends_nothing(fleet_form: FleetFormPage, qa_namer):
    fleet_form.select_type("Speed Alert")
    fleet_form.set_name(qa_namer.name("FLT"))
    sent = fleet_form.requests_to("alert_rule_create")
    fleet_form.create_button.click()
    fleet_form.banner.wait_for(state="visible")
    sent.stop()
    assert sent.count == 0 and re.search(r"/rules/new/?$", fleet_form.page.url)
    assert set(fleet_form.problem_messages()) == {"Select at least one unit.", "Speed: enter a value."}


# ------------------------------------------------------------------ CRT-009 / CRT-025 / CRT-039 / CRT-070: client-side limits
def test_field_limits_are_declared_on_the_inputs(fleet_form: FleetFormPage):
    fleet_form.select_type("Speed Alert")
    assert fleet_form.name.get_attribute("maxlength") == "120"
    fleet_form.set_name("x" * 130)
    assert len(fleet_form.name.input_value()) == 120, "the name field must stop at 120 characters"
    assert (float(fleet_form.speed_value.get_attribute("min")), float(fleet_form.speed_value.get_attribute("max"))) == (1.0, 200.0)
    assert (fleet_form.cooldown.get_attribute("min"), fleet_form.cooldown.get_attribute("max")) == ("0", "1440")
    assert fleet_form.alerts_per_hour.get_attribute("min") == "1"


@pytest.mark.parametrize("field, value", [("speed", 0), ("speed", 201), ("cooldown", -1), ("cooldown", 1441), ("per_hour", 0)])
def test_out_of_range_values_are_blocked_in_the_browser(fleet_form: FleetFormPage, qa_namer, field, value):
    _fill_valid_speed(fleet_form, qa_namer.name("FLT"), "B123459")
    {"speed": fleet_form.speed_value.fill, "cooldown": fleet_form.set_cooldown, "per_hour": fleet_form.set_alerts_per_hour}[field](str(value))
    sent = fleet_form.requests_to("alert_rule_create")
    fleet_form.create_button.click()
    fleet_form.page.wait_for_timeout(1500)
    sent.stop()
    assert sent.count == 0, f"{field}={value} was submitted although it is outside the allowed range"
    assert re.search(r"/rules/new/?$", fleet_form.page.url)


# ------------------------------------------------------------------ CRT-049 / CRT-072: acknowledgement reveals escalation
def test_requiring_acknowledgement_reveals_the_escalation_section(fleet_form: FleetFormPage):
    fleet_form.select_type("Speed Alert")
    assert (9, "Escalation") not in fleet_form.section_titles()
    fleet_form.set_require_ack(True)
    fleet_form.page.wait_for_timeout(500)
    assert (9, "Escalation") in fleet_form.section_titles()
    fleet_form.set_require_ack(False)
    fleet_form.page.wait_for_timeout(500)
    assert (9, "Escalation") not in fleet_form.section_titles()


# ------------------------------------------------------------------ CRT-053 / CRT-058 / CRT-011: create through the UI
@pytest.mark.alerts_smoke
def test_creating_a_rule_through_the_form_saves_exactly_what_was_entered(fleet_form: FleetFormPage, adas_api, qa_namer, qa_fleet_unit):
    name = qa_namer.name("FLT")
    _fill_valid_speed(fleet_form, name, qa_fleet_unit["veh_reg"])
    status, body = fleet_form.submit("alert_rule_create")
    assert status == 201 and body["message"] == "Alert rule created"
    rule_id = int(body["data"]["alert_rule_id"])
    adas_api.registry.add("fleet", rule_id, name, "adas")
    fleet_form.page.wait_for_url(re.compile(r"/settings/advanced-alerts/rules/?$"))
    detail = adas_api.post("alert_rule_detail", {"alert_rule_id": rule_id}).data
    assert (detail["name"], detail["alert_type_key"], detail["severity"], detail["scope"]) == (name, "speed", "critical", "vehicle")
    assert [v["veh_reg"] for v in detail["vehicle_ids"]] == [qa_fleet_unit["veh_reg"]]
    assert [(c["condition_key"], c["operator"], str(c["value"])) for c in detail["conditions"]] == [("speed", ">", "200")]
    assert detail["schedule"] == {"start_time": "00:00", "end_time": "23:59", "active_days": list(DAYS)}
    assert (detail["throttling"]["delivery_mode"], detail["throttling"]["cooldown_minutes"], detail["throttling"]["max_alerts_per_hour"]) == ("realtime", 15, None)
    assert detail["notification"]["channels"] == ["app"] and detail["ack_required"] is False and detail["is_active"] is False


# ------------------------------------------------------------------ CRT-056: double click creates one rule
def test_double_clicking_create_makes_a_single_rule(fleet_form: FleetFormPage, adas_api, qa_namer, qa_fleet_unit, alerts_run_id):
    name = qa_namer.name("FLT")
    _fill_valid_speed(fleet_form, name, qa_fleet_unit["veh_reg"])
    fleet_form.create_button.dblclick()
    fleet_form.page.wait_for_url(re.compile(r"/settings/advanced-alerts/rules/?$"), timeout=20000)
    fleet_form.page.wait_for_timeout(1500)
    adopt_run_rules(adas_api, alerts_run_id)                       # make sure every duplicate would be cleaned up
    rows = adas_api.post("alert_rules_list", {"page": 1, "page_size": 100, "search": name}).data
    assert [r["name"] for r in rows].count(name) == 1, f"a double click created {len(rows)} rules named {name}"


# ------------------------------------------------------------------ CRT-077: cancel
def test_cancel_returns_to_the_list_and_creates_nothing(fleet_form: FleetFormPage, adas_api, qa_namer):
    name = qa_namer.name("FLT")
    fleet_form.select_type("Speed Alert")
    fleet_form.set_name(name)
    fleet_form.cancel_button.click()
    fleet_form.page.wait_for_url(re.compile(r"/settings/advanced-alerts/rules/?$"))
    assert adas_api.post("alert_rules_list", {"page": 1, "page_size": 10, "search": name}).data == []


# ------------------------------------------------------------------ LIST-016 / LIST-017 / CRT-058 / NF-011: edit form
def _open_edit(alert_list_page: AlertListPage, name: str) -> FleetFormPage:
    alert_list_page.reload()
    alert_list_page.search_for(name)
    alert_list_page.open_edit(name)
    form = FleetFormPage(alert_list_page.page)
    form.wait_loaded()
    expect(form.name).to_have_value(name, timeout=10000)          # the form fills in asynchronously
    return form


def test_edit_form_is_prefilled_with_every_saved_value(alert_list_page: AlertListPage, adas_api, qa_fleet_rule, qa_fleet_unit):
    rule = qa_fleet_rule()
    form = _open_edit(alert_list_page, rule.body["name"])
    assert form.selected_type() == "Speed Alert" and form.severity_text() == "Critical"
    assert qa_fleet_unit["veh_reg"] in form.selected_units_text()
    assert form.operator_text() == ">" and form.speed_value.input_value() == "200"
    assert form.days_pressed() == list(DAYS) and form.schedule_text() == ("00:00", "23:59")
    assert form.delivery_mode_selected() == "Real-time" and form.cooldown.input_value() == "15" and form.alerts_per_hour.input_value() == ""
    assert form.channels_checked() == ["App"] and not form.require_ack.is_checked() and not form.enabled.is_checked()
    form.cancel_button.click()


@pytest.mark.alerts_smoke
def test_edit_and_save_persists_the_change_and_keeps_everything_else(alert_list_page: AlertListPage, adas_api, qa_fleet_rule):
    rule = qa_fleet_rule()
    before = adas_api.post("alert_rule_detail", {"alert_rule_id": rule.rule_id}).data
    form = _open_edit(alert_list_page, rule.body["name"])
    form.set_cooldown(20)
    form.set_alerts_per_hour(3)
    form.set_severity("High")
    status, body = form.submit("alert_rule_update", edit=True)
    assert status == 200 and body["message"] == "Alert rule updated"
    after = adas_api.post("alert_rule_detail", {"alert_rule_id": rule.rule_id}).data
    assert (after["throttling"]["cooldown_minutes"], after["throttling"]["max_alerts_per_hour"], after["severity"]) == (20, 3, "high")
    assert after["row_version"] != before["row_version"] and after["created_at"] == before["created_at"]
    for key in ("name", "alert_type_id", "scope", "vehicle_ids", "conditions", "schedule", "notification", "ack_required", "is_active", "escalation"):
        assert after[key] == before[key], f"'{key}' changed although only cooldown, alerts/hour and severity were edited"


# ------------------------------------------------------------------ pinned defects (intended behaviour)
@pytest.mark.known_defect
@pytest.mark.xfail(strict=True, reason="D6: section numbers are not re-flowed when 'Severity bands' is absent (Ignition shows 1, 2, 3, 5, 6, 7)")
def test_section_numbers_run_consecutively(fleet_form: FleetFormPage):
    fleet_form.select_type("Ignition Alert")
    numbers = [n for n, _ in fleet_form.section_titles()]
    assert numbers == list(range(1, len(numbers) + 1)), numbers


@pytest.mark.known_defect
@pytest.mark.xfail(strict=True, reason="D7: the Speed operator defaults to '=' (a 'speed above X' rule needs '>')")
def test_default_speed_operator_is_a_comparison_not_equality(fleet_form: FleetFormPage):
    fleet_form.select_type("Speed Alert")
    assert fleet_form.operator_text() in (">", ">=")


@pytest.mark.known_defect
@pytest.mark.xfail(strict=True, reason="D12: the summary reads 'Speed Alert: when Speed = on 0 units' while the value is empty")
def test_summary_sentence_is_well_formed_while_the_value_is_empty(fleet_form: FleetFormPage):
    fleet_form.select_type("Speed Alert")
    assert "= on" not in fleet_form.summary.first.inner_text()

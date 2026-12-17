"""Advanced Alerts > New Alert (ADAS Alert Configuration) - UI tests with API validation.

An ADAS save creates one rule per alarm x unit and RE-SAVING an existing pair UPDATES it, so the only save these tests
make is ONE alarm x ONE unit for the ADAS QA unit (DL1PD9300-ADAS) and only when no real rule covers that pair (the
`qa_adas_target` fixture skips otherwise: B123459 is fully covered by rule 862). Everything created is disabled, App-only
and named QA_AUTO_ADAS_*; the browser-level guard aborts anything else and the fixtures delete it afterwards.
CSV ids: ADAS-001..ADAS-010, CRT-*.
"""
import re

import pytest
from playwright.sync_api import expect

from Pages.advanced_alerts_adas_form_page import AdasFormPage

pytestmark = [pytest.mark.alerts, pytest.mark.alerts_ui]

ADAS_SECTIONS = [(1, "Alert type"), (2, "Select Unit"), (3, "ADAS Alarm Catalogue"), (4, "Priority"), (5, "Delivery"),
                 (6, "Active Hours"), (7, "Notifications"), (8, "Acknowledgement")]


# ------------------------------------------------------------------ ADAS-001: sections and units
@pytest.mark.alerts_smoke
def test_adas_form_has_its_own_sections_and_no_severity_select(adas_form: AdasFormPage):
    assert adas_form.section_titles() == ADAS_SECTIONS
    assert adas_form.severity.count() == 0, "ADAS rules have a Priority, not a Severity"
    assert adas_form.priority_text() == "Warning"


def test_only_mdvr_units_are_offered(adas_form: AdasFormPage, adas_api):
    expected = {v["veh_reg"] for v in adas_api.post("alert_rules_eligible_vehicles", {"is_mdvr": True}).data if v["eligible"]}
    adas_form.units.click()
    offered = {t.strip() for t in adas_form.page.get_by_role("option").all_inner_texts()} - {"Select Language", "Arabic", "French", "Hindi", "Japanese",
                                                                                              "Korean", "Portuguese (Brazil)", "Spanish"}
    adas_form.page.keyboard.press("Escape")
    assert offered == expected, f"offered {sorted(offered)} vs MDVR units {sorted(expected)}"


# ------------------------------------------------------------------ ADAS-002: the 53-alarm catalogue
def test_catalogue_lists_every_alarm_of_the_api(adas_form: AdasFormPage, adas_api):
    catalogue = {a["alarm_name"] for a in adas_api.post("adas_catalogue", {}).data}
    assert len(catalogue) == 53 and set(adas_form.alarm_names()) == catalogue


def test_alarm_search_narrows_the_list_in_the_browser(adas_form: AdasFormPage, adas_api):
    catalogue = [a["alarm_name"] for a in adas_api.post("adas_catalogue", {}).data]
    adas_form.search_alarms("speed")
    shown = adas_form.alarm_names()
    assert shown and set(shown) == {n for n in catalogue if "speed" in n.lower()}
    adas_form.search_alarms("zzzz-no-such-alarm")
    assert adas_form.alarm_names() == []
    adas_form.search_alarms("")
    assert len(adas_form.alarm_names()) == 53


# ------------------------------------------------------------------ ADAS-003: alarm x unit counter (nothing is saved)
def test_counter_shows_alarms_times_units_equals_alerts(adas_form: AdasFormPage, adas_api, adas_qa_alarm, qa_adas_unit):
    assert adas_form.counts() == (0, 0, 0)
    adas_form.select_units(qa_adas_unit["veh_reg"])
    adas_form.select_alarm(adas_qa_alarm["alarm_name"])
    assert adas_form.counts() == (1, 1, 1)
    adas_form.select_all.check()
    assert adas_form.counts() == (53, 1, 53)
    adas_form.select_all.uncheck()
    assert adas_form.counts() == (0, 1, 0)


# ------------------------------------------------------------------ ADAS-006 / ADAS-010: defaults follow the catalogue
def test_priority_and_channels_default_from_the_selected_alarm(adas_form: AdasFormPage, adas_api):
    catalogue = adas_api.post("adas_catalogue", {}).data
    samples = {a["default_priority"]: a for a in catalogue}                      # one alarm per distinct default priority
    assert len(samples) >= 2
    for priority, alarm in samples.items():
        adas_form.select_alarm(alarm["alarm_name"])
        # the form updates Priority and the channels AFTER the tick, so assert with retries (verified: 53 of 53 alarms follow the catalogue)
        expect(adas_form.priority).to_have_text(re.compile(rf"^\s*{priority}\s*$"), timeout=5000)
        expect(adas_form.channel("WhatsApp")).to_be_checked(checked=alarm["default_whatsapp"], timeout=5000)
        expect(adas_form.channel("Email")).to_be_checked(checked=alarm["default_email"], timeout=5000)
        adas_form.alarm(alarm["alarm_name"]).uncheck()


def test_adas_defaults_for_delivery_hours_and_flags(adas_form: AdasFormPage):
    assert adas_form.delivery_mode_selected() == "Real-time"
    assert adas_form.cooldown.input_value() == "15" and adas_form.alerts_per_hour.input_value() == ""
    assert adas_form.schedule_text() == ("00:00", "23:59") and len(adas_form.days_pressed()) == 7
    assert not adas_form.require_ack.is_checked() and adas_form.enabled.is_checked()


# ------------------------------------------------------------------ validation: nothing is sent
def test_submitting_an_empty_adas_form_sends_nothing(adas_form: AdasFormPage, qa_namer):
    adas_form.set_name(qa_namer.name("ADAS"))
    sent = adas_form.requests_to("adas_rule_save")
    adas_form.create_button.click()
    adas_form.page.wait_for_timeout(1200)
    sent.stop()
    assert sent.count == 0 and re.search(r"/rules/new/?$", adas_form.page.url)
    problems = " ".join(adas_form.problem_messages()).lower()
    assert "unit" in problems and "alarm" in problems, adas_form.problem_messages()


# ------------------------------------------------------------------ ADAS-004: create through the UI (one alarm x one unit)
@pytest.mark.alerts_smoke
def test_saving_one_alarm_on_one_unit_creates_exactly_one_disabled_app_only_rule(adas_form: AdasFormPage, adas_api, qa_namer, qa_adas_target,
                                                                                qa_adas_unit, adas_qa_alarm):
    name = qa_namer.name("ADAS")
    adas_form.set_name(name)
    adas_form.select_units(qa_adas_unit["veh_reg"])
    adas_form.select_alarm(adas_qa_alarm["alarm_name"])
    adas_form.set_app_only()
    adas_form.set_enabled(False)
    assert adas_form.counts() == (1, 1, 1)
    status, body = adas_form.submit("adas_rule_save")
    assert status == 200 and body["meta"]["created"] == 1 and body["meta"]["updated"] == 0 and len(body["data"]) == 1
    row = body["data"][0]
    adas_api.registry.add("adas", row["adas_rule_id"], name, "adas")
    adas_form.page.wait_for_url(re.compile(r"/settings/advanced-alerts/rules"))
    detail = adas_api.post("adas_rule_detail", {"adas_rule_id": row["adas_rule_id"]}).data
    assert (detail["name"], detail["alert_master_id"], detail["priority"]) == (name, adas_qa_alarm["alert_master_id"], adas_qa_alarm["default_priority"])
    assert [v["vehicle_id"] for v in detail["vehicles"]] == [qa_adas_unit["vehicle_id"]]
    assert (detail["app_enabled"], detail["whatsapp_enabled"], detail["email_enabled"], detail["is_active"]) == (True, False, False, False)
    assert (detail["delivery_mode"], detail["cooldown_minutes"], detail["max_alerts_per_hour"], detail["ack_required"]) == ("realtime", 15, None, False)


def test_cancel_returns_to_the_list_and_saves_nothing(adas_form: AdasFormPage, adas_api, qa_namer):
    name = qa_namer.name("ADAS")
    adas_form.set_name(name)
    adas_form.cancel_button.click()
    adas_form.page.wait_for_url(re.compile(r"/settings/advanced-alerts/rules/?$"))
    assert all(r["name"] != name for r in adas_api.post("adas_rules_list", {"page": 1, "page_size": 100}).data or [])

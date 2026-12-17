"""Advanced Alerts > New Alert (CAN Parameter Alert) - UI tests with API validation, on the CAN_TEST account.

The only save these tests make is ONE rule for the dedicated CAN QA unit (DL1PD-8096-Nangloi Depot): named QA_AUTO_CAN_*,
disabled, App-only, High limit 9999 (cannot be reached). The browser-level guard aborts anything else and the fixtures
delete what was created. CSV ids: CAN-*, CRT-*.
"""
import re

import pytest

from Pages.advanced_alerts_can_form_page import CONDITION_FIELDS, CanFormPage

pytestmark = [pytest.mark.alerts, pytest.mark.alerts_ui]


def _with_unit(label: str, unit: str | None) -> str:
    return f"{label} ({unit})" if unit else label


@pytest.fixture
def can_labels(can_api, qa_can_target) -> dict:
    """The texts the form is expected to show for the QA target, derived from the API (not hard-coded)."""
    protocols = can_api.post("can_protocols", {}).data
    protocol = next(p for p in protocols if p["protocol_code"] == qa_can_target["protocol_code"])
    metrics = can_api.post("can_protocol_metrics", {"protocol_code": qa_can_target["protocol_code"]}).data
    metric = next(m for m in metrics if m["metric_code"] == qa_can_target["metric_code"])
    units = can_api.post("can_protocol_vehicles", {"protocol_code": qa_can_target["protocol_code"]}).data
    unit = next(u for u in units if u["vehicle_id"] == qa_can_target["vehicle_id"])
    return {"protocol": f'{protocol["protocol_name"]} ({protocol["vehicle_count"]})', "metric": _with_unit(metric["label"], metric.get("unit")),
            "unit": unit["veh_reg"]}


# ------------------------------------------------------------------ sections and lists come from the API
@pytest.mark.alerts_smoke
def test_can_form_has_the_conditions_section(can_form: CanFormPage):
    titles = [t for _, t in can_form.section_titles()]
    assert titles[:3] == ["Alert type", "Select Unit", "Conditions"] and "Acknowledgement" in titles
    assert can_form.severity.count() == 1


def test_protocol_list_matches_the_api(can_form: CanFormPage, can_api):
    expected = {f'{p["protocol_name"]} ({p["vehicle_count"]})' for p in can_api.post("can_protocols", {}).data}
    assert set(can_form.protocol_options()) == expected


def test_units_and_metrics_follow_the_chosen_protocol(can_form: CanFormPage, can_api, qa_can_target, can_labels):
    can_form.select_protocol(can_labels["protocol"])
    code = qa_can_target["protocol_code"]
    expected_units = {u["veh_reg"] for u in can_api.post("can_protocol_vehicles", {"protocol_code": code}).data}
    can_form.units.click()
    offered = {t.strip() for t in can_form.page.get_by_role("option").all_inner_texts()}
    can_form.page.keyboard.press("Escape")
    assert expected_units <= offered, f"missing units: {sorted(expected_units - offered)}"
    expected_metrics = {_with_unit(m["label"], m.get("unit")) for m in can_api.post("can_protocol_metrics", {"protocol_code": code}).data}
    assert set(can_form.metric_options()) == expected_metrics


def test_units_are_offered_only_after_a_protocol_is_chosen(can_form: CanFormPage, can_labels):
    assert can_form.units.count() == 0
    can_form.select_protocol(can_labels["protocol"])
    assert can_form.units.count() == 1


def test_limit_label_carries_the_unit_of_the_chosen_metric(can_form: CanFormPage, can_api, qa_can_target, can_labels):
    can_form.select_protocol(can_labels["protocol"])
    can_form.select_metric(can_labels["metric"])
    metrics = can_api.post("can_protocol_metrics", {"protocol_code": qa_can_target["protocol_code"]}).data
    expected = next(m for m in metrics if m["metric_code"] == qa_can_target["metric_code"]).get("unit")
    assert can_form.limit_unit_suffix("High limit") == (expected or None)


# ------------------------------------------------------------------ condition modes
def test_condition_modes_show_the_matching_limit_fields(can_form: CanFormPage, can_labels):
    can_form.select_protocol(can_labels["protocol"])
    assert can_form.condition_options() == list(CONDITION_FIELDS)
    for mode, labels in CONDITION_FIELDS.items():
        can_form.select_condition(mode)
        assert can_form.limit_labels() == list(labels), mode
    assert can_form.limit_note.is_visible()


# ------------------------------------------------------------------ validation: nothing is sent
def test_submitting_an_empty_can_form_sends_nothing(can_form: CanFormPage, qa_namer):
    can_form.set_name(qa_namer.name("CAN"))
    sent = can_form.requests_to("can_rule_save")
    can_form.create_button.click()
    can_form.page.wait_for_timeout(1200)
    sent.stop()
    assert sent.count == 0 and re.search(r"/rules/new/?$", can_form.page.url)
    assert can_form.banner.is_visible() and can_form.problem_messages()


# ------------------------------------------------------------------ create through the UI
@pytest.mark.alerts_smoke
def test_saving_a_can_rule_stores_exactly_what_was_entered(can_form: CanFormPage, can_api, qa_namer, qa_can_target, can_labels):
    name = qa_namer.name("CAN")
    can_form.set_name(name)
    can_form.select_protocol(can_labels["protocol"])
    can_form.select_units(can_labels["unit"])
    can_form.select_metric(can_labels["metric"])
    can_form.set_limits("High", 9999)
    can_form.set_app_only()
    can_form.set_enabled(False)
    status, body = can_form.submit("can_rule_save")
    assert status == 200 and len(body["data"]) == 1
    rid = body["data"][0]["can_rule_id"]
    can_api.registry.add("can", rid, name, "can")
    can_form.page.wait_for_url(re.compile(r"/settings/advanced-alerts/rules"))
    d = can_api.post("can_rule_detail", {"can_rule_id": rid}).data
    assert (d["name"], d["protocol_code"], d["is_active"]) == (name, qa_can_target["protocol_code"], False)
    assert [(c["metric_code"], c["min"], c["max"]) for c in d["conditions"]] == [(qa_can_target["metric_code"], None, 9999)]
    assert [v["vehicle_id"] for v in d["vehicles"]] == [qa_can_target["vehicle_id"]]
    assert d["notification"]["channels"] == ["app"] and d["ack_required"] is False


def test_cancel_returns_to_the_list_and_saves_nothing(can_form: CanFormPage, can_api, qa_namer):
    name = qa_namer.name("CAN")
    can_form.set_name(name)
    can_form.cancel_button.click()
    can_form.page.wait_for_url(re.compile(r"/settings/advanced-alerts/rules/?$"))
    assert all(r["name"] != name for r in can_api.post("can_rules_list", {"page": 1, "page_size": 100}).data or [])

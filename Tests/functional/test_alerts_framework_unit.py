"""Offline unit tests for the Advanced Alerts automation framework itself (no network, no browser).

They prove the safety guard blocks everything that is not a QA_AUTO_ record created by this run, and that the
shared invariant/contract helpers behave - so a broken guard can never silently allow a dangerous call.
"""
import datetime as dt

import pytest

from Utils.alerts_api import AlertsApi, QaRegistry, UnsafeMutation, mask
from Utils.alerts_factories import QaNamer, adas_rule_payload, can_rule_payload, fleet_rule_payload
from Utils.alerts_invariants import (IST, cooldown_violations, delivery_conflicts, future_dated, message_mismatches,
                                     parse_dt, speed_violations)
from Utils.alerts_schema import assert_shape

pytestmark = [pytest.mark.alerts]


@pytest.fixture
def api():
    registry = QaRegistry()
    registry.add("fleet", 17, "QA_AUTO_FLT_1_1", "adas")
    registry.add("adas", 833, "QA_AUTO_ADAS_1_2", "adas")
    registry.add_event(555)
    return AlertsApi("adas", request_context=None, token_provider=lambda force=False: "x", registry=registry)


# ---------------------------------------------------------------- guard: what must be BLOCKED
@pytest.mark.parametrize("endpoint, body", [
    ("alert_rule_delete", {"alert_rule_id": 16, "row_version": "x"}),            # pre-existing customer rule
    ("alert_rule_update", {"alert_rule_id": 16, "name": "QA_AUTO_FLT_1_1"}),      # QA-looking name, foreign id
    ("alert_rule_status", {"alert_rule_id": 16, "is_active": True}),
    ("adas_rule_delete", {"adas_rule_ids": [833, 834]}),                          # one foreign id in the batch
    ("adas_rule_status", {"adas_rule_ids": [999], "is_active": False}),
    ("can_rule_delete", {"can_rule_ids": [100]}),
    ("alert_event_ack", {"event_id": 3035002}),                                   # real event
    ("alert_event_resolve", {"event_id": 3035002}),
    ("alert_event_read", {"event_id": "abc"}),
    ("alert_rule_delete", {}),                                                    # no id at all
])
def test_guard_blocks_records_not_owned_by_this_run(api, endpoint, body):
    with pytest.raises(UnsafeMutation):
        api.check_mutation(endpoint, body)


def _fleet(**kw):
    return fleet_rule_payload(name="QA_AUTO_FLT_1_9", alert_type_id=5, vehicle_id=1, **kw)


@pytest.mark.parametrize("endpoint, body", [
    ("alert_rule_create", {**_fleet(), "name": "customer rule"}),                                   # not a QA name
    ("alert_rule_create", _fleet(is_active=True)),                                                  # must start disabled
    ("alert_rule_create", _fleet(notification={"channels": ["app", "email"], "emails": [], "mobiles": []})),
    ("alert_rule_create", _fleet(notification={"channels": ["app"], "emails": ["a@example.invalid"], "mobiles": []})),
    ("adas_rule_save", adas_rule_payload(name="QA_AUTO_ADAS_1_9", vehicle_id=1, alert_master_id=1, email_enabled=True)),
    ("adas_rule_save", adas_rule_payload(name="QA_AUTO_ADAS_1_9", vehicle_id=1, alert_master_id=1, whatsapp_enabled=True)),
    ("adas_rule_save", adas_rule_payload(name="QA_AUTO_ADAS_1_9", vehicle_id=1, alert_master_id=1, vehicle_ids=[1, 2, 3])),  # bulk
    ("adas_rule_save", adas_rule_payload(name="QA_AUTO_ADAS_1_9", vehicle_id=1, alert_master_id=1, alert_master_ids=[1, 2, 3])),
    ("can_rule_save", can_rule_payload(name="QA_AUTO_CAN_1_9", vehicle_id=1, protocol_code="p", metric_code="m", is_active=True)),
])
def test_guard_blocks_unsafe_creates(api, endpoint, body):
    with pytest.raises(UnsafeMutation):
        api.check_mutation(endpoint, body)


# ---------------------------------------------------------------- guard: what must be ALLOWED
@pytest.mark.parametrize("endpoint, body", [
    ("alert_rule_create", _fleet()),
    ("adas_rule_save", adas_rule_payload(name="QA_AUTO_ADAS_1_9", vehicle_id=1, alert_master_id=1)),
    ("can_rule_save", can_rule_payload(name="QA_AUTO_CAN_1_9", vehicle_id=1, protocol_code="p", metric_code="m")),
    ("alert_rule_delete", {"alert_rule_id": 17, "row_version": "x"}),
    ("alert_rule_status", {"alert_rule_id": 17, "is_active": True}),
    ("adas_rule_delete", {"adas_rule_ids": [833]}),
    ("alert_event_ack", {"event_id": 555}),                                       # seeded QA event
])
def test_guard_allows_owned_qa_records(api, endpoint, body):
    api.check_mutation(endpoint, body)


def test_mutating_call_with_foreign_token_is_refused(api):
    with pytest.raises(UnsafeMutation):
        api.post("alert_rule_delete", {"alert_rule_id": 17}, token="Bearer other")


def test_anonymous_probe_refuses_a_valid_token(api):
    with pytest.raises(UnsafeMutation):
        api.anonymous("alert_rule_delete", authorization="x")


def test_qa_names_are_unique_and_prefixed():
    namer = QaNamer(1234)
    names = {namer.name("FLT") for _ in range(5)}
    assert len(names) == 5 and all(n.startswith("QA_AUTO_FLT_1234_") for n in names)


def test_masking_hides_recipients_and_emails():
    out = mask({"notification": {"emails": ["a@b.co"], "mobiles": ["123"], "channels": ["app"]}, "message": "mail a@b.co now"})
    assert out["notification"]["emails"] == "<masked>" and out["notification"]["mobiles"] == "<masked>"
    assert out["notification"]["channels"] == ["app"] and "a@b.co" not in out["message"]


# ---------------------------------------------------------------- contract checker
def test_assert_shape_accepts_matching_and_reports_path():
    assert_shape({"a": 1, "b": [{"c": None}], "x": 5}, {"a": int, "b": [{"c": (str, None)}], "d?": str})
    with pytest.raises(AssertionError, match=r"\$\.b\[0\]\.c"):
        assert_shape({"a": 1, "b": [{"c": 3}]}, {"a": int, "b": [{"c": (str, None)}]})
    with pytest.raises(AssertionError, match="missing key 'a'"):
        assert_shape({}, {"a": int})
    with pytest.raises(AssertionError):
        assert_shape({"a": True}, {"a": int})          # bool is not an int here


# ---------------------------------------------------------------- invariants (synthetic events)
def _event(eid, minutes, state, etype="Speed Alert", source="fleet", email=None, msg=None):
    base = dt.datetime(2026, 11, 20, 15, 0, tzinfo=IST) + dt.timedelta(minutes=minutes)
    return {"event_id": eid, "source": source, "type": etype, "vehicle_id": 1, "veh_reg": "B1",
            "occurred_at": base.isoformat(), "message": msg or f"B1 exceeded the speed limit of 30 km/hr (speed 40 km/hr) at {base:%d/%m/%Y %H:%M}",
            "delivery": {"state": state, "app": True, "email": state == "SENT" if email is None else email, "whatsapp": False}}


def test_cooldown_invariant_accepts_observed_pattern():
    events = [_event(1, 0, "SENT"), _event(2, 2, "SKIPPED"), _event(3, 14, "SKIPPED"), _event(4, 16, "SENT"), _event(5, 18, "SKIPPED")]
    assert cooldown_violations(events, 15) == []


def test_cooldown_invariant_flags_early_send_and_late_skip():
    problems = cooldown_violations([_event(1, 0, "SENT"), _event(2, 5, "SENT"), _event(3, 40, "SKIPPED")], 15)
    assert any("SENT only" in p for p in problems) and any("SKIPPED" in p for p in problems)


def test_cooldown_is_per_alert_type():
    events = [_event(1, 0, "SENT"), _event(2, 1, "SENT", etype="Ignition Alert")]
    assert cooldown_violations(events, 15) == []


def test_speed_future_delivery_and_message_checks():
    assert speed_violations([_event(1, 0, "SENT")]) == []
    assert speed_violations([_event(2, 0, "SENT", msg="speed limit of 30 km/hr (speed 25 km/hr)")]) == [2]
    now = dt.datetime(2026, 11, 20, 16, 0, tzinfo=IST)
    far = {"event_id": 9, "occurred_at": "2080-01-09T15:16:35+05:30"}
    assert future_dated([far, _event(1, 0, "SENT")], now=now) == [9]
    assert delivery_conflicts([_event(1, 0, "SKIPPED", source="adas", email=True), _event(2, 0, "SKIPPED", source="adas", email=False)], "adas") == [1]
    assert message_mismatches([_event(1, 0, "SENT")]) == []
    assert message_mismatches([_event(3, 0, "SENT", msg="B1 limit of 30 km/hr (speed 40 km/hr) at 01/01/2020 10:00")]) == [3]


def test_parse_dt_handles_all_observed_formats():
    assert parse_dt("2026-11-20T15:57:28+05:30").utcoffset() == dt.timedelta(hours=5, minutes=30)
    assert parse_dt("2026-11-18T17:23:40").utcoffset() == dt.timedelta(hours=5, minutes=30)      # naive acked_at = IST
    assert parse_dt("2026-11-18 11:36:49.5446466").microsecond == 544646                          # 7-digit fraction


# ---------------------------------------------------------------- Alerts Feed expectations (pure functions)
from Utils.alerts_feed_expectations import absolute_time, details_match, expected_row, search_haystack, status_label


def _feed_event(**kw):
    base = {"event_id": 1, "source": "fleet", "type": "Ignition Alert", "severity": "high", "veh_reg": "B1", "message": "Dear Customer, your vehicle B1 Ignition is ON near X at 21/11/2026 10:37",
            "occurred_at": "2026-11-21T10:37:10+05:30", "is_ack": False, "is_resolved": False, "ack_required": True,
            "delivery": {"state": "SENT", "app": True, "email": True, "whatsapp": False}}
    base.update(kw)
    return base


def test_status_label_follows_the_observed_rule():
    assert status_label(_feed_event()) == "Unacknowledged"                       # acknowledgement required, not acknowledged
    assert status_label(_feed_event(ack_required=False)) == "Open"               # not required (ADAS, trip)
    assert status_label(_feed_event(is_ack=True)) == "Acknowledged"
    assert status_label(_feed_event(is_ack=True, is_resolved=True)) == "Resolved"


def test_expected_row_maps_every_column():
    row = expected_row(_feed_event())
    assert row == {"Category": "Fleet", "Unit": "B1", "Alert Type": "Ignition Alert", "App": "Yes", "Email": "Yes", "WhatsApp": "No",
                   "Time": "21/11/2026, 10:37:10", "Severity": "High", "Status": "Unacknowledged"}
    unknown = expected_row(_feed_event(source="trip", delivery=None))
    assert unknown["Category"] == "" and (unknown["App"], unknown["Email"], unknown["WhatsApp"]) == ("No", "No", "No")


def test_time_is_rendered_in_the_events_own_offset():
    assert absolute_time(_feed_event(occurred_at="2026-11-21T05:07:10+00:00")) == "21/11/2026, 10:37:10"      # UTC input shown as IST


def test_details_truncation_and_search_haystack():
    msg = "Dear Customer, your vehicle B1 Ignition is ON near somewhere far away"
    assert details_match(msg[:40] + "...", msg) and details_match(msg, msg) and not details_match("Other text...", msg)
    assert "ignition alert" in search_haystack(_feed_event()) and "b1" in search_haystack(_feed_event())


# ---------------------------------------------------------------- Alert List: row expectations and the page-object safety rule
from Utils.alerts_list_expectations import expected_list_row


def _rule(**kw):
    base = {"source": "fleet", "alert_type_name": "Speed Alert", "name": "QA_AUTO_FLT_1_1", "vehicle_ids": [{"veh_reg": "B1"}],
            "notification": {"channels": ["app", "email"]}, "throttling": {"cooldown_minutes": 15, "max_alerts_per_hour": None},
            "severity": "critical", "is_active": False}
    base.update(kw)
    return base


def test_list_row_expectations():
    assert expected_list_row(_rule()) == {"Category": "Fleet", "Alert Type": "Speed Alert", "Alert Name": "QA_AUTO_FLT_1_1", "Units": "1",
                                          "WhatsApp": "No", "Email": "Yes", "App": "Yes", "Cooldown": "15 min", "Alerts / Hour": "—",
                                          "Severity": "Critical", "Status": "Inactive"}
    busy = expected_list_row(_rule(is_active=True, throttling={"cooldown_minutes": 20, "max_alerts_per_hour": 4}, vehicle_ids=[{}, {}, {}]))
    assert (busy["Status"], busy["Cooldown"], busy["Alerts / Hour"], busy["Units"]) == ("Active", "20 min", "4", "3")
    assert expected_list_row(_rule(source="can", throttling={}, cooldown_minutes=30, max_alerts_per_hour=2))["Cooldown"] == "30 min"


@pytest.mark.parametrize("name", ["test_main", "test-speed", "Speed rule", "qa_auto_lowercase", ""])
def test_list_page_refuses_to_change_a_rule_that_is_not_a_qa_record(name):
    from Pages.advanced_alerts_list_page import AlertListPage
    with pytest.raises(UnsafeMutation):
        AlertListPage._qa_only(name)


def test_list_page_allows_qa_records():
    from Pages.advanced_alerts_list_page import AlertListPage
    AlertListPage._qa_only("QA_AUTO_FLT_123_1")

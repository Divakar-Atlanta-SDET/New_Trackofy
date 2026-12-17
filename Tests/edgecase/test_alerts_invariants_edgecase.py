"""Advanced Alerts - invariants over the LIVE event stream (read-only, no test data).

Unit B123459 produces Speed/Ignition/Main Power events from pre-existing rules, so behaviour can be OBSERVED
without creating or changing anything. Known defects are pinned with xfail(strict) (D3, D20).
CSV ids: INV-001..010.
"""
import pytest

from Utils.alerts_helpers import eventually, fetch_events, stable_events, window_start
from Utils.alerts_invariants import (cooldown_violations, delivery_conflicts, future_dated, is_non_increasing,
                                     message_mismatches, parse_dt, speed_event_count, speed_violations)

pytestmark = [pytest.mark.alerts, pytest.mark.alerts_invariant]

D20 = pytest.mark.xfail(strict=True, reason="D20: 4 events dated 2070/2080 on the CAN account (device clock)")


def _api(request, name):
    return request.getfixturevalue(f"{name}_api")


@pytest.fixture(scope="module")
def adas_events(adas_api):
    rows, _, _ = fetch_events(adas_api, window_start(7))
    return rows


# ------------------------------------------------------------------ INV-001 / INV-009 / INV-006
@pytest.mark.alerts_smoke
def test_speed_events_report_a_speed_above_the_limit(adas_events):
    if speed_event_count(adas_events) == 0:
        pytest.skip("no Fleet speed events in the last 7 days")
    assert speed_violations(adas_events) == []


def test_fleet_message_matches_the_event_data(adas_events):
    assert message_mismatches(adas_events) == []


def test_acknowledgement_is_never_before_the_event(adas_events):
    bad = [e["event_id"] for e in adas_events if e["is_ack"] and e["acked_at"]
           and (parse_dt(e["acked_at"]) - parse_dt(e["occurred_at"])).total_seconds() < -60]
    assert bad == []


# ------------------------------------------------------------------ INV-002: cooldown suppresses the notification, not the event
def test_cooldown_suppresses_notifications_not_events(adas_api, qa_fleet_unit, adas_events):
    rules = adas_api.post("alert_rules_list", {"page": 1, "page_size": 100}).data
    rule = next((r for r in rules if r.get("source") == "fleet" and r["alert_type_key"] == "speed" and r["is_active"]
                 and any(v["veh_reg"] == qa_fleet_unit["veh_reg"] for v in r["vehicle_ids"])
                 and not str(r["name"]).startswith("QA_AUTO_")), None)
    if rule is None:
        pytest.skip("no pre-existing active Speed rule on the QA unit")
    if rule["throttling"].get("max_alerts_per_hour"):
        pytest.skip("rule has an hourly limit; the cooldown-only invariant does not apply")
    since = parse_dt(rule["updated_at"] or rule["created_at"])       # ignore events from before the last rule change
    events = [e for e in adas_events if e["type"] == rule["alert_type_name"]]
    if not any(parse_dt(e["occurred_at"]) >= since for e in events):
        pytest.skip("no events since the rule was last changed")
    assert cooldown_violations(events, rule["throttling"]["cooldown_minutes"], since=since) == []


# ------------------------------------------------------------------ INV-003: no future-dated events
@pytest.mark.parametrize("account", ["adas", pytest.param("can", marks=D20)])
def test_no_event_is_dated_in_the_future(request, account):
    rows, _, _ = fetch_events(_api(request, account), window_start(30))
    assert future_dated(rows) == []


# ------------------------------------------------------------------ INV-004 / INV-005: totals agree
@pytest.mark.parametrize("account", ["adas", pytest.param("can", marks=D20)])
def test_feed_today_equals_analytics_today(request, account):
    api = _api(request, account)

    def snapshot():
        a = api.post("alert_analytics", {"days": 7, "top": 5}).data["summary"]["today"]
        f = api.post("alert_events_list", {"page": 1, "page_size": 1, "occurred_after": window_start(1)}).body["meta"]["total"]
        return (a, f), a == f
    analytics_today, feed_today = eventually(snapshot)
    assert analytics_today == feed_today


@pytest.mark.parametrize("account", ["adas", pytest.param("can", marks=D20)])
def test_trend_adds_up_to_the_total(request, account):
    def snapshot():
        d = _api(request, account).post("alert_analytics", {"days": 30, "top": 5}).data
        s = sum(t["count"] for t in d["trend"])
        return (s, d["summary"]["total"]), s == d["summary"]["total"]
    trend_sum, total = eventually(snapshot)
    assert trend_sum == total


# ------------------------------------------------------------------ INV-007: delivery flags vs state
def test_fleet_delivery_flags_agree_with_the_state(adas_events):
    assert delivery_conflicts(adas_events, "fleet") == []


@pytest.mark.known_defect
@pytest.mark.xfail(strict=True, reason="D3: ADAS events carry email=true with state SKIPPED (719 of 910 observed)")
def test_adas_delivery_flags_agree_with_the_state(adas_events):
    assert delivery_conflicts(adas_events, "adas") == []


# ------------------------------------------------------------------ INV-008: paging integrity
def test_event_pages_are_unique_complete_and_newest_first(adas_api):
    rows = stable_events(adas_api, window_start(30))
    assert is_non_increasing(rows) and len({e["event_id"] for e in rows}) == len(rows)


# ------------------------------------------------------------------ INV-010: CAN events carry no delivery object
def test_can_events_have_no_delivery_object(can_api):
    rows, _, _ = fetch_events(can_api, window_start(1))
    if not rows:
        pytest.skip("no CAN events today")
    assert all(e["delivery"] is None for e in rows if e["source"] == "can")

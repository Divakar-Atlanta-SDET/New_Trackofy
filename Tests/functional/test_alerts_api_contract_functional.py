"""Advanced Alerts - API contract and data-accuracy tests (read-only, live shared data).

The API is the oracle: shapes come from Advanced_Alerts_API_Documentation.md, relationships (sums, order,
window totals) are compared instead of literals because the data changes while the suite runs.
"""
import statistics

import pytest

from Utils import alerts_schema as S
from Utils.alerts_helpers import eventually, stable_events, window_start
from Utils.alerts_invariants import is_non_increasing
from Utils.alerts_schema import assert_shape

pytestmark = [pytest.mark.alerts, pytest.mark.alerts_api]

@pytest.fixture(params=["adas_api", "can_api"], ids=["adas", "can"])
def any_api(request):
    return request.getfixturevalue(request.param)


# ------------------------------------------------------------------ shapes
@pytest.mark.alerts_smoke
def test_events_list_contract(any_api):
    r = any_api.post("alert_events_list", {"page": 1, "page_size": 20, "occurred_after": window_start(30)})
    assert r.status == 200
    assert_shape(r.body, S.EVENTS_LIST)
    for event in r.data:
        if event["delivery"] is not None:
            assert_shape(event["delivery"], S.DELIVERY)
    assert r.body["meta"]["page"] == 1 and r.body["meta"]["page_size"] == 20


@pytest.mark.alerts_smoke
@pytest.mark.parametrize("days", [7, 14, 30])
def test_analytics_contract(any_api, days):
    r = any_api.post("alert_analytics", {"days": days, "top": 5})
    assert r.status == 200
    assert_shape(r.body, S.ANALYTICS)
    assert r.data["window"]["days"] == days and len(r.data["trend"]) == days
    assert len(r.data["top_types"]) <= 5
    assert [x["key"] for x in r.data["by_severity"]] == ["critical", "high", "medium", "low"]


def test_fleet_rules_list_and_detail_contract(adas_api):
    rows = adas_api.post("alert_rules_list", {"page": 1, "page_size": 100}).data
    fleet = [r for r in rows if r.get("source") == "fleet"]
    assert fleet, "the ADAS account has no Fleet rules to validate"
    for row in fleet:
        assert_shape(row, S.FLEET_RULE)
    detail = adas_api.post("alert_rule_detail", {"alert_rule_id": fleet[0]["alert_rule_id"]})
    assert detail.status == 200
    assert_shape(detail.body, S.RULE_DETAIL)
    for key in ("name", "severity", "scope", "match_mode", "is_active", "row_version", "throttling", "schedule", "conditions"):
        assert detail.data[key] == fleet[0][key], f"list and detail disagree on '{key}'"


def test_lookup_endpoints_contract(adas_api):
    assert_shape(adas_api.post("alert_types", {}).body, S.ALERT_TYPES)
    assert_shape(adas_api.post("severities", {}).body, S.SEVERITIES)
    assert_shape(adas_api.post("notification_channels", {}).body, S.CHANNELS)
    assert_shape(adas_api.post("alert_rules_vehicle_groups", {}).body, S.VEHICLE_GROUPS)
    assert_shape(adas_api.post("alert_rules_eligible_vehicles", {}).body, S.ELIGIBLE_VEHICLES)
    cat = adas_api.post("adas_catalogue", {}).body
    assert_shape(cat, S.ADAS_CATALOGUE)
    assert cat["meta"]["total"] == len(cat["data"]) == sum(cat["meta"]["categories"].values())


def test_severity_and_channel_reference_data(adas_api):
    sev = {s["severity_key"]: s["rank"] for s in adas_api.post("severities", {}).data}
    assert sev == {"low": 1, "medium": 2, "high": 3, "critical": 4}
    ch = {c["channel_key"]: c["requires_recipient"] for c in adas_api.post("notification_channels", {}).data}
    assert ch == {"app": 0, "email": 1, "whatsapp": 1}


def test_alert_type_catalogue_depends_on_the_account(adas_api, can_api):
    adas = adas_api.post("alert_types", {}).data
    can = can_api.post("alert_types", {}).data
    fleet = lambda rows: sum(1 for t in rows if t["category"] == "fleet")
    assert fleet(adas) == fleet(can) == 15
    assert any(t["source"] == "adas_catalogue" for t in adas) and not any(t["source"] == "adas_catalogue" for t in can)
    assert any(t["category"] == "can" for t in can) and not any(t["category"] == "can" for t in adas)


def test_can_protocols_contract(can_api):
    r = can_api.post("can_protocols", {})
    assert r.status == 200
    assert_shape(r.body, S.CAN_PROTOCOLS)


# ------------------------------------------------------------------ not-found contract
@pytest.mark.parametrize("endpoint, body, message", [
    ("alert_rule_detail", {"alert_rule_id": 999999999}, "Alert rule not found"),
    ("adas_rule_detail", {"adas_rule_id": 999999999}, "ADAS rule not found"),
    ("can_rule_detail", {"can_rule_id": 999999999}, "CAN rule not found"),
])
def test_unknown_rule_ids_return_404(adas_api, endpoint, body, message):
    r = adas_api.post(endpoint, body)
    assert r.status == 404 and r.body == {"status": False, "message": message}


# ------------------------------------------------------------------ UI/API consistency inside the API
@pytest.mark.alerts_smoke
@pytest.mark.parametrize("days", [7, 30])
def test_analytics_total_equals_events_total_for_the_same_window(any_api, days):
    def snapshot():
        a = any_api.post("alert_analytics", {"days": days, "top": 5}).data
        since = f"{a['window']['from']}T00:00:00"
        total = any_api.post("alert_events_list", {"page": 1, "page_size": 1, "occurred_after": since}).body["meta"]["total"]
        return (a["summary"]["total"], total), a["summary"]["total"] == total
    analytics_total, events_total = eventually(snapshot)
    assert analytics_total == events_total, "Analytics total differs from the number of events for the same window"


def test_analytics_breakdowns_add_up_to_the_total(any_api):
    d = any_api.post("alert_analytics", {"days": 30, "top": 5}).data
    total = d["summary"]["total"]
    assert sum(x["count"] for x in d["by_severity"]) == total
    assert sum(x["count"] for x in d["by_source"]) == total
    assert d["funnel"]["total"] == total
    assert d["funnel"]["acknowledged"] + d["funnel"]["unacknowledged"] == total


@pytest.mark.alerts_smoke
def test_events_paging_is_complete_unique_and_newest_first(adas_api):
    rows = stable_events(adas_api, window_start(30))
    ids = [e["event_id"] for e in rows]
    assert len(set(ids)) == len(ids) and is_non_increasing(rows)


# ------------------------------------------------------------------ filtering / search (observed behaviour)
def test_events_server_side_filters_are_consistent(adas_api):
    since = window_start(30)
    total = lambda **f: adas_api.post("alert_events_list", {"page": 1, "page_size": 1, "occurred_after": since, **f}).body["meta"]["total"]
    all_total = total()
    assert total(severity="critical") <= all_total
    assert total(source="adas") + total(source="fleet") + total(source="can") + total(source="bms") == all_total
    assert total(is_ack=False) <= all_total and total(occurred_after="2999-01-01T00:00:00") == 0


def test_rules_list_filters_and_search(adas_api):
    base = adas_api.post("alert_rules_list", {"page": 1, "page_size": 100}).data
    assert base
    crit = adas_api.post("alert_rules_list", {"page": 1, "page_size": 100, "severity": "critical"}).data
    assert crit and all(r["severity"] == "critical" for r in crit)
    active = adas_api.post("alert_rules_list", {"page": 1, "page_size": 100, "is_active": True}).data
    assert all(r["is_active"] for r in active)
    fleet = adas_api.post("alert_rules_list", {"page": 1, "page_size": 100, "category": "fleet"}).data
    assert all(r["category"] == "fleet" for r in fleet)
    target = next(r for r in base if r.get("source") == "fleet")          # the list also holds ADAS/CAN rules (other id keys)
    needle = target["name"][:4]
    for variant in (needle, needle.upper(), needle.lower()):
        found = adas_api.post("alert_rules_list", {"page": 1, "page_size": 100, "search": variant}).data
        assert any(r.get("alert_rule_id") == target["alert_rule_id"] for r in found), f"search '{variant}' missed the rule (must be case-insensitive)"
    assert adas_api.post("alert_rules_list", {"page": 1, "page_size": 10, "search": "zzzz-no-such-rule"}).data == []


def test_rules_list_paging_returns_disjoint_pages(adas_api):
    one = adas_api.post("alert_rules_list", {"page": 1, "page_size": 3})
    two = adas_api.post("alert_rules_list", {"page": 2, "page_size": 3})
    total = one.body["meta"]["total"]
    if total < 4:
        pytest.skip("not enough rules to page")
    rid = lambda r: (r.get("source"), r.get("alert_rule_id") or r.get("adas_rule_id") or r.get("can_rule_id"))
    ids1 = {rid(r) for r in one.data}
    ids2 = {rid(r) for r in two.data}
    assert not ids1 & ids2 and len(one.data) == 3


# ------------------------------------------------------------------ response time budget (8 sequential samples)
@pytest.mark.parametrize("endpoint, body, budget_ms", [
    ("alert_analytics", {"days": 30, "top": 5}, 3000),       # observed p95 about 1.0 s
    ("alert_events_list", {"page": 1, "page_size": 100, "occurred_after": window_start(7)}, 1500),   # what the Feed sends
    ("alert_rules_list", {"page": 1, "page_size": 10}, 1500),
    ("alert_types", {}, 1500),
    ("adas_catalogue", {}, 1500),
])
def test_response_time_budget(adas_api, endpoint, body, budget_ms):
    """8 sequential samples; the SECOND-slowest must be within budget so one network blip cannot fail the build.
    Staging latency is bursty (events-list median seen at 133, 460, 1031 and 167 ms on different days), so a miss is
    measured ONCE MORE after a pause and only fails if both rounds exceed the budget (sustained slowness)."""
    import time
    rounds = []
    for attempt in range(2):
        samples = sorted(adas_api.post(endpoint, body).ms for _ in range(8))
        rounds.append((samples[-2], int(statistics.median(samples)), samples[-1]))
        if samples[-2] <= budget_ms:
            return
        if attempt == 0:
            time.sleep(20)
    assert False, f"{endpoint}: over the {budget_ms} ms budget in both rounds (second-slowest, median, max ms): {rounds}"


@pytest.mark.known_defect
@pytest.mark.xfail(strict=True, reason="Candidate P1 (unconfirmed): alert_events_list WITHOUT occurred_after is several times slower than the same call with a "
                                       "date filter (median ~1240 ms vs ~180 ms on 2026-11-23; ~460 ms unfiltered on 2026-11-21): the default query degrades as events accumulate")
def test_events_list_without_a_date_filter_is_not_much_slower_than_with_one(adas_api):
    """Relative check (independent of how fast staging is today): samples are interleaved so both calls see the same load."""
    filtered, unfiltered = [], []
    for _ in range(8):
        filtered.append(adas_api.post("alert_events_list", {"page": 1, "page_size": 100, "occurred_after": window_start(30)}).ms)
        unfiltered.append(adas_api.post("alert_events_list", {"page": 1, "page_size": 100}).ms)
    f, u = statistics.median(filtered), statistics.median(unfiltered)
    assert u <= 2 * f + 100, f"unfiltered median {int(u)} ms vs filtered median {int(f)} ms (x{u / f:.1f})"

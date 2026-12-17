"""Advanced Alerts - input validation tests.

Section A/B are read-only. Section C creates rules ONLY through the guarded client (QA_AUTO_ names, disabled,
App only): an invalid body is expected to be rejected with 422; if the server accepts it, the record is
auto-registered and deleted by the fixture and the test fails, which is the finding.
Known inconsistencies (D17) are written to the intended behaviour and marked xfail(strict).
"""
import pytest

pytestmark = [pytest.mark.alerts, pytest.mark.alerts_api, pytest.mark.negative]


def _fields(resp):
    return {e["field"] for e in resp.errors}


# ------------------------------------------------------------------ A. analytics
@pytest.mark.parametrize("days", [0, -1, 91, 365, 1000, "x", None])
def test_analytics_rejects_invalid_days(adas_api, days):
    r = adas_api.post("alert_analytics", {"days": days, "top": 5})
    assert r.status == 422 and "days" in _fields(r)


@pytest.mark.parametrize("days", [1, 90])
def test_analytics_accepts_the_documented_day_range_limits(adas_api, days):
    assert adas_api.post("alert_analytics", {"days": days, "top": 5}).status == 200


@pytest.mark.parametrize("top", [0, -1, 21, 1000])
def test_analytics_rejects_invalid_top(adas_api, top):
    r = adas_api.post("alert_analytics", {"days": 7, "top": top})
    assert r.status == 422 and "top" in _fields(r)


# ------------------------------------------------------------------ B. events and rules list
@pytest.mark.parametrize("page_size", [0, -1, 101, 1000, "abc"])
def test_events_list_rejects_invalid_page_size(adas_api, page_size):
    r = adas_api.post("alert_events_list", {"page": 1, "page_size": page_size})
    assert r.status == 422 and "page_size" in _fields(r)


@pytest.mark.parametrize("page_size", [1, 100])
def test_events_list_accepts_page_size_limits(adas_api, page_size):
    assert adas_api.post("alert_events_list", {"page": 1, "page_size": page_size}).status == 200


def test_events_list_rejects_a_non_date_filter(adas_api):
    r = adas_api.post("alert_events_list", {"page": 1, "page_size": 1, "occurred_after": "not-a-date"})
    assert r.status == 422 and "occurred_after" in _fields(r)


def test_rules_list_rejects_an_unknown_category(adas_api):
    r = adas_api.post("alert_rules_list", {"page": 1, "page_size": 10, "category": "bogus"})
    assert r.status == 422 and "category" in _fields(r)


@pytest.mark.parametrize("endpoint, body", [
    ("alert_rule_detail", {}), ("alert_rule_detail", {"alert_rule_id": None}), ("alert_rule_detail", {"alert_rule_id": "abc"}),
    ("alert_rule_detail", {"alert_rule_id": 0}), ("alert_rule_detail", {"alert_rule_id": -1}),
    ("alert_type_conditions", {}), ("adas_rule_detail", {}), ("can_rule_detail", {}), ("can_protocol_metrics", {}),
])
def test_detail_endpoints_require_a_valid_id(adas_api, endpoint, body):
    r = adas_api.post(endpoint, body)
    assert r.status == 422 and r.errors


# ------------------------------------------------------------------ known inconsistencies (D17) - intended behaviour
@pytest.mark.known_defect
@pytest.mark.xfail(strict=True, reason="D17: rules list silently clamps page_size 0 to 1 while the events list returns 422")
@pytest.mark.parametrize("page_size", [0, -1])
def test_rules_list_rejects_invalid_page_size(adas_api, page_size):
    assert adas_api.post("alert_rules_list", {"page": 1, "page_size": page_size}).status == 422


@pytest.mark.known_defect
@pytest.mark.xfail(strict=True, reason="D17: severity 'bogus' returns 200/empty although category 'bogus' returns 422")
def test_rules_list_rejects_an_unknown_severity(adas_api):
    assert adas_api.post("alert_rules_list", {"page": 1, "page_size": 10, "severity": "bogus"}).status == 422


@pytest.mark.known_defect
@pytest.mark.xfail(strict=True, reason="D17: page 0 / 'x' are silently coerced to 1")
@pytest.mark.parametrize("page", [0, -1, "x"])
def test_events_list_rejects_an_invalid_page(adas_api, page):
    assert adas_api.post("alert_events_list", {"page": page, "page_size": 5}).status == 422


@pytest.mark.known_defect
@pytest.mark.xfail(strict=True, reason="D17: alert_analytics ignores a malformed or non-JSON body and returns default data")
@pytest.mark.parametrize("raw, content_type", [("hello", "application/json"), ('{"days":', "application/json"), ("[]", "application/json"),
                                               ("days=7", "application/x-www-form-urlencoded")])
def test_analytics_rejects_a_malformed_body(adas_api, raw, content_type):
    assert adas_api.post_raw("alert_analytics", raw, content_type).status in (400, 422)


# ------------------------------------------------------------------ C. create validation (guarded QA calls)
def _bad(body_change):
    return pytest.param(body_change, id="-".join(f"{k}={str(v)[:12]}" for k, v in body_change.items()))


@pytest.mark.parametrize("change", [
    _bad({"throttling": {"delivery_mode": "realtime", "cooldown_minutes": -1}}),
    _bad({"throttling": {"delivery_mode": "realtime", "cooldown_minutes": 1441}}),
    _bad({"throttling": {"delivery_mode": "realtime", "cooldown_minutes": "abc"}}),
    _bad({"severity": "ultra"}),
    _bad({"vehicle_ids": []}),
])
def test_fleet_create_rejects_invalid_values(adas_api, qa_fleet_rule, qa_fleet_unit, fleet_speed_type_id, qa_namer, change):
    from Utils.alerts_factories import fleet_rule_payload
    body = fleet_rule_payload(name=qa_namer.name("FLT"), alert_type_id=fleet_speed_type_id, vehicle_id=qa_fleet_unit["vehicle_id"], **change)
    r = adas_api.post("alert_rule_create", body)
    assert r.status == 422, f"expected 422, got {r.status}: {r.body}"
    assert r.errors, "a 422 must name the offending field"


@pytest.mark.known_defect
@pytest.mark.xfail(strict=True, reason="D26: the server accepts speed values outside the UI range 1-200 km/h (0, 201, -5 observed)")
@pytest.mark.parametrize("value", [0, 201, -5])
def test_fleet_create_rejects_speed_values_outside_1_to_200(adas_api, qa_fleet_rule, qa_fleet_unit, fleet_speed_type_id, qa_namer, value):
    from Utils.alerts_factories import fleet_rule_payload
    cond = [{"condition_key": "speed", "operator": ">", "value": value, "value2": None, "meta": None}]
    body = fleet_rule_payload(name=qa_namer.name("FLT"), alert_type_id=fleet_speed_type_id, vehicle_id=qa_fleet_unit["vehicle_id"], conditions=cond)
    assert adas_api.post("alert_rule_create", body).status == 422


@pytest.mark.known_defect
@pytest.mark.xfail(strict=True, reason="D27: the server accepts a 133-character rule name although the UI limits it to 120")
def test_fleet_create_rejects_an_over_long_name(adas_api, qa_fleet_rule, qa_fleet_unit, fleet_speed_type_id):
    from Utils.alerts_factories import fleet_rule_payload
    name = "QA_AUTO_LONG_" + "x" * 120            # UI limit is 120 characters
    r = adas_api.post("alert_rule_create", fleet_rule_payload(name=name, alert_type_id=fleet_speed_type_id, vehicle_id=qa_fleet_unit["vehicle_id"]))
    assert r.status == 422, f"a {len(name)}-character name was accepted (HTTP {r.status})"


def test_fleet_create_rejects_a_missing_alert_type(adas_api, qa_fleet_rule, qa_fleet_unit, qa_namer):
    from Utils.alerts_factories import fleet_rule_payload
    body = fleet_rule_payload(name=qa_namer.name("FLT"), alert_type_id=0, vehicle_id=qa_fleet_unit["vehicle_id"])
    del body["alert_type_id"]
    assert adas_api.post("alert_rule_create", body).status == 422

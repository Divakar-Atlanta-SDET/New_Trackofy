"""Advanced Alerts - rule lifecycle through the API (Fleet, ADAS, CAN).

Only QA_AUTO_* records created by the test are touched: disabled, App-only, on the dedicated QA unit (B123459 on
the ADAS account; ADAS rules use DL1PD9300-ADAS because rule 862 covers every alarm on B123459). Pre-existing rules are never modified. The `qa_*` fixtures delete everything afterwards and
fail the run if anything is left behind. CAN tests use the CAN QA unit DL1PD-8096-Nangloi Depot (Utils/alerts_fixtures.py).
"""
import pytest

pytestmark = [pytest.mark.alerts, pytest.mark.alerts_api]

DETAIL_KEYS = ("name", "severity", "scope", "match_mode", "is_active", "ack_required", "alert_type_id")


def _detail(api, rule):
    r = api.post("alert_rule_detail", {"alert_rule_id": rule.rule_id})
    assert r.status == 200, r.body
    return r.data


# ====================================================================== FLEET
@pytest.mark.alerts_smoke
def test_fleet_create_roundtrip(adas_api, qa_fleet_rule, qa_fleet_unit):
    rule = qa_fleet_rule()
    assert rule.response.status == 201
    assert set(rule.response.data) >= {"alert_rule_id", "row_version", "created_at"}
    d = _detail(adas_api, rule)
    for key in DETAIL_KEYS:
        assert d[key] == rule.body[key], f"'{key}' changed on the round trip"
    assert d["vehicle_ids"][0]["veh_reg"] == qa_fleet_unit["veh_reg"] and len(d["vehicle_ids"]) == 1
    cond = d["conditions"][0]
    assert (cond["condition_key"], cond["operator"], str(cond["value"])) == ("speed", ">", "200")
    assert d["schedule"] == rule.body["schedule"]
    assert d["throttling"]["cooldown_minutes"] == 15 and d["throttling"]["delivery_mode"] == "realtime"
    assert d["notification"]["channels"] == ["app"] and d["escalation"]["enabled"] is False and d["is_active"] is False
    listed = adas_api.post("alert_rules_list", {"page": 1, "page_size": 10, "search": rule.body["name"]}).data
    assert [r["alert_rule_id"] for r in listed] == [rule.rule_id]
    assert listed[0]["row_version"] == d["row_version"] and listed[0]["source"] == "fleet"


@pytest.mark.known_defect
@pytest.mark.xfail(strict=True, reason="D10: alert_rule_create returns alert_rule_id as a string, every other endpoint an integer")
def test_fleet_create_returns_an_integer_id(qa_fleet_rule):
    assert isinstance(qa_fleet_rule().response.data["alert_rule_id"], int)


def test_fleet_update_persists_and_rotates_row_version(adas_api, qa_fleet_rule):
    rule = qa_fleet_rule()
    before = _detail(adas_api, rule)
    body = {**rule.body, "alert_rule_id": rule.rule_id, "row_version": before["row_version"],
            "throttling": {"delivery_mode": "realtime", "cooldown_minutes": 20, "max_alerts_per_hour": 3}}
    r = adas_api.post("alert_rule_update", body)
    assert r.status == 200, r.body
    after = _detail(adas_api, rule)
    assert after["throttling"]["cooldown_minutes"] == 20 and after["throttling"]["max_alerts_per_hour"] == 3
    assert after["row_version"] != before["row_version"]
    assert after["created_at"] == before["created_at"] and after["updated_at"] != before["updated_at"]
    assert all(after[k] == before[k] for k in ("name", "severity", "conditions", "schedule", "notification"))


@pytest.mark.alerts_smoke
def test_fleet_toggle_updates_state_and_rotates_row_version(adas_api, qa_fleet_rule):
    rule = qa_fleet_rule()
    versions = [_detail(adas_api, rule)["row_version"]]
    for state in (True, False):
        r = adas_api.post("alert_rule_status", {"alert_rule_id": rule.rule_id, "is_active": state, "row_version": versions[-1]})
        assert r.status == 200 and r.data["is_active"] is state
        versions.append(r.data["row_version"])
        assert _detail(adas_api, rule)["is_active"] is state
    assert len(set(versions)) == 3, "row_version must change on every accepted change"


def test_fleet_stale_row_version_is_rejected(adas_api, qa_fleet_rule):
    rule = qa_fleet_rule()
    old = _detail(adas_api, rule)["row_version"]
    first = adas_api.post("alert_rule_update", {**rule.body, "alert_rule_id": rule.rule_id, "row_version": old,
                                                "throttling": {"delivery_mode": "realtime", "cooldown_minutes": 20}})
    assert first.status == 200
    stale = adas_api.post("alert_rule_update", {**rule.body, "alert_rule_id": rule.rule_id, "row_version": old,
                                                "throttling": {"delivery_mode": "realtime", "cooldown_minutes": 30}})
    assert stale.status in (409, 422), f"a stale write must be rejected, got HTTP {stale.status}: {stale.body}"
    assert _detail(adas_api, rule)["throttling"]["cooldown_minutes"] == 20, "the stale write overwrote newer data"


def test_fleet_stale_row_version_cannot_toggle_or_delete(adas_api, qa_fleet_rule):
    rule = qa_fleet_rule()
    old = _detail(adas_api, rule)["row_version"]
    assert adas_api.post("alert_rule_status", {"alert_rule_id": rule.rule_id, "is_active": False, "row_version": old}).status == 200
    assert adas_api.post("alert_rule_status", {"alert_rule_id": rule.rule_id, "is_active": True, "row_version": old}).status in (409, 422)
    assert adas_api.post("alert_rule_delete", {"alert_rule_id": rule.rule_id, "row_version": old}).status in (409, 422)
    assert _detail(adas_api, rule)["is_active"] is False


@pytest.mark.alerts_smoke
def test_fleet_delete_removes_the_rule(adas_api, qa_fleet_rule):
    rule = qa_fleet_rule()
    version = _detail(adas_api, rule)["row_version"]
    r = adas_api.post("alert_rule_delete", {"alert_rule_id": rule.rule_id, "row_version": version})
    assert r.status == 200 and r.body["message"] == "Alert rule deleted"
    adas_api.registry.discard("fleet", rule.rule_id)
    assert adas_api.post("alert_rule_detail", {"alert_rule_id": rule.rule_id}).status == 404
    assert adas_api.post("alert_rules_list", {"page": 1, "page_size": 10, "search": rule.body["name"]}).data == []


# ====================================================================== ADAS
@pytest.mark.alerts_smoke
def test_adas_save_is_one_rule_per_alarm_and_unit(adas_api, adas_payload, qa_adas_unit, adas_qa_alarm):
    body = adas_payload()
    r = adas_api.post("adas_rule_save", body)
    assert r.status == 200 and r.body["message"].endswith("rules saved")
    assert r.body["meta"]["created"] == 1 and r.body["meta"]["updated"] == 0 and len(r.data) == 1
    row = r.data[0]
    assert row["alert_master_id"] == adas_qa_alarm["alert_master_id"] and row["priority"] == "Warning"
    assert (row["app_enabled"], row["whatsapp_enabled"], row["email_enabled"], row["is_active"]) == (True, False, False, False)
    assert row["vehicles"][0]["vehicle_id"] == qa_adas_unit["vehicle_id"]
    d = adas_api.post("adas_rule_detail", {"adas_rule_id": row["adas_rule_id"]})
    assert d.status == 200 and d.data["name"] == body["name"] and d.data["cooldown_minutes"] == 15


def test_adas_resaving_the_same_alarm_and_unit_updates_instead_of_duplicating(adas_api, adas_payload):
    body = adas_payload()
    first = adas_api.post("adas_rule_save", body)
    again = adas_api.post("adas_rule_save", {**body, "cooldown_minutes": 20})
    assert again.status == 200 and again.body["meta"]["updated"] == 1 and again.body["meta"]["created"] == 0
    assert again.data[0]["adas_rule_id"] == first.data[0]["adas_rule_id"]
    rows = adas_api.post("adas_rules_list", {"page": 1, "page_size": 100}).data
    assert [r["name"] for r in rows].count(body["name"]) == 1, "the re-save created a duplicate rule"


def test_adas_update_toggle_and_delete(adas_api, adas_payload):
    body = adas_payload()
    rid = adas_api.post("adas_rule_save", body).data[0]["adas_rule_id"]
    up = adas_api.post("adas_rule_update", {**body, "cooldown_minutes": 20, "adas_rule_ids": [rid]})
    assert up.status == 200 and up.data["cooldown_minutes"] == 20 and up.data["updated_at"] >= up.data["created_at"]
    for state in (True, False):
        s = adas_api.post("adas_rule_status", {"adas_rule_ids": [rid], "is_active": state})
        assert s.status == 200 and s.data["is_active"] is state and s.data["not_found"] == []
    d = adas_api.post("adas_rule_delete", {"adas_rule_ids": [rid]})
    assert d.status == 200 and d.data["deleted"] == 1 and d.data["deleted_ids"] == [rid] and d.data["alerts_affected"] == 0
    adas_api.registry.discard("adas", rid)
    assert adas_api.post("adas_rule_detail", {"adas_rule_id": rid}).status == 404


@pytest.mark.known_defect
@pytest.mark.xfail(strict=True, reason="D15: ADAS rules carry no row_version, so a stale update silently overwrites newer data")
def test_adas_stale_update_is_rejected(adas_api, adas_payload):
    body = adas_payload()
    rid = adas_api.post("adas_rule_save", body).data[0]["adas_rule_id"]
    stale_copy = adas_api.post("adas_rule_detail", {"adas_rule_id": rid}).data
    adas_api.post("adas_rule_update", {**body, "cooldown_minutes": 20, "adas_rule_ids": [rid]})
    late = adas_api.post("adas_rule_update", {**body, "cooldown_minutes": 30, "adas_rule_ids": [rid], "updated_at": stale_copy["updated_at"]})
    assert late.status in (409, 422)


# ====================================================================== CAN (QA unit DL1PD-8096-Nangloi Depot, CAN account)
def test_can_rule_lifecycle(can_api, can_payload):
    body = can_payload()
    saved = can_api.post("can_rule_save", body)
    assert saved.status == 200 and len(saved.data) == 1
    rid = saved.data[0]["can_rule_id"]
    d = can_api.post("can_rule_detail", {"can_rule_id": rid}).data
    assert d["name"] == body["name"] and d["is_active"] is False and d["conditions"][0]["max"] == 9999
    up = can_api.post("can_rule_update", {**body, "cooldown_minutes": 20, "can_rule_id": rid})
    assert up.status == 200 and up.data["cooldown_minutes"] == 20
    for state in (True, False):
        s = can_api.post("can_rule_status", {"can_rule_id": rid, "is_active": state})
        assert s.status == 200 and s.data["is_active"] is state
    dl = can_api.post("can_rule_delete", {"can_rule_ids": [rid]})
    assert dl.status == 200 and dl.data["deleted_ids"] == [rid]
    can_api.registry.discard("can", rid)
    assert can_api.post("can_rule_detail", {"can_rule_id": rid}).status == 404

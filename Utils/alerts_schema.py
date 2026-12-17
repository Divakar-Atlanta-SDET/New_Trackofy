"""Tiny contract checker built from the type maps in Advanced_Alerts_API_Documentation.md (section 4.2).

Shape language:
  dict            -> object; a key ending in '?' is optional; extra keys are allowed (forward compatible)
  [shape]         -> list whose every item matches shape (an empty list is fine)
  (int, None)     -> any of the listed types / None
  int / str / ... -> exact JSON type (bool is NOT accepted where int is expected)
"""
NUM = (int, float)


def assert_shape(obj, shape, path: str = "$"):
    if isinstance(shape, dict):
        assert isinstance(obj, dict), f"{path}: expected object, got {type(obj).__name__}"
        for key, sub in shape.items():
            optional = key.endswith("?")
            name = key[:-1] if optional else key
            if name not in obj:
                assert optional, f"{path}: missing key '{name}'"
                continue
            assert_shape(obj[name], sub, f"{path}.{name}")
    elif isinstance(shape, list):
        assert isinstance(obj, list), f"{path}: expected array, got {type(obj).__name__}"
        for i, item in enumerate(obj):
            assert_shape(item, shape[0], f"{path}[{i}]")
    elif isinstance(shape, tuple):
        allowed = tuple(type(None) if s is None else s for s in shape)
        flat = tuple(t for s in allowed for t in (s if isinstance(s, tuple) else (s,)))
        assert isinstance(obj, flat) and not (isinstance(obj, bool) and bool not in flat), \
            f"{path}: expected one of {[t.__name__ for t in flat]}, got {type(obj).__name__} ({obj!r})"
    else:
        ok = isinstance(obj, shape) and (shape is bool or not isinstance(obj, bool))
        assert ok, f"{path}: expected {shape.__name__}, got {type(obj).__name__} ({obj!r})"


ENVELOPE = {"status": bool, "message": str}
META = {"page": int, "page_size": int, "total": int}

EVENT = {
    "event_id": int, "source": str, "log_id": (int, None), "type": str, "severity": str,
    "vehicle_id": int, "veh_reg": (str, None), "message": str, "occurred_at": str,
    "lat": (float, int, None), "lng": (float, int, None),
    "evidence_snapshot_url": (str, None), "evidence_snapshot_urls": [str], "evidence_video_url": (str, None),
    "delivery": (dict, None),   # CAN events carry null; fields checked separately (DELIVERY)
    "is_read": bool, "ack_required": bool, "is_ack": bool, "acked_at": (str, None),
    "is_resolved": bool, "can_resolve": bool, "show_resolve": bool,
}
DELIVERY = {"state": str, "app": bool, "email": bool, "whatsapp": bool}
EVENTS_LIST = {**ENVELOPE, "data": [EVENT], "meta": META}

ANALYTICS = {**ENVELOPE, "data": {
    "window": {"days": int, "from": str, "to": str},
    "summary": {"total": int, "critical_open": int, "unread": int, "today": int, "vehicles_with_alerts": int,
                "needs_ack": int, "most_frequent_type": (dict, None)},
    "trend": [{"date": str, "count": int}],
    "by_severity": [{"key": str, "count": int}],
    "by_source": [{"key": str, "count": int}],
    "top_types": [{"label": str, "count": int}],
    "top_vehicles": [{"vehicle_id": int, "veh_reg": (str, None), "count": int}],
    "funnel": {"total": int, "acknowledged": int, "unacknowledged": int, "resolved": int},
}}

FLEET_RULE = {
    "source?": str, "alert_rule_id": int, "alert_type_id": int, "alert_type_key": str, "alert_type_name": str,
    "category": str, "name": str, "scope": str, "vehicle_ids": [{"sys_service_id": str, "veh_reg": (str, None)}],
    "vehicle_group_id": (int, None), "vehicle_group_name": (str, None), "match_mode": str,
    "conditions": [{"condition_key": str, "operator": str, "value": (str, None), "value2": (str, None), "meta": (dict, str, None)}],
    "bands": list, "severity": str,
    "schedule": {"start_time": str, "end_time": str, "active_days": [str]},
    "throttling": {"delivery_mode": str, "interval_minutes": (int, None), "cooldown_minutes": int, "max_alerts_per_hour": (int, None)},
    "panic_risk_confirmed": bool, "ack_required": bool, "evaluation_blocked": bool, "is_active": bool,
    "escalation": {"enabled": bool, "after_minutes": (int, None), "emails": list, "mobiles": list},
    "notification": {"channels": [str], "emails": list, "mobiles": list},
    "batch_id": (str, int, None), "created_at": str, "updated_at": (str, None), "row_version": str,
}
RULES_LIST = {**ENVELOPE, "data": list, "meta": META}
RULE_DETAIL = {**ENVELOPE, "data": FLEET_RULE}

ALERT_TYPES = {**ENVELOPE, "data": [{
    "id": (int, None), "type_key": str, "name": str, "category": str, "default_severity": str, "default_match_mode": str,
    "supports_match_mode_toggle": int, "sustained_duration_offered": int, "supports_threshold_bands": int,
    "is_resolvable": int, "source": str}]}
SEVERITIES = {**ENVELOPE, "data": [{"id": int, "severity_key": str, "label": str, "rank": int, "color_hex": (str, None)}]}
CHANNELS = {**ENVELOPE, "data": [{"id": int, "channel_key": str, "label": str, "requires_recipient": int}]}
ADAS_CATALOGUE = {**ENVELOPE, "data": [{
    "alert_master_id": int, "alarm_id": int, "alarm_name": str, "category": str, "default_priority": str,
    "default_severity": str, "default_whatsapp": bool, "default_email": bool, "description": (str, None), "sort_order": int}],
    "meta": {"total": int, "categories": dict}}
ELIGIBLE_VEHICLES = {**ENVELOPE, "data": [{
    "vehicle_id": int, "veh_reg": (str, None), "eligible": bool,
    "capabilities": {"is_can": bool, "is_bms": bool, "is_mdvr": bool}, "compatible_categories": [str]}]}
VEHICLE_GROUPS = {**ENVELOPE, "data": [{"group_id": int, "name": str, "vehicle_count": int, "compatible_categories": [str]}]}
CAN_PROTOCOLS = {**ENVELOPE, "data": [{
    "protocol_id": int, "protocol_code": str, "protocol_name": str, "protocol_type": str, "manufacturer": (str, None), "vehicle_count": int}]}

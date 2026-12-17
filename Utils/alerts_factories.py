"""Payload builders for QA rules. Every payload is disabled, App-only, recipient-free and named QA_AUTO_*."""
import itertools
import time

from Utils.alerts_api import QA_PREFIX


class QaNamer:
    """QA_AUTO_<KIND>_<run id>_<n> - unique per run so a crashed run's leftovers are recognisable."""

    def __init__(self, run_id: int | None = None):
        self.run_id = run_id or int(time.time())
        self._n = itertools.count(1)

    def name(self, kind: str) -> str:
        return f"{QA_PREFIX}{kind}_{self.run_id}_{next(self._n)}"


def fleet_rule_payload(*, name: str, alert_type_id: int, vehicle_id: int, **overrides) -> dict:
    """Speed rule that can never fire: speed > 200 (UI range is 1-200 km/h). Shape captured from alert_rule_create."""
    body = {
        "alert_type_id": alert_type_id, "name": name, "scope": "vehicle", "match_mode": "ALL",
        "conditions": [{"condition_key": "speed", "operator": ">", "value": 200, "value2": None, "meta": None}],
        "schedule": {"start_time": "00:00", "end_time": "23:59", "active_days": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]},
        "throttling": {"delivery_mode": "realtime", "cooldown_minutes": 15},
        "is_active": False,
        "notification": {"channels": ["app"], "emails": [], "mobiles": []},
        "escalation": {"enabled": False, "emails": [], "mobiles": []},
        "ack_required": False, "vehicle_ids": [vehicle_id], "severity": "critical",
    }
    body.update(overrides)
    return body


def adas_rule_payload(*, name: str, vehicle_id: int, alert_master_id: int, **overrides) -> dict:
    """One alarm x one unit. Shape captured from adas_rule_save."""
    body = {
        "name": name, "priority": "Warning", "app_enabled": True, "whatsapp_enabled": False, "email_enabled": False,
        "is_active": False, "delivery_mode": "realtime", "cooldown_minutes": 15, "schedule": None,
        "max_alerts_per_hour": None, "escalation": None, "ack_required": False,
        "vehicle_ids": [vehicle_id], "alert_master_ids": [alert_master_id],
    }
    body.update(overrides)
    return body


def can_rule_payload(*, name: str, vehicle_id: int, protocol_code: str, metric_code: str, **overrides) -> dict:
    """High limit 9999 (cannot be reached). Shape captured from can_rule_save."""
    body = {
        "name": name, "severity": "medium", "notification": {"channels": ["app"], "emails": [], "mobiles": []},
        "is_active": False, "cooldown_minutes": 15, "max_alerts_per_hour": None, "schedule": None, "escalation": None,
        "ack_required": False, "conditions": [{"metric_code": metric_code, "min": None, "max": 9999}],
        "protocol_code": protocol_code, "vehicle_ids": [vehicle_id],
    }
    body.update(overrides)
    return body

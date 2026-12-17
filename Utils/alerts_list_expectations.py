"""What an Alert List row must show for a rule returned by alert_rules_list (pure functions, unit-tested offline).

Mapping confirmed live (2026-11-21): Category = family label, Alert Type = alert_type_name, Alert Name = name,
Units = number of units, WhatsApp / Email / App = Yes/No from notification.channels, Cooldown = '<n> min',
Alerts / Hour = the limit or an em dash, Severity capitalised, Status = Active / Inactive.
"""
CATEGORY = {"fleet": "Fleet", "adas": "ADAS", "can": "CAN", "bms": "BMS"}


def yes_no(flag) -> str:
    return "Yes" if flag else "No"


def expected_list_row(rule: dict) -> dict:
    channels = (rule.get("notification") or {}).get("channels") or []
    throttling = rule.get("throttling") or {}
    cooldown = throttling.get("cooldown_minutes", rule.get("cooldown_minutes"))
    limit = throttling.get("max_alerts_per_hour", rule.get("max_alerts_per_hour"))
    return {
        "Category": CATEGORY.get(rule.get("source") or rule.get("category"), ""),
        "Alert Type": rule["alert_type_name"],
        "Alert Name": rule["name"],
        "Units": str(len(rule.get("vehicle_ids") or [])),
        "WhatsApp": yes_no("whatsapp" in channels),
        "Email": yes_no("email" in channels),
        "App": yes_no("app" in channels),
        "Cooldown": f"{cooldown} min",
        "Alerts / Hour": str(limit) if limit else "—",
        "Severity": rule["severity"].capitalize(),
        "Status": "Active" if rule["is_active"] else "Inactive",
    }

"""What the Alerts Feed table must show for an API event (pure functions, unit-tested offline).

Mapping confirmed live (2026-11-21): Category = source label (blank for the new 'trip' source), Unit = veh_reg, Alert Type = type, Details = message
truncated to about 40 characters + '...', App/Email/WhatsApp = the `delivery` flags as Yes/No, Time = relative text
plus 'DD/MM/YYYY, HH:MM:SS' in the event's own +05:30 offset, Severity capitalised, Status = Resolved /
Acknowledged / Unacknowledged.
"""
from Utils.alerts_invariants import IST, parse_dt

CATEGORY = {"fleet": "Fleet", "adas": "ADAS", "can": "CAN", "bms": "BMS"}


def yes_no(value) -> str:
    return "Yes" if value else "No"


def status_label(event: dict) -> str:
    """Resolved > Acknowledged > 'Unacknowledged' when acknowledgement is required, otherwise 'Open' (confirmed live:
    Fleet events that need acknowledgement show 'Unacknowledged'; ADAS and trip events that do not show 'Open')."""
    if event.get("is_resolved"):
        return "Resolved"
    if event.get("is_ack"):
        return "Acknowledged"
    return "Unacknowledged" if event.get("ack_required") else "Open"


def absolute_time(event: dict) -> str:
    return parse_dt(event["occurred_at"]).astimezone(IST).strftime("%d/%m/%Y, %H:%M:%S")


def expected_row(event: dict) -> dict:
    delivery = event.get("delivery") or {}
    return {
        "Category": CATEGORY.get(event["source"], ""),          # unknown source (e.g. trip) -> blank cell (observed)
        "Unit": event["veh_reg"],
        "Alert Type": event["type"],
        "App": yes_no(delivery.get("app")),
        "Email": yes_no(delivery.get("email")),
        "WhatsApp": yes_no(delivery.get("whatsapp")),
        "Time": absolute_time(event),
        "Severity": event["severity"].capitalize(),
        "Status": status_label(event),
    }


def details_match(cell_text: str, message: str) -> bool:
    """The Details cell shows the start of the message; a trailing '...' marks truncation."""
    cell = " ".join(cell_text.split())
    msg = " ".join(message.split())
    return cell == msg or (cell.endswith("...") and msg.startswith(cell[:-3].rstrip()))


def search_haystack(event: dict) -> str:
    """Text a client-side search could match (unit, type, message, category) - lower-case."""
    return " ".join([event["veh_reg"] or "", event["type"], event["message"], CATEGORY.get(event["source"], "")]).lower()

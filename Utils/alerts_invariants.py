"""Pure functions over alert event lists (no network): used by the read-only INV-* checks and unit-tested.

Event timestamps: `occurred_at` carries +05:30; naive timestamps (acked_at, rule created_at/updated_at)
are IST wall-clock values and are treated as +05:30 here (see defect D13).
"""
import datetime as dt
import re
from collections import defaultdict

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))


def parse_dt(value: str) -> dt.datetime:
    value = re.sub(r"(\.\d{6})\d+", r"\1", value.strip())      # 7-digit fractions -> microseconds
    parsed = dt.datetime.fromisoformat(value)
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=IST)


def now_ist() -> dt.datetime:
    return dt.datetime.now(IST)


def future_dated(events, now: dt.datetime | None = None, tolerance_min: float = 5) -> list[int]:
    now = now or now_ist()
    limit = now + dt.timedelta(minutes=tolerance_min)
    return [e["event_id"] for e in events if parse_dt(e["occurred_at"]) > limit]


def speed_violations(events) -> list[int]:
    """Fleet 'Speed Alert' events whose reported speed is not above the limit named in the message."""
    bad = []
    for e in events:
        if e["source"] != "fleet" or e["type"] != "Speed Alert":
            continue
        limit = re.search(r"limit of (\d+)", e["message"])
        speed = re.search(r"speed (\d+) km", e["message"])
        if limit and speed and int(speed.group(1)) <= int(limit.group(1)):
            bad.append(e["event_id"])
    return bad


def speed_event_count(events) -> int:
    return sum(1 for e in events if e["source"] == "fleet" and e["type"] == "Speed Alert" and re.search(r"limit of \d+", e["message"]))


def cooldown_violations(events, cooldown_min: float, since: dt.datetime | None = None, tolerance_min: float = 0.5) -> list[str]:
    """Observed behaviour: the cooldown suppresses the NOTIFICATION, not the event.
    Per (unit, alert type), measured from the last SENT event:
      - a SENT event must come >= cooldown after the previous SENT
      - a SKIPPED event must come < cooldown after the last SENT
    """
    groups = defaultdict(list)
    for e in events:
        if e.get("delivery") and e["source"] == "fleet":
            t = parse_dt(e["occurred_at"])
            if since is None or t >= since:
                groups[(e["vehicle_id"], e["type"])].append((t, e))
    problems = []
    for (_, etype), rows in groups.items():
        last_sent = None
        for t, e in sorted(rows, key=lambda r: r[0]):
            state = e["delivery"]["state"]
            gap = (t - last_sent).total_seconds() / 60 if last_sent else None
            if state == "SENT":
                if gap is not None and gap < cooldown_min - tolerance_min:
                    problems.append(f"{e['event_id']} {etype}: SENT only {gap:.1f} min after the previous SENT (cooldown {cooldown_min})")
                last_sent = t
            elif state == "SKIPPED" and gap is not None and gap >= cooldown_min + tolerance_min:
                problems.append(f"{e['event_id']} {etype}: SKIPPED {gap:.1f} min after the last SENT (cooldown {cooldown_min})")
    return problems


def delivery_conflicts(events, source: str) -> list[int]:
    """Events whose flags claim email/WhatsApp although the state says the notification was SKIPPED."""
    return [e["event_id"] for e in events
            if e["source"] == source and e.get("delivery")
            and e["delivery"]["state"] == "SKIPPED" and (e["delivery"].get("email") or e["delivery"].get("whatsapp"))]


def message_mismatches(events) -> list[int]:
    """Fleet messages end with 'at DD/MM/YYYY HH:MM' - must equal occurred_at (to the minute) and name the unit."""
    bad = []
    for e in events:
        if e["source"] != "fleet":
            continue
        m = re.search(r"at (\d{2})/(\d{2})/(\d{4}) (\d{2}):(\d{2})", e["message"])
        if not m:
            continue
        d, mo, y, h, mi = map(int, m.groups())
        t = parse_dt(e["occurred_at"]).astimezone(IST)
        if (t.day, t.month, t.year, t.hour, t.minute) != (d, mo, y, h, mi) or (e.get("veh_reg") and e["veh_reg"] not in e["message"]):
            bad.append(e["event_id"])
    return bad


def is_non_increasing(events) -> bool:
    times = [parse_dt(e["occurred_at"]) for e in events]
    return all(times[i] >= times[i + 1] for i in range(len(times) - 1))

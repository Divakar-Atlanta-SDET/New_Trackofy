"""Helpers shared by the Advanced Alerts API tests (live, shared data - never assume it holds still)."""
import datetime as dt
import time

import pytest

from Utils.alerts_invariants import now_ist


def window_start(days: int) -> str:
    """Local-midnight ISO string for a 'last N days' window (calendar days including today), like the Feed sends."""
    day = now_ist().date() - dt.timedelta(days=days - 1)
    return f"{day.isoformat()}T00:00:00"


def fetch_events(api, since: str, page_size: int = 100, max_pages: int = 40):
    """All events since `since`. Returns (rows, total_before, total_after)."""
    first = api.post("alert_events_list", {"page": 1, "page_size": 1, "occurred_after": since})
    total_before = first.body["meta"]["total"]
    rows, page = [], 1
    while page <= max_pages:
        r = api.post("alert_events_list", {"page": page, "page_size": page_size, "occurred_after": since})
        assert r.status == 200, r.body
        if not r.data:
            break
        rows.extend(r.data)
        page += 1
    last = api.post("alert_events_list", {"page": 1, "page_size": 1, "occurred_after": since})
    return rows, total_before, last.body["meta"]["total"]


def stable_events(api, since: str, attempts: int = 3):
    """Fetch every event; retry while new events arrive mid-fetch (offset paging shifts). Skip if it never settles."""
    for _ in range(attempts):
        rows, before, after = fetch_events(api, since)
        ids = [e["event_id"] for e in rows]
        if before == after == len(rows) and len(set(ids)) == len(ids):
            return rows
        time.sleep(2)
    pytest.skip("event stream kept changing while paging; try again (live data)")


def eventually(fn, attempts: int = 3, delay: float = 2.0):
    """Call fn() until it returns a truthy second value (stable) or attempts run out; returns the last result."""
    result = None
    for _ in range(attempts):
        result, stable = fn()
        if stable:
            return result
        time.sleep(delay)
    return result

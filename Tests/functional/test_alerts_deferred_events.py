"""Advanced Alerts - cases DEFERRED until the development team inserts dummy alert events (product owner decision,
2026-11-21). They are reported as SKIPPED - never passed, never failed - so their ids stay visible in every report and
the traceability to Trackofy_Advanced_Alerts_Test_Cases.csv is kept.

When the dev team provides the event ids: register them with `QaRegistry.add_event(<id>)`, replace the matching
entry below with a real test, and remove it from DEFERRED. The mutation guard keeps refusing acknowledge/resolve on
any event that was not registered as a seeded QA event.
"""
import pytest

pytestmark = [pytest.mark.alerts, pytest.mark.alerts_deferred]

DEFERRED = {
    "ACK-001": "Acknowledge an open event: 200, is_ack, acked_at, toast, Feed status",
    "ACK-002": "Re-acknowledging keeps the original acked_at (idempotent)",
    "ACK-006": "alert_event_read: marked / already_read / not_found",
    "ACK-007": "Resolve an event (needs a resolvable seeded event; success payload not captured yet)",
    "ACK-008": "Acknowledge is reflected in the Analytics acknowledgement card and Feed status",
    "SEC-003": "Cross-account acknowledge/resolve is denied",
    "INT-033": "Alert requiring acknowledgement is created Open / needs-ack",
    "INT-034": "Acknowledge changes status and records the time",
    "INT-035": "Acknowledging an already acknowledged alert is handled safely",
    "INT-036": "Two users acknowledging the same alert concurrently",
    "INT-037": "A new event after acknowledgement follows cooldown and acknowledgement rules",
    "CRT-051": "Acknowledge a generated alert from the Feed panel (UI flow)",
}


@pytest.mark.parametrize("case_id", sorted(DEFERRED))
def test_deferred_until_seeded_events_exist(case_id):
    pytest.skip(f"DEFERRED {case_id} - {DEFERRED[case_id]} - waiting for dev-seeded QA events (event ids pending)")

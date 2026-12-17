"""pytest plugin with the Trip Management / Cost Configuration fixtures
(loaded from the root conftest via `pytest_plugins`).

Account: main TEST_USERNAME account (same account the exploratory QA report
-- Trackofy_Trip_and_Cost_Configuration_QA_Report.md -- was produced against;
Trip Management / Cost Configuration are visible there, confirmed live
2026-12-07).

Safety:
- Trips cannot be deleted, only cancelled (confirmed in the report) -- every
  trip this suite creates is cancelled in teardown via
  TripManagementPage.cancel_trip(), which tolerates the row already being
  gone (already cancelled by an earlier run) as a no-op.
- Custom cost types have NO delete/deactivate action in the UI (confirmed in
  the report) -- `qa_cost_type_name` is session-scoped and created at most
  ONCE per test run (reused by every test that needs one) specifically to
  minimize this permanent accumulation, same trade-off already accepted for
  archived QA routes in Route Management.
- Rate overrides on that one custom cost type ARE cleanable (the Rate List's
  "Stop" toggle) -- tests that set a rate stop it again in their own
  teardown rather than relying on this module.
- Real shared financial data (the standard Fuel/Tyres/... cost types) is
  NEVER mutated by this suite -- only the one disposable custom type above.
- Route `teststop` and unit `GCBL10536MHG26DG07507` are reused from the
  report's own exploratory session (approved by the user 2026-12-07) rather
  than guessing new ones.
"""
import time
from datetime import datetime, timedelta

import pytest

QA_ROUTE_NAME = "teststop"
QA_UNIT_LABEL = "GCBL10536MHG26DG07507"
QA_DRIVER_NAME = "testQA"  # confirmed live 2026-12-07: QA_UNIT_LABEL has no default driver, Driver is required
QA_COST_TYPE_NAME = "QAAUTO Automation Test"
QA_COST_TYPE_CODE = "QAAUTO_AUTOTEST"


def pytest_configure(config):
    for marker, text in (
        ("trip_management", "Trip Management module tests"),
        ("cost_configuration", "Cost Configuration module tests"),
    ):
        config.addinivalue_line("markers", f"{marker}: {text}")


def tomorrow_ddmmyyyy() -> str:
    """Trip dates must be future-dated (past dates are disabled in the date
    picker, confirmed in the report) -- tomorrow is always safely future
    regardless of what time of day the suite runs."""
    return (datetime.now() + timedelta(days=1)).strftime("%d/%m/%Y")


def unique_suffix() -> str:
    return "".join(chr(ord("A") + int(d)) for d in str(int(time.time() * 1000))[-6:])


@pytest.fixture
def qa_trip(trip_management_page):
    """One disposable trip (route `teststop`, unit `GCBL10536MHG26DG07507`,
    One Way, Custom, tomorrow 11:00) -- cancelled in teardown regardless of
    test outcome."""
    # Confirmed live 2026-12-08: a test that also requests cost_types_page
    # (e.g. CC-02 regression) shares the same underlying browser page --
    # whichever fixture's setup navigates last wins, so this can start on
    # Cost Configuration instead of Trip Management ("Add Trip" then never
    # resolves at all). Re-navigate defensively rather than assume.
    trip_management_page.reopen()
    trip_management_page.cancel_all_active_for_unit(QA_UNIT_LABEL)
    form = trip_management_page.open_create_trip()
    trip_name = form.create_one_way_custom_trip(QA_ROUTE_NAME, QA_UNIT_LABEL, tomorrow_ddmmyyyy(), "11:00", QA_DRIVER_NAME)
    yield trip_name
    # Tests that open Trip Details (e.g. to add an expense) don't all
    # navigate back to the list before finishing -- cancel_trip's own
    # search_and_wait needs the list's searchbox, which doesn't exist on
    # Details, so re-opening the list here is required, not just safe.
    trip_management_page.reopen()
    trip_management_page.cancel_trip(trip_name)


@pytest.fixture
def qa_cost_type_name(cost_types_page):
    """Idempotent: creates ONE custom cost type the first time any test
    needs it, and every later call just finds the same one already there --
    reused by every test that needs a disposable, non-financial cost type to
    attach a rate to, since it can never be deleted again once created."""
    cost_types_page.search_and_wait(QA_COST_TYPE_NAME)
    if cost_types_page.row_containing(QA_COST_TYPE_NAME).count():
        cost_types_page.clear_search_and_wait()
        return QA_COST_TYPE_NAME
    cost_types_page.clear_search_and_wait()

    dialog = cost_types_page.open_create_cost_type()
    dialog.fill(
        name=QA_COST_TYPE_NAME,
        short_code=QA_COST_TYPE_CODE,
        category="Custom",
        applies_to="Unit",
        reports_under="Other",
        rate_basis="Per Trip",
    )
    dialog.save()
    return QA_COST_TYPE_NAME

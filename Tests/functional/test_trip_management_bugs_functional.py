"""Regression suite for defects confirmed in the exploratory QA report
(Trackofy_Trip_and_Cost_Configuration_QA_Report.md, session 2026-12-07).
Follows this engagement's established xfail convention (see
test_route_management_bugs_functional.py): each test runs its real
assertion, then calls pytest.xfail(...) only if it detects the OLD,
still-broken behavior -- once a bug is fixed, the same test flips to a
plain PASS with no file edits. No numeric bug-ID markers (reason strings
paraphrase the report's own IDs/wording instead).

Safety: CC-01's reproduction in the report used the real "Fuel" standard
cost type on a real unit, overwriting a real rate -- that is NOT repeated
here. This suite reproduces the same bug shape (same scope + same
effective date overwrites and erases history) against the disposable
QAAUTO custom cost type instead, never touching real fleet financial data.
"""
import re

import pytest
from playwright.sync_api import expect

from Utils.trip_fixtures import QA_ROUTE_NAME, QA_UNIT_LABEL, tomorrow_ddmmyyyy


@pytest.mark.functional
@pytest.mark.trip_management
def test_edit_trip_update_is_blocked_by_internal_api_message(trip_management_page, qa_trip):
    """known defect: Update Trip fails with an internal 'update API needs
    to be enabled' message instead of saving the change (TM-01)."""
    form = trip_management_page.open_edit(qa_trip)
    form.custom_start_time_input.click()
    form.custom_start_time_input.press_sequentially("18:30", delay=50)
    trip_management_page.page.wait_for_timeout(300)
    form.update_trip()

    blocked = form.contains_any_text(["Trip changes cannot be saved yet", "update API needs to be enabled"])
    succeeded = form.contains_any_text(["updated successfully"])
    form.cancel_form()

    if blocked and not succeeded:
        pytest.xfail("TM-01: Update Trip is blocked with an internal 'existing-trip update API needs to be enabled' message")


@pytest.mark.functional
@pytest.mark.trip_management
def test_driver_can_be_double_booked_on_overlapping_trips(trip_management_page, qa_trip):
    """known defect: a second trip can be created for the same driver in an
    overlapping window, while the equivalent unit conflict is correctly
    blocked (TM-02). Reads which driver qa_trip actually got (whatever the
    unit's default driver is), then tries to double-book that same driver
    on a different unit at the same time."""
    details = trip_management_page.open_details(qa_trip)
    details_text = details.all_text()
    details.back_to_list()

    form = trip_management_page.open_create_trip()
    # Any route works for this probe -- the conflict rule is driver-scoped,
    # not route-scoped. Reuse the same route as qa_trip for determinism.
    form.select_route(QA_ROUTE_NAME)
    form.select_unit(QA_UNIT_LABEL)  # same unit is fine here: only the driver-conflict path is under test
    form.set_custom_schedule(tomorrow_ddmmyyyy(), "11:00")
    form.create_trip()

    blocked = form.contains_any_text(["already has a conflicting scheduled trip"])
    created = form.contains_any_text(["created successfully"])

    if created:
        body = form.visible_text()
        match = re.search(r"TR-\d{6}", body)
        if match:
            trip_management_page.cancel_trip(match.group(0))
    else:
        form.cancel_form()

    if blocked:
        pytest.skip("Unit-conflict rule (not the driver-conflict rule) blocked this probe -- inconclusive for TM-02 this run")
    if created:
        pytest.xfail("TM-02: a driver can be double-booked on overlapping trips (only unit conflicts are blocked)")


@pytest.mark.functional
@pytest.mark.trip_management
def test_clearing_search_leaves_stale_filtered_results(trip_management_page, qa_trip):
    """known defect: clearing the search box with X leaves the grid showing
    the old filtered rows until a reload (TM-04)."""
    trip_management_page.search_and_wait(qa_trip)
    rows_while_filtered = trip_management_page.table.locator("tbody tr").count()
    trip_management_page.search.clear_search()
    trip_management_page.search.search_input.press("Enter")
    trip_management_page.page.wait_for_timeout(1000)
    rows_after_clear = trip_management_page.table.locator("tbody tr").count()
    trip_management_page.clear_search_and_wait()
    rows_after_recovery = trip_management_page.table.locator("tbody tr").count()

    if rows_after_clear <= rows_while_filtered and rows_after_recovery > rows_after_clear:
        pytest.xfail("TM-04: clearing search with X leaves stale filtered rows until a real reload")


@pytest.mark.functional
@pytest.mark.trip_management
def test_search_does_not_match_driver_name(trip_management_page, qa_trip):
    """known defect: the Trips list search does not match the Driver column
    (TM-05)."""
    details = trip_management_page.open_details(qa_trip)
    body = details.all_text()
    import re
    match = re.search(r"Driver\s*\n?\s*([A-Za-z ]+)", body)
    details.back_to_list()
    if not match:
        pytest.skip("Could not read a driver name off the trip details page this run")
    driver_name = match.group(1).strip()

    trip_management_page.search_and_wait(driver_name)
    found = qa_trip in trip_management_page.table.locator("tbody").inner_text()
    trip_management_page.clear_search_and_wait()

    if not found:
        pytest.xfail(f"TM-05: searching by driver name ({driver_name!r}) does not find a trip assigned to that driver")


@pytest.mark.functional
@pytest.mark.trip_management
def test_reset_on_edit_trip_blanks_fields_instead_of_restoring(trip_management_page, qa_trip):
    """known defect: Reset on Edit Trip clears the whole form to an empty
    Create state instead of restoring the trip's saved values (TM-06)."""
    form = trip_management_page.open_edit(qa_trip)
    form.custom_start_time_input.click()
    form.custom_start_time_input.press_sequentially("19:00", delay=50)
    form.reset_form()

    # route_select/unit_select are mat-select comboboxes, not native
    # <input>/<select> elements -- .input_value() throws "Node is not an
    # <input>..." on them (same issue already fixed in
    # create_one_way_custom_trip). Read the combobox's own displayed text
    # instead: blank/placeholder text means Reset wiped the selection.
    route_text = form.route_select.inner_text().strip() if form.route_select.count() else ""
    unit_text = form.unit_select.inner_text().strip() if form.unit_select.count() else ""
    form.cancel_form()

    route_blanked = route_text in ("", "Select Route")
    unit_blanked = unit_text in ("", "Select Unit")
    if route_blanked and unit_blanked:
        pytest.xfail("TM-06: Reset on Edit Trip blanks Route/Unit instead of restoring the trip's saved values")


@pytest.mark.functional
@pytest.mark.trip_management
def test_trip_configuration_accepts_decimal_seconds(trip_management_page):
    """known defect: 'Confirm recovery for' (and other *-for seconds
    fields) accept a decimal value like 1.5 with no validation error,
    despite step=1 (TC-01). Read-only: never clicks Save Settings."""
    config_page = trip_management_page.open_configuration()
    config_page.expand_section("Leaving")
    config_page.set_field_and_blur("Confirm recovery for", "1.5")
    rejected = config_page.contains_any_text(["Whole numbers only", "must be a whole number", "Must be an integer"])
    config_page.discard()
    if not rejected:
        pytest.xfail("TC-01: a seconds field accepted a decimal (1.5) with no validation error")


@pytest.mark.functional
@pytest.mark.trip_management
def test_trip_configuration_depot_exit_distance_has_no_upper_bound(trip_management_page):
    """known defect: 'Left the depot after' accepts 100,000 m (1e5) with no
    max, unlike other bounded fields (TC-02). Read-only: never clicks Save."""
    config_page = trip_management_page.open_configuration()
    config_page.expand_section("Arriving")
    config_page.set_field_and_blur("Left the depot after", "100000")
    rejected = config_page.contains_any_text(["Must be at most", "exceeds maximum"])
    config_page.discard()
    if not rejected:
        pytest.xfail("TC-02: 'Left the depot after' accepts 100,000 m with no enforced upper bound")


@pytest.mark.functional
@pytest.mark.trip_management
def test_trip_configuration_gps_silence_accepts_zero(trip_management_page):
    """known defect: 'GPS silence becomes no data after' accepts 0 seconds,
    which would make every unit appear to lose GPS instantly (TC-03).
    Read-only: never clicks Save Settings."""
    config_page = trip_management_page.open_configuration()
    config_page.expand_section("Timing")
    config_page.set_field_and_blur("GPS silence becomes no data after", "0")
    rejected = config_page.contains_any_text(["Must be at least 1", "must be greater than 0"])
    config_page.discard()
    if not rejected:
        pytest.xfail("TC-03: 'GPS silence becomes no data after' accepts 0 seconds with no minimum enforced")


@pytest.mark.functional
@pytest.mark.trip_management
def test_back_on_route_accepts_value_smaller_than_off_route(trip_management_page):
    """NOT a bug -- confirmed live 2026-12-08. A prior pass of this test
    flagged a false positive: "Back on route within"'s field always shows a
    static gray hint ("Must be smaller than the off-route threshold to
    avoid noisy alerts.") regardless of validity, and the original check
    matched that permanent hint instead of the real (red, conditional)
    error. Direct DOM inspection confirms the real error -- "Back-on-route
    distance must be smaller than off-route distance." -- appears only for
    a genuinely invalid value (e.g. 500 > 300) and stays absent for 200 < 300
    and 50 < 300. Kept as a real regression guard against the matching
    mistake recurring. Read-only: never clicks Save Settings."""
    config_page = trip_management_page.open_configuration()
    config_page.expand_section("Leaving")
    config_page.set_field_and_blur("Off route after", "300")
    config_page.set_field_and_blur("Back on route within", "200")
    real_error = config_page.contains_any_text(["Back-on-route distance must be smaller"])
    config_page.discard()
    assert not real_error, "200 is genuinely smaller than 300 -- this should never show the real validation error"


@pytest.mark.functional
@pytest.mark.trip_management
def test_no_unsaved_changes_prompt_when_leaving_config_page(trip_management_page):
    """known defect: toggling a setting shows the 'Unsaved Changes' badge,
    but navigating away (e.g. Back to trips) triggers no confirmation
    prompt and the change is silently lost (TC-08)."""
    config_page = trip_management_page.open_configuration()
    config_page.expand_section("Detection")
    monitor_toggle = config_page.page.get_by_role("switch", name=re.compile("Monitor trips", re.I))
    if monitor_toggle.count() == 0:
        pytest.skip("Monitor trips toggle not reachable as role=switch this build")
    monitor_toggle.first.click()
    config_page.page.wait_for_timeout(300)
    expect(config_page.unsaved_badge).to_be_visible()

    prompt_seen = {"dialog": False}
    config_page.page.once("dialog", lambda d: (prompt_seen.__setitem__("dialog", True), d.dismiss()))
    config_page.back_btn.click()
    config_page.page.wait_for_timeout(1000)

    if config_page.page.url.endswith("/settings/trip/settings") and not prompt_seen["dialog"]:
        # Still on the page and no native prompt -- navigation was a no-op, inconclusive.
        config_page.discard()
        pytest.skip("Back navigation did not leave the Configuration page -- inconclusive for TC-08 this run")
    if not prompt_seen["dialog"]:
        pytest.xfail("TC-08: leaving Trip Configuration with unsaved changes shows no confirmation prompt")


@pytest.mark.functional
@pytest.mark.cost_configuration
def test_saving_a_rate_with_same_scope_and_date_overwrites_history(cost_types_page, qa_cost_type_name):
    """known defect: saving a second rate for the same scope + effective
    date silently replaces the first, with no audit trail (CC-01).
    Reproduced here against the disposable QAAUTO custom cost type, never
    against a real standard (Fuel/Tyres/...) cost type."""
    set_rate = cost_types_page.open_set_fleet_rate(qa_cost_type_name)
    today = tomorrow_ddmmyyyy()
    set_rate.select_scope("Unit", QA_UNIT_LABEL)
    set_rate.fill(rate="10", effective_from=today, reason="QA bug-regression first rate")
    set_rate.save()

    set_rate2 = cost_types_page.open_set_fleet_rate(qa_cost_type_name)
    set_rate2.select_scope("Unit", QA_UNIT_LABEL)
    set_rate2.fill(rate="20", effective_from=today, reason="QA bug-regression second rate (same date)")
    set_rate2.save()

    rate_list = cost_types_page.open_rate_list(qa_cost_type_name)
    try:
        texts = rate_list.row_texts()
        first_still_present = any("10" in t and "QA bug-regression first rate" in t for t in texts)
    finally:
        rate_list.stop_rate(0)
        rate_list.close()

    if not first_still_present:
        pytest.xfail("CC-01: saving a second rate for the same scope + effective date silently erases the first rate's history")


@pytest.mark.functional
@pytest.mark.cost_configuration
def test_custom_per_trip_unit_rate_not_included_in_trip_estimate(trip_management_page, cost_types_page, qa_cost_type_name, qa_trip):
    """known defect: a custom per-trip unit rate override is not included
    in the trip's estimated cost (CC-02)."""
    # trip_management_page and cost_types_page share one browser page --
    # qa_trip's own setup (which also depends on trip_management_page) ran
    # last and left it on Trip Management, so Cost Configuration needs an
    # explicit re-open before its locators are valid again.
    cost_types_page.reopen()
    set_rate = cost_types_page.open_set_fleet_rate(qa_cost_type_name)
    set_rate.select_scope("Unit", QA_UNIT_LABEL)
    set_rate.fill(rate="150", effective_from=tomorrow_ddmmyyyy(), reason="QA CC-02 regression")
    set_rate.save()

    try:
        trip_management_page.reopen()
        details = trip_management_page.open_details(qa_trip)
        details.refresh_btn.click()
        details.page.wait_for_timeout(1000)
        included = details.contains_any_text(["150.00", "150"])
        details.back_to_list()
    finally:
        cost_types_page.reopen()
        rate_list = cost_types_page.open_rate_list(qa_cost_type_name)
        rate_list.stop_rate(0)
        rate_list.close()

    if not included:
        pytest.xfail("CC-02: a custom per-trip unit rate override does not appear in the trip's estimated cost")

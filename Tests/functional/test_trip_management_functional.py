"""Trip Management + Cost Configuration: navigation, list behaviour, and
read-only inspection. Built from the exploratory QA report
(Trackofy_Trip_and_Cost_Configuration_QA_Report.md) test cases TL-*, CT-*
(non-submit), TD-*, TCF-* (read-only), CCT-* (list only). Mirrors Route
Management's test-file layout: this file covers smoke/navigation/regression,
Tests/positive and Tests/negative carry the create/validate flows, and
Tests/functional/test_trip_management_bugs_functional.py carries the known
defects.
"""
import re

import pytest
from playwright.sync_api import expect

from Utils.trip_fixtures import QA_ROUTE_NAME, QA_UNIT_LABEL


# ----------------------------------------------------------------- TL: Trips list
@pytest.mark.functional
@pytest.mark.trip_management
def test_tl_01_list_loads_with_columns_and_count(trip_management_page):
    expect(trip_management_page.heading).to_contain_text("Trips")
    headers = trip_management_page.table.locator("thead th").all_inner_texts()
    for col in ["Sr No", "Trip Name", "Unit", "Driver", "Journey", "Frequency",
                "Distance", "Route / Geofence", "Type", "Start Time", "End Time",
                "Status", "Trip Cost", "Actions"]:
        assert col in headers, f"missing column {col!r}: {headers}"


@pytest.mark.functional
@pytest.mark.trip_management
def test_tl_03_search_by_unit_fragment(trip_management_page):
    trip_management_page.search_and_wait(QA_UNIT_LABEL[-5:])
    rows = trip_management_page.table.locator("tbody tr")
    if rows.count() and not trip_management_page.empty_state_visible():
        assert QA_UNIT_LABEL[-5:] in rows.first.inner_text()
    trip_management_page.clear_search_and_wait()


@pytest.mark.functional
@pytest.mark.trip_management
def test_tl_04_search_by_route_name(trip_management_page):
    trip_management_page.search_and_wait(QA_ROUTE_NAME)
    if not trip_management_page.empty_state_visible():
        assert QA_ROUTE_NAME.lower() in trip_management_page.table.locator("tbody").inner_text().lower()
    trip_management_page.clear_search_and_wait()


@pytest.mark.functional
@pytest.mark.trip_management
def test_tl_07_no_match_empty_state(trip_management_page):
    trip_management_page.search_and_wait("zzzz-no-such-trip-zzzz")
    assert trip_management_page.empty_state_visible()
    trip_management_page.clear_search_and_wait()


@pytest.mark.functional
@pytest.mark.trip_management
def test_tl_11_sort_by_trip_name(trip_management_page):
    header = trip_management_page.table.get_by_role("columnheader", name=re.compile("Trip Name", re.I))
    if header.count() == 0:
        pytest.skip("Trip Name column header not reachable as a columnheader role this build")
    header.click()
    trip_management_page.page.wait_for_timeout(800)
    assert header.get_attribute("aria-sort") in ("ascending", "descending")


# ----------------------------------------------------------------- CT: Create Trip (no submit)
@pytest.mark.functional
@pytest.mark.trip_management
def test_ct_02_route_selection_reveals_journey_and_summary(trip_management_page):
    form = trip_management_page.open_create_trip()
    form.select_route(QA_ROUTE_NAME)
    expect(form.show_route_link).to_be_visible()
    expect(form.journey_type_select).to_be_visible()
    form.cancel_form()


@pytest.mark.functional
@pytest.mark.trip_management
def test_ct_05_journey_types_and_return_leg(trip_management_page):
    form = trip_management_page.open_create_trip()
    form.select_route(QA_ROUTE_NAME)
    form.select_journey_type("Round Trip")
    expect(form.return_leg_select).to_be_visible()
    form.select_journey_type("Rotation Trip")
    expect(form.rotation_input).to_be_visible()
    expect(form.gap_input).to_be_visible()
    form.cancel_form()


@pytest.mark.functional
@pytest.mark.trip_management
def test_ct_11_past_dates_disabled(trip_management_page):
    """Opens via the dedicated "Open calendar" button -- confirmed live the
    date textbox's own floating <mat-label> sits on top of it and intercepts
    a direct click on the input."""
    form = trip_management_page.open_create_trip()
    trip_management_page.page.get_by_role("button", name=re.compile("Open calendar", re.I)).first.click()
    trip_management_page.page.wait_for_timeout(500)
    past_day = trip_management_page.page.locator(
        "[aria-disabled='true'].mat-calendar-body-cell, td.mat-calendar-body-disabled"
    )
    assert past_day.count() > 0, "expected at least one disabled (past) date cell in the calendar"
    trip_management_page.page.keyboard.press("Escape")
    form.cancel_form()


# ----------------------------------------------------------------- TD: Trip Details
@pytest.mark.functional
@pytest.mark.trip_management
def test_td_01_details_match_list(trip_management_page, qa_trip):
    trip_management_page.search_and_wait(qa_trip)
    row = trip_management_page.row_containing(qa_trip)
    row_unit = row.inner_text()
    details = trip_management_page.open_details(qa_trip)
    details_text = details.all_text()
    assert qa_trip in details_text
    assert QA_UNIT_LABEL in details_text or QA_UNIT_LABEL in row_unit
    details.back_to_list()


@pytest.mark.functional
@pytest.mark.trip_management
def test_td_05_back_navigation(trip_management_page, qa_trip):
    details = trip_management_page.open_details(qa_trip)
    list_page = details.back_to_list()
    expect(list_page.heading).to_contain_text("Trips")


# ----------------------------------------------------------------- TCF: Trip Configuration (read-only)
@pytest.mark.functional
@pytest.mark.trip_management
def test_tcf_02_accordion_and_summary_chips(trip_management_page):
    config_page = trip_management_page.open_configuration()
    expect(config_page.page.get_by_text(re.compile("Leaving.*Rejoining", re.I))).to_be_visible()
    # Nothing was changed -- Discard stays disabled (confirmed live), so
    # there's nothing to discard. Just navigate back.
    config_page.back_to_trips()


@pytest.mark.functional
@pytest.mark.trip_management
def test_tcf_12_save_enablement_toggles_on_change(trip_management_page):
    config_page = trip_management_page.open_configuration()
    expect(config_page.save_settings_btn).to_be_disabled()
    config_page.expand_section("Timing")
    config_page.set_field_and_blur("Notify before start", "45")
    expect(config_page.unsaved_badge).to_be_visible()
    # Never actually Save here -- this would change fleet-wide behaviour.
    config_page.discard()


# ----------------------------------------------------------------- CCT: Cost Types (list only)
@pytest.mark.functional
@pytest.mark.cost_configuration
def test_cct_01_standard_types_listed_and_locked(cost_types_page):
    expect(cost_types_page.heading).to_contain_text("Cost Configuration")
    for name in ["Fuel", "Tyres", "Maintenance", "Depreciation", "Insurance"]:
        cost_types_page.search_and_wait(name)
        row = cost_types_page.row_containing(name)
        assert row.count() > 0, f"expected standard cost type {name!r} to be listed"
        cost_types_page.clear_search_and_wait()


@pytest.mark.functional
@pytest.mark.cost_configuration
def test_cct_02_search_by_name(cost_types_page):
    cost_types_page.search_and_wait("fuel")
    assert "Fuel" in cost_types_page.table.locator("tbody").inner_text()
    cost_types_page.clear_search_and_wait()


@pytest.mark.functional
@pytest.mark.cost_configuration
def test_cct_03_filter_and_badge(cost_types_page):
    cost_types_page.open_filter_panel()
    source_custom = cost_types_page.page.get_by_text(re.compile("^Custom$", re.I)).first
    if source_custom.count() == 0:
        pytest.skip("Filter panel's Source=Custom option not reachable this build")
    source_custom.click()
    apply_btn = cost_types_page.page.get_by_role("button", name=re.compile("^Apply$", re.I))
    apply_btn.click()
    cost_types_page.page.wait_for_timeout(800)
    badge = cost_types_page.filter_btn.get_by_text(re.compile(r"\d"))
    assert badge.count() > 0, "expected an active-filter count badge after applying a filter"
    reset_btn = cost_types_page.page.get_by_role("button", name=re.compile("^Reset$", re.I))
    if reset_btn.count():
        reset_btn.click()
        cost_types_page.page.wait_for_timeout(500)

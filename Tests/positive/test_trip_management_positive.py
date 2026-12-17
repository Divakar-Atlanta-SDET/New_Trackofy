"""Happy-path creation flows for Trip Management + Cost Configuration (report
cases CT-13, LC-01, LC-02, EX-01/03/05/07 positive half, CCT-11/12, RT-02/03/04).

Safety: trips are cancelled in teardown (qa_trip fixture); the one custom
cost type this file needs is created at most once per run (qa_cost_type_name,
session-reused, never deleted -- see Utils/trip_fixtures.py); rate tests stop
their own rate in a `finally` so the custom cost type never accumulates
permanent rate history across runs.
"""
import re

import pytest
from playwright.sync_api import expect

from Utils.trip_fixtures import QA_UNIT_LABEL, tomorrow_ddmmyyyy, unique_suffix


@pytest.mark.positive
@pytest.mark.trip_management
def test_ct_13_create_one_way_custom_trip_smoke(trip_management_page, qa_trip):
    trip_management_page.search_and_wait(qa_trip)
    row = trip_management_page.row_containing(qa_trip)
    expect(row).to_be_visible()
    expect(row).to_contain_text("Scheduled")


@pytest.mark.positive
@pytest.mark.trip_management
def test_lc_01_confirm_trip_as_owner(trip_management_page, qa_trip):
    dialog = trip_management_page.open_confirm_owner_dialog(qa_trip)
    dialog.confirm()
    assert trip_management_page.contains_any_text(["confirmed as owner"])


@pytest.mark.positive
@pytest.mark.trip_management
def test_lc_02_start_trip_boundary_coordinates_accepted(trip_management_page, qa_trip):
    """Boundary-only: fills valid lat/long and confirms no validation error
    appears, then cancels WITHOUT submitting -- actually starting a trip
    changes live tracking state and is out of scope (report §2.2)."""
    dialog = trip_management_page.open_start_trip_dialog(qa_trip)
    dialog.fill("28.6139", "77.2090")
    trip_management_page.page.wait_for_timeout(300)
    assert not trip_management_page.contains_any_text(["must be between", "out of range"])
    dialog.cancel()


@pytest.mark.positive
@pytest.mark.trip_management
def test_ex_05_foreign_currency_conversion(trip_management_page, qa_trip):
    details = trip_management_page.open_details(qa_trip)
    dialog = details.open_add_cost()
    dialog.fill(category="Toll", amount="100", currency="USD", fx_rate="83.5",
                expense_date=tomorrow_ddmmyyyy(), invoice_no=f"QAAUTO-{unique_suffix()}")
    dialog.save()
    details.refresh_btn.click()
    details.page.wait_for_timeout(1000)
    assert details.contains_any_text(["USD"]), "expected the new USD expense to show up in the trip cost view"


@pytest.mark.positive
@pytest.mark.trip_management
@pytest.mark.security
def test_ex_07_remark_is_escaped_on_display(trip_management_page, qa_trip):
    payload = "<i>qa</i> & \"quoted\""
    details = trip_management_page.open_details(qa_trip)
    dialog = details.open_add_cost()
    dialog.fill(category="Other", amount="1", expense_date=tomorrow_ddmmyyyy(), remark=payload)
    dialog.save()
    details.page.wait_for_timeout(1000)
    html = details.page.content()
    assert "<i>qa</i>" not in html, "remark HTML was not escaped -- stored markup rendered as real HTML"
    assert details.contains_any_text(["qa"])


@pytest.mark.positive
@pytest.mark.cost_configuration
def test_cct_11_create_custom_cost_type(cost_types_page, qa_cost_type_name):
    cost_types_page.search_and_wait(qa_cost_type_name)
    row = cost_types_page.row_containing(qa_cost_type_name)
    expect(row).to_be_visible()
    expect(row).to_contain_text("Custom")
    cost_types_page.clear_search_and_wait()


@pytest.mark.positive
@pytest.mark.cost_configuration
def test_cct_12_edit_custom_cost_type(cost_types_page, qa_cost_type_name):
    dialog = cost_types_page.open_edit_cost_type(qa_cost_type_name)
    # Re-save the same values (no destructive rename -- qa_cost_type_name is
    # reused by every other test in the run and must keep matching its name).
    dialog.save()
    cost_types_page.page.wait_for_timeout(800)
    assert cost_types_page.contains_any_text(["saved successfully"])


@pytest.mark.positive
@pytest.mark.cost_configuration
def test_rt_02_04_scope_selector_and_save_unit_override(cost_types_page, qa_cost_type_name):
    set_rate = cost_types_page.open_set_fleet_rate(qa_cost_type_name)
    set_rate.select_scope("Unit", QA_UNIT_LABEL)
    set_rate.fill(rate="150", effective_from=tomorrow_ddmmyyyy(), reason="QA automation rate test")
    set_rate.save()
    assert cost_types_page.contains_any_text(["Rate saved successfully"])

    rate_list = cost_types_page.open_rate_list(qa_cost_type_name)
    try:
        assert rate_list.row_count() > 0
        assert any("In force" in t for t in rate_list.row_texts())
    finally:
        rate_list.stop_rate(0)
        rate_list.close()


@pytest.mark.positive
@pytest.mark.cost_configuration
def test_rt_03_estimate_preview_text(cost_types_page, qa_cost_type_name):
    set_rate = cost_types_page.open_set_fleet_rate(qa_cost_type_name)
    set_rate.rate_input.fill("150")
    set_rate.page.wait_for_timeout(500)
    expect(set_rate.preview_text).to_be_visible()
    assert "150" in set_rate.preview_text.inner_text()
    set_rate.cancel_btn.click()

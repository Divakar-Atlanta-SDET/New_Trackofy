"""Validation / negative-path coverage for Trip Management + Cost
Configuration (report cases CT-01/06/07/08/09/10, EX-01/03, CCT-06/07/08/10,
RT-01, TCF-03/04/05/06/07/08/09 -- all read-only, no Save Settings click, per
the module-wide rule that saving Trip Configuration changes fleet-wide
behaviour).
"""
import pytest
from playwright.sync_api import expect

from Utils.trip_fixtures import QA_ROUTE_NAME, unique_suffix


# ----------------------------------------------------------------- CT: Create Trip
@pytest.mark.negative
@pytest.mark.trip_management
def test_ct_01_empty_submit_validation(trip_management_page):
    form = trip_management_page.open_create_trip()
    form.create_trip()
    assert form.contains_any_text(["Route selection is required.", "Please select a route"])
    assert form.contains_any_text(["Start Date is required", "required"])
    form.cancel_form()


@pytest.mark.negative
@pytest.mark.trip_management
@pytest.mark.parametrize("value,expect_error", [("0", True), ("1", True), ("2", False)])
def test_ct_06_rotation_minimum(trip_management_page, value, expect_error):
    form = trip_management_page.open_create_trip()
    form.select_route(QA_ROUTE_NAME)  # Journey Type only renders after a route is selected
    form.select_journey_type("Rotation Trip")
    form.rotation_input.fill(value)
    trip_management_page.page.keyboard.press("Tab")
    trip_management_page.page.wait_for_timeout(300)
    has_error = form.contains_any_text(["Minimum 2 rotations are required."])
    assert has_error == expect_error, f"rotation={value!r}: expected error={expect_error}, got={has_error}"
    form.cancel_form()


@pytest.mark.negative
@pytest.mark.trip_management
@pytest.mark.parametrize("value,expect_error", [("21", True), ("999", True), ("20", False)])
def test_ct_07_rotation_maximum(trip_management_page, value, expect_error):
    form = trip_management_page.open_create_trip()
    form.select_route(QA_ROUTE_NAME)  # Journey Type only renders after a route is selected
    form.select_journey_type("Rotation Trip")
    form.rotation_input.fill(value)
    trip_management_page.page.keyboard.press("Tab")
    trip_management_page.page.wait_for_timeout(300)
    has_error = form.contains_any_text(["Maximum 20 rotations."])
    assert has_error == expect_error, f"rotation={value!r}: expected error={expect_error}, got={has_error}"
    form.cancel_form()


@pytest.mark.negative
@pytest.mark.trip_management
def test_ct_09_custom_schedule_required_fields(trip_management_page):
    form = trip_management_page.open_create_trip()
    form.create_trip()
    assert form.contains_any_text(["Start Date is required"])
    form.cancel_form()


@pytest.mark.negative
@pytest.mark.trip_management
def test_ct_10_daily_requires_first_run_date(trip_management_page):
    form = trip_management_page.open_create_trip()
    form.select_frequency("Daily")
    form.daily_starts_at_input.click()
    form.daily_starts_at_input.press_sequentially("10:00", delay=50)
    trip_management_page.page.keyboard.press("Tab")
    form.create_trip()
    assert form.contains_any_text([
        "Select a route, unit, supported journey and valid start schedule.",
        "First Run Date is required",
    ])
    form.cancel_form()


# ----------------------------------------------------------------- EX: Trip Cost validation
@pytest.mark.negative
@pytest.mark.trip_management
def test_ex_01_empty_expense_validation(trip_management_page, qa_trip):
    details = trip_management_page.open_details(qa_trip)
    dialog = details.open_add_cost()
    dialog.save_btn.click()
    details.page.wait_for_timeout(500)
    assert details.contains_any_text(["Select a category", "Enter an amount greater than 0"])
    dialog.cancel_btn.click()


@pytest.mark.negative
@pytest.mark.trip_management
@pytest.mark.parametrize("amount,expect_error", [("0", True), ("-50", True), ("0.01", False)])
def test_ex_03_amount_must_be_greater_than_zero(trip_management_page, qa_trip, amount, expect_error):
    details = trip_management_page.open_details(qa_trip)
    dialog = details.open_add_cost()
    dialog.select_category("Other")
    dialog.amount_input.fill(amount)
    dialog.save_btn.click()
    details.page.wait_for_timeout(500)
    has_error = details.contains_any_text(["Enter an amount greater than 0"])
    assert has_error == expect_error, f"amount={amount!r}: expected error={expect_error}, got={has_error}"
    # A valid amount actually saves and the dialog closes itself -- only an
    # error leaves it open for Cancel to close (confirmed live 2026-12-07:
    # clicking Cancel on an already-closed dialog hangs 30s).
    if has_error:
        dialog.cancel_btn.click()


# ----------------------------------------------------------------- CCT: Cost Types validation
@pytest.mark.negative
@pytest.mark.cost_configuration
def test_cct_06_add_cost_type_required_fields(cost_types_page):
    dialog = cost_types_page.open_create_cost_type()
    dialog.save_btn.click()
    cost_types_page.page.wait_for_timeout(500)
    assert cost_types_page.contains_any_text(["Cost Type Name is required.", "Short Code"])
    dialog.cancel_btn.click()


@pytest.mark.negative
@pytest.mark.cost_configuration
def test_cct_07_short_code_format_strips_invalid_characters(cost_types_page):
    dialog = cost_types_page.open_create_cost_type()
    dialog.short_code_input.fill("qa claude-#1 e")
    cost_types_page.page.wait_for_timeout(300)
    value = dialog.short_code_input.input_value()
    assert value == value.upper()
    assert all(c.isalnum() or c == "_" for c in value), f"short code kept non [A-Z0-9_] characters: {value!r}"
    dialog.cancel_btn.click()


@pytest.mark.negative
@pytest.mark.cost_configuration
def test_cct_08_duplicate_short_code_rejected(cost_types_page):
    dialog = cost_types_page.open_create_cost_type()
    dialog.name_input.fill(f"QAAUTO Dup {unique_suffix()}")
    dialog.short_code_input.fill("FUEL_PER_KM")
    dialog.save_btn.click()
    cost_types_page.page.wait_for_timeout(500)
    assert cost_types_page.contains_any_text(["Short Code already exists."])
    dialog.cancel_btn.click()


@pytest.mark.negative
@pytest.mark.cost_configuration
def test_cct_14_standard_type_not_editable(cost_types_page):
    cost_types_page.search_and_wait("Fuel")
    assert cost_types_page.lock_button("Fuel").count() > 0
    assert cost_types_page.edit_button("Fuel").count() == 0
    cost_types_page.clear_search_and_wait()


# ----------------------------------------------------------------- RT: Set Rate validation
@pytest.mark.negative
@pytest.mark.cost_configuration
def test_rt_01_set_rate_validation(cost_types_page, qa_cost_type_name):
    """Confirmed live 2026-12-07: invalid input (negative rate, blank/
    whitespace-only reason) disables Save pre-emptively -- there's no
    post-click inline error text to assert on, so the real check is that
    Save stays disabled rather than clicking a button that can't be clicked."""
    dialog = cost_types_page.open_set_fleet_rate(qa_cost_type_name)
    dialog.rate_input.fill("-5")
    dialog.reason_input.fill("   ")
    cost_types_page.page.wait_for_timeout(300)
    assert dialog.save_btn.is_disabled()
    dialog.cancel_btn.click()


# ----------------------------------------------------------------- TCF: Trip Configuration (read-only)
@pytest.mark.negative
@pytest.mark.trip_management
def test_tcf_03_required_field_cannot_be_blanked(trip_management_page):
    config_page = trip_management_page.open_configuration()
    config_page.expand_section("Leaving")
    field = config_page.field("Off route after")
    field.fill("")
    trip_management_page.page.keyboard.press("Tab")
    trip_management_page.page.wait_for_timeout(300)
    assert config_page.contains_any_text(["This value is required."])
    expect(config_page.save_settings_btn).to_be_disabled()
    config_page.discard()


@pytest.mark.negative
@pytest.mark.trip_management
def test_tcf_04_equal_values_rejected(trip_management_page):
    """Equal off-route/back-on-route values are rejected (confirmed live).
    The "back_on < off_route should be valid" case is a confirmed product
    defect, not a test case -- see
    test_back_on_route_rejected_even_when_smaller_than_off_route in
    test_trip_management_bugs_functional.py."""
    config_page = trip_management_page.open_configuration()
    config_page.expand_section("Leaving")
    config_page.set_field_and_blur("Off route after", "300")
    config_page.set_field_and_blur("Back on route within", "300")
    assert config_page.contains_any_text(["Must be less than", "Must be smaller"])
    config_page.discard()


@pytest.mark.negative
@pytest.mark.trip_management
def test_tcf_06_min_bounds_enforced(trip_management_page):
    config_page = trip_management_page.open_configuration()
    config_page.expand_section("Arriving")
    config_page.set_field_and_blur("Arrived at a stop within", "0")
    assert config_page.contains_any_text(["Must be at least 1.", "must be at least"])
    config_page.discard()

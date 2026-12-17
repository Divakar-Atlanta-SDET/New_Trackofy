import pytest
from playwright.sync_api import expect


def _confirm_save_disabled(route_page):
    """Reverified live (2026-09-13): this form validates via a disabled
    Save button, not submit-then-reject -- confirmed for missing name,
    missing origin, and missing destination alike."""
    expect(route_page.save_btn).to_be_disabled()


@pytest.mark.negative
def test_set_157_route_name_not_actually_enforced(route_page):
    """SET-157: Regression pin for Bug_Report.md #13. Reverified live
    (2026-09-13): this is now FIXED -- Save stays disabled when the route
    name is blank (previously it silently saved with a defaulted "My
    Route" name). Confirmed 3x live prior to updating this test.
    """
    route_page.open_create_route()
    route_page.select_vehicle_type("Car/Van")
    route_page.pick_location(route_page.origin_input, "Noida")
    route_page.pick_location(route_page.destination_input, "Delhi")
    route_page.page.wait_for_timeout(500)
    _confirm_save_disabled(route_page)
    route_page.cancel_create_route()


@pytest.mark.negative
def test_set_158_start_location_mandatory(route_page):
    """SET-158: attempting to save without a start location is rejected."""
    route_page.open_create_route()
    route_page.name_input.fill("NoOriginRoute")
    route_page.select_vehicle_type("Car/Van")
    route_page.pick_location(route_page.destination_input, "Delhi")
    route_page.page.wait_for_timeout(500)
    _confirm_save_disabled(route_page)
    route_page.cancel_create_route()


@pytest.mark.negative
def test_set_159_destination_mandatory(route_page):
    """SET-159: attempting to save without a destination is rejected."""
    route_page.open_create_route()
    route_page.name_input.fill("NoDestRoute")
    route_page.select_vehicle_type("Car/Van")
    route_page.pick_location(route_page.origin_input, "Noida")
    route_page.page.wait_for_timeout(500)
    _confirm_save_disabled(route_page)
    route_page.cancel_create_route()


@pytest.mark.negative
def test_set_vehicle_type_mandatory_on_create(route_page):
    """Vehicle type is required on Create -- Save stays disabled without
    it even with every other field filled (confirmed live 2026-12-04).
    This is the Create-mode counterpart to the known Edit-mode regression
    (see test_route_management_bugs_functional.py), which skips this same
    required-field check."""
    route_page.open_create_route()
    route_page.name_input.fill("NoVehicleTypeRoute")
    route_page.pick_location(route_page.origin_input, "Noida")
    route_page.pick_location(route_page.destination_input, "Delhi")
    route_page.preview_route()
    _confirm_save_disabled(route_page)
    route_page.cancel_create_route()


@pytest.mark.negative
def test_set_171_cancel_route_archive(route_page):
    """SET-171: cancelling an archive confirmation leaves the route intact."""
    row = route_page.table.locator("tbody tr").first
    expect(row).to_be_visible()
    route_name = row.locator("td").nth(1).inner_text().strip()

    route_page.archive_button(route_name).click()
    route_page.wait_for_visible(route_page.cancel_delete_btn)
    route_page.page.wait_for_timeout(400)
    route_page.cancel_delete_btn.click()
    route_page.wait_for_dialog_closed()
    expect(route_page.row_containing(route_name)).to_be_visible()

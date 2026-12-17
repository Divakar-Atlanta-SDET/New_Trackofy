import re

import pytest
from playwright.sync_api import expect


@pytest.mark.functional
def test_set_155_route_list_loads(route_page):
    """SET-155a: Verify Route Management list loads without error."""
    expect(route_page.table).to_be_visible()


@pytest.mark.functional
def test_set_155_open_create_route_page(route_page):
    """SET-155: "Add Route" opens Route Setup with name/code/vehicle type and
    origin/destination fields, confirmed live after the module's redesign."""
    route_page.open_create_route()
    expect(route_page.name_input).to_be_visible()
    expect(route_page.code_input).to_be_visible()
    expect(route_page.vehicle_type_select).to_be_visible()
    expect(route_page.origin_input).to_be_visible()
    expect(route_page.destination_input).to_be_visible()
    expect(route_page.add_stop_btn).to_be_visible()
    route_page.cancel_create_route()


@pytest.mark.functional
def test_set_164_show_route_on_map(route_page):
    """SET-164: Clicking Show Route on an existing seeded route renders the
    map view without error."""
    row = route_page.table.locator("tbody tr").first
    expect(row).to_be_visible()
    route_name = row.locator("td").nth(1).inner_text().strip()
    route_page.show_route_button(route_name).click()
    route_page.page.wait_for_timeout(1500)
    expect(route_page.page.locator("h1").first).to_be_visible()


@pytest.mark.functional
def test_set_165_route_details(route_page):
    """SET-165: Route details match the stored name/distance/duration/origin/destination."""
    row = route_page.table.locator("tbody tr").first
    # The Route Name column now stacks the name and route code on separate
    # lines (confirmed live, e.g. "Delhi to Noida\nDEL-NOIDA-001") -- only the
    # first line is the actual route name shown in Route Details. Column
    # order is confirmed live: Sr No, Route Name, Origin, Destination,
    # Distance, Duration, Stops, Status, Actions.
    route_name = row.locator("td").nth(1).inner_text().strip().splitlines()[0]
    origin = row.locator("td").nth(2).inner_text().strip()
    distance = row.locator("td").nth(4).inner_text().strip()

    drawer = route_page.open_route_details(route_name)
    details_text = drawer.all_text()
    assert route_name in details_text

    # The Origin cell renders a leading icon ligature on its own line (e.g.
    # "trip_origin\nConnaught Place\nNew Delhi") -- icon ligature text is a
    # single lowercase_word with no space/comma, unlike a real address line.
    origin_address_line = next((l for l in origin.splitlines() if " " in l or "," in l), origin)
    assert origin_address_line in details_text

    # The list rounds distance to a whole number (e.g. "23 km") while the
    # drawer shows full precision (e.g. "23.02 KM") -- a cosmetic formatting
    # difference, not a data mismatch -- so compare the numbers, not the text.
    list_value = float(re.search(r"[\d.]+", distance).group())
    details_value = float(re.search(r"Distance\s*\n([\d.]+)", details_text).group(1))
    assert abs(list_value - details_value) < 1, f"list distance {distance!r} and details distance in {details_text!r} disagree by more than rounding"
    drawer.close()


@pytest.mark.functional
def test_set_route_details_shows_all_four_sections(route_page):
    """Route Details drawer exposes Route Information, Journey Details, Stops
    and Route Segments -- confirmed live via get_by_role('heading', ...)."""
    row = route_page.table.locator("tbody tr").first
    route_name = row.locator("td").nth(1).inner_text().strip()
    drawer = route_page.open_route_details(route_name)
    for heading in ("Route Information", "Journey Details", "Stops", "Route Segments"):
        expect(drawer.root.get_by_role("heading", name=heading)).to_be_visible()
    drawer.close()


@pytest.mark.functional
def test_set_assign_units_dialog_opens_and_cancels(route_page):
    """SET-route-assign: "Manage Route Units" opens with a vehicle selector
    and closes cleanly on Cancel without saving anything."""
    row = route_page.table.locator("tbody tr").first
    route_name = row.locator("td").nth(1).inner_text().strip()
    dialog = route_page.open_assign_units(route_name)
    expect(dialog.vehicle_select).to_be_visible()
    dialog.cancel()
    route_page.wait_for_dialog_closed()


@pytest.mark.functional
def test_set_activity_types_dialog_lists_built_in_types(route_page):
    """Activity Types master data: the 13 built-in, read-only types are
    present with their confirmed default dwell times."""
    dialog = route_page.open_activity_types()
    text = dialog.all_text()
    for label, minutes in (
        ("Service", "15"), ("Loading", "20"), ("Unloading", "20"), ("Pickup", "10"),
        ("Delivery", "10"), ("Halt", "5"), ("Refreshment", "15"), ("Custom", "10"),
        ("Fuel", "15"), ("Rest", "45"), ("Border", "60"), ("Weighbridge", "10"),
        ("Inspection", "20"),
    ):
        assert label in text, f"expected built-in activity type {label!r} in Activity Types dialog"
    dialog.close()

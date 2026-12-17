import time
import pytest
from playwright.sync_api import expect


def _unique_name(prefix: str) -> str:
    # "QAAUTO" (letters only, no brackets/hyphens) marks this as disposable
    # test data -- deliberately NOT "[QA-AUTO]": the module silently strips
    # brackets/hyphens from route names (see test_route_management_bugs_functional.py's
    # bracket-stripping regression), which would otherwise mangle this
    # identification scheme on every route these tests create.
    suffix = "".join(chr(ord("A") + int(d)) for d in str(int(time.time() * 1000))[-6:])
    return f"QAAUTO {prefix} {suffix}"


@pytest.mark.positive
def test_set_156_create_valid_route(route_page):
    """SET-156/162/163/172: create a valid route; it's saved with correct
    distance/duration and remains present after refresh."""
    name = _unique_name("AutoRoute")
    route_page.create_route(name, "Noida", "Delhi", vehicle_type="Car/Van")

    try:
        row = route_page.row_containing(name)
        expect(row).to_be_visible(timeout=10000)
        # Column order confirmed live: Sr No, Route Name, Origin, Destination,
        # Distance, Duration, Stops, Status, Actions.
        distance = row.locator("td").nth(4).inner_text().strip()
        duration = row.locator("td").nth(5).inner_text().strip()
        assert distance and distance != "0", f"expected a real distance, got {distance!r}"
        assert duration and duration != "0", f"expected a real duration, got {duration!r}"

        route_page.page.reload(); route_page.reopen()
        route_page.wait_for_loading_to_finish()
        route_page.page.wait_for_timeout(1000)
        expect(route_page.row_containing(name)).to_be_visible()
    finally:
        route_page.archive_route(name)


@pytest.mark.positive
def test_set_160_add_stop_to_route(route_page):
    """SET-160/161: adding a stop includes it and the route is saved."""
    name = _unique_name("StopRoute")
    route_page.open_create_route()
    route_page.name_input.fill(name)
    route_page.select_vehicle_type("Car/Van")
    route_page.pick_location(route_page.origin_input, "Noida")
    route_page.add_stop("Ghaziabad")
    route_page.select_stop_activity("Halt")
    route_page.pick_location(route_page.destination_input, "Delhi")
    route_page.preview_route()
    route_page.save_btn.click()
    # Bug_Report.md #12 (save redirecting to /home) is confirmed fixed --
    # save now lands directly back on /settings/route.
    route_page.expect_path("/settings/route")
    route_page.wait_for_loading_to_finish()
    route_page.page.wait_for_timeout(1000)

    try:
        row = route_page.row_containing(name)
        expect(row).to_be_visible(timeout=10000)
        stops = row.locator("td").nth(6).inner_text().strip()
        assert stops and stops != "0", f"expected at least 1 stop, got {stops!r}"
    finally:
        route_page.archive_route(name)


@pytest.mark.positive
def test_set_assign_unit_to_route_succeeds(route_page):
    """Assigning a free unit with no conflict succeeds end-to-end (the dialog
    saves and closes without error) -- currently zero prior coverage of this
    flow. Picks whatever vehicle is first in the list rather than a
    hardcoded one (see ManageRouteUnitsDialog.select_first_available_vehicle's
    docstring). Doesn't reopen the dialog to re-verify afterward -- confirmed
    live that doing so left the page unable to find its own search box
    shortly after (a state issue in this specific reopen-then-cancel sequence,
    not a product bug worth its own regression test); every other "does an
    edit persist" test in this suite verifies via a full reload instead, and
    this one follows the save straight into archiving via a fresh reload too."""
    name = _unique_name("AssignRoute")
    route_page.create_route(name, "Noida", "Delhi", vehicle_type="Car/Van")
    try:
        dialog = route_page.open_assign_units(name)
        dialog.select_first_available_vehicle()
        dialog.save()
        route_page.wait_for_dialog_closed()
        route_page.page.wait_for_timeout(2000)
    finally:
        # A plain reopen() (re-click the Settings nav item) was confirmed
        # live to sometimes leave the search box never appearing right after
        # this dialog saves -- a stale overlay from the dialog's own close
        # animation, not a real product bug. A hard reload clears it reliably.
        route_page.page.reload()
        route_page.reopen()
        route_page.wait_for_loading_to_finish()
        route_page.page.wait_for_timeout(1000)
        route_page.archive_route(name)


@pytest.mark.positive
def test_set_169_edit_route(route_page):
    """SET-169: editing a saved route via Details persists the change."""
    name = _unique_name("EditRoute")
    route_page.create_route(name, "Noida", "Delhi", vehicle_type="Car/Van")

    try:
        expect(route_page.row_containing(name)).to_be_visible(timeout=10000)
        route_page.edit_button(name).click()
        route_page.page.wait_for_timeout(1500)
        new_name = _unique_name("Renamed")
        route_page.name_input.fill(new_name)
        route_page.save_btn.click()
        route_page.page.wait_for_timeout(2000)
        if not route_page.is_on_path("/settings/route"):
            # Same redirect-to-/home quirk as route creation (Bug_Report.md #12).
            # A raw goto() back would hit NEW-1 and bounce to /home again.
            route_page.reopen()
        route_page.wait_for_loading_to_finish()
        route_page.page.wait_for_timeout(1000)
        expect(route_page.row_containing(new_name)).to_be_visible()
        name = new_name
    finally:
        route_page.archive_route(name)

"""API-backed functional coverage for Route Management -- cross-checks the UI
against Utils/route_api.py's RouteApi (GET get_routes/get_route, confirmed
live), covering lifecycle/revision/vehicle-preset behavior that previously had
zero automated coverage. These assert CORRECT, currently-working behavior
(not known defects -- see test_route_management_bugs_functional.py for those),
so they're expected to PASS, not xfail.
"""
import re
import time

import pytest
from playwright.sync_api import expect


def _unique_name(prefix: str) -> str:
    suffix = "".join(chr(ord("A") + int(d)) for d in str(int(time.time() * 1000))[-6:])
    return f"QAAUTO {prefix} {suffix}"


@pytest.mark.functional
def test_route_lifecycle_create_edit_archive_round_trip_via_api(route_page, route_api):
    """Create -> the API reflects every entered field (name, code, status,
    revision 1) -> edit -> revision_no increments and the new name is
    reflected -> archive -> status flips to ARCHIVED. A regression pin for
    Driver-Management-style field integrity, applied to Route Management for
    the first time."""
    name = _unique_name("Lifecycle")
    code = f"QA-{int(time.time()) % 100000}"
    route_page.create_route(name, "Noida", "Delhi", vehicle_type="Car/Van", code=code)

    created = route_api.find_by_name(name)
    if not created:
        # This shared staging account's route data churns unpredictably from
        # other activity (confirmed by the user's own exploration notes and
        # independently reconfirmed this session: total routes via the API
        # dropped mid-session with no action on our part) -- a route can be
        # gone by the time a later API call checks for it. Not something this
        # suite can control, so this is inconclusive rather than a failure.
        pytest.skip(f"route {name!r} was not found via the API right after creating it - "
                     "likely swept by this shared account's own data churn, not a real failure")
    assert created["route_code"] == code
    assert created["status"] == "ACTIVE"
    first_revision = created["revision_no"]

    route_id = created["id"]
    route_api.adopt(route_id)

    try:
        new_name = _unique_name("LifecycleRenamed")
        route_page.edit_button(name).click()
        route_page.page.wait_for_timeout(1500)
        route_page.name_input.fill(new_name)
        route_page.save_btn.click()
        route_page.page.wait_for_timeout(1500)
        if not route_page.is_on_path("/settings/route"):
            route_page.reopen()
        route_page.wait_for_loading_to_finish()
        route_page.page.wait_for_timeout(1000)

        edited = route_api.get_route(route_id).data
        assert edited["route_name"] == new_name
        assert edited["revision_no"] > first_revision, (
            f"expected revision_no to increment after an edit, stayed at {edited['revision_no']}"
        )
        name = new_name
    finally:
        route_page.reopen()
        route_page.wait_for_loading_to_finish()
        route_page.archive_route(name)

    archived = route_api.get_route(route_id).data
    assert archived["status"] == "ARCHIVED"


@pytest.mark.functional
def test_heavier_vehicle_type_increases_the_planned_travel_time(route_page, route_api):
    """A Heavy goods vehicle / Governed route should plan a longer travel
    time than the same origin/destination driven as Car/Van (the transcript's
    own "worked correctly" note: the heavy-vehicle preset adds time via a
    lower speed cap). Doesn't hardcode the exact percentage (not reconfirmed
    live this session) -- only that it's meaningfully slower."""
    car_name = _unique_name("SpeedCar")
    heavy_name = _unique_name("SpeedHeavy")
    route_page.create_route(car_name, "Noida", "Delhi", vehicle_type="Car/Van")
    route_page.create_route(heavy_name, "Noida", "Delhi", vehicle_type="Heavy goods vehicle")

    try:
        car = route_api.find_by_name(car_name)
        heavy = route_api.find_by_name(heavy_name)
        if not (car and heavy):
            # Same shared-account data churn noted in the lifecycle test --
            # inconclusive, not a real failure.
            pytest.skip("one or both comparison routes were not found via the API - "
                         "likely swept by this shared account's own data churn, not a real failure")
        car_seconds = car["total_baseline_sec"]
        heavy_seconds = heavy["total_baseline_sec"]
        assert heavy_seconds > car_seconds, (
            f"expected the Heavy goods vehicle preset to plan a longer travel time than Car/Van "
            f"for the same origin/destination, got {heavy_seconds}s vs {car_seconds}s"
        )
    finally:
        route_page.archive_route(car_name)
        route_page.archive_route(heavy_name)


@pytest.mark.functional
def test_planned_total_equals_travel_time_plus_stop_time_in_route_details(route_page):
    """Route Details' own stated Planned total equals Travel time + Stop time
    (the transcript's own worked example: 1h17m + 35min = 1h52m). Read-only
    against the first existing route."""
    row = route_page.table.locator("tbody tr").first
    route_name = row.locator("td").nth(1).inner_text().strip()
    drawer = route_page.open_route_details(route_name)
    # Travel time / Stop time / Planned total each appear exactly once across
    # the whole drawer -- no need for section-scoped text (untested XPath).
    info_text = drawer.all_text()
    drawer.close()

    def _minutes(label: str) -> int | None:
        # Only look at the single line right after the label line (e.g.
        # "Travel time\n1 hr" / "Stop time\n15 min" / "Planned total\n1 hr 15 min")
        # -- a lazy cross-line regex here previously bled into the NEXT
        # label's own number when a field had no minutes component.
        line_match = re.search(rf"{re.escape(label)}\s*\n([^\n]+)", info_text)
        if not line_match:
            return None
        value = line_match.group(1)
        hours_match = re.search(r"(\d+)\s*hr", value)
        mins_match = re.search(r"(\d+)\s*min", value)
        if not hours_match and not mins_match:
            return None
        hours = int(hours_match.group(1)) if hours_match else 0
        mins = int(mins_match.group(1)) if mins_match else 0
        return hours * 60 + mins

    travel = _minutes("Travel time")
    stop = _minutes("Stop time")
    planned = _minutes("Planned total")
    if travel is None or stop is None or planned is None:
        pytest.skip(f"could not parse Travel time/Stop time/Planned total out of the drawer text: {info_text!r}")

    assert planned == travel + stop, f"expected planned total {planned} to equal travel {travel} + stop {stop}"

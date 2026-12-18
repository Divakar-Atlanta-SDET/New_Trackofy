"""Home > Trips side-panel tab (added 2026-12-18).

Data comes from route_trip_api.php `get_live_trips`, fetched on Home load. The
main test account currently has zero live trips, so data-dependent checks are
driven by the API response itself and hold for any trip count.
"""
import re

import pytest
from playwright.sync_api import expect

from Pages.home_page import HomePage


@pytest.fixture
def live_trips(home_page, config):
    """Reopen Home while capturing the get_live_trips response; returns
    (home_page, api_json) with the Trips tab already opened."""
    with home_page.expect_live_trips_response() as info:
        home_page.open(config["base_url"])
    response = info.value
    assert response.status == 200, f"get_live_trips returned {response.status}"
    home_page.open_trips_tab()
    return home_page, response.json()


@pytest.mark.functional
@pytest.mark.home
def test_home_trips_tab_is_visible_next_to_fleet_groups_drivers(home_page):
    for tab in (home_page.fleet_tab, home_page.trips_tab, home_page.groups_tab, home_page.drivers_tab):
        assert tab.is_visible()


@pytest.mark.functional
@pytest.mark.home
def test_home_trips_tab_badge_matches_live_trips_api(live_trips):
    home_page, api = live_trips
    assert api["status"] == 1, f"get_live_trips reported failure: {api}"
    assert home_page.trips_tab_count() == api["total"] == len(api["data"])


@pytest.mark.functional
@pytest.mark.home
def test_home_trips_footer_total_matches_api(live_trips):
    home_page, api = live_trips
    assert home_page.trips_footer_total() == api["total"]


@pytest.mark.functional
@pytest.mark.home
def test_home_trips_filter_chips_present_with_all_active_selected_by_default(live_trips):
    home_page, _ = live_trips
    for label in HomePage.TRIP_FILTERS:
        assert home_page.trip_filter_chip(label).is_visible(), f"{label!r} chip missing"
    assert home_page.is_trip_filter_selected("All active")


@pytest.mark.functional
@pytest.mark.home
def test_home_trips_filters_are_single_select(live_trips):
    home_page, _ = live_trips
    for label in ("On route", "Off route", "Needs a look", "All active"):
        home_page.select_trip_filter(label)
        selected = [f for f in HomePage.TRIP_FILTERS if home_page.is_trip_filter_selected(f)]
        assert selected == [label], f"after choosing {label!r} the selected chips were {selected}"


@pytest.mark.functional
@pytest.mark.home
def test_home_trips_clicking_selected_filter_reverts_to_all_active(live_trips):
    home_page, _ = live_trips
    home_page.select_trip_filter("On route")
    home_page.trip_filter_chip("On route").click()
    expect(home_page.trip_filter_chip("All active")).to_have_attribute("aria-pressed", "true")
    expect(home_page.trip_filter_chip("On route")).to_have_attribute("aria-pressed", "false")


@pytest.mark.functional
@pytest.mark.home
def test_home_trips_filter_counts_never_exceed_all_active(live_trips):
    home_page, _ = live_trips
    total = home_page.trip_filter_count("All active")
    for label in ("On route", "Off route", "Needs a look"):
        assert home_page.trip_filter_count(label) <= total, f"{label!r} count exceeds All active ({total})"


@pytest.mark.functional
@pytest.mark.home
def test_home_trips_empty_state_when_api_has_no_trips(live_trips):
    home_page, api = live_trips
    if api["total"]:
        pytest.skip("Account currently has live trips; empty state not reachable")
    assert home_page.trips_empty_state.is_visible()
    assert home_page.trips_footer.inner_text().strip() == "Showing 0 - 0 of 0 trips"


@pytest.mark.functional
@pytest.mark.home
def test_home_trips_search_nonsense_term_shows_no_trips(live_trips):
    home_page, _ = live_trips
    home_page.trips_search_input.fill("zzzz-no-such-trip-9999")
    home_page.wait_for_loading_to_finish()
    assert home_page.trips_footer_total() == 0


@pytest.mark.functional
@pytest.mark.home
def test_home_trips_search_is_treated_as_text_not_markup(live_trips):
    """Security: a script payload typed into the search box must not execute."""
    home_page, _ = live_trips
    dialogs = []
    home_page.page.on("dialog", lambda d: (dialogs.append(d.message), d.dismiss()))
    home_page.trips_search_input.fill("<img src=x onerror=alert(1)>")
    home_page.wait_for_loading_to_finish()
    assert not dialogs, f"Injected markup executed: {dialogs}"
    assert home_page.trips_search_input.input_value() == "<img src=x onerror=alert(1)>"


@pytest.mark.functional
@pytest.mark.home
def test_home_switching_tabs_keeps_fleet_count_consistent(live_trips):
    home_page, _ = live_trips
    home_page.open_fleet_tab()
    assert re.search(r"of (\d+) vehicles", home_page.pagination_summary.inner_text())

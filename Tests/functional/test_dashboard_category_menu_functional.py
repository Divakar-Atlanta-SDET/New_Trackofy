"""Dashboard left category menu (Fleet / Driver / Trip / Alert / Video / BMS / TCO)."""
import pytest
from playwright.sync_api import expect

from components.dashboard_category_menu import DashboardCategoryMenu
from Pages.main_dashboard_page import MainDashboardPage


@pytest.fixture
def category_menu(authenticated_page):
    dashboard = MainDashboardPage(authenticated_page)
    dashboard.open_graphical_dashboard()
    dashboard.wait_until_ready()
    dashboard.category_menu.wait_until_ready()
    return dashboard.category_menu


def test_dashboard_menu_lists_every_category(category_menu):
    assert category_menu.visible_categories() == DashboardCategoryMenu.CATEGORIES


def test_dashboard_menu_fleet_overview_is_active_by_default(category_menu):
    assert category_menu.is_active("Fleet Overview")


@pytest.mark.functional
@pytest.mark.parametrize("category", DashboardCategoryMenu.CATEGORIES)
def test_dashboard_category_renders_its_widgets_without_server_errors(category_menu, category):
    """authenticated_page's teardown fails the test on any 5xx XHR, so this
    also guards each category's backing API calls."""
    category_menu.open_category(category)
    page = category_menu.page
    for heading in DashboardCategoryMenu.CATEGORY_HEADINGS[category]:
        expect(page.get_by_role("heading", name=heading, exact=True).first).to_be_visible(timeout=15000)


@pytest.mark.functional
def test_dashboard_menu_search_filters_categories(category_menu):
    category_menu.search("Trip")
    assert category_menu.wait_for_categories(["Trip Analysis"]) == ["Trip Analysis"]


@pytest.mark.functional
def test_dashboard_menu_search_no_match_then_clear_restores_all(category_menu):
    category_menu.search("zzzqq")
    assert category_menu.wait_for_categories([]) == []
    category_menu.clear_search()
    assert category_menu.wait_for_categories(DashboardCategoryMenu.CATEGORIES) == DashboardCategoryMenu.CATEGORIES


@pytest.mark.functional
def test_dashboard_menu_search_is_text_not_markup(category_menu):
    """Security: script payload in the category search must not execute."""
    dialogs = []
    category_menu.page.on("dialog", lambda d: (dialogs.append(d.message), d.dismiss()))
    category_menu.search("<img src=x onerror=alert(1)>")
    category_menu.page.wait_for_timeout(500)
    assert not dialogs, f"Injected markup executed: {dialogs}"


@pytest.mark.functional
def test_dashboard_menu_collapse_and_expand(category_menu):
    category_menu.collapse()
    assert category_menu.is_collapsed()
    category_menu.expand()
    assert not category_menu.is_collapsed()
    assert category_menu.category_button("Driver Analysis").is_visible()

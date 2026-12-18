import re

from playwright.sync_api import Locator, Page, expect


class DashboardCategoryMenu:
    """Left-hand analytics category menu on /dashboard/graphical.

    Confirmed live 2026-12-18: each category swaps the widget area to its own
    view. The active one carries aria-current="page". Includes a client-side
    "Search analytics..." filter (with a "Clear dashboard search" button) and a
    collapse/expand toggle.
    """

    # Category -> headings its view must render (confirmed live on the main
    # test account, which is entitled to every category).
    CATEGORY_HEADINGS = {
        "Fleet Overview": ["Fleet Overview", "Halt Status", "Vehicle Performance"],
        "Driver Analysis": ["Driver Availability", "Scoring Readiness", "Safety Events by Type", "Driver Performance"],
        "Trip Analysis": ["Trips to review", "Trip exceptions"],
        "Alert Analysis": ["Analytics"],
        "Video Telematics": ["Video Telematics Dashboard", "Live Video"],
        "BMS Analysis": ["Battery Insights", "Live Overview", "Trends & Cells"],
        "TCO Analysis": ["Spending over time", "Where the money went", "Highest cost vehicles", "Quick takeaways"],
    }
    CATEGORIES = list(CATEGORY_HEADINGS)

    def __init__(self, page: Page):
        self.page = page
        self.search_input = page.get_by_placeholder("Search analytics...")
        self.clear_search_button = page.get_by_role("button", name="Clear dashboard search")
        self.collapse_button = page.get_by_role("button", name="Collapse dashboard menu")
        self.expand_button = page.get_by_role("button", name="Expand dashboard menu")

    def category_button(self, name: str) -> Locator:
        return self.page.get_by_role("button", name=re.compile(rf"^{re.escape(name)}\b"))

    def wait_until_ready(self):
        """Wait for the default Fleet Overview view to finish rendering.
        Clicking a category while it is still loading can be overridden when
        the default view's data lands (seen live as an intermittent
        "category not active after click")."""
        expect(self.page.get_by_role("heading", name="Halt Status", exact=True).first).to_be_visible(timeout=20000)

    def open_category(self, name: str):
        """Click a category and wait until the app marks it active."""
        button = self.category_button(name)
        button.click()
        expect(button).to_have_attribute("aria-current", "page", timeout=10000)

    def is_active(self, name: str) -> bool:
        return self.category_button(name).get_attribute("aria-current") == "page"

    def visible_categories(self) -> list[str]:
        return [name for name in self.CATEGORIES if self.category_button(name).count() > 0]

    def wait_for_categories(self, expected: list[str], timeout_ms: int = 5000) -> list[str]:
        """Poll until the visible categories equal `expected` (the search
        filter applies asynchronously); returns the last observed list."""
        visible = self.visible_categories()
        waited = 0
        while visible != expected and waited < timeout_ms:
            self.page.wait_for_timeout(200)
            waited += 200
            visible = self.visible_categories()
        return visible

    def search(self, text: str):
        self.search_input.fill(text)

    def clear_search(self):
        self.clear_search_button.click()

    def collapse(self):
        self.collapse_button.click()
        expect(self.expand_button).to_be_visible()

    def expand(self):
        self.expand_button.click()
        expect(self.collapse_button).to_be_visible()

    def is_collapsed(self) -> bool:
        return self.expand_button.is_visible()

from playwright.sync_api import Page

from Pages.base_page import BasePage
from components.navbar import Navbar

PATHS = {
    "Analytics": "/settings/advanced-alerts/analytics",
    "Alerts Feed": "/settings/advanced-alerts/feed",
    "Alert List": "/settings/advanced-alerts/rules",
}


class AdvancedAlertsNav(BasePage):
    """Settings > Advanced Alerts navigation (shared by the three submodule page objects).

    Confirmed live (2026-11-21):
    - A raw goto to /settings/... bounces to /home for some accounts (NEW-1), so the module is reached through the
      top-nav 'Settings' link and the Settings sidebar, never by URL.
    - The sidebar is `complementary "Settings navigation"` and REMEMBERS a collapsed state between visits; when
      collapsed its toggle is `button "Expand settings menu"`, when expanded `button "Collapse settings menu"`.
    - 'Advanced Alerts' is a tree item whose button reports `aria-expanded`; its children are the buttons
      'Analytics', 'Alerts Feed' and 'Alert List'.
    """

    def __init__(self, page: Page):
        super().__init__(page)
        self.sidebar = page.get_by_role("complementary", name="Settings navigation")
        self.expand_sidebar_button = self.sidebar.get_by_role("button", name="Expand settings menu")
        self.group_button = self.sidebar.get_by_role("button", name="Alert Configuration", exact=True)

    def open(self, submodule: str):
        """Open Analytics / Alerts Feed / Alert List and wait until its route is active."""
        if "/settings" not in self.page.url:
            Navbar(self.page).go_to("Settings")
        self.wait_for_visible(self.sidebar)
        self._expand_sidebar()
        self._expand_group()
        self.sidebar.get_by_role("button", name=submodule, exact=True).click()
        self.expect_path(PATHS[submodule])

    def _expand_sidebar(self):
        if self.expand_sidebar_button.count() and self.expand_sidebar_button.is_visible():
            self.expand_sidebar_button.click()
            self.wait_for_visible(self.group_button)

    def _expand_group(self):
        self.wait_for_visible(self.group_button)
        if self.group_button.get_attribute("aria-expanded") != "true":
            self.group_button.click()
        self.wait_for_visible(self.sidebar.get_by_role("button", name="Analytics", exact=True))

    def visible_submodules(self) -> list[str]:
        """Names of the three submodule buttons. The sidebar collapses itself after a submodule opens, so expand first."""
        self._expand_sidebar()
        self._expand_group()
        return [name for name in PATHS if self.sidebar.get_by_role("button", name=name, exact=True).count()]

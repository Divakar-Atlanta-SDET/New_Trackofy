from playwright.sync_api import Page


class AdminNavBar:
    """The Admin Panel's top nav (Dashboard/Tax/Plan/User/Device/
    Configuration/Menu) plus the Notifications icon -- shared across every
    admin page, so any admin Page Object can navigate without depending on
    AdminDashboardPage.

    Confirmed live (2026-09-17): a child link's href is present in the DOM
    even while its parent submenu is visually collapsed, but it isn't
    *actionable* (click() times out) until the parent top-level item is
    opened. `.hover()` does NOT reliably open it (confirmed: link count
    stayed 0 even 1.5s after hover) -- a direct `.click()` on the parent
    does (confirmed: link count becomes 1 immediately after). The top-level
    parent trigger itself has no href, so it doesn't expose an accessible
    role="link" -- get_by_text is the closest role/label-based locator
    available for it (documented exception, not a default to CSS). The
    Notifications bell IS reachable via get_by_role("button",
    name="Notifications").

    Also confirmed live: top-level items with NO submenu (Dashboard, Tax,
    Menu) are plain `<span>` elements too, same as the submenu-parent
    triggers -- not real `<a>` links. click_link() tries role="link" first
    (genuinely true for submenu CHILD items like "Manage User") and falls
    back to get_by_text for everything else, rather than assuming which
    shape a given nav name has."""

    NAV_PARENT = {
        "Manage User": "User",
        "Manage Dealer": "User",
        "Add Device": "Device",
        "UnassignDevice": "Device",
        "Manage Device": "Device",
        "Migrate Device": "Device",
        "Device Distribution": "Device",
        "Device Expiry": "Device",
        "Search Device": "Device",
        "Bulk Upload Device": "Device",
        "Create Plan": "Plan",
        "Manage Plan": "Plan",
        "Manage Brand": "Configuration",
        "Manage Model": "Configuration",
        "Documentation": "Configuration",
    }

    def __init__(self, page: Page):
        self.page = page
        self.notifications_button = page.get_by_role("button", name="Notifications")

    def nav_link(self, name: str, exact: bool = True):
        return self.page.get_by_role("link", name=name, exact=exact)

    def open_submenu(self, parent_name: str):
        self.page.get_by_text(parent_name, exact=True).first.click()
        self.page.wait_for_timeout(500)

    def click_link(self, name: str, exact: bool = True):
        parent = self.NAV_PARENT.get(name)
        if parent:
            self.open_submenu(parent)
        link = self.nav_link(name, exact=exact)
        if link.count() > 0:
            link.click()
        else:
            self.page.get_by_text(name, exact=exact).first.click()
        # Confirmed live: the route transition isn't instant -- the URL is
        # still the previous page immediately after click() returns (a bare
        # is_on_path() check right after this call reads stale). A short
        # settle wait avoids every caller needing its own wait/expect_path.
        self.page.wait_for_timeout(1000)

    def open_notifications(self):
        self.notifications_button.click()

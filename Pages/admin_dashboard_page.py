from playwright.sync_api import Page

from Pages.base_page import BasePage
from components.admin_nav_bar import AdminNavBar
from components.admin_profile_menu import AdminProfileMenu


class AdminDashboardPage(BasePage):
    """/admin/dashboard -- the Admin Panel landing page. Distinct app from
    the main fleet-management SPA: PrimeNG components (p-menubar,
    p-toggleswitch, p-tag), not Angular Material."""

    def __init__(self, page: Page):
        super().__init__(page)
        self.nav = AdminNavBar(page)
        self.profile_menu = AdminProfileMenu(page)

    # Kept for backward compatibility with existing tests -- delegate to the
    # shared AdminNavBar component (components/admin_nav_bar.py) so nav logic
    # lives in one reusable place instead of being owned by this page alone.
    NAV_PARENT = AdminNavBar.NAV_PARENT

    def nav_link(self, name: str, exact: bool = True):
        return self.nav.nav_link(name, exact=exact)

    def open_nav_submenu(self, parent_name: str):
        self.nav.open_submenu(parent_name)

    def click_nav_link(self, name: str, exact: bool = True):
        self.nav.click_link(name, exact=exact)

    def open(self, base_url: str):
        self.page.goto(f"{base_url}/admin/dashboard")
        self.expect_path("/admin/dashboard")

    def goto_manage_user(self):
        self.click_nav_link("Manage User")
        self.expect_path("/admin/user/manage-user")

    def goto_manage_dealer(self):
        self.click_nav_link("Manage Dealer")
        self.expect_path("/admin/user/manage-dealer")

    def goto_add_device(self):
        self.click_nav_link("Add Device")
        self.expect_path("/admin/device/add-device")

    def goto_unassign_device(self):
        # Confirmed live: this nav link's real accessible name is
        # "UnassignDevice" (no space) -- inconsistent with every other
        # nav item's spaced label (logged as a Minor UI-inconsistency bug).
        self.click_nav_link("UnassignDevice")
        self.expect_path("/admin/device/unassign-device")

    def goto_manage_device(self):
        self.click_nav_link("Manage Device")
        self.expect_path("/admin/device/manage-device")

    def goto_create_plan(self):
        self.click_nav_link("Create Plan")
        self.expect_path("/admin/plan/create-plan")

    def goto_manage_plan(self):
        self.click_nav_link("Manage Plan")
        self.expect_path("/admin/plan/manage-plan")

    def goto_tax(self):
        self.nav_link("Tax", exact=True).click()
        self.expect_path("/admin/tax")

    # ------------------------------------------------------------- dashboard content
    # Confirmed live (2026-09-18): the 6 top KPI cards are real <article>
    # elements (article is an implicit ARIA role, reachable via
    # get_by_role -- no CSS needed), each shaped
    # <article><p>Name</p><strong>Value</strong>...</article>. The 3rd
    # card was relabeled "In Stock" (2026-09-19, live) -- same value as
    # the old "Unassigned Devices" name, a real app-side rename.
    KPI_CARD_NAMES = [
        "Total Devices",
        "Assigned Devices",
        "In Stock",
        "Total Dealer",
        "Total End User",
        "Direct End User",
    ]

    SECTION_HEADINGS = [
        "User Utilization",
        "Device Utilization",
        "Device Expiry Overview",
        "Renewal Risk",
        "Network Hierarchy",
        "Action Center",
        "Live Devices",
        "Top Performing Dealers",
        "Growth",
        "Quick Actions",
    ]

    QUICK_ACTION_NAMES = [
        "Add Device",
        "Bulk Upload Device",
        "Create Dealer",
        "Create User",
        "Create Plan",
        "Search Device",
    ]

    def wait_for_dashboard_loaded(self, timeout_ms: int = 15000):
        try:
            self.page.locator(".p-skeleton").first.wait_for(state="hidden", timeout=timeout_ms)
        except Exception:
            pass
        self.page.wait_for_timeout(500)

    def kpi_card(self, name: str):
        # Confirmed live: has_text=name does substring matching, so
        # "Assigned Devices" would also match a card literally named
        # "Unassigned Devices" -- has=get_by_text(name, exact=True) scopes
        # to the card whose own label paragraph is an exact match instead.
        return self.page.locator("article").filter(has=self.page.get_by_text(name, exact=True))

    def kpi_value(self, name: str) -> str:
        card = self.kpi_card(name)
        return card.locator("strong").inner_text().strip()

    def section_heading(self, name: str):
        return self.page.get_by_role("heading", name=name, level=2)

    def section_visible(self, name: str) -> bool:
        heading = self.section_heading(name)
        return heading.count() > 0 and heading.first.is_visible()

    def quick_action(self, name: str):
        return self.page.get_by_role("button", name=name, exact=True)

    # ---- User Utilization ----
    def user_utilization_distribution_link(self):
        # Confirmed live: Network Hierarchy has an identically-worded
        # "View Detailed Distribution" link further down the page (a
        # different href) -- User Utilization's is the first of the two
        # in DOM order.
        return self.page.get_by_role("link", name="View Detailed Distribution").nth(0)

    # ---- Device Utilization ----
    def device_utilization_button(self, name: str):
        return self.page.get_by_role("button", name=name, exact=True)

    # ---- Device Expiry Overview ----
    def expiry_overview_time_range(self):
        return self.page.get_by_role("combobox", name="Next 30 Days")

    def expiry_overview_button(self, name: str):
        return self.page.get_by_role("button", name=name, exact=True)

    # ---- Renewal Risk ----
    def renewal_risk_time_range(self):
        return self.page.get_by_role("combobox", name="Next 30 days")

    def renewal_risk_expiring_devices_link(self):
        return self.page.get_by_role("link", name="View Expiring Devices")

    # ---- Network Hierarchy ----
    def network_hierarchy_distribution_link(self):
        return self.page.get_by_role("link", name="View Detailed Distribution").nth(1)

    # ---- Action Center ----
    def action_center_items(self):
        # Confirmed live: Action Center is the only real <ul>/<li> list on
        # the dashboard (Renewal Risk's dealer rows are plain text, not a
        # list) -- get_by_role("listitem") alone is unambiguous here.
        return self.page.get_by_role("listitem")

    # ---- Live Devices ----
    def live_devices_text(self) -> str:
        # Confirmed live: the Online/Not reporting/Reporting total stats
        # are siblings further down from the heading, not nested under a
        # common container the heading's own parent captures -- these
        # labels are unique page-wide, so a full-body read is simplest and
        # correct rather than a fragile ancestor/range scope.
        return self.page.locator("body").inner_text()

    # ---- Top Performing Dealers ----
    def top_dealers_selector(self):
        return self.page.get_by_role("combobox", name="Top 5")

    def top_dealers_table_rows(self):
        heading = self.section_heading("Top Performing Dealers")
        return heading.locator("xpath=following::table[1]//tbody/tr")

    def top_dealers_view_all_link(self):
        return self.page.get_by_role("link", name="View All Dealers")

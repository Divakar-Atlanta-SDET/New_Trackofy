from playwright.sync_api import Page


class AdminProfileMenu:
    """The Admin Panel's top-right profile icon dropdown -- My Profile /
    Support & Complain / Change Password / Sign Out.

    Confirmed live (2026-09-17, and previously in
    test_admin_security_005_admin_session_cookie_not_usable_after_logout):
    the profile trigger is a bare `<i class="pi pi-user cursor-pointer">`
    with no accessible role or label at all -- a documented, unavoidable
    CSS-selector exception (same family as the ptooltip-only row-action
    icons elsewhere in the Admin Panel). A `get_by_role("button",
    name="Profile")` control also exists in the header but opens a
    different overlay (a profile-info panel with its own close button), not
    this dropdown -- do not use it here. Once opened, the four menu items
    ARE reachable as plain text via get_by_text."""

    def __init__(self, page: Page):
        self.page = page
        self.trigger = page.locator(".pi.pi-user.cursor-pointer")
        # Confirmed live (2026-09-19): the nav now renders a second, hidden
        # copy of each menu item (same "hidden tab/menu still in DOM"
        # pattern as elsewhere in the Admin Panel) -- get_by_text alone can
        # match the hidden copy first, so every item is scoped to :visible.
        self.my_profile_item = page.get_by_text("My Profile", exact=True).and_(page.locator(":visible"))
        self.support_item = page.get_by_text("Support & Complain", exact=True).and_(page.locator(":visible"))
        self.change_password_item = page.get_by_text("Change Password", exact=True).and_(page.locator(":visible"))
        self.sign_out_item = page.get_by_text("Sign Out", exact=False).and_(page.locator(":visible"))

    def open(self):
        self.trigger.first.click()
        self.page.wait_for_timeout(500)

    def is_open(self) -> bool:
        return self.my_profile_item.count() > 0 and self.my_profile_item.first.is_visible()

    def go_to_my_profile(self):
        if not self.is_open():
            self.open()
        self.my_profile_item.first.click()

    def go_to_support(self):
        if not self.is_open():
            self.open()
        self.support_item.first.click()

    def go_to_change_password(self):
        if not self.is_open():
            self.open()
        self.change_password_item.first.click()

    def sign_out(self):
        if not self.is_open():
            self.open()
        self.sign_out_item.first.click()

    def visible_items(self) -> list[str]:
        if not self.is_open():
            self.open()
        items = []
        for locator, name in (
            (self.my_profile_item, "My Profile"),
            (self.support_item, "Support & Complain"),
            (self.change_password_item, "Change Password"),
            (self.sign_out_item, "Sign Out"),
        ):
            if locator.count() > 0 and locator.first.is_visible():
                items.append(name)
        return items

from playwright.sync_api import Locator, Page

from Pages.base_page import BasePage


class AdminProfilePage(BasePage):
    """/admin/profile -- My Profile overview/contact/billing display, plus
    3 separate edit entry points reached via pencil icons (confirmed live
    2026-09-21, in DOM order): the account's own Update Profile form
    (Name/Pan/GST/Address/Billing Address, a real form, no OTP gate),
    Update Mobile Number, and Update Email Address (both OTP-gated --
    "Send OTP to Current Mobile/Email"). Change Password is reached via
    AdminProfileMenu.go_to_change_password() instead (it's a profile-menu
    item, not a pencil on this page) and is also OTP-gated ("Receive OTP
    via Email/Mobile").

    Update Profile edits this account's own real identity/billing data
    (Name/PAN/GST/Address) -- there is no safe disposable record to create
    here the way Tax/Category/Menu allow, so tests drive the form to a
    real, submit-enabled state (proving validation works) and then Cancel,
    same precedent as Manage Brand/Manage Model. The two OTP-gated flows
    (Update Mobile/Email, Change Password) can only be verified up to
    "Send OTP" being present/enabled -- actually sending one would email/
    SMS this real account, and the resulting code isn't retrievable by
    this suite, so the flow can't be completed end-to-end."""

    def __init__(self, page: Page):
        super().__init__(page)
        self.pencils = page.locator(".pi-pencil")

    def open(self, base_url: str):
        self.page.goto(f"{base_url}/admin/profile")
        self.expect_path("/admin/profile")
        self.page.wait_for_timeout(2500)

    def dialog(self) -> Locator:
        return self.page.get_by_role("dialog").first

    def dialog_button(self, name: str, exact: bool = True) -> Locator:
        return self.dialog().get_by_role("button").filter(has=self.page.get_by_text(name, exact=exact))

    def close_dialog(self):
        self.page.keyboard.press("Escape")
        self.page.wait_for_timeout(400)

    # ------------------------------------------------------------- Overview / Contact / Billing display
    def labeled_value(self, label: str) -> str:
        # Confirmed live: each field's value is a plain sibling <p>, no
        # shared id/for or role to hook into -- but the label's DOM depth
        # relative to its value varies by section (Overview/Billing: a
        # direct sibling of the label; Contact: a sibling of the label's
        # own wrapper div, one level up, because the label's immediate
        # sibling there is the field's edit-pencil icon instead). Walk up
        # a few levels looking for the first next-sibling with real,
        # different text rather than assuming one fixed depth.
        label_el = self.page.get_by_text(label, exact=True).first
        return label_el.evaluate(
            """(el, label) => {
                let node = el;
                for (let depth = 0; depth < 4 && node; depth++) {
                    let sib = node.nextElementSibling;
                    while (sib) {
                        const text = sib.innerText ? sib.innerText.trim() : '';
                        if (text && text !== label.trim()) return text;
                        sib = sib.nextElementSibling;
                    }
                    node = node.parentElement;
                }
                return '';
            }""",
            label,
        )

    def social_link(self, name: str) -> Locator:
        # Confirmed live: each link is <a><img alt="Name">Name</a> -- the
        # icon's own alt text plus the visible text can combine into a
        # duplicated accessible name, breaking an exact match.
        return self.page.get_by_role("link", name=name, exact=False)

    # ------------------------------------------------------------- Update Profile (pencil 0)
    def open_update_profile(self):
        self.pencils.nth(0).click()
        self.page.wait_for_timeout(1000)

    @property
    def profile_name_input(self) -> Locator:
        return self.dialog().get_by_placeholder("Enter your name")

    @property
    def profile_pan_input(self) -> Locator:
        return self.dialog().get_by_placeholder("Enter pan number")

    @property
    def profile_gst_input(self) -> Locator:
        # Confirmed live (2026-09-21): this field and the Country dropdown
        # both carry formcontrolname="country" (a duplicate-formcontrolname
        # bug, same family as Bug #108) -- no <label for> pairing exists,
        # so get_by_label never worked here regardless; placeholder is the
        # only reliable hook. See Bug_Report.md #113.
        return self.dialog().get_by_placeholder("Enter gst number")

    @property
    def profile_country_dropdown(self) -> Locator:
        return self.dialog().locator("#country")

    def is_update_profile_submit_enabled(self) -> bool:
        return self.dialog_button("Update Profile").is_enabled()

    # ------------------------------------------------------------- Update Mobile (pencil 1)
    def open_update_mobile(self):
        self.pencils.nth(1).click()
        self.page.wait_for_timeout(1000)

    def send_otp_to_mobile_button(self) -> Locator:
        return self.dialog_button("Send OTP to Current Mobile", exact=False)

    # ------------------------------------------------------------- Update Email (pencil 2)
    def open_update_email(self):
        self.pencils.nth(2).click()
        self.page.wait_for_timeout(1000)

    def send_otp_to_email_button(self) -> Locator:
        return self.dialog_button("Send OTP to Current Email", exact=False)

    # ------------------------------------------------------------- Change Password (via AdminProfileMenu)
    def change_password_email_radio(self) -> Locator:
        return self.dialog().get_by_role("radio", name="Email", exact=True)

    def change_password_mobile_radio(self) -> Locator:
        return self.dialog().get_by_role("radio", name="Mobile", exact=True)

    def send_otp_button(self) -> Locator:
        return self.dialog_button("Send OTP", exact=True)

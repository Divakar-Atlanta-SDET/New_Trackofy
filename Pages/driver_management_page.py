"""Settings > Driver Management (redesigned module): driver list, Add / Edit / Change Status / Remove dialogs, driver details.

Confirmed live on staging (2026-11-26). Locators prefer role / label / text. The only workaround is typing into the search box
with real key presses - the list filter ignores programmatic fill().
"""
import re

from playwright.sync_api import Locator, Page, expect

from Pages.base_page import BasePage

STATUS_LABELS = {1: "Active", 2: "Inactive", 3: "Suspended"}


class DriverManagementPage(BasePage):
    PATH = "/settings/driver"

    def __init__(self, page: Page):
        super().__init__(page)
        self.add_driver_btn = page.get_by_role("button", name="Add Driver").first
        self.search_box = page.get_by_role("searchbox")
        self.table = page.get_by_role("table")
        self.record_count = page.get_by_text(re.compile(r"\d+ matching record"))
        self.dialog = page.get_by_role("dialog")

        # Add / Edit dialog (same form; Edit is pre-filled)
        self.name_input = self.dialog.get_by_role("textbox", name="Name", exact=True)
        self.mobile_input = self.dialog.get_by_role("textbox", name="Mobile No", exact=True)
        self.email_input = self.dialog.get_by_role("textbox", name="Email", exact=True)
        self.dob_input = self.dialog.get_by_role("textbox", name="Date of Birth", exact=True)
        self.emergency_input = self.dialog.get_by_role("textbox", name="Emergency Contact", exact=True)
        self.address_input = self.dialog.get_by_role("textbox", name="Address *", exact=True)
        self.dl_number_input = self.dialog.get_by_role("textbox", name="DL Number", exact=True)
        self.dl_issue_input = self.dialog.get_by_role("textbox", name="DL Issue Date", exact=True)
        self.dl_expiry_input = self.dialog.get_by_role("textbox", name="DL Expiry Date", exact=True)
        self.create_btn = self.dialog.get_by_role("button", name="Add Driver")
        self.save_changes_btn = self.dialog.get_by_role("button", name=re.compile("Save Changes"))

        # Change Status dialog
        self.status_select = self.dialog.get_by_role("combobox").first
        self.status_reason_input = self.dialog.get_by_role("textbox").first
        self.update_status_btn = self.dialog.get_by_role("button", name=re.compile("Update Status"))

        # Remove dialog
        self.remove_cancel_btn = self.dialog.get_by_role("button", name="Cancel")
        self.remove_confirm_btn = self.dialog.get_by_role("button", name="Delete")

        # Assign Vehicle dialog ("Driver Assignment" - row menu item reads "Assign Vehicle" when the
        # driver has none, "Manage Vehicle" once one exists; both open the same dialog)
        self.assign_dialog = page.get_by_role("dialog")
        self.vehicle_select = self.assign_dialog.get_by_role("combobox", name="Select Vehicle")
        self.assign_reason_input = self.assign_dialog.get_by_role("textbox", name=re.compile("Reason"))
        self.assign_btn = self.assign_dialog.get_by_role("button", name="Assign Vehicle", exact=True)
        self.assign_close_btn = self.assign_dialog.get_by_role("button", name="Close", exact=True)

    def _submit(self, button: Locator, *methods: str):
        """Click and wait for the server's answer: the dialog closes before the request has finished."""
        with self.page.expect_response(lambda r: r.request.method in methods and re.search(r"/api/drivers(/|$|\?)", r.url)) as response:
            button.click()
        expect(self.dialog).to_be_hidden()
        assert response.value.ok, f"{response.value.request.method} {response.value.url} returned {response.value.status}"

    # ------------------------------------------------------------- navigation
    def open(self):
        from components.navbar import Navbar

        Navbar(self.page).go_to("Settings")
        self.page.goto(self.PATH)
        expect(self.add_driver_btn).to_be_visible()
        self.wait_for_loading_to_finish()
        return self

    # ------------------------------------------------------------------- list
    def search(self, text: str):
        """Real key presses: the list filter does not react to fill()."""
        self.search_box.click()
        self.search_box.press("Control+A")
        self.search_box.press("Backspace")
        self.search_box.press_sequentially(text, delay=40)
        self.page.wait_for_timeout(1500)

    def data_rows(self) -> Locator:
        return self.table.get_by_role("row").filter(has=self.page.get_by_role("button", name="Driver actions"))

    def row(self, name: str) -> Locator:
        return self.data_rows().filter(has_text=name)

    def visible_names(self) -> list[str]:
        """Driver names in table order (the second line of the first cell is the DL number)."""
        names = []
        for row in self.data_rows().all():
            lines = [line.strip() for line in row.inner_text().split("\n") if line.strip()]
            names.append(lines[1] if len(lines) > 1 and len(lines[0]) <= 2 else lines[0])
        return names

    def matching_records(self) -> int:
        return int(re.search(r"(\d+) matching record", self.record_count.inner_text()).group(1))

    def row_status_cell(self, name: str) -> Locator:
        return self.row(name).get_by_role("cell").nth(4)  # columns: driver, contact, licence, assigned unit, status

    def _row_action(self, name: str, action: str):
        self.row(name).get_by_role("button", name="Driver actions").click()
        self.page.get_by_role("button", name=action, exact=True).click()

    # ----------------------------------------------------------------- create
    def open_add_form(self):
        self.add_driver_btn.click()
        expect(self.name_input).to_be_visible()

    def fill_form(self, name=None, mobile=None, email=None, dob=None, emergency=None, address=None, dl_number=None, dl_issued=None, dl_expiry=None):
        for locator, value in ((self.name_input, name), (self.mobile_input, mobile), (self.email_input, email), (self.dob_input, dob),
                               (self.emergency_input, emergency), (self.address_input, address), (self.dl_number_input, dl_number),
                               (self.dl_issue_input, dl_issued), (self.dl_expiry_input, dl_expiry)):
            if value is not None:
                locator.fill(value)
                locator.press("Tab")

    def add_driver(self, **fields):
        self.open_add_form()
        self.fill_form(**fields)
        expect(self.create_btn).to_be_enabled()
        self._submit(self.create_btn, "POST")

    # ------------------------------------------------------------------- edit
    def open_edit_form(self, name: str):
        self._row_action(name, "Edit Driver")
        # the dialog opens empty and is pre-filled a moment later; anything typed before that is overwritten
        expect(self.name_input).to_have_value(name)
        for required_field in (self.mobile_input, self.address_input):  # these fill in after the name (Edit has no licence fields)
            expect(required_field).not_to_have_value("")

    def edit_driver(self, name: str, **fields):
        self.open_edit_form(name)
        self.fill_form(**fields)
        expect(self.save_changes_btn).to_be_enabled()
        self._submit(self.save_changes_btn, "POST", "PUT")

    # ----------------------------------------------------------------- status
    def change_status(self, name: str, status: str, reason: str | None = None):
        self._row_action(name, "Change Status")
        expect(self.status_select).to_be_visible()
        self.status_select.click()
        self.page.get_by_role("option", name=status, exact=True).click()
        if reason is not None:
            self.status_reason_input.fill(reason)
        return self

    def submit_status(self):
        expect(self.update_status_btn).to_be_enabled()
        self._submit(self.update_status_btn, "PATCH")

    # ----------------------------------------------------------------- remove
    def open_remove_dialog(self, name: str):
        self._row_action(name, "Remove Driver")
        expect(self.remove_confirm_btn).to_be_visible()

    def cancel_remove(self):
        self.remove_cancel_btn.click()
        expect(self.dialog).to_be_hidden()

    def confirm_remove(self):
        self._submit(self.remove_confirm_btn, "DELETE")

    # ------------------------------------------------------------------ assign
    def open_assign_vehicle(self, name: str):
        self.row(name).get_by_role("button", name="Driver actions").click()
        self.page.get_by_role("button", name=re.compile("^(Assign|Manage) Vehicle$")).click()
        expect(self.vehicle_select).to_be_visible()

    def select_vehicle(self, reg: str):
        self.vehicle_select.click()
        self.page.get_by_role("option", name=reg, exact=True).click()
        # the dialog shows "Checking eligibility..." while it asks the server; wait for that to clear
        # rather than a fixed sleep (confirmed live: a fixed 800ms wait was still too short at times).
        self.wait_for_text_absent("Checking eligibility")

    def eligibility_text(self) -> str:
        """Full dialog text - callers check for 'Eligible for assignment'. A heading like 'Warnings'
        shares its element with a preceding icon ligature ('warning'), so get_by_text(exact=True)
        on just the heading never matches (confirmed live) - reading the whole dialog and checking
        substrings is simpler and does not depend on exactly where the DOM splits text nodes."""
        return self.assign_dialog.inner_text()

    def warnings_text(self) -> str:
        return self.assign_dialog.inner_text()

    def submit_assign(self):
        self._submit(self.assign_btn, "POST")

    def close_assign_dialog(self):
        self.assign_close_btn.click()
        expect(self.assign_dialog).to_be_hidden()

    # ---------------------------------------------------------------- details
    def open_details(self, name: str) -> "DriverDetailsPage":
        self._row_action(name, "View Driver")
        self.page.wait_for_url(re.compile(r"/settings/driver/\d+$"))
        details = DriverDetailsPage(self.page)
        expect(details.heading_block).to_be_visible()
        return details


class DriverDetailsPage(BasePage):
    """/settings/driver/<id>: Profile, Current Setup (licence), Default Vehicle, Driving Now."""

    PROFILE_LABELS = ("MOBILE", "EMAIL", "DATE OF BIRTH", "EMERGENCY CONTACT", "ADDRESS")

    def __init__(self, page: Page):
        super().__init__(page)
        self.content = page.locator("app-settings").get_by_role("main").first
        self.heading_block = self.content.get_by_text("Profile", exact=True)
        self.update_licence_btn = page.get_by_role("button", name=re.compile("Update Licence"))

    def profile(self) -> dict:
        """{'MOBILE': '...', 'EMAIL': '...', ...} read from the label/value pairs under Profile."""
        lines = [line.strip() for line in self.content.inner_text().split("\n") if line.strip()]
        return {label: lines[lines.index(label) + 1] for label in self.PROFILE_LABELS if label in lines}

    def licence_text(self) -> str:
        return self.content.inner_text()

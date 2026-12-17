"""Settings > Driver Management > Sessions: session list, Start Session, row actions
(Cancel/End/Correct/View session details), and the Who Is Driving? dialog.

Confirmed live on staging (2026-12-01). Locators prefer role/label/text, matching
driver_management_page.py's style. A reason is required whenever the driver is not
the vehicle's current default driver (confirmed live) - callers should always pass one.

Angular Material leaves a closed dialog's <mat-dialog-container role="dialog"> in the DOM
(confirmed live: it keeps role="dialog" and its "...--open" class even once visually closed),
so a single page-wide "the dialog" locator (`.first`/`.last`) becomes ambiguous after the first
dialog in a test run. Every dialog here is instead looked up by its own heading text via
`_dialog(title)`, which is unambiguous regardless of how many stale containers have accumulated.
"""
import re

from playwright.sync_api import Locator, Page, expect

from Pages.base_page import BasePage


class DriverSessionsPage(BasePage):
    PATH = "/settings/driver-sessions"

    def __init__(self, page: Page):
        super().__init__(page)
        self.start_session_btn = page.get_by_role("button", name="Start Session").first
        self.who_is_driving_btn = page.get_by_role("button", name="Who Is Driving?")
        self.refresh_btn = page.get_by_role("button", name="Refresh sessions")
        self.table = page.get_by_role("table")

    def _dialog(self, title: str) -> Locator:
        # :visible, not just role=dialog: Angular Material does not remove a closed dialog's
        # <mat-dialog-container> from the DOM (confirmed live - it keeps role="dialog" and its own
        # "...--open" class indefinitely, even with duplicate ids), so dozens of stale containers can
        # accumulate across a test run. Only the genuinely open one is actually visible at any time.
        return self.page.locator('[role="dialog"]:visible').filter(has=self.page.get_by_role("heading", name=title, exact=True))

    def wait_for_dialog_to_close(self, title: str):
        expect(self._dialog(title)).to_be_hidden(timeout=self.DEFAULT_TIMEOUT_MS)

    # ------------------------------------------------------------- navigation
    def open(self):
        from components.navbar import Navbar

        Navbar(self.page).go_to("Settings")
        self.page.goto(self.PATH)
        if self.page.get_by_role("dialog").count() > 0:
            # Angular's client-side router can leave a prior route's state (including stale, closed
            # dialog containers - see _dialog()) alive across a goto() that doesn't trigger a real
            # document reload. A hard reload clears it so each test starts from a clean DOM.
            self.page.reload()
        expect(self.start_session_btn).to_be_visible()
        self.wait_for_loading_to_finish()
        return self

    def reopen(self):
        return self.open()

    # ------------------------------------------------------------------- rows
    def data_rows(self) -> Locator:
        return self.table.get_by_role("row").filter(has=self.page.get_by_role("button", name="View session details"))

    def row(self, driver_name: str) -> Locator:
        return self.data_rows().filter(has_text=driver_name).first

    def _row_icon(self, row: Locator, name: str) -> Locator:
        return row.get_by_role("button", name=name)

    # -------------------------------------------------------------- dialog helpers
    def _fill_reason(self, dialog: Locator, reason: str | None):
        if reason is not None:
            dialog.get_by_role("textbox", name=re.compile("Reason")).fill(reason)

    def _close(self, dialog: Locator):
        if dialog.is_visible():
            dialog.get_by_role("button", name="Close", exact=True).click()
            expect(dialog).to_be_hidden(timeout=self.DEFAULT_TIMEOUT_MS)

    # -------------------------------------------------------------- start session
    def _fill_start_session(self, dialog: Locator, driver: str, vehicle_reg: str, reason: str | None):
        dialog.get_by_role("combobox", name="Driver").click()
        self.page.get_by_role("option", name=driver, exact=True).click()
        dialog.get_by_role("combobox", name=re.compile("Vehicle")).click()
        self.page.get_by_role("option", name=vehicle_reg, exact=False).first.click()
        self._fill_reason(dialog, reason)

    def start_session(self, driver: str, vehicle_reg: str, reason: str | None = None):
        """Submits and waits for the dialog to close (happy path - server accepted it)."""
        self.start_session_btn.click()
        dialog = self._dialog("Start Session")
        expect(dialog).to_be_visible()
        self._fill_start_session(dialog, driver, vehicle_reg, reason)
        with self.page.expect_response(lambda r: r.request.method == "POST" and "driver-sessions/start" in r.url) as resp:
            dialog.get_by_role("button", name="Start Session").click()
        expect(dialog).to_be_hidden(timeout=self.DEFAULT_TIMEOUT_MS)
        return resp.value

    def start_session_expect_refusal(self, driver: str, vehicle_reg: str, reason: str | None = None) -> str:
        """Submits where a refusal is expected: dialog may stay open. Returns the message shown, and closes it."""
        self.start_session_btn.click()
        dialog = self._dialog("Start Session")
        expect(dialog).to_be_visible()
        self._fill_start_session(dialog, driver, vehicle_reg, reason)
        dialog.get_by_role("button", name="Start Session").click()
        self.page.wait_for_timeout(1500)
        message = dialog.inner_text()
        self._close(dialog)
        return message

    def driver_option_in_start_dialog(self, driver: str) -> Locator:
        """Opens the Start Session dialog's Driver dropdown and returns the (unclicked) option locator."""
        self.start_session_btn.click()
        dialog = self._dialog("Start Session")
        expect(dialog).to_be_visible()
        dialog.get_by_role("combobox", name="Driver").click()
        return self.page.get_by_role("option", name=driver, exact=True)

    def close_start_dialog(self):
        self._close(self._dialog("Start Session"))

    # -------------------------------------------------------------- row actions
    def cancel_session(self, row: Locator, reason: str):
        self._row_icon(row, "Cancel session").click()
        dialog = self._dialog("Cancel Session")
        expect(dialog).to_be_visible()
        self._fill_reason(dialog, reason)
        dialog.get_by_role("button", name="Cancel Session").click()
        expect(dialog).to_be_hidden(timeout=self.DEFAULT_TIMEOUT_MS)

    def end_session(self, row: Locator, reason: str | None = None):
        self._row_icon(row, "End session").click()
        dialog = self._dialog("End Session")
        expect(dialog).to_be_visible()
        self._fill_reason(dialog, reason)
        dialog.get_by_role("button", name="End Session").click()
        expect(dialog).to_be_hidden(timeout=self.DEFAULT_TIMEOUT_MS)

    def open_correct(self, row: Locator):
        self._row_icon(row, "Correct session").click()
        expect(self._dialog("Correct Session")).to_be_visible()

    def set_correct_driver(self, driver: str):
        dialog = self._dialog("Correct Session")
        dialog.get_by_role("combobox", name="Driver").click()
        self.page.get_by_role("option", name=driver, exact=True).click()

    def correction_message(self) -> str:
        return self._dialog("Correct Session").inner_text()

    @property
    def save_correction_btn(self) -> Locator:
        return self._dialog("Correct Session").get_by_role("button", name="Save Correction")

    def fill_correction_reason(self, reason: str):
        """A reason is always required for any correction - fill it before reading save_correction_btn's
        state, otherwise it reads disabled for that reason alone, not for whatever you're actually testing."""
        self._fill_reason(self._dialog("Correct Session"), reason)

    def save_correction(self, reason: str):
        self.fill_correction_reason(reason)
        dialog = self._dialog("Correct Session")
        self.save_correction_btn.click()
        expect(dialog).to_be_hidden(timeout=self.DEFAULT_TIMEOUT_MS)

    def close_correct_dialog(self):
        self._close(self._dialog("Correct Session"))

    # -------------------------------------------------------------- session details
    def open_details(self, row: Locator):
        self._row_icon(row, "View session details").click()
        dialog = self._dialog("Session Details")
        expect(dialog).to_be_visible()
        expect(dialog.get_by_text("Loading session details")).to_be_hidden(timeout=self.DEFAULT_TIMEOUT_MS)
        expect(dialog.get_by_text("Actual Driving", exact=True)).to_be_visible(timeout=self.DEFAULT_TIMEOUT_MS)

    def details_text(self) -> str:
        return self._dialog("Session Details").inner_text()

    def close_details(self):
        self._close(self._dialog("Session Details"))

    # -------------------------------------------------------------- Who Is Driving?
    def open_who_is_driving(self) -> "WhoIsDrivingDialog":
        self.who_is_driving_btn.click()
        dialog = self._dialog("Who Is Driving?")
        expect(dialog).to_be_visible()
        return WhoIsDrivingDialog(self.page, dialog)


class WhoIsDrivingDialog:
    """The two tabs of the Who Is Driving? dialog: Default Assignment and Actual Driver (Sessions)."""

    def __init__(self, page: Page, dialog: Locator):
        self.page = page
        self.dialog = dialog

    def _lookup(self, tab_text: str, vehicle_reg: str) -> str:
        self.dialog.get_by_text(tab_text, exact=True).click()
        self.page.wait_for_timeout(300)
        self.dialog.get_by_role("combobox").first.click()
        self.page.wait_for_timeout(300)
        self.page.get_by_role("option", name=vehicle_reg, exact=False).first.click()
        self.page.wait_for_timeout(200)
        self.dialog.get_by_role("button", name="Look Up").click()
        self.page.wait_for_timeout(1000)
        return self.dialog.inner_text()

    def default_assignment_lookup(self, vehicle_reg: str) -> str:
        return self._lookup("Default Assignment", vehicle_reg)

    def actual_driver_lookup(self, vehicle_reg: str) -> str:
        return self._lookup("Actual Driver (Sessions)", vehicle_reg)

    def close(self):
        self.dialog.get_by_role("button", name="Close", exact=True).click()
        expect(self.dialog).to_be_hidden()

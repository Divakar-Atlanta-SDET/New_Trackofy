"""Settings > Driver Management > Performance: the versioned scoring-policy screen (Create Draft,
edit a draft's Event Rules / Score Bands, Save Draft, Publish Version, version history).

Confirmed live on staging (2026-12-01). Deliberately named *VersionsPage, not DriverPerformancePage -
that class already exists at Pages/driver_performance_page.py for an older, unrelated screen
(Poor/Average/Good/Excellent performance categories) that this module does not touch.

The Score Bands table's Label/Minimum/Maximum inputs have no accessible name of their own (confirmed
live - no aria-label, no id, no associated <label>; the column header is the only label a sighted user
or screen reader gets), so they are addressed by row/column position - the one place in this file that
isn't get_by_role/label/text, because there is no such accessible name to use.
"""
import re

from playwright.sync_api import Page

from Pages.base_page import BasePage

EVENTS = ("Overspeed", "Excessive Idle", "Harsh Acceleration", "Harsh Braking")


class DriverPerformanceVersionsPage(BasePage):
    def __init__(self, page: Page):
        super().__init__(page)
        self.create_draft_btn = page.get_by_role("button", name="Create Draft")
        self.table = page.get_by_role("table")
        self.effective_date_input = page.get_by_label(re.compile("Select Effective Date"))
        self.min_distance_input = page.get_by_label(re.compile("Min Distance"))
        self.min_driving_hours_input = page.get_by_label(re.compile("Min Driving Hours"))
        self.change_reason_input = page.get_by_label(re.compile("Change Reason"))
        self.save_draft_btn = page.get_by_role("button", name=re.compile("Save Draft"))
        self.publish_btn = page.get_by_role("button", name=re.compile("Publish Version"))
        self.event_enabled_checkboxes = page.get_by_role("checkbox", name=re.compile("Enabled"))
        self.event_weight_inputs = page.get_by_label(re.compile("Weight %"))

    # ------------------------------------------------------------- navigation
    def open(self):
        from components.navbar import Navbar

        Navbar(self.page).go_to("Settings")
        self.page.goto("/settings/driver")
        self.wait_for_loading_to_finish()
        self.page.get_by_role("button", name="Performance").click()
        self.wait_for_visible(self.table)
        return self

    # --------------------------------------------------------- version history
    def version_rows(self):
        return self.table.get_by_role("row").filter(has_text=re.compile(r"V\d"))

    def draft_row(self):
        return self.version_rows().filter(has_text="DRAFT")

    def published_rows(self):
        return self.version_rows().filter(has_text="PUBLISHED")

    def create_draft(self):
        self.create_draft_btn.click()
        self.wait_for_loading_to_finish()
        if self.min_distance_input.count() == 0:
            self.open_draft_editor()
        return self

    def open_draft_editor(self):
        """Open the DRAFT row's Edit/Continue Draft action; the overview must already show one draft row."""
        btn = self.draft_row().get_by_role("button", name=re.compile("Edit|Continue Draft"))
        btn.click()
        self.wait_for_visible(self.min_distance_input)
        return self

    # -------------------------------------------------------------- draft form
    def set_min_distance(self, value):
        self.min_distance_input.fill(str(value))
        self.min_distance_input.press("Tab")

    def enable_event(self, name: str, weight: float | None = None):
        idx = EVENTS.index(name)
        checkbox = self.event_enabled_checkboxes.nth(idx)
        if not checkbox.is_checked():
            checkbox.check()
        if weight is not None:
            self.event_weight_inputs.nth(idx).fill(str(weight))

    def score_band_row(self, rating: int):
        """rating: 1-4, matching the Score Bands table's own Rating column."""
        return self.table.get_by_role("row").nth(rating)  # row 0 is the header

    def score_band_label(self, rating: int) -> str:
        return self.score_band_row(rating).locator("input").nth(0).input_value()

    def set_score_band(self, rating: int, label=None, minimum=None, maximum=None):
        inputs = self.score_band_row(rating).locator("input")
        if label is not None:
            inputs.nth(0).fill(label)
        if minimum is not None:
            inputs.nth(1).fill(str(minimum))
        if maximum is not None:
            inputs.nth(2).fill(str(maximum))

    def save_draft(self):
        self.save_draft_btn.click()
        self.page.wait_for_timeout(1500)

    def publish(self):
        self.publish_btn.click()
        self.page.wait_for_timeout(1500)

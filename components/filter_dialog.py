import re

from playwright.sync_api import Page


class FilterDialog:
    """Filter dialog with Material selects: open, choose per field, Apply / Reset / Close.

    Confirmed live (Alerts Feed): button 'Filter' opens `dialog "Filter alerts"` with `combobox` fields named
    System, Severity, Status and Alert Type, and buttons 'Reset', 'Apply' and 'Close filters'. Options are role
    `option` inside a listbox overlay that lives outside the dialog.
    """

    def __init__(self, page: Page, dialog_name: str = "Filter alerts", open_button_name: str = "Filter"):
        self.page = page
        # the button name gains a suffix once filters are active ('Filter' -> 'Filter ...'), so match the prefix
        self.open_button = page.get_by_role("button", name=re.compile(rf"^{re.escape(open_button_name)}"))
        self.dialog = page.get_by_role("dialog", name=dialog_name)
        self.apply_button = self.dialog.get_by_role("button", name="Apply", exact=True)
        self.reset_button = self.dialog.get_by_role("button", name="Reset", exact=True)
        self.close_button = self.dialog.get_by_role("button", name="Close filters")

    def open(self):
        if not (self.dialog.count() and self.dialog.is_visible()):
            self.open_button.click()
        self.dialog.wait_for(state="visible")

    def field(self, name: str):
        return self.dialog.get_by_role("combobox", name=name)

    def options(self, name: str) -> list[str]:
        self.field(name).click()
        texts = [t.strip() for t in self.page.get_by_role("listbox").get_by_role("option").all_inner_texts()]
        self.page.get_by_role("listbox").get_by_role("option").first.click()      # close the list without changing intent
        return texts

    def choose(self, name: str, option: str):
        self.field(name).click()
        self.page.get_by_role("listbox").get_by_role("option", name=option, exact=True).click()

    def selected(self, name: str) -> str:
        return self.field(name).inner_text().strip()

    def apply(self):
        self.apply_button.click()
        self.dialog.wait_for(state="hidden")

    def reset(self):
        self.reset_button.click()

    def reset_and_apply(self):
        """Reset all fields. The dialog re-renders after a reset (an Apply click right away hit a detached button), so
        wait for it to settle and only press Apply if the dialog is still open."""
        self.reset()
        self.page.wait_for_timeout(500)
        if self.dialog.count() and self.dialog.is_visible():
            self.apply()

    def close(self):
        self.close_button.click()
        self.dialog.wait_for(state="hidden")

    def apply_filters(self, **fields: str):
        """apply_filters(System='Fleet', Severity='High') - opens the dialog, picks each option, applies."""
        self.open()
        for name, option in fields.items():
            self.choose(name.replace("_", " "), option)
        self.apply()

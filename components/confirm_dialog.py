import re

from playwright.sync_api import Page


class ConfirmDialog:
    """Confirmation dialog for destructive actions (Alert List: 'Delete Alert').

    Confirmed live: `dialog` containing heading 'Delete Alert', the paragraphs 'Are you sure you want to delete the
    alert "<name>" (<type>)?' and 'This action cannot be undone.', and the buttons 'Close', 'Cancel' and 'Delete'.
    The dialog has no accessible name, so it is found by its heading.
    """

    def __init__(self, page: Page, heading: str = "Delete Alert", confirm_label: str = "Delete"):
        self.page = page
        self.dialog = page.get_by_role("dialog").filter(has=page.get_by_role("heading", name=heading))
        self.confirm_button = self.dialog.get_by_role("button", name=confirm_label, exact=True)
        self.cancel_button = self.dialog.get_by_role("button", name="Cancel", exact=True)
        self.close_button = self.dialog.get_by_role("button", name="Close", exact=True)

    def wait_open(self):
        self.dialog.wait_for(state="visible")

    def is_open(self) -> bool:
        return self.dialog.count() > 0 and self.dialog.is_visible()

    def message(self) -> str:
        return " ".join(" ".join(self.dialog.get_by_role("paragraph").all_inner_texts()).split())

    def cancel(self):
        self.cancel_button.click()
        self.dialog.wait_for(state="hidden")

    def confirm(self):
        self.confirm_button.click()

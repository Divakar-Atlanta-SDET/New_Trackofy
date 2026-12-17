from playwright.sync_api import Locator, Page


class DateRangeButtons:
    """Quick date-range toggle group used by Advanced Alerts (Analytics: Last 7/14/30 days; Alerts Feed adds Today).

    Confirmed live: the buttons sit in `role=group name="Date range"` and expose their selection through
    `aria-pressed`, so role + pressed state is all that is needed.
    """

    def __init__(self, page: Page, group_name: str = "Date range"):
        self.group = page.get_by_role("group", name=group_name)

    def button(self, label: str) -> Locator:
        return self.group.get_by_role("button", name=label, exact=True)

    def select(self, label: str):
        self.button(label).click()

    def labels(self) -> list[str]:
        return [text.strip() for text in self.group.get_by_role("button").all_inner_texts()]

    def selected(self) -> str | None:
        """Label of the single pressed button, or None when none/several are pressed."""
        pressed = self.group.get_by_role("button", pressed=True)
        return pressed.inner_text().strip() if pressed.count() == 1 else None

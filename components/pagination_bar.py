import re

from playwright.sync_api import Page


class PaginationBar:
    """Role-based pagination group (rows-per-page select, 'a-b / total' text, first/previous/next/last buttons).

    Confirmed live on the Alerts Feed: `group "Alerts feed pagination"` containing a NATIVE select named
    'Rows per page' (options 10/25/50/100), the text '1-25 / 313' and buttons 'First page', 'Previous page',
    'Next page', 'Last page' (disabled at the ends). The older components/pagination.py targets other modules'
    mattooltip buttons; this one needs no CSS.
    """

    _RANGE = re.compile(r"(\d+)\s*[–-]\s*(\d+)\s*/\s*(\d+)")

    def __init__(self, page: Page, group_name: str = "Alerts feed pagination"):
        self.group = page.get_by_role("group", name=group_name)
        self.rows_per_page = self.group.get_by_role("combobox", name="Rows per page")
        self.first = self.group.get_by_role("button", name="First page")
        self.previous = self.group.get_by_role("button", name="Previous page")
        self.next = self.group.get_by_role("button", name="Next page")
        self.last = self.group.get_by_role("button", name="Last page")

    def set_rows_per_page(self, count: int):
        self.rows_per_page.select_option(str(count))

    def rows_per_page_value(self) -> int:
        # the native select's value is an Angular token like "1: 25"; the selected option's TEXT is the number
        return int(self.rows_per_page.evaluate("select => select.selectedOptions[0].textContent.trim()"))

    def rows_per_page_options(self) -> list[int]:
        return [int(o) for o in self.rows_per_page.locator("option").all_inner_texts()]

    def range(self) -> tuple[int, int, int] | None:
        """(first row, last row, total) from the '1–25 / 313' text; None when the group shows no range."""
        match = self._RANGE.search(self.group.inner_text())
        return tuple(int(g) for g in match.groups()) if match else None

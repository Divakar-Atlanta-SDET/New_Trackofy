from playwright.sync_api import Locator, Page


class DataTable:
    """Read-only access to a semantic table (`role=table`) - headers, rows and cells as plain text.

    Reusable for the Analytics 'Units with Most Alerts' table and the Alerts Feed / Alert List tables.
    `scope` narrows the search when a page has more than one table (default: whole page).
    """

    def __init__(self, scope: Page | Locator, name: str | None = None):
        self.table = scope.get_by_role("table", name=name) if name else scope.get_by_role("table")

    def headers(self) -> list[str]:
        return [text.strip() for text in self.table.get_by_role("columnheader").all_inner_texts()]

    def data_rows(self) -> Locator:
        """Rows that contain cells (header rows contain column headers only)."""
        return self.table.get_by_role("row").filter(has=self.table.page.get_by_role("cell"))

    def rows(self) -> list[list[str]]:
        result = []
        for row in self.data_rows().all():
            cells = [text.strip() for text in row.get_by_role("cell").all_inner_texts()]
            if cells:
                result.append(cells)
        return result

    def as_dicts(self) -> list[dict[str, str]]:
        headers = self.headers()
        return [dict(zip(headers, row)) for row in self.rows()]

    def row_count(self) -> int:
        return self.data_rows().count()

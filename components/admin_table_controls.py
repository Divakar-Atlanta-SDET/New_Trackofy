import re

from playwright.sync_api import Locator, Page


class AdminTableControls:
    """Shared PrimeNG table chrome used by nearly every Admin Panel list page
    (Tax, Plan, Manage User/Dealer, Manage Device, Configuration lists, ...):
    search, clear, export, column settings, and pagination.

    Confirmed live (2026-09-17) on Manage User, representative of the shape
    used across the Admin Panel:
    - Search input's real accessible role is "textbox" with placeholder
      "Search" (not role="searchbox").
    - Export/Print buttons have real aria-labels shaped
      "Export <entity> to Excel/CSV/PDF" / "Print <entity> table" -- pass
      `entity` (e.g. "users", "taxes", "plans") once at construction so every
      export/print locator resolves correctly per page without hardcoding a
      single entity name into this shared component.
    - Column Settings is an icon-only button, aria-label "Column Settings"
      (no visible text) -- get_by_role/label reaches it fine, no CSS needed.
    - The Clear button's accessible name isn't a plain exact "Clear" (it
      renders with a leading icon that folds into the computed name) --
      get_by_role("button", name="Clear") with exact=False (substring)
      reaches it; exact=True matched zero elements when confirmed live.
    - Pagination buttons are real accessible buttons named "First Page" /
      "Previous Page" / "Next Page" / "Last Page"; the page-size control is a
      combobox with aria-label "Rows per page".
    - Table rows render as `p-skeleton` placeholders before real data
      arrives -- every action here waits that out via
      `wait_for_skeleton_rows_to_clear` (duplicated locally since components
      in this codebase are plain classes, not BasePage subclasses).
    - The Column Settings panel has real "Reset"/"Apply" buttons at its
      foot -- toggling a checkbox does NOT live-update the table (confirmed
      live: the column header was still present immediately after toggling,
      panel still open); the change only takes effect after clicking
      Apply. Escape or clicking outside dismisses the panel WITHOUT
      committing the change (also tears the checkbox elements out of the
      DOM). toggle_column() only flips the checkbox -- call
      apply_column_settings() afterward to commit.
    """

    def __init__(self, page: Page, entity: str = ""):
        self.page = page
        self.entity = entity
        # Some pages (e.g. Device Expiry's 2 tabs, Migrate Device's 4 tabs) render
        # one copy of the table chrome per tab simultaneously in the DOM, only one
        # visible -- `.and_(:visible)` scopes every ambiguous control to whichever
        # copy belongs to the currently active tab, confirmed live 2026-09-19.
        self.search_input = page.get_by_placeholder("Search").and_(page.locator(":visible"))
        self.clear_button = page.get_by_role("button", name="Clear", exact=False).and_(page.locator(":visible"))
        self.column_settings_button = page.get_by_role("button", name="Column Settings")
        self.column_settings_apply_button = page.get_by_role("button", name="Apply", exact=True)
        self.column_settings_reset_button = page.get_by_role("button", name="Reset", exact=True)
        entity_pattern = re.escape(entity) if entity else r"\w+"
        self.export_excel_button = page.get_by_role(
            "button", name=re.compile(rf"Export {entity_pattern} to Excel", re.IGNORECASE)
        )
        self.export_csv_button = page.get_by_role(
            "button", name=re.compile(rf"Export {entity_pattern} to CSV", re.IGNORECASE)
        )
        self.export_pdf_button = page.get_by_role(
            "button", name=re.compile(rf"Export {entity_pattern} to PDF", re.IGNORECASE)
        )
        self.print_button = page.get_by_role(
            "button", name=re.compile(rf"Print {entity_pattern} table", re.IGNORECASE)
        )
        self.first_page_button = page.get_by_role("button", name="First Page")
        self.previous_page_button = page.get_by_role("button", name="Previous Page")
        self.next_page_button = page.get_by_role("button", name="Next Page")
        self.last_page_button = page.get_by_role("button", name="Last Page")
        self.rows_per_page_combobox = page.get_by_role("combobox", name="Rows per page")
        self.rows = page.locator("table tbody tr:visible")

    def wait_for_skeleton_rows_to_clear(self, timeout_ms: int = 15000):
        skeleton = self.page.locator(".p-skeleton, p-skeleton")
        try:
            skeleton.first.wait_for(state="visible", timeout=500)
        except Exception:
            return
        try:
            skeleton.first.wait_for(state="hidden", timeout=timeout_ms)
        except Exception:
            pass
        self.page.wait_for_timeout(400)

    def search(self, query: str):
        self.search_input.fill(query)
        self.search_input.press("Enter")
        self.wait_for_skeleton_rows_to_clear()

    def clear(self):
        self.clear_button.click()
        self.wait_for_skeleton_rows_to_clear()

    def row_count(self) -> int:
        return self.rows.count()

    def total_count(self) -> int:
        """Reads "Showing X to Y of Z <entity>" from the page body."""
        pattern = re.compile(r"Showing\s+\d+\s+to\s+\d+\s+of\s+(\d+)", re.IGNORECASE)
        match = pattern.search(self.page.locator("body").inner_text())
        return int(match.group(1)) if match else 0

    def open_column_settings(self):
        self.column_settings_button.click()

    def toggle_column(self, column_name: str):
        """Toggles a column's checkbox inside the (already-open) Column
        Settings panel. Does not commit -- call apply_column_settings()
        afterward.

        Confirmed live (2026-09-17): each row is `<p-checkbox><input
        id="manage-user-email">...</p-checkbox><label for="manage-user-
        email">`, a real label/for association -- but the checkbox's own
        computed ARIA role/accessible-name (get_by_role("checkbox",
        name=...)) does NOT pick it up (PrimeNG's wrapper interferes) --
        get_by_label does, and is the more direct, standard API for a
        real label/for pair regardless of that gap."""
        self.page.get_by_label(column_name, exact=True).click()

    def apply_column_settings(self):
        self.column_settings_apply_button.click()
        self.wait_for_skeleton_rows_to_clear()

    def go_to_first_page(self):
        self.first_page_button.click()
        self.wait_for_skeleton_rows_to_clear()

    def go_to_previous_page(self):
        self.previous_page_button.click()
        self.wait_for_skeleton_rows_to_clear()

    def go_to_next_page(self):
        self.next_page_button.click()
        self.wait_for_skeleton_rows_to_clear()

    def go_to_last_page(self):
        self.last_page_button.click()
        self.wait_for_skeleton_rows_to_clear()

    def change_rows_per_page(self, rows: int):
        self.rows_per_page_combobox.click()
        option = self.page.get_by_role("option", name=str(rows), exact=True)
        option.click()
        self.wait_for_skeleton_rows_to_clear()

    def row_by_text(self, text: str) -> Locator:
        return self.rows.filter(has_text=text).first

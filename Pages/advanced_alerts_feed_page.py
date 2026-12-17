import re
from dataclasses import dataclass, field

from playwright.sync_api import Page

from Pages.advanced_alerts_nav_page import PATHS, AdvancedAlertsNav
from Pages.base_page import BasePage
from components.alert_details_panel import AlertDetailsPanel
from components.data_table import DataTable
from components.date_range_buttons import DateRangeButtons
from components.filter_dialog import FilterDialog
from components.pagination_bar import PaginationBar
from components.search import SearchComponent
from Utils.alerts_api import UnsafeMutation
from Utils.alerts_feed_expectations import absolute_time

EVENTS_CALL = re.compile(r"alert_events_list\.php")
COLUMNS = ["Sr No", "Category", "Unit", "Alert Type", "Details", "App", "Email", "WhatsApp", "Time", "Severity", "Status", "Actions"]
DISPLAY_CAP = 500


@dataclass
class FeedLoad:
    """Everything the page fetched for one selection: all pages of alert_events_list, in order."""
    events: list[dict] = field(default_factory=list)
    total: int = 0                      # meta.total reported by the API
    calls: int = 0


class AlertsFeedPage(BasePage):
    """Settings > Advanced Alerts > Alerts Feed.

    Locators captured from the live accessibility tree (2026-11-21): heading 'Alerts Feed', group 'Date range'
    (Today / Last 7 days / Last 30 days), button 'Reload alerts', group 'Alerts feed pagination', export buttons
    ('Export alerts to Excel|CSV|PDF', 'Print alerts'), searchbox 'Search alerts', button 'Filter', one table and
    per-row buttons 'View alert details' / 'View alert location' / 'View alert evidence'.
    The page loads data client-side: it requests alert_events_list (page_size 100) repeatedly until complete, shows
    at most 500 rows and filters/searches/pages in the browser - so `select_range` returns the complete API data the
    screen was built from, which is the oracle for every comparison.
    """

    PATH = PATHS["Alerts Feed"]

    def __init__(self, page: Page):
        super().__init__(page)
        self.nav = AdvancedAlertsNav(page)
        self.heading = page.get_by_role("heading", name="Alerts Feed", level=1)
        self.date_range = DateRangeButtons(page)
        self.reload_button = page.get_by_role("button", name="Reload alerts")
        self.pagination = PaginationBar(page)
        self.search = SearchComponent(page)                      # existing component, pointed at the named search box
        self.search.search_input = page.get_by_role("searchbox", name="Search alerts")
        self.search_box = self.search.search_input
        self.filter = FilterDialog(page)
        self.table = DataTable(page)
        self.panel = AlertDetailsPanel(page)
        self.export_excel = page.get_by_role("button", name="Export alerts to Excel")
        self.export_csv = page.get_by_role("button", name="Export alerts to CSV")
        self.export_pdf = page.get_by_role("button", name="Export alerts to PDF")
        self.print_button = page.get_by_role("button", name="Print alerts")
        self.cap_banner = page.get_by_text(re.compile(r"Showing the newest \d+ of \d+ alerts"))
        self.empty_message = page.get_by_text("No alerts in this period", exact=True)
        self.subtitle = page.get_by_text(re.compile(r"^Alerts raised by your .* newest first$"))
        # content area = the second <main> (first is the settings shell, third wraps the table)
        self._content = page.get_by_role("main").nth(1)
        self._events_by_key: dict[tuple, dict] = {}              # filled by select_range()/reload(): the data the screen shows

    # ------------------------------------------------------------------ navigation and loading
    def open(self):
        self.nav.open("Alerts Feed")
        self.wait_loaded()

    def wait_loaded(self):
        self.wait_for_visible(self.heading)
        self.wait_for_visible(self.date_range.group)
        self.wait_for_visible(self.table.data_rows().first.or_(self.empty_message))

    def _collect(self, trigger, quiet_ms: int = 1500, timeout_ms: int = 60000) -> FeedLoad:
        """Run `trigger` and return every alert_events_list response it caused, once responses stop arriving."""
        bodies: list[dict] = []

        def on_response(response):
            if EVENTS_CALL.search(response.url) and response.request.method == "POST":
                try:
                    bodies.append(response.json())
                except Exception:
                    pass

        self.page.on("response", on_response)
        try:
            trigger()
            waited, last, quiet = 0, -1, 0
            while waited < timeout_ms and (quiet < quiet_ms or not bodies):
                self.page.wait_for_timeout(250)
                waited += 250
                quiet = quiet + 250 if len(bodies) == last else 0
                last = len(bodies)
        finally:
            self.page.remove_listener("response", on_response)
        seen, events = set(), []
        for body in sorted(bodies, key=lambda b: b["meta"]["page"]):
            for event in body.get("data") or []:
                if event["event_id"] not in seen:
                    seen.add(event["event_id"])
                    events.append(event)
        self._events_by_key = {(e["veh_reg"], e["type"], absolute_time(e)): e for e in events}
        return FeedLoad(events=events, total=bodies[0]["meta"]["total"] if bodies else 0, calls=len(bodies))

    def select_range(self, label: str) -> FeedLoad:
        """Make 'Today' / 'Last 7 days' / 'Last 30 days' active and return the API data behind the screen.
        Re-clicking the active range sends no request (confirmed live), so Reload is used for that case."""
        if self.date_range.selected() == label:
            return self.reload()
        load = self._collect(lambda: self.date_range.select(label))
        self.wait_loaded()
        return load

    def reload(self) -> FeedLoad:
        load = self._collect(lambda: self.reload_button.click())
        self.wait_loaded()
        return load

    # ------------------------------------------------------------------ header
    def header_counts(self) -> tuple[int, int]:
        """('shown', 'loaded') from the header '313 of 313 alerts' (the number and the words are separate elements)."""
        text = " ".join(self._content.get_by_text(re.compile(r"\d+\s*of\s*\d+\s*alerts")).first.inner_text().split())
        shown, loaded = re.search(r"(\d[\d,]*)\s+of\s+(\d[\d,]*)\s+alerts", text).groups()
        return int(shown.replace(",", "")), int(loaded.replace(",", ""))

    def cap_banner_numbers(self) -> tuple[int, int] | None:
        if not self.cap_banner.count():
            return None
        shown, total = re.search(r"newest (\d+) of (\d+) alerts", self.cap_banner.first.inner_text()).groups()
        return int(shown), int(total)

    def is_empty(self) -> bool:
        return self.empty_message.count() > 0 and self.empty_message.is_visible()

    # ------------------------------------------------------------------ table
    def rows(self) -> list[dict[str, str]]:
        """Rows currently displayed, as {column: text}; 'Time' is split into 'Relative' and 'Time' (absolute)."""
        result = []
        for row in self.table.data_rows().all():
            cells = [text.strip() for text in row.get_by_role("cell").all_inner_texts()]
            data = dict(zip(COLUMNS, cells))
            data["Unit"] = data.get("Unit", "").splitlines()[-1].strip() if data.get("Unit") else ""     # cell starts with an icon ligature
            lines = [line.strip() for line in data.get("Time", "").splitlines() if line.strip()]
            data["Relative"], data["Time"] = (lines[0], lines[-1]) if len(lines) > 1 else ("", lines[0] if lines else "")
            result.append(data)
        return result

    def row(self, index: int):
        return self.table.data_rows().nth(index)

    def row_button(self, index: int, name: str):
        return self.row(index).get_by_role("button", name=name)

    def _event_for_row(self, row: dict) -> dict | None:
        return self._events_by_key.get((row["Unit"], row["Alert Type"], row["Time"]))

    def event_at(self, index: int) -> dict | None:
        """The API event behind displayed row `index`, from the data this page object fetched (None if unknown).
        Reads ONLY that row (reading the whole table for every lookup was quadratic)."""
        cells = [t.strip() for t in self.row(index).get_by_role("cell").all_inner_texts()]
        row = dict(zip(COLUMNS, cells))
        row["Unit"] = row.get("Unit", "").splitlines()[-1].strip() if row.get("Unit") else ""
        lines = [line.strip() for line in row.get("Time", "").splitlines() if line.strip()]
        row["Time"] = lines[-1] if lines else ""
        return self._event_for_row(row)

    def _guard_panel_open(self, index: int, allow_mark_read: bool):
        """Opening the detail panel MARKS AN UNREAD EVENT AS READ (observed 2026-11-21: Read flips to Yes and the API
        is_read becomes true; the UI has no way to undo it). That is a state change on shared data, so the panel may
        only be opened for events that are already read, unless the caller explicitly owns the event (a seeded QA
        event) and passes allow_mark_read=True."""
        if allow_mark_read:
            return
        event = self.event_at(index)
        if event is None:
            raise UnsafeMutation("cannot tell whether this event is already read (not in the data this page fetched); refusing to open its panel")
        if not event["is_read"]:
            raise UnsafeMutation(f"event {event['event_id']} is unread: opening its panel would mark it as read on shared data")

    def open_details(self, index: int, allow_mark_read: bool = False) -> AlertDetailsPanel:
        self._guard_panel_open(index, allow_mark_read)
        self.row_button(index, "View alert details").click()
        self.panel.wait_open()
        return self.panel

    def open_location(self, index: int, allow_mark_read: bool = False) -> AlertDetailsPanel:
        self._guard_panel_open(index, allow_mark_read)
        self.row_button(index, "View alert location").click()
        self.panel.wait_open()
        return self.panel

    def read_row_indexes(self, source: str | None = None) -> list[int]:
        """Indexes of displayed rows whose event is already read (optionally of one source) - safe to open."""
        result = []
        for i, row in enumerate(self.rows()):                    # one pass over the table
            event = self._event_for_row(row)
            if event and event["is_read"] and (source is None or event["source"] == source):
                result.append(i)
        return result

    def find_read_row(self, source: str | None = None) -> int | None:
        """Show 100 rows per page and walk the pages until one has an already-read event (of `source` if given).
        Returns that row's index ON THE CURRENT PAGE, or None when no page has one."""
        self.pagination.set_rows_per_page(100)
        self.page.wait_for_timeout(300)
        if self.pagination.first.is_enabled():
            self.pagination.first.click()
            self.page.wait_for_timeout(300)
        while True:
            indexes = self.read_row_indexes(source)
            if indexes:
                return indexes[0]
            if not self.pagination.next.is_enabled():
                return None
            self.pagination.next.click()
            self.page.wait_for_timeout(300)

    def unread_row_indexes(self) -> list[int]:
        return [i for i, row in enumerate(self.rows()) if (self._event_for_row(row) or {}).get("is_read") is False]

    # ------------------------------------------------------------------ search / paging helpers
    def search_for(self, text: str):
        self.search.search(text)
        self.page.wait_for_timeout(400)       # client-side filtering: no request to wait for

    def clear_search(self):
        self.search.clear_search()
        self.page.wait_for_timeout(400)

    def collect_all_pages(self) -> list[dict[str, str]]:
        """Walk first -> last page with the current rows-per-page and return every displayed row."""
        if self.pagination.first.is_enabled():
            self.pagination.first.click()
        rows = self.rows()
        while self.pagination.next.is_enabled():
            self.pagination.next.click()
            self.page.wait_for_timeout(200)
            rows.extend(self.rows())
        return rows

    # ------------------------------------------------------------------ export
    def export(self, kind: str):
        """Click 'csv' | 'excel' | 'pdf' export and return the Playwright Download."""
        button = {"csv": self.export_csv, "excel": self.export_excel, "pdf": self.export_pdf}[kind]
        with self.page.expect_download() as info:
            button.click()
        return info.value

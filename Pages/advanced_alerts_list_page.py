import json
import re

from playwright.sync_api import Locator, Page

from Pages.advanced_alerts_nav_page import PATHS, AdvancedAlertsNav
from Pages.advanced_alerts_rule_view_page import RuleViewPage
from Pages.base_page import BasePage
from Utils.alerts_api import QA_PREFIX, UnsafeMutation
from components.confirm_dialog import ConfirmDialog
from components.data_table import DataTable
from components.filter_dialog import FilterDialog
from components.pagination_bar import PaginationBar
from components.search import SearchComponent

LIST_CALL = re.compile(r"alert_rules_list\.php")
COLUMNS = ["Sr No", "Category", "Alert Type", "Alert Name", "Units", "WhatsApp", "Email", "App", "Cooldown",
           "Alerts / Hour", "Severity", "Status", "Actions"]


def _is_post(response, pattern) -> bool:
    return bool(pattern.search(response.url)) and response.request.method == "POST"


class AlertListPage(BasePage):
    """Settings > Advanced Alerts > Alert List.

    Locators captured from the live accessibility tree (2026-11-21): heading 'Alert List', buttons 'Reload alerts' and
    'New Alert', group 'Advanced alerts pagination' (rows per page 5/10/20/50), searchbox 'Search alerts', button
    'Filter' (dialog 'Filter alerts': Category / Severity / Status), one table, and per-row buttons 'View alert
    details', 'Edit alert', 'Delete alert' plus a status switch that has NO accessible name (candidate defect D8).
    Search, filters and paging are SERVER-side: every one of them issues alert_rules_list, and the methods below
    return that response body so tests compare the screen with the data it was built from.

    SAFETY: this page is used against a shared staging account. Every action that changes data (toggle, delete)
    refuses to run unless the rule name starts with QA_AUTO_ - a rule the test created itself.
    """

    PATH = PATHS["Alert List"]

    def __init__(self, page: Page):
        super().__init__(page)
        self.nav = AdvancedAlertsNav(page)
        self.heading = page.get_by_role("heading", name="Alert List", level=1)
        self.reload_button = page.get_by_role("button", name="Reload alerts")
        self.new_alert_button = page.get_by_role("button", name="New Alert")
        self.pagination = PaginationBar(page, group_name="Advanced alerts pagination")
        self.search = SearchComponent(page)                      # existing component, pointed at the named search box
        self.search.search_input = page.get_by_role("searchbox", name="Search alerts")
        self.search_box = self.search.search_input
        self.filter = FilterDialog(page)
        self.table = DataTable(page)
        self.confirm = ConfirmDialog(page, heading="Delete Alert", confirm_label="Delete")
        self.subtitle = page.get_by_text("Create and manage alerts for your units and unit groups", exact=True)
        # confirmed live: empty result = one table row 'No alerts found / Create a new alert or change your search and filters'
        self.empty_message = page.get_by_text("No alerts found", exact=True)
        self._content = page.get_by_role("main").nth(1)

    # ------------------------------------------------------------------ navigation and loading
    def open(self):
        self.nav.open("Alert List")
        self.wait_loaded()

    def wait_loaded(self):
        self.wait_for_visible(self.heading)
        self.wait_for_visible(self.new_alert_button)
        self.wait_for_visible(self.table.data_rows().first.or_(self.empty_message))

    def _after(self, trigger, predicate=None) -> dict:
        """Run `trigger` and return the JSON body of the alert_rules_list response it caused."""
        predicate = predicate or (lambda response: _is_post(response, LIST_CALL))
        with self.page.expect_response(predicate) as info:
            trigger()
        body = info.value.json()
        self.page.wait_for_timeout(300)
        return body

    def reload(self) -> dict:
        return self._after(lambda: self.reload_button.click())

    def search_for(self, term: str) -> dict:
        """Type `term` and return the server response for exactly that search term."""
        def matches(response) -> bool:
            return _is_post(response, LIST_CALL) and json.loads(response.request.post_data or "{}").get("search", "") == term
        return self._after(lambda: self.search_box.fill(term), matches)

    def clear_search(self) -> dict:
        return self.search_for("")

    def apply_filters(self, **fields: str) -> dict:
        return self._after(lambda: self.filter.apply_filters(**fields))

    def go_next_page(self) -> dict:
        return self._after(lambda: self.pagination.next.click())

    def go_first_page(self) -> dict:
        return self._after(lambda: self.pagination.first.click())

    def set_rows_per_page(self, count: int) -> dict:
        return self._after(lambda: self.pagination.set_rows_per_page(count))

    # ------------------------------------------------------------------ header and table
    def header_count(self) -> int:
        """The number in '9 alerts' (all rules matching the current search and filters). Confirmed live: the word is
        singular for one result ('1 alert')."""
        text = " ".join(self._content.get_by_text(re.compile(r"\d+\s*alerts?\b")).first.inner_text().split())
        return int(re.search(r"(\d[\d,]*)\s+alerts?\b", text).group(1).replace(",", ""))

    def is_empty(self) -> bool:
        return self.empty_message.count() > 0 and self.empty_message.is_visible()

    def rows(self) -> list[dict[str, str]]:
        """Rule rows only. With no result the table shows ONE row with a single cell ('No alerts found'): skipped."""
        result = []
        for row in self.table.data_rows().all():
            cells = [text.strip() for text in row.get_by_role("cell").all_inner_texts()]
            if len(cells) < len(COLUMNS):
                continue
            data = dict(zip(COLUMNS, cells))
            for column in ("Alert Type", "Category"):                     # these cells start with an icon ligature
                if data.get(column):
                    data[column] = data[column].splitlines()[-1].strip()
            result.append(data)
        return result

    def row(self, rule_name: str) -> Locator:
        """The single row of the rule with this exact name (fails if it is missing or ambiguous)."""
        matches = self.table.data_rows().filter(has=self.page.get_by_role("cell", name=rule_name, exact=True))
        assert matches.count() == 1, f"expected exactly one row named '{rule_name}', found {matches.count()}"
        return matches.first

    def status_switch(self, rule_name: str) -> Locator:
        # the switch has no accessible name (D8): it can only be reached through its row
        return self.row(rule_name).get_by_role("switch")

    # ------------------------------------------------------------------ guarded actions (QA records only)
    @staticmethod
    def _qa_only(rule_name: str):
        if not rule_name.startswith(QA_PREFIX):
            raise UnsafeMutation(f"refusing to change the rule '{rule_name}': only {QA_PREFIX}* rules created by the tests may be changed")

    def view(self, rule_name: str) -> RuleViewPage:
        self.row(rule_name).get_by_role("button", name="View alert details").click()
        self.page.wait_for_url(re.compile(r"/rules/\d+/?$"))
        view = RuleViewPage(self.page)
        view.wait_loaded()
        return view

    def open_edit(self, rule_name: str):
        """Open the edit form of a rule. Read-only until something is saved, but still limited to QA rules."""
        self._qa_only(rule_name)
        self.row(rule_name).get_by_role("button", name="Edit alert").click()
        self.page.wait_for_url(re.compile(r"/rules/\d+/edit/?$"))

    def toggle(self, rule_name: str) -> dict:
        """Flip the status switch and return the alert_rule_status response body."""
        self._qa_only(rule_name)
        with self.page.expect_response(lambda r: _is_post(r, re.compile(r"alert_rule_status\.php"))) as info:
            self.status_switch(rule_name).click()
        body = info.value.json()
        self.page.wait_for_timeout(500)
        return body

    def delete(self, rule_name: str, confirm: bool) -> dict | None:
        """Open the delete dialog; Cancel it, or confirm and return the alert_rule_delete response body."""
        self._qa_only(rule_name)
        self.row(rule_name).get_by_role("button", name="Delete alert").click()
        self.confirm.wait_open()
        if not confirm:
            self.confirm.cancel()
            return None
        with self.page.expect_response(lambda r: _is_post(r, re.compile(r"alert_rule_delete\.php"))) as info:
            self.confirm.confirm()
        body = info.value.json()
        self.page.wait_for_timeout(500)
        return body

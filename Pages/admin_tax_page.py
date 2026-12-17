import re

from playwright.sync_api import Locator, Page

from Pages.base_page import BasePage
from components.admin_table_controls import AdminTableControls


class AdminTaxPage(BasePage):
    """/admin/tax -- Create Tax Profile form (left) + Tax List table (right)."""

    def __init__(self, page: Page):
        super().__init__(page)
        self.table = AdminTableControls(page, entity="taxes")
        # Confirmed live: get_by_label("Tax")/("Percent") is too broad --
        # it also case-insensitively matches the "Tax" nav menuitem and the
        # "Export taxes to .../Print taxes table" action buttons (their
        # aria-labels contain "tax"/"taxes"). get_by_placeholder on each
        # input's real, unique placeholder is the reliable choice here.
        self.tax_name_input = page.get_by_placeholder("Enter Tax Name")
        # Confirmed live: Percent is a PrimeNG p-inputnumber -- the wrapper
        # component and its real inner input both match the placeholder,
        # but the inner input alone has a proper role="spinbutton".
        self.percent_input = page.get_by_role("spinbutton", name="Enter Tax Percentage")
        self.create_tax_button = page.get_by_role("button", name="Create Tax")
        # Confirmed live: same role/placeholder quirk as Manage User/Dealer
        # -- real role is "textbox" not "searchbox", placeholder is " Search".
        self.search_input = page.get_by_placeholder("Search")

    def open(self, base_url: str):
        self.page.goto(f"{base_url}/admin/tax")
        self.expect_path("/admin/tax")

    def create_tax(self, name: str, percent: str, wait_for_row: bool = True):
        self.tax_name_input.fill(name)
        # Confirmed live: this PrimeNG p-inputnumber field doesn't register
        # plain fill() as real input (the Submit button stayed disabled
        # even after fill() populated it) -- same Angular-reactive-form
        # gap documented in BasePage.type_into(), real keystrokes required.
        self.type_into(self.percent_input, percent)
        self.create_tax_button.click()
        self.wait_for_loading_to_finish()
        # wait_for_loading_to_finish() checks Material-spinner selectors
        # that don't exist on this PrimeNG page (a near-instant no-op,
        # same gap already found on Unassign Device's search()), and this
        # particular table refresh doesn't reliably show a .p-skeleton
        # placeholder either (wait_for_skeleton_rows_to_clear can also
        # return near-instantly) -- confirmed live the create-tax API call
        # plus table refetch needs a few real seconds to settle before a
        # search for the brand-new row reliably finds it.
        self.page.wait_for_timeout(3000)
        if wait_for_row:
            # Confirmed live (2026-09-19): the Tax List is not sorted
            # newest-first, and this suite's own accumulated test data
            # (plus other pre-existing rows) now exceeds one page -- a
            # newly created row is real (create-tax-master API returns
            # 200, and it's immediately findable via search) but is NOT
            # necessarily on the default (page 1) view, so a plain
            # wait_for_texts() body scan can time out even on a fully
            # successful create. Searching for it directly both confirms
            # creation and leaves the table filtered to just that row for
            # any immediately-following row_by_name()/delete_icon() call.
            self.table.search(name)
        self.page.wait_for_timeout(500)

    def is_create_button_enabled(self) -> bool:
        # Confirmed live: "Create Tax" is a real native-disabled button
        # (disabled attribute, not just a class) until required fields are
        # filled -- this is client-side required-field enforcement without
        # a separate validation-message element.
        return self.create_tax_button.is_enabled()

    def wait_for_table_loaded(self):
        # Confirmed live: rows render as p-skeleton placeholders briefly
        # before real data arrives -- wait those out before reading cells.
        self.page.locator("p-skeleton").first.wait_for(state="hidden", timeout=self.DEFAULT_TIMEOUT_MS)

    def rows(self) -> Locator:
        return self.table.rows

    def row_by_name(self, name: str) -> Locator:
        return self.rows().filter(has_text=name).first

    def total_count(self) -> int:
        self.wait_for_body_pattern(r"Showing\s+\d+\s+to\s+\d+\s+of\s+\d+\s+taxes?")
        return self.table.total_count()

    def edit_icon(self, row: Locator) -> Locator:
        # Confirmed live: bare <i class="pi pi-pencil">, no ptooltip and no
        # aria-label at all on this page's row icons (candidate
        # accessibility bug, same family as the ptooltip-only icons on
        # Manage User/Dealer -- here there isn't even a tooltip attribute).
        return row.locator("i.pi-pencil")

    def delete_icon(self, row: Locator) -> Locator:
        return row.locator("i.pi-trash")

    def delete_confirm_dialog(self) -> Locator:
        # Confirmed live: this is a PrimeNG p-confirmpopup (a small
        # tooltip-style popup anchored to the clicked icon), NOT a
        # .cdk-overlay-container/.p-dialog modal like every CRUD confirm
        # elsewhere in the admin panel -- "Do you want to delete this tax ?"
        # with No/Yes buttons.
        return self.page.locator(".p-confirmpopup")

    def confirm_delete(self):
        self.delete_confirm_dialog().get_by_role("button", name="Yes", exact=True).click()
        self.wait_for_loading_to_finish()
        self.page.wait_for_timeout(1000)

    def cancel_delete(self):
        self.delete_confirm_dialog().get_by_role("button", name="No", exact=True).click()
        self.page.wait_for_timeout(500)

    def validation_errors(self) -> list[str]:
        return self.validation_messages()

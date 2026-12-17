import re

from playwright.sync_api import Locator, Page

from Pages.base_page import BasePage
from components.admin_table_controls import AdminTableControls


class AdminConfigurationPage(BasePage):
    """Configuration: Manage Brand (/admin/configuration/manage-brand),
    Manage Model (/admin/configuration/manage-model), Documentation's
    Category tab (/admin/configuration/documentation), and Menu List
    (/admin/menu) -- one class, same precedent as AdminUserPage covering
    both User and Dealer.

    Confirmed live (2026-09-19): each "Add X" trigger is a plain PrimeNG
    button whose computed accessible name includes an icon glyph that
    breaks get_by_role(name=...) exact AND substring matching (same family
    of gap as Manage Device's export buttons) -- filtering button elements
    by an exact-text descendant (has=get_by_text(name, exact=True)) is the
    reliable way to reach them instead. Every create/update form is a real
    p-dialog (role="dialog"), not a confirmpopup. Status dropdowns on
    Brand/Model/Category share the same PrimeNG p-select shape with an
    auto-generated, unstable id -- selected via the real Angular
    formcontrolname attribute instead (a stable semantic attribute, not a
    raw PrimeNG id)."""

    def __init__(self, page: Page):
        super().__init__(page)
        self.brand_table = AdminTableControls(page, entity="brands")
        self.model_table = AdminTableControls(page, entity="models")
        self.category_table = AdminTableControls(page, entity="categories")
        self.menu_table = AdminTableControls(page, entity="menus")

    # ------------------------------------------------------------- navigation
    # Confirmed live (2026-09-19): expect_path()'s own settle check
    # (loading-indicator hidden) is a near-instant no-op on this PrimeNG
    # page, same gap already found on Tax/Unassign Device -- the "Add X"
    # trigger button can be clicked before the Angular component has
    # actually hydrated, silently not opening its dialog. Waiting out each
    # table's own skeleton loader gives real settle time instead.
    def open_manage_brand(self, base_url: str):
        self.page.goto(f"{base_url}/admin/configuration/manage-brand")
        self.expect_path("/admin/configuration/manage-brand")
        self.brand_table.wait_for_skeleton_rows_to_clear()

    def open_manage_model(self, base_url: str):
        self.page.goto(f"{base_url}/admin/configuration/manage-model")
        self.expect_path("/admin/configuration/manage-model")
        self.model_table.wait_for_skeleton_rows_to_clear()

    def open_documentation(self, base_url: str):
        self.page.goto(f"{base_url}/admin/configuration/documentation")
        self.expect_path("/admin/configuration/documentation")
        self.category_table.wait_for_skeleton_rows_to_clear()

    def open_menu_list(self, base_url: str):
        self.page.goto(f"{base_url}/admin/menu")
        self.expect_path("/admin/menu")
        self.menu_table.wait_for_skeleton_rows_to_clear()

    # ------------------------------------------------------------- shared dialog helpers
    def _add_button(self, label: str) -> Locator:
        return self.page.get_by_role("button").filter(has=self.page.get_by_text(label, exact=True))

    def dialog(self) -> Locator:
        return self.page.get_by_role("dialog").first

    def dialog_button(self, name: str, exact: bool = True) -> Locator:
        # Confirmed live: several dialog submit buttons (e.g. "Create
        # Menu") have the same icon-polluted accessible name gap as the
        # "Add X" triggers -- get_by_role(name=...) can time out even
        # though the button's own visible text matches exactly. Filtering
        # by an exact-text descendant is the reliable path, same fix as
        # _add_button() above.
        return self.dialog().get_by_role("button").filter(has=self.page.get_by_text(name, exact=exact))

    def close_dialog(self):
        self.page.keyboard.press("Escape")
        self.page.wait_for_timeout(400)

    def select_dropdown(self, formcontrolname: str, option_name: str):
        self.dialog().locator(f'[formcontrolname="{formcontrolname}"]').click()
        self.page.get_by_role("option", name=option_name, exact=True).click()
        self.page.wait_for_timeout(500)

    # ------------------------------------------------------------- Manage Brand
    def open_add_brand(self):
        self._add_button("Brand").first.click()
        self.page.wait_for_timeout(800)

    @property
    def brand_name_input(self) -> Locator:
        return self.page.locator("#brandName")

    @property
    def brand_code_input(self) -> Locator:
        return self.page.locator("#brandCode")

    @property
    def brand_description_input(self) -> Locator:
        return self.page.locator("#remarks")

    def select_brand_status(self, status: str):
        self.select_dropdown("status", status)

    def submit_brand(self):
        self.dialog_button("Submit").click()

    def is_brand_submit_enabled(self) -> bool:
        return self.dialog_button("Submit").is_enabled()

    def row_by_brand_name(self, name: str) -> Locator:
        return self.brand_table.rows.filter(has_text=name).first

    # ------------------------------------------------------------- Manage Model
    def open_add_model(self):
        self._add_button("Model").first.click()
        self.page.wait_for_timeout(800)

    @property
    def model_name_input(self) -> Locator:
        return self.page.locator("#modelName")

    @property
    def model_description_input(self) -> Locator:
        return self.page.locator("#description")

    def select_model_brand(self, brand_name: str):
        self.select_dropdown("brand", brand_name)

    def select_model_status(self, status: str):
        self.select_dropdown("status", status)

    def submit_model(self):
        self.dialog_button("Submit").click()

    def is_model_submit_enabled(self) -> bool:
        return self.dialog_button("Submit").is_enabled()

    def row_by_model_name(self, name: str) -> Locator:
        return self.model_table.rows.filter(has_text=name).first

    # ------------------------------------------------------------- Documentation: Category
    def open_add_category(self):
        self._add_button("Category").first.click()
        self.page.wait_for_timeout(800)

    @property
    def category_name_input(self) -> Locator:
        return self.page.locator("#categoryName")

    @property
    def category_slug_input(self) -> Locator:
        return self.page.locator("#categorySlug")

    @property
    def category_icon_input(self) -> Locator:
        return self.page.locator("#categoryIcon")

    @property
    def category_sort_order_input(self) -> Locator:
        return self.page.locator("#categorySortOrder")

    @property
    def category_description_input(self) -> Locator:
        return self.page.locator("#categoryDescription")

    def select_category_status(self, status: str):
        self.select_dropdown("status", status)

    def submit_category(self):
        self.dialog_button("Create").click()
        # Confirmed live: same create-API-vs-search settle race already
        # found on Tax/Menu -- searching immediately after this can find
        # nothing even though creation succeeded.
        self.page.wait_for_timeout(3000)

    def is_category_create_enabled(self) -> bool:
        return self.dialog_button("Create").is_enabled()

    def row_by_category_name(self, name: str) -> Locator:
        return self.category_table.rows.filter(has_text=name).first

    def add_subcategory_icon(self, row: Locator) -> Locator:
        return row.locator(".pi-plus-circle")

    # Confirmed live: Add Subcategory is a separate form with its own
    # "subCategory*"-prefixed field ids, not a reuse of the Create
    # Category dialog's ids.
    @property
    def subcategory_name_input(self) -> Locator:
        return self.page.locator("#subCategoryName")

    @property
    def subcategory_slug_input(self) -> Locator:
        return self.page.locator("#subCategorySlug")

    def submit_subcategory(self):
        self.dialog_button("Create").click()
        self.page.wait_for_timeout(3000)

    def view_hierarchy_icon(self, row: Locator) -> Locator:
        return row.locator(".pi-sitemap")

    def edit_category_icon(self, row: Locator) -> Locator:
        return row.locator(".pi-pencil")

    def delete_category_icon(self, row: Locator) -> Locator:
        return row.locator(".pi-trash")

    def confirm_delete_category(self, *names: str):
        # Confirmed live: the Delete Category dialog opens with the
        # clicked row's whole category tree (the category itself, plus
        # any subcategories) shown as one selectable checkbox card per
        # item -- checking a name here (accepts one or more, e.g. a
        # parent plus its subcategory, to delete both together) selects
        # it as a delete target. The confirm button starts disabled, and
        # its own LABEL dynamically flips between "Delete Category" (only
        # root-level items selected) and "Delete Subcategory" (any
        # subcategory-level item selected) -- always the dialog's last
        # button regardless of label, so targeted by position instead of
        # text to stay correct either way.
        for name in names:
            self.dialog().get_by_role("button", name=name, exact=False).get_by_role("checkbox").first.click()
            self.page.wait_for_timeout(300)
        self.dialog().get_by_role("button").last.click()

    def submit_category_update(self):
        self.dialog_button("Update").click()
        self.page.wait_for_timeout(3000)

    def hierarchy_dialog_text(self) -> str:
        return self.dialog().inner_text()

    # ------------------------------------------------------------- Menu List
    def open_add_menu(self):
        self._add_button("Menu").first.click()
        self.page.wait_for_timeout(800)

    @property
    def menu_name_input(self) -> Locator:
        return self.page.locator("#menuName")

    @property
    def menu_alias_input(self) -> Locator:
        return self.page.locator("#alias")

    @property
    def menu_icon_input(self) -> Locator:
        return self.page.locator("#icon")

    @property
    def menu_url_input(self) -> Locator:
        return self.page.locator("#url")

    @property
    def menu_cost_input(self) -> Locator:
        return self.page.locator("input#cost")

    def select_menu_category(self, category_name: str):
        self.select_dropdown("menuCategory", category_name)

    def select_menu_order(self, order_name: str):
        self.select_dropdown("order", order_name)

    def create_menu(self):
        self.dialog_button("Create Menu").click()
        # Confirmed live: same create-API-vs-search race already found on
        # Tax -- searching for the new row immediately after this can find
        # nothing even though creation succeeded, needs a real settle wait.
        self.page.wait_for_timeout(3000)

    def is_create_menu_enabled(self) -> bool:
        return self.dialog_button("Create Menu").is_enabled()

    def row_by_menu_name(self, name: str) -> Locator:
        return self.menu_table.rows.filter(has_text=name).first

    def delete_menu_icon(self, row: Locator) -> Locator:
        return row.locator(".pi-trash")

    def confirm_delete_menu(self, row: Locator, name: str):
        # Confirmed live: unlike Category's real p-dialog, Menu delete is
        # a PrimeNG p-confirmpopup ("Do you want to delete this Menu ?"
        # No/Yes), same shape as Tax's delete confirmation -- the trash
        # icon click alone does not delete anything.
        self.delete_menu_icon(row).click()
        self.page.wait_for_timeout(600)
        self.page.locator(".p-confirmpopup").get_by_role("button", name="Yes", exact=True).click()
        # Same create/update-API settle race as elsewhere in this page --
        # confirmed live a flat wait alone was sometimes not long enough;
        # poll for the deleted name to actually disappear instead.
        self.wait_for_text_absent(name)

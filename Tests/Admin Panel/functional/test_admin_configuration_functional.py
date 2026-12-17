"""Admin Panel Configuration: Manage Brand, Manage Model, Documentation's
Category tab, and Menu List. Covers the Critical/High priority subset of
ADM-144..174.

Manage Brand/Manage Model have no delete action anywhere in their UI
(confirmed live, same "no delete" shape as Manage Plan) -- create tests
drive the form to a real, submit-enabled state and then Cancel, rather
than leaving a permanent, un-removable record, matching this suite's
existing precedent (test_admin_plan_008). Category and Menu both have a
real delete action, so their create tests create-then-delete a disposable
record using a unique "AutoConfig" prefix -- never touching the
pre-existing "AutoQA*"-prefixed leftover records already in the account."""
import time

import pytest


def _unique(prefix: str) -> str:
    return f"AutoConfig{prefix}{int(time.time() * 1000) % 10_000_000}"


# ------------------------------------------------------------- Manage Brand

@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_config_001_brand_list_loads(admin_configuration_page, config):
    """ADM-144: Brand list loads successfully."""
    admin_configuration_page.open_manage_brand(config["base_url"])
    assert admin_configuration_page.brand_table.total_count() > 0
    assert admin_configuration_page.brand_table.rows.count() > 0


@pytest.mark.positive
@pytest.mark.admin_panel
def test_admin_config_002_create_brand_valid_data(admin_configuration_page, config):
    """ADM-145: Create Brand with valid data -- drives the form to a real
    submit-enabled state (proving the happy path works) then Cancels,
    since Manage Brand has no delete action to clean the record up
    afterward."""
    name = _unique("Brand")
    admin_configuration_page.open_manage_brand(config["base_url"])
    admin_configuration_page.open_add_brand()
    admin_configuration_page.brand_name_input.fill(name)
    admin_configuration_page.brand_code_input.fill(name[:20])
    admin_configuration_page.brand_description_input.fill("Automated QA test brand, safe to delete")
    admin_configuration_page.page.wait_for_timeout(500)
    assert admin_configuration_page.is_brand_submit_enabled(), "Expected Submit enabled with all required fields filled"
    admin_configuration_page.dialog_button("Cancel").click()


@pytest.mark.negative
@pytest.mark.admin_panel
def test_admin_config_003_brand_required_fields(admin_configuration_page, config):
    """ADM-146: Required Brand fields (Name/Code/Description) block Submit
    until all are filled."""
    admin_configuration_page.open_manage_brand(config["base_url"])
    admin_configuration_page.open_add_brand()
    assert not admin_configuration_page.is_brand_submit_enabled(), "Expected Submit disabled with all fields blank"
    admin_configuration_page.brand_name_input.fill(_unique("Brand"))
    admin_configuration_page.page.wait_for_timeout(400)
    assert not admin_configuration_page.is_brand_submit_enabled(), "Expected Submit still disabled with only Name filled"
    admin_configuration_page.dialog_button("Cancel").click()


# ------------------------------------------------------------- Manage Model

@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_config_004_model_list_loads(admin_configuration_page, config):
    """ADM-149: Model list loads successfully."""
    admin_configuration_page.open_manage_model(config["base_url"])
    assert admin_configuration_page.model_table.total_count() > 0
    assert admin_configuration_page.model_table.rows.count() > 0


@pytest.mark.positive
@pytest.mark.admin_panel
def test_admin_config_005_create_model_valid_data(admin_configuration_page, config):
    """ADM-150: Create Model with valid data -- same Cancel-after-validating
    approach as Brand (no delete action on Manage Model)."""
    name = _unique("Model")
    admin_configuration_page.open_manage_model(config["base_url"])
    admin_configuration_page.open_add_model()
    admin_configuration_page.model_name_input.fill(name)
    admin_configuration_page.model_description_input.fill("Automated QA test model, safe to delete")
    admin_configuration_page.dialog().locator('[formcontrolname="brand"]').click()
    admin_configuration_page.page.wait_for_timeout(400)
    admin_configuration_page.page.get_by_role("option").first.click()
    admin_configuration_page.page.wait_for_timeout(500)
    assert admin_configuration_page.is_model_submit_enabled(), "Expected Submit enabled with all required fields filled"
    admin_configuration_page.dialog_button("Cancel").click()


@pytest.mark.negative
@pytest.mark.admin_panel
def test_admin_config_006_model_required_fields(admin_configuration_page, config):
    """ADM-151: Required Model fields block Submit until filled."""
    admin_configuration_page.open_manage_model(config["base_url"])
    admin_configuration_page.open_add_model()
    assert not admin_configuration_page.is_model_submit_enabled(), "Expected Submit disabled with all fields blank"
    admin_configuration_page.model_name_input.fill(_unique("Model"))
    admin_configuration_page.page.wait_for_timeout(400)
    assert not admin_configuration_page.is_model_submit_enabled(), "Expected Submit still disabled without Brand/Description"
    admin_configuration_page.dialog_button("Cancel").click()


# ------------------------------------------------------------- Documentation: Category

@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_config_007_category_list_loads(admin_configuration_page, config):
    """ADM-154: Category list loads successfully."""
    admin_configuration_page.open_documentation(config["base_url"])
    assert admin_configuration_page.category_table.rows.count() > 0


@pytest.mark.positive
@pytest.mark.admin_panel
def test_admin_config_008_create_category_valid_data(admin_configuration_page, config):
    """ADM-155 (Critical): Create Category with valid data, then clean up
    via the real Delete Category action (unlike Brand/Model, Category has
    one)."""
    name = _unique("Cat")
    admin_configuration_page.open_documentation(config["base_url"])
    admin_configuration_page.open_add_category()
    admin_configuration_page.category_name_input.fill(name)
    admin_configuration_page.category_description_input.fill("Automated QA test category, safe to delete")
    admin_configuration_page.page.wait_for_timeout(500)
    assert admin_configuration_page.is_category_create_enabled(), "Expected Create enabled with required fields filled"
    admin_configuration_page.submit_category()
    admin_configuration_page.category_table.search(name)
    try:
        row = admin_configuration_page.row_by_category_name(name)
        assert row.count() == 1, f"Expected newly created category {name!r} to appear in the list"
    finally:
        admin_configuration_page.category_table.clear()
        row = admin_configuration_page.row_by_category_name(name)
        if row.count() > 0:
            admin_configuration_page.delete_category_icon(row).click()
            admin_configuration_page.page.wait_for_timeout(800)
            admin_configuration_page.confirm_delete_category(name)
            admin_configuration_page.page.wait_for_timeout(1000)


@pytest.mark.negative
@pytest.mark.admin_panel
def test_admin_config_009_category_required_name(admin_configuration_page, config):
    """ADM-156: Required Category Name blocks Create until filled."""
    admin_configuration_page.open_documentation(config["base_url"])
    admin_configuration_page.open_add_category()
    assert not admin_configuration_page.is_category_create_enabled(), "Expected Create disabled with Name blank"
    admin_configuration_page.dialog_button("Cancel").click()


@pytest.mark.negative
@pytest.mark.admin_panel
def test_admin_config_010_category_required_slug(admin_configuration_page, config):
    """ADM-157: Slug auto-fills from Name, but explicitly clearing it
    (simulating a user deleting the auto-filled value) blocks Create."""
    admin_configuration_page.open_documentation(config["base_url"])
    admin_configuration_page.open_add_category()
    admin_configuration_page.category_name_input.fill(_unique("Cat"))
    admin_configuration_page.page.wait_for_timeout(400)
    assert admin_configuration_page.category_slug_input.input_value() != "", "Expected Slug to auto-fill from Name"
    admin_configuration_page.category_slug_input.fill("")
    admin_configuration_page.page.wait_for_timeout(400)
    assert not admin_configuration_page.is_category_create_enabled(), "Expected Create disabled with Slug cleared"
    admin_configuration_page.dialog_button("Cancel").click()


@pytest.mark.positive
@pytest.mark.admin_panel
def test_admin_config_011_edit_category(admin_configuration_page, config):
    """ADM-161: Editing a category (created by this test, never a
    pre-existing record) updates its description."""
    name = _unique("Cat")
    admin_configuration_page.open_documentation(config["base_url"])
    admin_configuration_page.open_add_category()
    admin_configuration_page.category_name_input.fill(name)
    admin_configuration_page.category_description_input.fill("Original description")
    admin_configuration_page.page.wait_for_timeout(500)
    admin_configuration_page.submit_category()
    admin_configuration_page.category_table.search(name)
    try:
        row = admin_configuration_page.row_by_category_name(name)
        assert row.count() == 1
        admin_configuration_page.edit_category_icon(row).click()
        admin_configuration_page.page.wait_for_timeout(1000)
        admin_configuration_page.category_description_input.fill("Updated by automated test")
        admin_configuration_page.page.wait_for_timeout(300)
        admin_configuration_page.submit_category_update()
        admin_configuration_page.category_table.search(name)
        row = admin_configuration_page.row_by_category_name(name)
        assert "Updated by automated test" in row.inner_text(), "Expected the updated description to be reflected"
    finally:
        admin_configuration_page.category_table.clear()
        admin_configuration_page.category_table.search(name)
        row = admin_configuration_page.row_by_category_name(name)
        if row.count() > 0:
            admin_configuration_page.delete_category_icon(row).click()
            admin_configuration_page.page.wait_for_timeout(800)
            admin_configuration_page.confirm_delete_category(name)
            admin_configuration_page.page.wait_for_timeout(1000)


@pytest.mark.positive
@pytest.mark.admin_panel
def test_admin_config_012_delete_category(admin_configuration_page, config):
    """ADM-162: Deleting a category (created by this test) removes it from
    the list."""
    name = _unique("Cat")
    admin_configuration_page.open_documentation(config["base_url"])
    admin_configuration_page.open_add_category()
    admin_configuration_page.category_name_input.fill(name)
    admin_configuration_page.page.wait_for_timeout(500)
    admin_configuration_page.submit_category()
    admin_configuration_page.category_table.search(name)
    row = admin_configuration_page.row_by_category_name(name)
    assert row.count() == 1, f"Expected {name!r} to exist before delete"

    admin_configuration_page.delete_category_icon(row).click()
    admin_configuration_page.page.wait_for_timeout(800)
    admin_configuration_page.confirm_delete_category(name)
    admin_configuration_page.page.wait_for_timeout(1500)
    admin_configuration_page.category_table.search(name)
    assert admin_configuration_page.row_by_category_name(name).count() == 0, f"Expected {name!r} to be gone after delete"


@pytest.mark.positive
@pytest.mark.admin_panel
def test_admin_config_013_add_subcategory(admin_configuration_page, config):
    """ADM-163: Adding a subcategory to a category (created by this test)
    succeeds via the row's Add Subcategory action. Confirmed live: a
    subcategory does NOT appear as its own row in the flat Category List
    (search for it there returns nothing) -- it's only visible nested
    under its parent's Category Hierarchy view, so that's what this
    asserts against."""
    parent_name = _unique("ParentCat")
    sub_name = _unique("SubCat")
    admin_configuration_page.open_documentation(config["base_url"])
    admin_configuration_page.open_add_category()
    admin_configuration_page.category_name_input.fill(parent_name)
    admin_configuration_page.page.wait_for_timeout(500)
    admin_configuration_page.submit_category()
    admin_configuration_page.category_table.search(parent_name)
    try:
        parent_row = admin_configuration_page.row_by_category_name(parent_name)
        assert parent_row.count() == 1

        admin_configuration_page.add_subcategory_icon(parent_row).click()
        admin_configuration_page.page.wait_for_timeout(1000)
        admin_configuration_page.subcategory_name_input.fill(sub_name)
        admin_configuration_page.page.wait_for_timeout(400)
        assert admin_configuration_page.subcategory_slug_input.input_value() != "", "Expected subcategory Slug to auto-fill"
        admin_configuration_page.submit_subcategory()

        admin_configuration_page.category_table.clear()
        admin_configuration_page.category_table.search(parent_name)
        parent_row = admin_configuration_page.row_by_category_name(parent_name)
        assert parent_row.count() == 1
        admin_configuration_page.view_hierarchy_icon(parent_row).click()
        admin_configuration_page.page.wait_for_timeout(1000)
        hierarchy_text = admin_configuration_page.hierarchy_dialog_text()
        assert sub_name in hierarchy_text, f"Expected subcategory {sub_name!r} to appear under the parent's hierarchy"
        assert "LEVEL 2" in hierarchy_text, "Expected the subcategory to be nested one level below its parent"
        admin_configuration_page.close_dialog()
    finally:
        # A parent with a subcategory can't be deleted alone (confirmed
        # live: the confirm button stays unresponsive with only the
        # parent checked) -- select both in the one dialog opened from
        # the parent's own trash icon to delete the whole tree together.
        admin_configuration_page.category_table.clear()
        admin_configuration_page.category_table.search(parent_name)
        row = admin_configuration_page.row_by_category_name(parent_name)
        if row.count() > 0:
            admin_configuration_page.delete_category_icon(row).click()
            admin_configuration_page.page.wait_for_timeout(800)
            admin_configuration_page.confirm_delete_category(parent_name, sub_name)
            admin_configuration_page.page.wait_for_timeout(1000)


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_config_014_view_category_hierarchy(admin_configuration_page, config):
    """ADM-164: Viewing hierarchy for an existing category (a real,
    pre-existing record -- read-only action, never modified) shows its
    level/name correctly."""
    admin_configuration_page.open_documentation(config["base_url"])
    row = admin_configuration_page.category_table.rows.first
    category_name = row.locator("td").nth(1).inner_text().strip()
    admin_configuration_page.view_hierarchy_icon(row).click()
    admin_configuration_page.page.wait_for_timeout(1000)
    hierarchy_text = admin_configuration_page.hierarchy_dialog_text()
    assert "Category Hierarchy" in hierarchy_text
    assert category_name in hierarchy_text, f"Expected {category_name!r} in the hierarchy view"
    assert "LEVEL 1" in hierarchy_text or "Level 1" in hierarchy_text.title()


# ------------------------------------------------------------- Menu List

@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_config_015_menu_list_loads(admin_configuration_page, config):
    """ADM-166: Menu list loads successfully."""
    admin_configuration_page.open_menu_list(config["base_url"])
    assert admin_configuration_page.menu_table.total_count() > 0
    assert admin_configuration_page.menu_table.rows.count() > 0


@pytest.mark.positive
@pytest.mark.admin_panel
def test_admin_config_016_create_menu_valid_data(admin_configuration_page, config):
    """ADM-167 (Critical): Create Menu with valid data, then clean up via
    the real per-row delete action."""
    name = _unique("Menu")
    admin_configuration_page.open_menu_list(config["base_url"])
    admin_configuration_page.open_add_menu()
    admin_configuration_page.menu_name_input.fill(name)
    admin_configuration_page.menu_alias_input.fill(name.lower())
    admin_configuration_page.menu_icon_input.fill("pi pi-star")
    admin_configuration_page.menu_url_input.fill(f"/{name.lower()}")
    admin_configuration_page.menu_cost_input.fill("100")
    admin_configuration_page.select_menu_category("Home")
    admin_configuration_page.select_menu_order("1")
    admin_configuration_page.page.wait_for_timeout(500)
    assert admin_configuration_page.is_create_menu_enabled(), "Expected Create Menu enabled with all required fields filled"
    admin_configuration_page.create_menu()
    admin_configuration_page.menu_table.search(name)
    try:
        row = admin_configuration_page.row_by_menu_name(name)
        assert row.count() == 1, f"Expected newly created menu {name!r} to appear in the list"
    finally:
        admin_configuration_page.menu_table.clear()
        admin_configuration_page.menu_table.search(name)
        row = admin_configuration_page.row_by_menu_name(name)
        if row.count() > 0:
            admin_configuration_page.delete_menu_icon(row).click()
            admin_configuration_page.page.wait_for_timeout(1500)


@pytest.mark.negative
@pytest.mark.admin_panel
def test_admin_config_017_menu_required_name(admin_configuration_page, config):
    """ADM-168: Required Menu Name blocks Create Menu until filled."""
    admin_configuration_page.open_menu_list(config["base_url"])
    admin_configuration_page.open_add_menu()
    assert not admin_configuration_page.is_create_menu_enabled(), "Expected Create Menu disabled with Name blank"
    # Confirmed live: unlike Brand/Model/Category, this dialog has no
    # plain "Cancel" button -- close it via Escape instead.
    admin_configuration_page.close_dialog()


@pytest.mark.negative
@pytest.mark.admin_panel
def test_admin_config_018_menu_required_alias(admin_configuration_page, config):
    """ADM-169: Required Alias blocks Create Menu even with every other
    field filled."""
    admin_configuration_page.open_menu_list(config["base_url"])
    admin_configuration_page.open_add_menu()
    name = _unique("Menu")
    admin_configuration_page.menu_name_input.fill(name)
    admin_configuration_page.menu_icon_input.fill("pi pi-star")
    admin_configuration_page.menu_url_input.fill(f"/{name.lower()}")
    admin_configuration_page.menu_cost_input.fill("100")
    admin_configuration_page.select_menu_category("Home")
    admin_configuration_page.select_menu_order("1")
    admin_configuration_page.page.wait_for_timeout(500)
    assert not admin_configuration_page.is_create_menu_enabled(), "Expected Create Menu disabled with Alias blank"
    admin_configuration_page.close_dialog()


@pytest.mark.positive
@pytest.mark.admin_panel
def test_admin_config_019_delete_menu(admin_configuration_page, config):
    """ADM-174: Deleting a menu (created by this test) removes it from the
    list."""
    name = _unique("Menu")
    admin_configuration_page.open_menu_list(config["base_url"])
    admin_configuration_page.open_add_menu()
    admin_configuration_page.menu_name_input.fill(name)
    admin_configuration_page.menu_alias_input.fill(name.lower())
    admin_configuration_page.menu_icon_input.fill("pi pi-star")
    admin_configuration_page.menu_url_input.fill(f"/{name.lower()}")
    admin_configuration_page.menu_cost_input.fill("100")
    admin_configuration_page.select_menu_category("Home")
    admin_configuration_page.select_menu_order("1")
    admin_configuration_page.page.wait_for_timeout(500)
    admin_configuration_page.create_menu()
    admin_configuration_page.menu_table.search(name)
    row = admin_configuration_page.row_by_menu_name(name)
    assert row.count() == 1, f"Expected {name!r} to exist before delete"

    admin_configuration_page.confirm_delete_menu(row, name)
    # Confirmed live via network capture: delete-menu itself reliably
    # succeeds server-side ({"status":true,"message":"Deleted
    # successfully"}), but the list re-fetch right after can occasionally
    # still be a beat stale (same eventual-consistency shape already
    # documented for Bug #105) -- retry the search a few times rather
    # than trusting one immediate snapshot.
    found = True
    for _ in range(3):
        admin_configuration_page.menu_table.search(name)
        if admin_configuration_page.row_by_menu_name(name).count() == 0:
            found = False
            break
        admin_configuration_page.page.wait_for_timeout(2000)
    assert not found, f"Expected {name!r} to be gone after delete"

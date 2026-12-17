"""Admin Panel global UI: full primary navigation, profile menu, and the
shared PrimeNG table-controls chrome (search/clear/pagination/page-size/
export/column-settings) via components/admin_table_controls.py.

ADM-012/013 (search matches / clear) use Tax's list, whose search box is
confirmed functional (unlike Manage User/Dealer/Unassign Device -- Bug #56
and its counterparts, already pinned elsewhere). ADM-014/015/016/017
(pagination/page-size/export/column-settings) use Manage User's real,
large dataset (26,000+ rows), representative of every other Admin Panel
list and exactly the shape these controls exist for."""
import time

import pytest


def _unique_tax_name() -> str:
    return f"AutoTaxUI{int(time.time() * 1000) % 10_000_000}"


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_global_ui_001_all_primary_nav_items_open_correct_module(admin_dashboard_page, config):
    """ADM-007: Every primary nav item (Dashboard/Tax/Plan/User/Device/
    Configuration/Menu) opens its correct destination."""
    nav = admin_dashboard_page.nav

    nav.click_link("Tax", exact=True)
    assert admin_dashboard_page.is_on_path("/admin/tax")

    admin_dashboard_page.open(config["base_url"])
    nav.click_link("Manage Plan")
    assert admin_dashboard_page.is_on_path("/admin/plan/manage-plan")

    admin_dashboard_page.open(config["base_url"])
    nav.click_link("Manage User")
    assert admin_dashboard_page.is_on_path("/admin/user/manage-user")

    admin_dashboard_page.open(config["base_url"])
    nav.click_link("Manage Device")
    assert admin_dashboard_page.is_on_path("/admin/device/manage-device")

    admin_dashboard_page.open(config["base_url"])
    nav.click_link("Manage Brand")
    assert admin_dashboard_page.is_on_path("/admin/configuration/manage-brand")

    admin_dashboard_page.open(config["base_url"])
    nav.click_link("Menu", exact=True)
    assert admin_dashboard_page.is_on_path("/admin/menu")

    admin_dashboard_page.open(config["base_url"])
    nav.click_link("Dashboard", exact=True)
    assert admin_dashboard_page.is_on_path("/admin/dashboard")


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_global_ui_002_profile_menu_shows_all_items(admin_dashboard_page):
    """ADM-010: Opening the profile menu shows My Profile, Support &
    Complain, Change Password and Sign Out."""
    items = admin_dashboard_page.profile_menu.visible_items()
    assert items == ["My Profile", "Support & Complain", "Change Password", "Sign Out"], (
        f"Expected all 4 profile-menu items visible, got {items!r}"
    )


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_global_ui_003_sign_out_ends_session(admin_dashboard_page):
    """ADM-011: Signing out from the profile menu ends the session and
    shows the login page."""
    page = admin_dashboard_page.page
    admin_dashboard_page.profile_menu.sign_out()
    page.wait_for_timeout(2000)
    assert "/admin" not in page.url, f"Expected sign-out to leave the Admin Panel, still on {page.url!r}"
    assert page.get_by_placeholder("Enter username or email").count() > 0, (
        "Expected the login page to be shown after sign-out"
    )


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_global_ui_004_search_matches_known_record(admin_tax_page):
    """ADM-012: Searching for a known record's exact name returns it."""
    name = _unique_tax_name()
    admin_tax_page.create_tax(name, "7")
    try:
        admin_tax_page.table.search(name)
        assert admin_tax_page.row_by_name(name).count() == 1, f"Expected search for {name!r} to return it"
        assert admin_tax_page.table.row_count() >= 1
    finally:
        admin_tax_page.table.clear()
        row = admin_tax_page.row_by_name(name)
        if row.count() > 0:
            admin_tax_page.delete_icon(row).click()
            admin_tax_page.page.wait_for_timeout(500)
            admin_tax_page.confirm_delete()
            admin_tax_page.wait_for_text_absent(name)


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_global_ui_005_clear_search_restores_default_list(admin_tax_page):
    """ADM-013: Clearing an active search restores the full/default list.

    Confirmed live 2026-09-17: a no-match search doesn't render zero rows --
    it renders one placeholder row with the text "No Tax found.", so the
    no-match check looks for that text rather than row_count() == 0."""
    before_count = admin_tax_page.total_count()
    admin_tax_page.table.search("a_query_that_matches_nothing_real_zzz_qqq")
    assert "No Tax found" in admin_tax_page.rows().first.inner_text(), "Expected a no-match state for a nonsense query"
    admin_tax_page.table.clear()
    assert admin_tax_page.total_count() == before_count, "Expected the default tax list restored after Clear"


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_global_ui_006_pagination_navigation(admin_user_page):
    """ADM-014: First/Previous/Next/Last Page navigate correctly on a
    multi-page dataset (Manage User has 26,000+ real rows)."""
    table = admin_user_page.table
    table.wait_for_skeleton_rows_to_clear()
    assert table.first_page_button.is_enabled() is False or not table.previous_page_button.is_enabled(), (
        "Expected to start on page 1 (Previous Page disabled)"
    )

    table.go_to_next_page()
    assert table.previous_page_button.is_enabled(), "Previous Page should be enabled after moving to page 2"

    table.go_to_last_page()
    assert not table.next_page_button.is_enabled(), "Next Page should be disabled on the last page"

    table.go_to_first_page()
    assert not table.previous_page_button.is_enabled(), "Previous Page should be disabled back on page 1"


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_global_ui_007_change_page_size(admin_user_page):
    """ADM-015: Selecting a different page size shows that many rows and
    pagination recalculates."""
    table = admin_user_page.table
    table.wait_for_skeleton_rows_to_clear()
    total_before = table.total_count()

    table.change_rows_per_page(25)
    assert table.row_count() == min(25, total_before), f"Expected 25 rows, got {table.row_count()}"

    table.change_rows_per_page(10)
    assert table.row_count() == min(10, total_before), f"Expected 10 rows, got {table.row_count()}"


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_global_ui_008_export_table_data(admin_user_page):
    """ADM-016: Each available export option produces a real downloaded file."""
    table = admin_user_page.table
    table.wait_for_skeleton_rows_to_clear()
    page = table.page

    for button in (table.export_excel_button, table.export_csv_button, table.export_pdf_button):
        assert button.count() > 0, "Expected an export button to be present"
        with page.expect_download(timeout=15000) as download_info:
            button.click()
        download = download_info.value
        assert download.suggested_filename, "Expected a real downloaded file"


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_global_ui_009_column_visibility_settings(admin_user_page):
    """ADM-017: Hiding then re-enabling a column via Column Settings
    applies correctly without corrupting the table layout.

    Confirmed live 2026-09-17: toggling a checkbox does not live-update the
    table -- the panel has real Reset/Apply buttons at its foot, and the
    change only takes effect after clicking Apply."""
    table = admin_user_page.table
    table.wait_for_skeleton_rows_to_clear()
    header_before = table.page.get_by_role("columnheader", name="Email", exact=False)
    assert header_before.count() > 0, "Expected an Email column to be visible by default"

    table.open_column_settings()
    table.toggle_column("Email")
    table.apply_column_settings()
    assert table.page.get_by_role("columnheader", name="Email", exact=False).count() == 0, (
        "Expected the Email column hidden after toggling it off and applying"
    )

    table.open_column_settings()
    table.toggle_column("Email")
    table.apply_column_settings()
    assert table.page.get_by_role("columnheader", name="Email", exact=False).count() > 0, (
        "Expected the Email column restored after toggling it back on and applying"
    )

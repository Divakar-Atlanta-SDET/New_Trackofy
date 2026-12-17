"""Admin Panel Device Expiry (/admin/device/device-expiry). Confirmed
live 2026-09-19: 2 tabs (Expiring Devices / Expired Devices), each using
the standard Admin Panel table-controls shape (search/export/clear/
column-settings/pagination + a real S.No/Unit/Username/IMEI/Customer/
Previous Expiry/Expiry table) -- components/admin_table_controls.py
applies directly."""
import re

import pytest


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_device_expiry_001_page_loads(admin_device_page, config):
    """ADM-135: Expiring and Expired device tables are displayed."""
    admin_device_page.open_device_expiry(config["base_url"])
    assert admin_device_page.expiry_tab("Expiring Devices").get_attribute("aria-selected") == "true"
    assert admin_device_page.expiry_tab("Expired Devices").count() == 1
    assert admin_device_page.expiry_table().rows.count() > 0


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_device_expiry_002_expiring_and_expired_are_separated(admin_device_page, config):
    """ADM-136: Devices are categorized correctly -- an Expiring Devices
    row's Expiry date is in the future, an Expired Devices row's is in
    the past. Confirmed live (2026-09-19, 2 independent runs) via the real
    page-object flow (properly waiting out the skeleton loader on each
    tab): Expired Devices' first row is a genuinely past-due device (e.g.
    Expiry 2026-09-18, one day before "today"). An earlier ad-hoc
    diagnostic script had suggested both tabs showed identical data, but
    that was a false positive from reading the row before the tab's table
    had finished re-rendering -- not reproducible through the real,
    properly-waited flow."""
    admin_device_page.open_device_expiry(config["base_url"])
    admin_device_page.expiry_table().wait_for_skeleton_rows_to_clear()
    expiring_first_row = admin_device_page.expiry_table().rows.first.inner_text()

    admin_device_page.select_expiry_tab("Expired Devices")
    admin_device_page.expiry_table().wait_for_skeleton_rows_to_clear()
    expired_first_row = admin_device_page.expiry_table().rows.first.inner_text()

    def _latest_date(text: str) -> str:
        dates = re.findall(r"\d{4}-\d{2}-\d{2}", text)
        assert dates, f"Expected at least one date in row text: {text!r}"
        return max(dates)

    from datetime import date
    today = date.today().isoformat()
    assert _latest_date(expiring_first_row) >= today, "Expected an Expiring Devices row's expiry to be today or later"
    assert _latest_date(expired_first_row) < today, "Expected an Expired Devices row's expiry to be in the past"


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_device_expiry_003_search_expiring_device(admin_device_page, config):
    """ADM-137: Searching a known expiring device's IMEI/Unit returns it."""
    admin_device_page.open_device_expiry(config["base_url"])
    table = admin_device_page.expiry_table()
    table.wait_for_skeleton_rows_to_clear()
    known_value = table.rows.first.locator("td").nth(1).inner_text().strip()
    table.search(known_value)
    assert table.rows.filter(has_text=known_value).count() >= 1, f"Expected search for {known_value!r} to return it"
    table.clear()


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_device_expiry_004_search_expired_device(admin_device_page, config):
    """ADM-138: Searching a known expired device's IMEI/Unit returns it."""
    admin_device_page.open_device_expiry(config["base_url"])
    admin_device_page.select_expiry_tab("Expired Devices")
    table = admin_device_page.expiry_table()
    table.wait_for_skeleton_rows_to_clear()
    known_value = table.rows.first.locator("td").nth(1).inner_text().strip()
    table.search(known_value)
    assert table.rows.filter(has_text=known_value).count() >= 1, f"Expected search for {known_value!r} to return it"
    table.clear()

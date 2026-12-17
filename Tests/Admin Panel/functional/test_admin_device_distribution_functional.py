"""Admin Panel Device Distribution (/admin/device/device-distribution).
Confirmed live 2026-09-19: 2 tabs (Device Distribution / Live Devices), 5
KPI values (Total Devices/Assign Devices/Unassign Devices/Total Dealers/
Total End Users) that populate asynchronously after the page itself is
already interactive, and an All/Dealers/Users radio filter -- selecting
Dealers or Users reveals a per-owner drill-down search ("Dealer *" /
"User *"), not a flat table.

Scope note: ADM-129/130/131/132 (search distribution by user, view/
search/export unassigned devices) are NOT duplicated here -- they
describe the same underlying unassigned-device inventory already covered
by `Tests/Admin Panel/functional/test_admin_device_functional.py`'s
Unassign Device tests (the dedicated, real browse/search list at
/admin/device/unassign-device), reached via a different nav path."""
import pytest


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_device_distribution_001_loads_with_kpi_cards(admin_device_page, config):
    """ADM-126: Distribution page loads with KPI cards."""
    admin_device_page.open_device_distribution(config["base_url"])
    admin_device_page.wait_for_distribution_loaded()
    for name in admin_device_page.DISTRIBUTION_KPI_NAMES:
        assert admin_device_page.page.get_by_text(name, exact=True).count() > 0, f"Expected KPI label {name!r}"


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_device_distribution_002_kpi_values_are_numeric(admin_device_page, config):
    """ADM-127: All configured KPI values are displayed and numeric."""
    admin_device_page.open_device_distribution(config["base_url"])
    admin_device_page.wait_for_distribution_loaded()
    for name in admin_device_page.DISTRIBUTION_KPI_NAMES:
        value = admin_device_page.distribution_kpi_value(name)
        assert value != "", f"Expected a numeric value for {name!r}"
        assert int(value.replace(",", "")) >= 0


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_device_distribution_003_switch_all_dealers_users_filter(admin_device_page, config):
    """ADM-128: Switching between All/Dealers/Users updates the selected
    filter state correctly."""
    admin_device_page.open_device_distribution(config["base_url"])
    admin_device_page.wait_for_distribution_loaded()

    admin_device_page.select_distribution_filter("Dealers")
    assert admin_device_page.is_distribution_filter_selected("Dealers")

    admin_device_page.select_distribution_filter("Users")
    assert admin_device_page.is_distribution_filter_selected("Users")
    assert not admin_device_page.is_distribution_filter_selected("Dealers")

    admin_device_page.select_distribution_filter("All")
    assert admin_device_page.is_distribution_filter_selected("All")

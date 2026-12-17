"""Admin Panel Migrate Device (/admin/device/migrate-device). Confirmed
live 2026-09-19: 4 tabs (End User To End User / Dealer To Dealer /
Rollback device from End User / Rollback device from Dealer), each
rendering its own copy of the form in the DOM at once (only one visible)
-- every locator is scoped to the active tab (see AdminDevicePage's
Migrate Device section).

Scope note: ADM-118 (a real, valid migration) is deliberately NOT
attempted here -- it moves a real device between real accounts with no
guaranteed instant undo, the same category of risk already documented as
unreliable for Device's own assign/unassign cycle
(test_admin_device_008, skipped). Every test here is form-validation-only
and never clicks the real "Migrate Devices" submit with a genuinely
complete, valid selection."""
import pytest

REAL_END_USER_NAME_PREFIX = "Atla"
REAL_END_USER_FULL_NAME = "Atlanta Cars"


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_device_migrate_001_end_user_to_end_user_loads(admin_device_page, config):
    """ADM-117: Migrate Device opens with End User To End User selected
    by default and its real form controls present."""
    admin_device_page.open_migrate_device(config["base_url"])
    assert admin_device_page.migrate_tab("End User To End User").get_attribute("aria-selected") == "true"
    assert admin_device_page.migrate_remark_input().count() == 1
    assert admin_device_page.migrate_devices_button().count() == 1


@pytest.mark.negative
@pytest.mark.admin_panel
def test_admin_device_migrate_002_required_source_end_user(admin_device_page, config):
    """ADM-119: Migrate Devices stays disabled with the source End User left blank."""
    admin_device_page.open_migrate_device(config["base_url"])
    admin_device_page.migrate_remark_input().fill("AutoQA validation check")
    admin_device_page.page.wait_for_timeout(500)
    assert not admin_device_page.migrate_devices_button().is_enabled(), (
        "Expected Migrate Devices disabled with source End User blank"
    )


@pytest.mark.negative
@pytest.mark.admin_panel
def test_admin_device_migrate_003_required_target_end_user(admin_device_page, config):
    """ADM-120: Migrate Devices stays disabled with the target
    (Migrate To) End User left blank."""
    admin_device_page.open_migrate_device(config["base_url"])
    admin_device_page.migrate_remark_input().fill("AutoQA validation check")
    admin_device_page.select_migrate_owner(0, REAL_END_USER_NAME_PREFIX, REAL_END_USER_FULL_NAME)
    admin_device_page.page.wait_for_timeout(500)
    assert not admin_device_page.migrate_devices_button().is_enabled(), (
        "Expected Migrate Devices disabled with target End User blank"
    )


@pytest.mark.negative
@pytest.mark.admin_panel
def test_admin_device_migrate_004_reject_same_source_and_target(admin_device_page, config):
    """ADM-121: Selecting the SAME end user as both source and target
    does not enable Migrate Devices."""
    admin_device_page.open_migrate_device(config["base_url"])
    admin_device_page.migrate_remark_input().fill("AutoQA validation check")
    admin_device_page.select_migrate_owner(0, REAL_END_USER_NAME_PREFIX, REAL_END_USER_FULL_NAME)
    admin_device_page.select_migrate_owner(1, REAL_END_USER_NAME_PREFIX, REAL_END_USER_FULL_NAME)
    admin_device_page.page.wait_for_timeout(500)
    assert not admin_device_page.migrate_devices_button().is_enabled(), (
        "Expected Migrate Devices disabled when source and target are the same end user"
    )


@pytest.mark.negative
@pytest.mark.admin_panel
def test_admin_device_migrate_005_required_remark(admin_device_page, config):
    """ADM-122: Migrate Devices stays disabled with Remark left blank."""
    admin_device_page.open_migrate_device(config["base_url"])
    admin_device_page.select_migrate_owner(0, REAL_END_USER_NAME_PREFIX, REAL_END_USER_FULL_NAME)
    admin_device_page.page.wait_for_timeout(500)
    assert not admin_device_page.migrate_devices_button().is_enabled(), "Expected Migrate Devices disabled with Remark blank"


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_device_migrate_006_dealer_to_dealer_tab_opens(admin_device_page, config):
    """ADM-123: The Dealer To Dealer tab opens with its own form."""
    admin_device_page.open_migrate_device(config["base_url"])
    admin_device_page.select_migrate_tab("Dealer To Dealer")
    assert admin_device_page.migrate_tab("Dealer To Dealer").get_attribute("aria-selected") == "true"
    assert admin_device_page.migrate_remark_input().count() == 1


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_device_migrate_007_rollback_from_end_user_tab_opens(admin_device_page, config):
    """ADM-124: The Rollback device from End User tab opens correctly."""
    admin_device_page.open_migrate_device(config["base_url"])
    admin_device_page.select_migrate_tab("Rollback device from End User")
    assert admin_device_page.migrate_tab("Rollback device from End User").get_attribute("aria-selected") == "true"


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_device_migrate_008_rollback_from_dealer_tab_opens(admin_device_page, config):
    """ADM-125: The Rollback device from Dealer tab opens correctly."""
    admin_device_page.open_migrate_device(config["base_url"])
    admin_device_page.select_migrate_tab("Rollback device from Dealer")
    assert admin_device_page.migrate_tab("Rollback device from Dealer").get_attribute("aria-selected") == "true"

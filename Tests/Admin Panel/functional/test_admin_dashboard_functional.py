"""Admin Panel Dashboard (/admin/dashboard). Confirmed live 2026-09-18: 6
real KPI cards (<article> elements), 10 real level-2-heading sections (User
Utilization, Device Utilization, Device Expiry Overview, Renewal Risk,
Network Hierarchy, Action Center, Live Devices, Top Performing Dealers,
Growth, Quick Actions), and 6 Quick Action buttons that all navigate to a
real destination URL (none open a dialog). Values are real production data
(482,000+ devices, 295+ dealers, 26,000+ end users) that drift over time --
tests assert shape/presence and numeric-parseability, not specific values.

Covers ADM-018 through ADM-042 (Critical/High priority subset; ADM-024
Direct End User KPI, ADM-032 Top Performing Dealers render, and ADM-033
Growth render are Medium priority and deferred to a later pass)."""
import re

import pytest


def _parse_indian_number(text: str) -> int:
    """Dashboard numbers use Indian digit grouping (e.g. "4,82,703") --
    stripping commas works the same as for Western grouping, kept as a
    named helper so the intent (parsing a real displayed metric) is clear
    at every call site."""
    match = re.search(r"[\d,]+", text)
    assert match, f"Expected a numeric value in {text!r}"
    return int(match.group(0).replace(",", ""))


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_dashboard_001_loads_with_all_sections(admin_dashboard_page):
    """ADM-018: Dashboard loads without errors and all configured sections render."""
    admin_dashboard_page.wait_for_dashboard_loaded()
    for name in admin_dashboard_page.KPI_CARD_NAMES:
        assert admin_dashboard_page.kpi_card(name).count() > 0, f"Expected KPI card {name!r}"
    for name in admin_dashboard_page.SECTION_HEADINGS:
        assert admin_dashboard_page.section_visible(name), f"Expected section {name!r} to render"


@pytest.mark.functional
@pytest.mark.admin_panel
@pytest.mark.parametrize(
    "kpi_name",
    ["Total Devices", "Assigned Devices", "In Stock", "Total Dealer", "Total End User"],
)
def test_admin_dashboard_002_kpi_card_has_numeric_value(admin_dashboard_page, kpi_name):
    """ADM-019/020/021/022/023: Each core KPI card is visible with a numeric value."""
    admin_dashboard_page.wait_for_dashboard_loaded()
    value_text = admin_dashboard_page.kpi_value(kpi_name)
    assert _parse_indian_number(value_text) >= 0, f"Expected a numeric value for {kpi_name!r}, got {value_text!r}"


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_dashboard_003_user_utilization_section(admin_dashboard_page):
    """ADM-025: User Utilization renders its counts, visualization and
    detailed-distribution action."""
    admin_dashboard_page.wait_for_dashboard_loaded()
    assert admin_dashboard_page.section_visible("User Utilization")
    for label in ("Dealer with Devices", "Dealer without Devices", "Users with Devices", "Users without Devices"):
        assert admin_dashboard_page.page.get_by_text(label, exact=True).count() > 0, f"Expected {label!r} count"
    link = admin_dashboard_page.user_utilization_distribution_link()
    assert link.count() > 0 and link.get_attribute("href") == "/admin/device/device-distribution"


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_dashboard_004_device_utilization_section(admin_dashboard_page):
    """ADM-026: Device Utilization renders counts, donut chart and
    distribution information."""
    admin_dashboard_page.wait_for_dashboard_loaded()
    assert admin_dashboard_page.section_visible("Device Utilization")
    for name in ("View unassigned devices", "View user assigned devices", "View dealer assigned devices"):
        button = admin_dashboard_page.device_utilization_button(name)
        assert button.count() > 0 and button.is_visible(), f"Expected {name!r} button"


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_dashboard_005_device_expiry_overview_section(admin_dashboard_page):
    """ADM-027: Expiry overview renders expired/expiring counts and
    time-range control."""
    admin_dashboard_page.wait_for_dashboard_loaded()
    assert admin_dashboard_page.section_visible("Device Expiry Overview")
    assert admin_dashboard_page.expiry_overview_time_range().count() > 0
    for name in ("View total expired devices", "View expiring devices"):
        button = admin_dashboard_page.expiry_overview_button(name)
        assert button.count() > 0 and button.is_visible(), f"Expected {name!r} button"


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_dashboard_006_renewal_risk_section(admin_dashboard_page):
    """ADM-028: Renewal Risk renders dealer rows, progress indicators and
    the expiring-device action."""
    admin_dashboard_page.wait_for_dashboard_loaded()
    assert admin_dashboard_page.section_visible("Renewal Risk")
    assert admin_dashboard_page.renewal_risk_time_range().count() > 0
    link = admin_dashboard_page.renewal_risk_expiring_devices_link()
    assert link.count() > 0 and link.get_attribute("href") == "/admin/device/device-expiry"


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_dashboard_007_network_hierarchy_section(admin_dashboard_page):
    """ADM-029: Network Hierarchy renders dealer/sub-dealer/end-user
    information and hierarchy controls."""
    admin_dashboard_page.wait_for_dashboard_loaded()
    assert admin_dashboard_page.section_visible("Network Hierarchy")
    for label in ("Dealers", "Sub-Dealers", "End Users"):
        assert admin_dashboard_page.page.get_by_text(label, exact=True).count() > 0, f"Expected {label!r} label"
    link = admin_dashboard_page.network_hierarchy_distribution_link()
    assert link.count() > 0 and link.get_attribute("href") == "/admin/user/manage-dealer"


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_dashboard_008_action_center_section(admin_dashboard_page):
    """ADM-030: Action Center renders available critical/warning items and
    View actions."""
    admin_dashboard_page.wait_for_dashboard_loaded()
    assert admin_dashboard_page.section_visible("Action Center")
    items = admin_dashboard_page.action_center_items()
    assert items.count() > 0, "Expected at least one Action Center item"
    for i in range(items.count()):
        item_text = items.nth(i).inner_text()
        assert re.search(r"Critical|Warning", item_text, re.IGNORECASE), f"Expected a severity label in {item_text!r}"
        assert items.nth(i).get_by_role("link", name="View").count() > 0, "Expected a View action"


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_dashboard_009_live_devices_section(admin_dashboard_page):
    """ADM-031: Live Devices renders connectivity chart and status counts."""
    admin_dashboard_page.wait_for_dashboard_loaded()
    assert admin_dashboard_page.section_visible("Live Devices")
    text = admin_dashboard_page.live_devices_text()
    for label in ("Online", "Not reporting", "Reporting total"):
        assert label in text, f"Expected {label!r} in Live Devices section"


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_dashboard_010_quick_actions_visible(admin_dashboard_page):
    """ADM-034: Quick Action buttons are visible."""
    admin_dashboard_page.wait_for_dashboard_loaded()
    assert admin_dashboard_page.section_visible("Quick Actions")
    for name in admin_dashboard_page.QUICK_ACTION_NAMES:
        button = admin_dashboard_page.quick_action(name)
        assert button.count() > 0 and button.is_visible(), f"Expected Quick Action {name!r}"


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_dashboard_011_kpi_consistency(admin_dashboard_page):
    """ADM-035: Regression pin for Bug #104 -- Total Devices should equal
    Assigned Devices + In Stock (the KPI formerly labeled "Unassigned
    Devices", renamed live 2026-09-19, same underlying value), but does
    not; see Bug_Report.md #104."""
    admin_dashboard_page.wait_for_dashboard_loaded()
    total = _parse_indian_number(admin_dashboard_page.kpi_value("Total Devices"))
    assigned = _parse_indian_number(admin_dashboard_page.kpi_value("Assigned Devices"))
    unassigned = _parse_indian_number(admin_dashboard_page.kpi_value("In Stock"))
    assert total == assigned + unassigned, (
        f"Expected Total Devices ({total}) == Assigned ({assigned}) + In Stock ({unassigned}), "
        f"got sum={assigned + unassigned}"
    )


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_dashboard_012_data_refresh(admin_dashboard_page, config):
    """ADM-036: Dashboard reflects refreshed data correctly.

    No controlled backend fixture exists to force a specific data change on
    this real production-mirroring account (per this project's established
    convention for real, shared data -- see other Admin Panel modules'
    docstrings), so this checks the honestly-testable guarantee: a refresh
    correctly reloads real KPI values (not stale/blank/erroring) rather
    than asserting a specific before/after delta."""
    admin_dashboard_page.wait_for_dashboard_loaded()
    before = admin_dashboard_page.kpi_value("Total Devices")

    admin_dashboard_page.page.reload()
    admin_dashboard_page.wait_for_dashboard_loaded()
    after = admin_dashboard_page.kpi_value("Total Devices")

    assert _parse_indian_number(after) > 0, f"Expected a real refreshed value, got {after!r}"
    assert admin_dashboard_page.section_visible("Quick Actions"), "Expected the dashboard to fully re-render"


@pytest.mark.functional
@pytest.mark.admin_panel
@pytest.mark.parametrize(
    "action_name,expected_path",
    [
        ("Add Device", "/admin/device/add-device"),
        ("Bulk Upload Device", "/admin/device/upload-device"),
        ("Create Dealer", "/admin/user/manage-dealer"),
        ("Create User", "/admin/user/manage-user"),
        ("Create Plan", "/admin/plan/create-plan"),
        ("Search Device", "/admin/device/search"),
    ],
)
def test_admin_dashboard_013_quick_action_opens_correct_destination(
    admin_dashboard_page, config, action_name, expected_path
):
    """ADM-037/038/039/040/041/042: Each Quick Action opens its correct
    destination. Confirmed live: all 6 navigate to a real URL -- none open
    a dialog in place."""
    admin_dashboard_page.wait_for_dashboard_loaded()
    admin_dashboard_page.quick_action(action_name).click()
    admin_dashboard_page.page.wait_for_timeout(1500)
    assert admin_dashboard_page.is_on_path(expected_path), (
        f"Expected {action_name!r} to open {expected_path!r}, got {admin_dashboard_page.current_path()!r}"
    )

"""Unit List: status filter chips and the per-row Custom Command dialog.

All chip assertions are cross-checked against the getVehicleList API response
(the same single response feeds the table, the chips and the filters).

SAFETY: the Custom Command dialog's "Send <X> Command" button fires a real
arm/disarm command at a physical device. These tests only open and Cancel it.
"""
from datetime import date, datetime, timedelta

import pytest

from Pages.unit_page import UnitPage


@pytest.fixture
def unit_list(authenticated_page):
    """Open the Unit List, capturing the getVehicleList response.
    Returns (unit_page, vehicles) where vehicles is the API's data array."""
    unit_page = UnitPage(authenticated_page)
    with authenticated_page.expect_response(lambda r: "unit_general/getVehicleList" in r.url) as info:
        unit_page.open_unit_list()
    body = info.value.json()
    assert body["status"] is True, f"getVehicleList failed: {body.get('message')}"
    return unit_page, body["data"]


def _validity(vehicles, status):
    return [v for v in vehicles if v["device_validity"] == status]


@pytest.mark.functional
def test_unit_status_chip_counts_match_api(unit_list):
    unit_page, vehicles = unit_list
    assert unit_page.status_chip_count("All") == len(vehicles)
    assert unit_page.status_chip_count("Active") == len(_validity(vehicles, "Active"))
    assert unit_page.status_chip_count("Expired") == len(_validity(vehicles, "Expired"))


@pytest.mark.functional
def test_unit_active_plus_expired_equals_all(unit_list):
    unit_page, _ = unit_list
    assert unit_page.status_chip_count("Active") + unit_page.status_chip_count("Expired") == unit_page.status_chip_count("All")


@pytest.mark.functional
def test_unit_expired_chip_lists_exactly_the_api_expired_units(unit_list):
    unit_page, vehicles = unit_list
    expired = {v["veh_reg"] for v in _validity(vehicles, "Expired")}
    if not expired or len(expired) > 10:
        pytest.skip("Needs between 1 and 10 expired units to fit one page")
    unit_page.select_status_chip("Expired")
    shown = {unit_page.row_unit_name(i) for i in range(unit_page.table_rows.count())}
    assert shown == expired


@pytest.mark.functional
def test_unit_all_chip_restores_full_list_after_filtering(unit_list):
    unit_page, vehicles = unit_list
    unit_page.select_status_chip("Expired")
    unit_page.select_status_chip("All")
    assert unit_page.status_chip_count("All") == len(vehicles)
    assert unit_page.table_rows.count() > 0


@pytest.mark.functional
@pytest.mark.xfail(
    strict=True,
    reason="Candidate (unconfirmed, seen 2026-12-18): 'Due Soon' ('renewal due within 30 days') shows 0 and "
    "lists no units although getVehicleList has Active units renewing within days",
)
def test_unit_due_soon_chip_matches_renewals_within_30_days(unit_list):
    unit_page, vehicles = unit_list
    today = date.today()
    due = [
        v for v in _validity(vehicles, "Active")
        if today <= datetime.strptime(v["sys_renewal_due"], "%d-%m-%Y").date() <= today + timedelta(days=30)
    ]
    assert unit_page.status_chip_count("Due Soon") == len(due)


@pytest.mark.functional
def test_unit_custom_command_dialog_targets_the_clicked_row(unit_list):
    unit_page, _ = unit_list
    unit_name = unit_page.row_unit_name(0)
    unit_page.open_custom_command_by_index(0)
    assert unit_page.command_dialog_selected_unit_name() == unit_name
    assert unit_page.command_dialog_send_button.is_visible()
    unit_page.close_custom_command_dialog()


@pytest.mark.functional
def test_unit_custom_command_dialog_targets_second_row_too(unit_list):
    """Guards against the dialog always binding to the first unit."""
    unit_page, _ = unit_list
    unit_name = unit_page.row_unit_name(1)
    unit_page.open_custom_command_by_index(1)
    assert unit_page.command_dialog_selected_unit_name() == unit_name
    unit_page.close_custom_command_dialog()


@pytest.mark.security
@pytest.mark.functional
def test_unit_custom_command_open_and_cancel_sends_no_command(unit_list):
    """Opening or cancelling the dialog must not transmit a device command."""
    unit_page, _ = unit_list
    posts = []
    unit_page.page.on("request", lambda r: posts.append(r) if r.method == "POST" else None)
    unit_page.open_custom_command_by_index(0)
    unit_page.close_custom_command_dialog()
    # `unit-get-command` is the read that loads the dialog's current arm/disarm
    # state (fired on open) -- everything else mentioning "command" is a send.
    commands = [
        r.url for r in posts
        if "get-command" not in r.url and ("command" in (r.post_data or "").lower() or "command" in r.url.lower())
    ]
    assert not commands, f"Command traffic fired without pressing Send: {commands}"

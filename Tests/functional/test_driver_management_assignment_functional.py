"""Driver Management - vehicle assignment (Assign Vehicle dialog, Remove Driver's effect on an
active assignment), staging, ADAS_TEST account.

Uses vehicle B123456 (service id 128215) rather than the shared qa_vehicle fixture (B123459, used
by the Sessions suite) so these tests never fight another suite over the same vehicle's default
assignment. Any QAAUTO driver found holding it from a previous run is freed first (adopt + unassign)
so each test starts from a known, free state; a non-QAAUTO (real) driver is never touched.
"""
import pytest
from playwright.sync_api import expect

from Utils.driver_api import mask

pytestmark = [pytest.mark.driver_mgmt, pytest.mark.functional]

VEHICLE_REG = "B123456"
VEHICLE_SERVICE_ID = 128215


def _free_vehicle(driver_api):
    """Unassign whatever QAAUTO driver currently holds VEHICLE_SERVICE_ID, if any. Never touches a
    non-QAAUTO (real) driver - if one holds it, the vehicle is left alone and callers should expect
    `vehicle_assigned_driver` to still show that real assignment."""
    resp = driver_api.vehicle_assigned_driver(VEHICLE_SERVICE_ID)
    assignment = (resp.data or {}).get("assignment")
    if not assignment:
        return
    holder_id, holder_name = assignment["driver_id"], assignment["driver_name"]
    if str(holder_name).startswith("QAAUTO"):
        driver_api.adopt(holder_id)
        driver_api.unassign(holder_id, reason="QA regression: freeing the vehicle for a fresh test")


@pytest.fixture
def free_vehicle(driver_api):
    _free_vehicle(driver_api)
    yield {"reg": VEHICLE_REG, "service_id": VEHICLE_SERVICE_ID}
    _free_vehicle(driver_api)


# --------------------------------------------------------------------------------------- BUG: remove leaves assignment
@pytest.mark.functional
def test_remove_driver_leaves_vehicle_assignment_active(driver_mgmt_page, driver_api, qa_driver, free_vehicle):
    """known defect: removing (deactivating) a driver who has an active default vehicle assignment
    does not end that assignment - the vehicle keeps reporting the removed driver as its default
    driver, and the UI still shows the vehicle under the driver's Assigned Unit despite the row
    being Inactive."""
    driver = qa_driver()
    assigned = driver_api.assign(driver["id"], free_vehicle["service_id"])
    assert assigned.status == 200, mask(assigned.body)

    driver_mgmt_page.page.reload()
    driver_mgmt_page.search(driver["name"])
    driver_mgmt_page.open_remove_dialog(driver["name"])
    driver_mgmt_page.confirm_remove()

    detail = driver_api.get(driver["id"])
    assert detail.status == 200, "a driver with assignment history is deactivated, not deleted"
    assert detail.data["status_label"] == "INACTIVE"

    row = driver_mgmt_page.row(driver["name"])
    still_shows_vehicle = row.count() == 1 and free_vehicle["reg"] in row.inner_text()
    still_assigned_on_vehicle = (driver_api.vehicle_assigned_driver(free_vehicle["service_id"]).data or {}).get("assignment", {}).get("driver_id") == driver["id"]

    if still_shows_vehicle and still_assigned_on_vehicle:
        pytest.xfail("known defect: Remove Driver deactivates the driver but leaves their default vehicle assignment active")

    # the bug is fixed: removing/deactivating the driver correctly ended the assignment
    assert not still_assigned_on_vehicle, "the vehicle API still reports the removed driver as its default driver"


# --------------------------------------------------------------------------------------- BUG: raw API wording
@pytest.mark.functional
def test_assign_vehicle_warning_shows_raw_api_wording(driver_mgmt_page, driver_api, qa_driver, free_vehicle):
    """known defect: when a vehicle already has a default driver, the Assign Vehicle dialog's
    Warnings panel shows the literal developer-facing text 'requires replace_existing=true and a
    reason' instead of a plain-language message, and the Assign Vehicle button stays enabled even
    though Reason is empty and a reason would be required to actually replace the assignment."""
    holder = qa_driver()
    assert driver_api.assign(holder["id"], free_vehicle["service_id"]).status == 200

    second = qa_driver()
    driver_mgmt_page.page.reload()
    driver_mgmt_page.search(second["name"])
    driver_mgmt_page.open_assign_vehicle(second["name"])
    driver_mgmt_page.select_vehicle(free_vehicle["reg"])

    warnings = driver_mgmt_page.warnings_text()
    reason_empty_but_enabled = "replace_existing=true" in warnings and driver_mgmt_page.assign_btn.is_enabled() and driver_mgmt_page.assign_reason_input.input_value() == ""
    driver_mgmt_page.close_assign_dialog()  # never finalize the replace - just prove the warning text/button state

    if reason_empty_but_enabled:
        pytest.xfail("known defect: Assign Vehicle warning shows raw API wording ('requires replace_existing=true and a reason') and the button stays enabled without a reason")

    assert "replace_existing" not in warnings, f"warning still contains raw API wording: {warnings!r}"


# --------------------------------------------------------------------------------- functional coverage (no prior coverage)
@pytest.mark.functional
@pytest.mark.smoke
def test_assign_vehicle_with_no_conflict_succeeds(driver_mgmt_page, driver_api, qa_driver, free_vehicle):
    """Assigning a genuinely free vehicle (no existing default driver) succeeds end-to-end: the
    dialog shows the eligible/no-warning state, the UI submit succeeds, and the API agrees
    afterward. Covers a flow with zero prior automated coverage."""
    driver = qa_driver()
    driver_mgmt_page.page.reload()
    driver_mgmt_page.search(driver["name"])
    driver_mgmt_page.open_assign_vehicle(driver["name"])
    driver_mgmt_page.select_vehicle(free_vehicle["reg"])

    expect(driver_mgmt_page.assign_dialog.get_by_text("Eligible for assignment")).to_be_visible()
    assert "Warnings" not in driver_mgmt_page.assign_dialog.inner_text(), "a genuinely free vehicle should show no conflict warning"
    driver_mgmt_page.submit_assign()

    after = driver_api.vehicle_assigned_driver(free_vehicle["service_id"])
    assert after.status == 200 and after.data["assignment"]["driver_id"] == driver["id"], mask(after.body)
    row = driver_mgmt_page.row(driver["name"])
    expect(row).to_contain_text(free_vehicle["reg"])

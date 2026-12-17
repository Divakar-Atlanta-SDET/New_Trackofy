"""Driver Management - Sessions regression set (staging, ADAS_TEST account, vehicle B123459).

Bug tests run the real assertion and only call pytest.xfail() when the OLD/broken behavior is
detected - once a bug is fixed in the app, the same test reports a plain PASS with no file edits
(mirrors the existing pattern in test_driver_management_roles_security.py). No numeric bug-ID
markers are used: CSV row numbers have already shifted twice this engagement from retractions.
"""
import time
from datetime import datetime

import pytest
from playwright.sync_api import expect

from Utils.driver_api import mask

pytestmark = [pytest.mark.driver_mgmt, pytest.mark.functional]


def _field(text: str, label: str) -> str:
    """Value on the line right after `label` in a dialog's inner_text() (same pattern as
    DriverDetailsPage.profile() in Pages/driver_management_page.py)."""
    lines = [line.strip() for line in text.split("\n") if line.strip()]
    return lines[lines.index(label) + 1] if label in lines else ""


def _wait_for_next_minute(max_wait: int = 65):
    """A session's start/end are compared at minute precision (BUG: too coarse) - a correction
    only has a chance to succeed once start and end fall in different minutes."""
    started = time.time()
    first_minute = datetime.now().minute
    while datetime.now().minute == first_minute and time.time() - started < max_wait:
        time.sleep(1)


# ------------------------------------------------------------------------------------- WHO IS DRIVING


@pytest.mark.functional
def test_default_assignment_tab_shows_na_for_a_vehicle_with_a_real_default_driver(driver_sessions_page, driver_api, qa_vehicle):
    assignment = driver_api.vehicle_assigned_driver(qa_vehicle["service_id"])
    if assignment.status != 200 or not assignment.data:
        pytest.skip(f"{qa_vehicle['reg']} currently has no default assignment to compare against")

    dlg = driver_sessions_page.open_who_is_driving()
    result = dlg.default_assignment_lookup(qa_vehicle["reg"])
    dlg.close()

    driver_shown = _field(result, "DRIVER")
    if driver_shown in ("N/A", ""):
        pytest.xfail("known defect: the Default Assignment tab of Who Is Driving? shows N/A for driver/source "
                     "although the vehicle has an active default assignment (confirmed via the API)")
    assert driver_shown not in ("N/A", ""), mask(assignment.body)


@pytest.mark.functional
def test_actual_driver_tab_default_driver_contradicts_its_own_source_field(driver_sessions_page, driver_api, qa_vehicle):
    assignment = driver_api.vehicle_assigned_driver(qa_vehicle["service_id"])
    if assignment.status != 200 or not assignment.data:
        pytest.skip(f"{qa_vehicle['reg']} currently has no default assignment to compare against")

    dlg = driver_sessions_page.open_who_is_driving()
    result = dlg.actual_driver_lookup(qa_vehicle["reg"])
    dlg.close()

    source = _field(result, "SOURCE")
    default_driver = _field(result, "DEFAULT DRIVER")
    if source == "Default Assignment" and default_driver in ("N/A", ""):
        pytest.xfail("known defect: the Actual Driver tab names 'Default Assignment' as the source but shows "
                     "DEFAULT DRIVER N/A for the same lookup - a source cannot exist without its own driver")
    assert default_driver not in ("N/A", "") or source != "Default Assignment"


@pytest.mark.functional
def test_session_details_assignment_match_contradicts_unknown_default_driver(driver_sessions_page, driver_api, qa_driver, qa_vehicle):
    """A fresh session with a QA driver who is NOT the vehicle's default driver: the dialog
    computes some concrete ASSIGNMENT MATCH verdict while claiming the default driver is unknown -
    contradictory regardless of which verdict it picks."""
    driver = qa_driver()
    driver_sessions_page.start_session(driver["name"], qa_vehicle["reg"], reason="QA sessions regression: not the default driver")
    row = driver_sessions_page.row(driver["name"])
    try:
        driver_sessions_page.open_details(row)
        details = driver_sessions_page.details_text()
    finally:
        driver_sessions_page.close_details()
        driver_sessions_page.cancel_session(row, "QA sessions regression: cleanup")

    match = _field(details, "ASSIGNMENT MATCH")
    default_at_start = _field(details, "DEFAULT DRIVER AT START")
    if default_at_start in ("N/A", "") and match not in ("N/A", ""):
        pytest.xfail("known defect: Session Details shows a concrete ASSIGNMENT MATCH verdict "
                     "while DEFAULT DRIVER AT START is N/A - a match cannot exist without a default driver")
    assert default_at_start not in ("N/A", ""), details


# ------------------------------------------------------------------------------------- CANCEL / STATUS DISPLAY


@pytest.mark.functional
def test_cancelled_session_is_still_shown_as_active(driver_sessions_page, driver_api, qa_driver, qa_vehicle):
    driver = qa_driver()
    driver_sessions_page.start_session(driver["name"], qa_vehicle["reg"], reason="QA sessions regression: cancel display")
    row = driver_sessions_page.row(driver["name"])
    driver_sessions_page.cancel_session(row, "QA sessions regression: cancel reason")
    driver_sessions_page.reopen()
    driver_sessions_page.page.wait_for_timeout(1000)

    row = driver_sessions_page.row(driver["name"])
    row_text = row.inner_text()
    end_icon_present = driver_sessions_page._row_icon(row, "End session").count() > 0

    sessions = driver_api.sessions_list(search=driver["name"]).data["items"]
    assert sessions and sessions[0]["status"] == "CANCELLED", mask(sessions)

    if "ACTIVE" in row_text and end_icon_present:
        pytest.xfail("known defect: a cancelled session (API status CANCELLED) is still shown as ACTIVE in the "
                     "row, keeps a running/frozen duration, and still offers the End session icon")
    assert "ACTIVE" not in row_text


# ------------------------------------------------------------------------------------- START SESSION ELIGIBILITY


@pytest.mark.functional
def test_inactive_driver_is_selectable_and_gets_only_a_generic_refusal(driver_sessions_page, driver_api, qa_driver, qa_vehicle):
    driver = qa_driver()
    status = driver_api.set_status(driver["id"], 2, "QA sessions regression: deactivate for eligibility check")
    assert status.status == 200, mask(status.body)
    driver_sessions_page.reopen()

    option = driver_sessions_page.driver_option_in_start_dialog(driver["name"])
    listed = option.count() > 0
    driver_sessions_page.page.keyboard.press("Escape")  # close the still-open Driver dropdown panel first
    driver_sessions_page.page.wait_for_timeout(300)
    driver_sessions_page.close_start_dialog()
    if not listed:
        pytest.skip("inactive driver is no longer listed in Start Session - cannot probe the refusal message")

    message = driver_sessions_page.start_session_expect_refusal(driver["name"], qa_vehicle["reg"], reason="QA sessions regression: inactive driver")
    specific_reason_shown = "INACTIVE" in message.upper()
    if not specific_reason_shown:
        pytest.xfail("known defect: starting a session with an Inactive driver only shows the generic "
                     "'not eligible for this operation' message, not the server's specific Inactive-driver reason")
    assert specific_reason_shown, message


# ------------------------------------------------------------------------------------- CORRECT SESSION


@pytest.mark.functional
def test_correct_session_is_blocked_for_a_same_minute_session(driver_sessions_page, qa_driver, qa_vehicle):
    driver = qa_driver()
    other = qa_driver()
    driver_sessions_page.start_session(driver["name"], qa_vehicle["reg"], reason="QA sessions regression: same-minute")
    row = driver_sessions_page.row(driver["name"])
    driver_sessions_page.end_session(row, reason="QA sessions regression: same-minute end")

    driver_sessions_page.reopen()
    row = driver_sessions_page.row(driver["name"])
    driver_sessions_page.open_correct(row)
    driver_sessions_page.set_correct_driver(other["name"])
    driver_sessions_page.fill_correction_reason("QA sessions regression: same-minute correction reason")
    message = driver_sessions_page.correction_message()
    save_disabled = not driver_sessions_page.save_correction_btn.is_enabled()
    driver_sessions_page.close_correct_dialog()

    if save_disabled and "after session start" in message:
        pytest.xfail("known defect: Correct Session cannot be saved for a session that started and ended in the "
                     "same minute, even when only the driver is being changed (times are compared at minute precision)")
    assert not save_disabled, message


@pytest.mark.functional
def test_change_and_cancel_reasons_and_who_performed_them_are_never_shown(driver_sessions_page, driver_api, qa_driver, qa_vehicle):
    driver = qa_driver()
    other = qa_driver()
    driver_sessions_page.start_session(driver["name"], qa_vehicle["reg"], reason="QA sessions regression: reason A")
    _wait_for_next_minute()
    row = driver_sessions_page.row(driver["name"])
    driver_sessions_page.end_session(row, reason="QA sessions regression: end reason")

    driver_sessions_page.reopen()
    row = driver_sessions_page.row(driver["name"])
    driver_sessions_page.open_correct(row)
    driver_sessions_page.set_correct_driver(other["name"])
    driver_sessions_page.fill_correction_reason("QA sessions regression: reason B")
    if not driver_sessions_page.save_correction_btn.is_enabled():
        driver_sessions_page.close_correct_dialog()
        pytest.skip("the correction wasn't saveable (same-minute precision, see the dedicated test) - cannot check post-correction display")
    driver_sessions_page.save_correction_btn.click()
    driver_sessions_page.wait_for_dialog_to_close("Correct Session")

    driver_sessions_page.reopen()
    row = driver_sessions_page.row(other["name"])
    driver_sessions_page.open_details(row)
    details = driver_sessions_page.details_text()
    driver_sessions_page.close_details()

    change_reason = _field(details, "CHANGE REASON")
    by_line = "By: N/A" in details
    if change_reason == "QA sessions regression: reason A" and by_line:
        pytest.xfail("known defect: CHANGE REASON still shows the session's original start reason after a "
                     "correction, and 'By:' stays N/A for manual start/end actions, although the API returns a user id")
    assert change_reason != "QA sessions regression: reason A" and not by_line, details


# ------------------------------------------------------------------------------------- FUNCTIONAL COVERAGE (no known bug)


@pytest.mark.functional
@pytest.mark.smoke
def test_normal_session_start_and_end_round_trip(driver_sessions_page, driver_api, qa_driver, qa_vehicle):
    driver = qa_driver()
    driver_sessions_page.start_session(driver["name"], qa_vehicle["reg"], reason="QA sessions regression: normal round trip")
    sessions = driver_api.sessions_list(search=driver["name"]).data["items"]
    assert sessions and sessions[0]["status"] == "ACTIVE", mask(sessions)

    row = driver_sessions_page.row(driver["name"])
    driver_sessions_page.end_session(row, reason="QA sessions regression: normal end")
    sessions = driver_api.sessions_list(search=driver["name"]).data["items"]
    assert sessions[0]["status"] == "CLOSED", mask(sessions)

    driver_sessions_page.reopen()
    row = driver_sessions_page.row(driver["name"])
    expect(driver_sessions_page._row_icon(row, "End session")).to_have_count(0)


@pytest.mark.functional
def test_correct_session_succeeds_for_a_normal_different_minute_gap(driver_sessions_page, driver_api, qa_driver, qa_vehicle):
    driver = qa_driver()
    other = qa_driver()
    driver_sessions_page.start_session(driver["name"], qa_vehicle["reg"], reason="QA sessions regression: normal correct")
    _wait_for_next_minute()
    row = driver_sessions_page.row(driver["name"])
    driver_sessions_page.end_session(row, reason="QA sessions regression: normal correct end")

    driver_sessions_page.reopen()
    row = driver_sessions_page.row(driver["name"])
    driver_sessions_page.open_correct(row)
    driver_sessions_page.set_correct_driver(other["name"])
    driver_sessions_page.fill_correction_reason("QA sessions regression: normal correction reason")
    assert driver_sessions_page.save_correction_btn.is_enabled(), driver_sessions_page.correction_message()
    driver_sessions_page.save_correction_btn.click()
    driver_sessions_page.wait_for_dialog_to_close("Correct Session")

    sessions = driver_api.sessions_list(search=other["name"]).data["items"]
    assert sessions and sessions[0]["driver_id"] == other["id"], mask(sessions)

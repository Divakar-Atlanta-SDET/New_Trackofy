"""Driver Management - create / read / update / delete regression set (staging, ADAS_TEST account).

Every test uses a QAAUTO driver it created itself; pre-existing drivers are only ever READ. The UI is the thing under test and the API is
the independent oracle (what the user sees must equal what the server stored). Defects found during exploratory testing are written to
the intended behaviour and marked xfail(strict) until fixed.
"""
import re

import pytest
from playwright.sync_api import expect

from Utils.driver_api import mask

pytestmark = [pytest.mark.driver_mgmt, pytest.mark.crud]


def _stored(driver_api, driver_id: int) -> dict:
    resp = driver_api.get(driver_id)
    assert resp.status == 200, mask(resp.body)
    return resp.data


# ------------------------------------------------------------------------------------------------ READ
@pytest.mark.functional
@pytest.mark.smoke
def test_list_matches_the_server(driver_mgmt_page, driver_api):
    """The list shows exactly the drivers (and the count) the API returns."""
    api_rows = driver_api.list().data
    expect(driver_mgmt_page.record_count).to_contain_text(str(api_rows["meta"]["total"]))
    assert sorted(driver_mgmt_page.visible_names()) == sorted(row["name"] for row in api_rows["items"])


@pytest.mark.functional
def test_list_row_shows_status_and_unit_from_the_server(driver_mgmt_page, driver_api, qa_driver):
    driver = qa_driver()
    driver_mgmt_page.page.reload()
    driver_mgmt_page.search(driver["name"])
    row = driver_mgmt_page.row(driver["name"])
    expect(row).to_have_count(1)
    expect(row).to_contain_text(driver["mobile"])
    expect(row).to_contain_text(driver["dl_no"])
    expect(row).to_contain_text("Not Assigned")
    expect(driver_mgmt_page.row_status_cell(driver["name"])).to_have_text(re.compile(r"Active"))


@pytest.mark.functional
def test_view_driver_details_match_the_server(driver_mgmt_page, qa_driver):
    driver = qa_driver(email="qa.crud@example.com", emergency_contact_no="9000000002")
    driver_mgmt_page.page.reload()
    driver_mgmt_page.search(driver["name"])
    profile = driver_mgmt_page.open_details(driver["name"]).profile()
    assert profile["MOBILE"] == driver["mobile"]
    assert profile["EMAIL"] == driver["email"]
    assert profile["DATE OF BIRTH"] == driver["dob"]
    assert profile["EMERGENCY CONTACT"] == driver["emergency_contact_no"]
    assert profile["ADDRESS"] == driver["address"]


# ---------------------------------------------------------------------------------------------- CREATE
@pytest.mark.functional
@pytest.mark.smoke
def test_create_driver_through_the_form(driver_mgmt_page, driver_api, driver_factory, qa_ui_driver_names):
    data = driver_factory.fields(email="qa.create@example.com", emergency_contact_no="9000000003")
    qa_ui_driver_names.append(data["name"])
    driver_mgmt_page.add_driver(name=data["name"], mobile=data["mobile"], email=data["email"], dob=data["dob"], emergency=data["emergency_contact_no"],
                                address=data["address"], dl_number=data["dl_no"], dl_issued=data["dl_issued"], dl_expiry=data["dl_expiry"])
    stored = driver_api.find_by_name(data["name"])
    assert stored, "the server has no driver with the submitted name"
    detail = _stored(driver_api, stored["id"])
    for field in ("name", "mobile", "email", "dob", "emergency_contact_no", "address", "dl_no", "dl_issued", "dl_expiry"):
        assert detail[field] == data[field], f"{field} stored as {detail[field]!r}, submitted {data[field]!r}"
    assert detail["status_label"] == "ACTIVE" and detail["licence_status"] == "VALID" and detail["current_assignment"] is None
    driver_mgmt_page.search(data["name"])
    expect(driver_mgmt_page.row(data["name"])).to_have_count(1)


@pytest.mark.functional
def test_add_driver_stays_disabled_until_the_form_is_valid(driver_mgmt_page, driver_factory):
    data = driver_factory.fields()
    driver_mgmt_page.open_add_form()
    expect(driver_mgmt_page.create_btn).to_be_disabled()
    driver_mgmt_page.fill_form(name=data["name"], mobile=data["mobile"], dob=data["dob"], address=data["address"])
    expect(driver_mgmt_page.create_btn).to_be_disabled()  # licence section still empty
    driver_mgmt_page.fill_form(dl_number=data["dl_no"], dl_issued=data["dl_issued"], dl_expiry=data["dl_expiry"])
    expect(driver_mgmt_page.create_btn).to_be_enabled()


@pytest.mark.negative
def test_duplicate_licence_number_is_rejected_by_the_server(driver_api, qa_driver):
    first = qa_driver()
    again = driver_api.create(**{k: v for k, v in first.items() if k != "id"} | {"name": first["name"][:-1] + "Z"})
    assert again.status == 409, mask(again.body)


# ---------------------------------------------------------------------------------------------- UPDATE
@pytest.mark.functional
def test_edit_driver_through_the_form(driver_mgmt_page, driver_api, qa_driver):
    driver = qa_driver()
    driver_mgmt_page.page.reload()
    driver_mgmt_page.search(driver["name"])
    driver_mgmt_page.edit_driver(driver["name"], address="QA edited address", emergency="9000000009")
    detail = _stored(driver_api, driver["id"])
    assert detail["address"] == "QA edited address" and detail["emergency_contact_no"] == "9000000009"
    assert detail["updated_at"] is not None
    assert (detail["dl_no"], detail["dl_expiry"], detail["name"]) == (driver["dl_no"], driver["dl_expiry"], driver["name"]), "an edit must not change the licence or name"


@pytest.mark.functional
def test_change_status_to_inactive_needs_a_reason_and_persists(driver_mgmt_page, driver_api, qa_driver):
    driver = qa_driver()
    driver_mgmt_page.page.reload()
    driver_mgmt_page.search(driver["name"])
    driver_mgmt_page.change_status(driver["name"], "Inactive")
    expect(driver_mgmt_page.update_status_btn).to_be_disabled()  # reason is mandatory for Inactive
    driver_mgmt_page.status_reason_input.fill("QA regression: deactivate")
    driver_mgmt_page.submit_status()
    detail = _stored(driver_api, driver["id"])
    assert (detail["status_label"], detail["status_reason"]) == ("INACTIVE", "QA regression: deactivate")
    assert detail["status_changed_at"] is not None
    expect(driver_mgmt_page.row_status_cell(driver["name"])).to_contain_text("Inactive")
    driver_mgmt_page.change_status(driver["name"], "Active")
    driver_mgmt_page.submit_status()
    assert _stored(driver_api, driver["id"])["status_label"] == "ACTIVE"
    expect(driver_mgmt_page.row_status_cell(driver["name"])).to_have_text(re.compile(r"Active"))  # case-sensitive: does not match "Inactive"


# ---------------------------------------------------------------------------------------------- DELETE
@pytest.mark.functional
def test_remove_driver_cancel_keeps_it_and_confirm_deletes_it(driver_mgmt_page, driver_api, qa_driver):
    driver = qa_driver()
    driver_mgmt_page.page.reload()
    driver_mgmt_page.search(driver["name"])
    driver_mgmt_page.open_remove_dialog(driver["name"])
    driver_mgmt_page.cancel_remove()
    assert driver_api.get(driver["id"]).status == 200, "Cancel must not remove the driver"
    driver_mgmt_page.open_remove_dialog(driver["name"])
    driver_mgmt_page.confirm_remove()
    assert driver_api.get(driver["id"]).status == 404, "a driver without history is deleted"
    expect(driver_mgmt_page.row(driver["name"])).to_have_count(0)


# ------------------------------------------------------------------------------- API CONTRACT (all four verbs)
@pytest.mark.functional
@pytest.mark.smoke
def test_driver_api_crud_round_trip(driver_api, driver_factory):
    data = driver_factory.fields()
    created = driver_api.create(**data)
    assert created.status == 201 and created.message == "Driver created successfully", mask(created.body)
    driver_id = created.data["id"]

    assert _stored(driver_api, driver_id)["dl_no"] == data["dl_no"]

    updated = driver_api.update(driver_id, **{**data, "address": "QA api edited address"})
    assert updated.status == 200, mask(updated.body)
    assert _stored(driver_api, driver_id)["address"] == "QA api edited address"

    status = driver_api.set_status(driver_id, 3, "QA api suspend")
    assert status.status == 200 and _stored(driver_api, driver_id)["status_label"] == "SUSPENDED"

    deleted = driver_api.delete(driver_id)
    assert deleted.status == 200 and deleted.data["deleted"] is True
    assert driver_api.get(driver_id).status == 404


@pytest.mark.negative
@pytest.mark.parametrize("override, field", [({"name": "QAAUTO 123"}, "name"), ({"mobile": "12345"}, "mobile"), ({"dl_no": ""}, "dl_no"),
                                             ({"dl_expiry": "2019-01-01"}, "dl_expiry"), ({"dob": "not-a-date"}, "dob")])
def test_create_rejects_invalid_input_with_a_field_error(driver_api, driver_factory, override, field):
    resp = driver_api.create(**driver_factory.fields(**{"name": "QAAUTO Invalid", **override}))
    assert resp.status == 422, mask(resp.body)
    assert field in resp.errors, f"expected an error on {field}, got {list(resp.errors)}"


@pytest.mark.negative
def test_unknown_driver_returns_404(driver_api):
    assert driver_api.get(999999999).status == 404


# ------------------------------------------------------------------------------------------------ SECURITY
@pytest.mark.security
def test_without_a_token_no_data_is_returned_and_nothing_changes(driver_api, qa_driver):
    """Exploratory result 2026-11-26: refused for reads and writes (see the BUG-09 test below for the status code)."""
    driver = qa_driver()
    for method, path, kwargs in (("GET", "drivers", {}), ("GET", f"drivers/{driver['id']}", {}), ("GET", f"drivers/{driver['id']}/licence-document", {}),
                                 ("PATCH", f"drivers/{driver['id']}/status", {"data": {"status": 3, "reason": "sec"}}), ("DELETE", f"drivers/{driver['id']}", {})):
        resp = driver_api.anonymous(method, path, **kwargs)
        body = str(resp.body)
        assert driver["name"] not in body and driver["dl_no"] not in body and "items" not in body, f"{method} {path} leaked data"
    after = _stored(driver_api, driver["id"])
    assert after["status_label"] == "ACTIVE", "an unauthenticated PATCH changed the driver"


@pytest.mark.security
@pytest.mark.known_defect
@pytest.mark.xfail(strict=True, reason="BUG-09: a missing token returns HTTP 200 'You are not authorised to access' instead of 401")
def test_missing_token_returns_401(driver_api):
    assert driver_api.anonymous("GET", "drivers").status == 401


@pytest.mark.security
def test_invalid_token_returns_401(driver_api):
    assert driver_api.anonymous("GET", "drivers", token="not.a.token").status == 401


@pytest.mark.security
def test_another_account_cannot_read_or_change_a_driver(driver_api, main_driver_api, qa_driver):
    driver = qa_driver()
    for method, path, kwargs in (("GET", f"drivers/{driver['id']}", {}), ("GET", f"drivers/{driver['id']}/licence-document", {}),
                                 ("PATCH", f"drivers/{driver['id']}/status", {"data": {"status": 3, "reason": "sec"}}), ("DELETE", f"drivers/{driver['id']}", {})):
        resp = driver_api.anonymous(method, path, token=main_driver_api.token, **kwargs)
        assert resp.status == 404, f"{method} {path} with another account's token returned {resp.status}"
    assert _stored(driver_api, driver["id"])["status_label"] == "ACTIVE"
    assert driver["id"] not in [row["id"] for row in main_driver_api.list().data["items"]]


@pytest.mark.security
@pytest.mark.known_defect
@pytest.mark.xfail(strict=True, reason="Unknown routes / oversized ids return Laravel debug output (exception class, absolute server paths, stack trace)")
def test_errors_do_not_expose_server_internals(driver_api):
    for path in ("nonexistent-route", "drivers/99999999999999999999"):
        body = str(driver_api.anonymous("GET", path, token=driver_api.token).body)
        assert not re.search(r"vendor[\\/]|\.php|Stack trace|\"trace\"|\"exception\"", body), f"{path} exposes internals"

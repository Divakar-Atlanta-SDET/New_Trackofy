"""Driver Management - API bugs beyond the CRUD file's security section (staging, ADAS_TEST account).

Every driver here is QAAUTO-prefixed, created through `driver_api`/`driver_factory` and cleaned up by their
fixtures' own teardown. No pre-existing driver is ever touched.
"""
import pytest

from Utils.driver_api import mask

pytestmark = [pytest.mark.driver_mgmt, pytest.mark.security]


def test_dl_number_format_is_enforced_only_by_the_form(driver_api, driver_factory):
    """The Add Driver form rejects a 2-character DL number; the create API does not."""
    resp = driver_api.create(**driver_factory.fields(dl_no="AB"))
    if resp.status == 201:
        pytest.xfail("known defect: the create API accepts a DL number the Add Driver form would reject (e.g. 'AB')")
    assert resp.status == 422, mask(resp.body)


def test_future_licence_issue_date_is_rejected(driver_api, driver_factory):
    """An issue date years in the future should not produce a VALID licence."""
    resp = driver_api.create(**driver_factory.fields(dl_issued="2099-01-01", dl_expiry="2100-01-01"))
    assert resp.status == 201, mask(resp.body)
    detail = driver_api.get(resp.data["id"])
    assert detail.status == 200, mask(detail.body)
    if detail.data["licence_status"] == "VALID":
        pytest.xfail("known defect: a driving licence issue date in the future is accepted and stored as VALID")
    assert detail.data["licence_status"] != "VALID"


def test_licence_document_is_not_cacheable_by_shared_caches(main_driver_api):
    """A personal identity document must never be served Cache-Control: public.

    No QAAUTO driver created through this suite has a real uploaded document (the multipart
    create() call doesn't carry file bytes) - read-only against the main account's own
    pre-existing driver with a document on file, the same one the original finding used.
    """
    rahul_singh_id = 782
    resp = main_driver_api.get(rahul_singh_id)
    if resp.status != 200:
        pytest.skip(f"driver {rahul_singh_id} not reachable (status {resp.status}) - cannot probe its licence document")
    headers = main_driver_api.response_headers(f"drivers/{rahul_singh_id}/licence-document")
    if headers.get("cache-control", "").strip().lower() == "public":
        pytest.xfail("known defect: the licence document is served with Cache-Control: public instead of private, no-store")
    assert "public" not in headers.get("cache-control", "").lower()


def test_status_boolean_true_is_not_silently_coerced_to_active(driver_api, qa_driver):
    """status: true is treated as 1/ACTIVE by the server's loose typing; status: false is correctly rejected - the asymmetry is the bug."""
    driver = qa_driver()
    deactivated = driver_api.set_status(driver["id"], 2, "reverify: set inactive before fuzzing")
    assert deactivated.status == 200, mask(deactivated.body)

    true_resp = driver_api.set_status_raw(driver["id"], True, "reverify: boolean true")
    false_resp = driver_api.set_status_raw(driver["id"], False, "reverify: boolean false")

    coerced_to_active = true_resp.status == 200 and driver_api.get(driver["id"]).data["status_label"] == "ACTIVE"
    false_rejected = false_resp.status == 422

    if coerced_to_active and false_rejected:
        pytest.xfail("known defect: PATCH status silently accepts the JSON boolean true as ACTIVE while false is correctly rejected")
    assert not coerced_to_active, "status: true must not be silently coerced to ACTIVE"

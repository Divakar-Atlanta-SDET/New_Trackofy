"""Admin Panel Search Device (/admin/device/search). Confirmed live
2026-09-19: a radio group (IMEI / Mobile / Vehicle No) plus one textbox
whose placeholder changes with the mode, and Search/Clear buttons
(disabled until input is entered)."""
import pytest


@pytest.mark.negative
@pytest.mark.admin_panel
def test_admin_device_search_001_by_imei_not_found(admin_device_page, config):
    """ADM-139: Regression pin -- searching by IMEI is confirmed broken.
    Live evidence (2026-09-19): a real, currently-existing device's IMEI
    (976141590752319, Atlanta Cars) returns "No Device Found" -- the same
    device IS correctly found via Vehicle No mode (see
    test_admin_device_search_003), proving the record exists and IMEI
    matching specifically is what's broken, not a bad test value."""
    admin_device_page.open_search_device(config["base_url"])
    admin_device_page.search_device_by("IMEI", "976141590752319")
    assert not admin_device_page.search_device_found_a_result(), (
        "IMEI search now found a result -- this bug may be fixed; update this test to assert the real match"
    )


@pytest.mark.negative
@pytest.mark.admin_panel
def test_admin_device_search_002_by_mobile_not_found(admin_device_page, config):
    """ADM-140: Mobile search is confirmed non-deterministic, not a stable
    "always broken" or "always works" outcome. Live evidence (2026-09-19),
    same identical query (Mobile 8002096736, a real number read directly
    off a live Device Expiry row for UTTAM STEEL / JH04Y9943) across
    repeated independent runs: "not found" 3x, "found" 2x (once in a
    full-suite run, once in this test's own isolated rerun immediately
    after). Not test-order interference -- reproduced both in and out of
    the full suite. Since neither outcome is reliably reproducible,
    asserting either direction would just be a coin flip; honest skip
    rather than a flaky/meaningless assertion, matching this suite's
    established pattern for confirmed non-deterministic behavior (see
    test_admin_tax_011's docstring). See Bug_Report.md #112."""
    admin_device_page.open_search_device(config["base_url"])
    admin_device_page.search_device_by("Mobile", "8002096736")
    pytest.skip(
        "Mobile search result is non-deterministic for this identical, known-real query "
        "(see Bug_Report.md #112) -- not asserted either direction"
    )


@pytest.mark.positive
@pytest.mark.admin_panel
def test_admin_device_search_003_by_vehicle_number_found(admin_device_page, config):
    """ADM-141: Searching by Vehicle Number correctly finds a real,
    known device (unlike IMEI/Mobile -- see the two regression pins
    above), returning its real details (Username/IMEI/Mobile/Email/
    Vehicle Type/Status)."""
    admin_device_page.open_search_device(config["base_url"])
    admin_device_page.search_device_by("Vehicle No", "JH04Y9943")
    assert admin_device_page.search_device_found_a_result(), "Expected a real device to be found by Vehicle No"
    body_text = admin_device_page.page.locator("body").inner_text()
    assert "863070047140156" in body_text, "Expected the known device's real IMEI in the result"


@pytest.mark.negative
@pytest.mark.admin_panel
def test_admin_device_search_004_unknown_identifier_no_error(admin_device_page, config):
    """ADM-142: Searching a genuinely non-existent identifier shows a
    clean no-record state, no crash."""
    admin_device_page.open_search_device(config["base_url"])
    admin_device_page.search_device_by("Vehicle No", "ZZ99XX9999")
    assert not admin_device_page.search_device_found_a_result()
    assert "No Device Found" in admin_device_page.page.locator("body").inner_text()


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_device_search_005_clear_resets_search(admin_device_page, config):
    """ADM-143: Regression pin -- Clear is confirmed to only reset the
    input field, not the displayed result. Live evidence (2026-09-19):
    after searching Vehicle No JH04Y9943 (found) and clicking Clear, the
    input value correctly empties, but the page still shows the same
    device's full result details (IMEI 863070047140156, UTTAM STEEL) --
    the result is never cleared. See Bug_Report.md #110."""
    admin_device_page.open_search_device(config["base_url"])
    admin_device_page.search_device_by("Vehicle No", "JH04Y9943")
    assert admin_device_page.search_device_found_a_result()

    admin_device_page.search_device_clear_button().click()
    admin_device_page.page.wait_for_timeout(500)
    assert admin_device_page.search_device_input().input_value() == "", "Expected the search field cleared"
    assert "863070047140156" in admin_device_page.page.locator("body").inner_text(), (
        "Clear now also clears the previous result -- this bug may be fixed; update this test to assert the reset state"
    )

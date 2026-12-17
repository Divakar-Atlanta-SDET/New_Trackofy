"""Admin Panel Device Bulk Upload (/admin/device/upload-device). Confirmed
live 2026-09-19: User Type/Protocol are unlabeled positional comboboxes;
selecting User Type reveals an additional required owner selector
("Dealer *", or for End User a fuller End User*/Vehicle Type*/Vehicle
Icon* set matching Add Device's own single-step assignment shape) plus a
native file input (accept=".csv") behind a "Choose" button.

Scope note: ADM-108 (upload a valid CSV) and ADM-109/110/111 (malformed
CSV / missing required column / duplicate IMEIs) are NOT covered here --
the "Download Format" button (the only way to get the real expected CSV
schema) is itself broken (see the new bug logged below), so there is no
reliable way to construct a CSV known to match the real expected columns
without guessing, and guessing risks a false-negative "rejected" reading
that's actually just wrong headers, or (worse) an accidental partial
upload of malformed inventory data. ADM-112 (unsupported file type) does
not depend on knowing the schema and is covered."""
import os

import pytest


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_device_bulk_001_page_loads(admin_device_page, config):
    """ADM-106: Bulk upload form and Download Format control load."""
    admin_device_page.open_bulk_upload(config["base_url"])
    assert admin_device_page.bulk_download_format_button().count() == 1
    assert admin_device_page.bulk_upload_button().count() == 1


@pytest.mark.negative
@pytest.mark.admin_panel
def test_admin_device_bulk_002_download_format_is_noop(admin_device_page, config):
    """ADM-107: Regression pin -- same download no-op family as Bug #103
    (export) and its Manage Device counterpart: "Download Format" is
    present, visible, and enabled, but clicking it produces no download
    within 10s."""
    admin_device_page.open_bulk_upload(config["base_url"])
    button = admin_device_page.bulk_download_format_button()
    assert button.is_enabled(), "Expected a real, enabled Download Format button"
    from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
    try:
        with admin_device_page.page.expect_download(timeout=10000):
            button.click()
        pytest.fail("Download Format now produced a real download -- Bug #103's family may be fixed here; update this test")
    except PlaywrightTimeoutError:
        pass  # Expected: confirms the no-op persists.


@pytest.mark.negative
@pytest.mark.admin_panel
def test_admin_device_bulk_003_unsupported_file_type_rejected(admin_device_page, config):
    """ADM-112: A non-CSV file is rejected with a real, visible error
    ("Oops, Wrong Format! We only accept .csv files.") and Upload Device
    stays disabled."""
    admin_device_page.open_bulk_upload(config["base_url"])
    admin_device_page.select_bulk_user_type("End User")
    admin_device_page.select_bulk_protocol()

    tmp_txt = os.path.join(os.environ.get("TEMP", "."), "admin_bulk_upload_wrong_type_test.txt")
    with open(tmp_txt, "w") as f:
        f.write("not a csv file")
    try:
        admin_device_page.bulk_file_input().set_input_files(tmp_txt)
        admin_device_page.page.wait_for_timeout(500)
        assert "We only accept .csv files" in admin_device_page.page.locator("body").inner_text()
        assert not admin_device_page.bulk_upload_button().is_enabled(), (
            "Expected Upload Device to stay disabled after an unsupported file type"
        )
    finally:
        os.remove(tmp_txt)

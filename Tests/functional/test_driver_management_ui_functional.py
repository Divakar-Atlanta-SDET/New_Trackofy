"""Driver Management - UI-quality regression set: Add Driver form validation/accessibility/layout,
search, and a tablet-width layout check. Staging.

Each test runs the real assertion; when it detects the OLD/BROKEN behavior it calls pytest.xfail(...)
with no bug number (CSV row positions have already shifted twice this engagement) so the exact same
test flips to a plain PASS the moment the app is fixed - no file edits needed. See
Tests/functional/test_driver_management_roles_security.py for the same idiom already in use.
"""
import re

import pytest
from playwright.sync_api import expect

from Pages.driver_management_page import DriverManagementPage
from Pages.login_page import LoginPage

pytestmark = [pytest.mark.driver_mgmt, pytest.mark.functional]


# ----------------------------------------------------------------- Add Driver form (main account)
@pytest.mark.negative
def test_add_driver_silently_truncates_name_and_email(authenticated_page):
    page = DriverManagementPage(authenticated_page).open()
    page.open_add_form()
    page.name_input.fill("A" * 40)
    page.email_input.fill("qa.long.address.example@testdomain.co.in")  # 44 characters
    if len(page.name_input.input_value()) < 40 or len(page.email_input.input_value()) < 44:
        assert not page.validation_messages(), "a silent truncation with no message is the defect; a message would mean this is fixed"
        pytest.xfail("known defect: Add Driver silently cuts Name at 20 and Email at 30 characters with no counter or message")


@pytest.mark.negative
def test_add_driver_name_rejects_hyphens_apostrophes_accents(authenticated_page):
    page = DriverManagementPage(authenticated_page).open()
    page.open_add_form()
    rejected = []
    for name in ("Ana-Maria", "O'Brien", "José Álvarez"):  # hyphen, apostrophe, accents
        page.name_input.fill(name)
        page.name_input.press("Tab")
        if "Name can contain only alphabets and spaces" in page.validation_messages():
            rejected.append(name)
    if rejected:
        assert page.create_btn.is_disabled()
        pytest.xfail(f"known defect: Driver Name rejects valid names with hyphens, apostrophes or accents ('Name can contain only alphabets and spaces') - rejected: {rejected}")


@pytest.mark.negative
def test_add_driver_future_dob_disables_with_no_message(authenticated_page, driver_factory):
    data = driver_factory.fields()
    page = DriverManagementPage(authenticated_page).open()
    page.open_add_form()
    page.fill_form(name=data["name"], mobile=data["mobile"], address=data["address"], dl_number=data["dl_no"],
                   dl_issued=data["dl_issued"], dl_expiry=data["dl_expiry"], dob=data["dob"])
    expect(page.create_btn).to_be_enabled()
    page.dob_input.fill("2099-01-01")
    page.dob_input.press("Tab")
    if page.create_btn.is_disabled():
        assert not page.validation_messages(), "a disabled button with no message is the defect; any message would mean this is fixed"
        pytest.xfail("known defect: Add Driver button disables with no message when the date of birth is in the future")


@pytest.mark.functional
def test_search_with_percent_wildcard_does_not_match_everything(authenticated_page):
    page = DriverManagementPage(authenticated_page).open()
    before = page.matching_records()
    page.search("%")
    after = page.matching_records()
    if before > 0 and after == before:
        pytest.xfail("known defect: driver search treats '%' as a SQL LIKE wildcard and returns every driver instead of a literal match")


@pytest.mark.accessibility
def test_address_field_required_without_aria_required(authenticated_page):
    page = DriverManagementPage(authenticated_page).open()
    page.open_add_form()
    assert page.name_input.get_attribute("aria-required") == "true"  # sanity: every OTHER required field does this correctly
    if page.address_input.get_attribute("aria-required") != "true":
        page.fill_form(name="QA Driver", mobile="9000000001", dl_number="QADL000098",
                        dl_issued="2020-01-01", dl_expiry="2030-01-01", dob="1990-01-15")
        expect(page.create_btn).to_be_disabled()  # Address alone left empty - still functionally required
        pytest.xfail("known defect: Address is functionally required but, unlike every other required field, has no aria-required attribute")


@pytest.mark.negative
def test_empty_licence_file_accepted_and_server_error_names_raw_field(driver_mgmt_page, driver_api, driver_factory, qa_ui_driver_names, tmp_path):
    data = driver_factory.fields()
    qa_ui_driver_names.append(data["name"])
    empty_file = tmp_path / "qa_empty.png"
    empty_file.write_bytes(b"")

    page = driver_mgmt_page
    page.open_add_form()
    page.fill_form(name=data["name"], mobile=data["mobile"], address=data["address"], dl_number=data["dl_no"],
                   dl_issued=data["dl_issued"], dl_expiry=data["dl_expiry"], dob=data["dob"])
    page.dialog.locator("input[type=file]").set_input_files(str(empty_file))
    expect(page.dialog.get_by_text(re.compile(r"qa_empty\.png", re.I))).to_be_visible()
    expect(page.create_btn).to_be_enabled()
    page.create_btn.click()
    page.page.wait_for_timeout(2000)
    if "dl_copy" in page.page.locator("body").inner_text():
        pytest.xfail("known defect: an empty licence file is accepted by the form, and the server's rejection names the raw internal field 'dl_copy' instead of a readable label")


# --------------------------------------------------------------- dialogs / layout (ADAS account)
@pytest.mark.accessibility
def test_escape_key_dialog_consistency(driver_mgmt_page):
    page = driver_mgmt_page
    page.open_add_form()
    page.page.keyboard.press("Escape")
    add_driver_closed_on_escape = not page.dialog.is_visible()
    if not add_driver_closed_on_escape:
        page.dialog.get_by_role("button", name="Cancel").click()
        expect(page.dialog).to_be_hidden()

    first_row_name = page.visible_names()[0]
    page.row(first_row_name).get_by_role("button", name="Driver actions").click()
    # the row menu's own items (not .cdk-overlay-container, which stays in the DOM as an empty
    # wrapper even with nothing open in it - the Material overlay PANE inside it is what disappears)
    menu_item = page.page.get_by_role("button", name="Edit Driver", exact=True)
    expect(menu_item).to_be_visible()
    page.page.keyboard.press("Escape")
    expect(menu_item).to_be_hidden()  # the row menu closing on Escape is not in dispute, always true

    if not add_driver_closed_on_escape:
        pytest.xfail("known defect: Add Driver, Edit Driver and Change Status dialogs do not close on Escape, unlike the row-action menu and Remove Driver's confirmation, which do")


@pytest.mark.responsive
def test_add_driver_required_errors_shift_fields_down(driver_mgmt_page):
    page = driver_mgmt_page
    page.open_add_form()
    before = page.dob_input.bounding_box()
    page.name_input.click()
    page.name_input.press("Tab")
    page.mobile_input.press("Tab")
    page.email_input.press("Tab")  # matches the bug's own repro: tab through Name, Mobile No, Email
    page.wait_for_texts(["required"])  # deterministic: wait for at least one "required" message to actually render
    page.page.wait_for_timeout(300)  # settle any layout animation after it appears
    after = page.dob_input.bounding_box()
    # the confirmed defect is that the field's position is NOT stable while required-errors appear
    # above it (it was measured moving down at one viewport, and moves here too, just not always
    # straight down - the column layout can also rewrap at this width); any real displacement counts.
    moved = abs(after["y"] - before["y"]) > 3 or abs(after["x"] - before["x"]) > 3
    if moved:
        pytest.xfail(f"known defect: Add Driver form - validation error text shifts fields below it while tabbing through the form (Date of Birth moved from {before} to {after})")


@pytest.mark.responsive
def test_settings_overflow_at_tablet_width(browser, config, adas_credentials):
    context = browser.new_context(base_url=config["base_url"], viewport={"width": 768, "height": 1024})
    page = context.new_page()
    try:
        login = LoginPage(page, config)
        login.open()
        login.login(adas_credentials["username"], adas_credentials["password"])
        page.wait_for_url(re.compile(r"/home/?$"), timeout=30000)

        page.goto("/home")
        page.wait_for_timeout(1500)
        home_overflow = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")

        # force=True: at 768px the overlapping "Applications" toolbar button intercepts a plain
        # click on the Settings link - itself extra evidence of the same nav-bar crowding bug,
        # not a flaw in this check (confirmed live: a real user hits this too, not just Playwright).
        # dispatch_event (not click/force=True): a real mouse click still lands on whatever is
        # topmost at that point - the very overlap this test is about - a synthetic DOM click
        # targets the Settings link directly regardless, which Angular's routerLink still honors.
        page.get_by_role("link", name="Settings", exact=True).dispatch_event("click")
        page.wait_for_timeout(2500)  # client-side routed SPA: no "load" event fires, settle on a timeout like the rest of this codebase does
        expect(page.get_by_role("button", name="Add Driver").first).to_be_visible(timeout=15000)
        dm_overflow = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")

        if dm_overflow > 20 and home_overflow <= 5:
            pytest.xfail(f"known defect: Settings/Driver Management overflows horizontally by ~{dm_overflow}px at 768px tablet width while Home does not ({home_overflow}px)")
    finally:
        context.close()

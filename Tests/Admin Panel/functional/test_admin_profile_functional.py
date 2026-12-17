"""Admin Panel Profile: My Profile display, Update Profile, Update Mobile/
Email, Change Password, and Support. Covers the Critical/High priority
subset of ADM-176..194.

Update Profile edits this account's own real identity/billing data (Name/
PAN/GST/Address) -- unlike Tax/Category/Menu there is no disposable record
to create and delete here, so tests that need a submit-enabled state drive
the form there and Cancel, never actually submitting (same precedent as
Manage Brand/Manage Model). Update Mobile/Email and Change Password are all
OTP-gated ("Send OTP to ..."); this suite verifies those forms load and
their Send OTP control is present/enabled, but cannot complete the flow
end-to-end since the resulting OTP isn't retrievable by an automated
suite."""
import pytest


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_profile_001_open_my_profile(admin_dashboard_page, admin_profile_page):
    """ADM-176: My Profile is reachable via the profile menu and shows the
    account's identity."""
    admin_dashboard_page.profile_menu.open()
    admin_dashboard_page.profile_menu.go_to_my_profile()
    admin_dashboard_page.page.wait_for_timeout(2500)
    assert admin_dashboard_page.page.url.rstrip("/").endswith("/admin/profile")
    assert admin_profile_page.labeled_value("Total Devices") != ""


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_profile_002_overview_kpis_display(admin_profile_page, config):
    """ADM-177: The Overview section's KPIs all show real, non-empty
    values."""
    admin_profile_page.open(config["base_url"])
    for label in ("Total Devices", "Assign Devices", "Unassign Devices", "Total Dealers", "Total End Users", "Plan"):
        value = admin_profile_page.labeled_value(label)
        assert value != "", f"Expected a value for {label!r}"


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_profile_003_contact_information_display(admin_profile_page, config):
    """ADM-178: Contact Information (Mobile/Email/Current Address) is
    displayed."""
    admin_profile_page.open(config["base_url"])
    for label in ("Mobile", "Email", "Current Address"):
        value = admin_profile_page.labeled_value(label)
        assert value != "", f"Expected a value for {label!r}"


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_profile_004_billing_information_display(admin_profile_page, config):
    """ADM-179: Billing & Information (GST/PAN/Billing Address) is
    displayed."""
    admin_profile_page.open(config["base_url"])
    for label in ("GST Number", "Pan Number", "Billing Address"):
        value = admin_profile_page.labeled_value(label)
        assert value != "", f"Expected a value for {label!r}"


@pytest.mark.positive
@pytest.mark.admin_panel
def test_admin_profile_005_update_profile_valid_data(admin_profile_page, config):
    """ADM-182 (Critical): Update Profile's Name field accepts a valid
    edit, driving the form to a real submit-enabled state -- then Cancels
    rather than actually overwriting this account's real identity data
    (there is no disposable copy of "the account" to test against, unlike
    Tax/Category/Menu)."""
    admin_profile_page.open(config["base_url"])
    admin_profile_page.open_update_profile()
    original_name = admin_profile_page.profile_name_input.input_value()
    admin_profile_page.profile_name_input.fill(f"{original_name} ")
    admin_profile_page.page.wait_for_timeout(500)
    assert admin_profile_page.is_update_profile_submit_enabled(), "Expected Update Profile enabled with valid data"
    admin_profile_page.profile_name_input.fill(original_name)
    admin_profile_page.page.wait_for_timeout(300)
    admin_profile_page.close_dialog()


@pytest.mark.negative
@pytest.mark.admin_panel
def test_admin_profile_006_required_name(admin_profile_page, config):
    """ADM-183: Required Name blocks Update Profile until filled."""
    admin_profile_page.open(config["base_url"])
    admin_profile_page.open_update_profile()
    original = admin_profile_page.profile_name_input.input_value()
    admin_profile_page.profile_name_input.fill("")
    admin_profile_page.page.wait_for_timeout(500)
    assert not admin_profile_page.is_update_profile_submit_enabled(), "Expected Update Profile disabled with Name blank"
    admin_profile_page.profile_name_input.fill(original)
    admin_profile_page.page.wait_for_timeout(300)
    admin_profile_page.close_dialog()


@pytest.mark.negative
@pytest.mark.admin_panel
def test_admin_profile_007_required_pan(admin_profile_page, config):
    """ADM-184: Required PAN blocks Update Profile until filled."""
    admin_profile_page.open(config["base_url"])
    admin_profile_page.open_update_profile()
    original = admin_profile_page.profile_pan_input.input_value()
    admin_profile_page.profile_pan_input.fill("")
    admin_profile_page.page.wait_for_timeout(500)
    assert not admin_profile_page.is_update_profile_submit_enabled(), "Expected Update Profile disabled with Pan blank"
    admin_profile_page.profile_pan_input.fill(original)
    admin_profile_page.page.wait_for_timeout(300)
    admin_profile_page.close_dialog()


@pytest.mark.negative
@pytest.mark.admin_panel
def test_admin_profile_008_required_gst(admin_profile_page, config):
    """ADM-185: Required GST blocks Update Profile until filled -- the
    required-field check itself works correctly even though the field's
    initial pre-fill value is confirmed wrong (see the separate regression
    pin below, Bug_Report.md #113)."""
    admin_profile_page.open(config["base_url"])
    admin_profile_page.open_update_profile()
    original = admin_profile_page.profile_gst_input.input_value()
    admin_profile_page.profile_gst_input.fill("")
    admin_profile_page.page.wait_for_timeout(500)
    assert not admin_profile_page.is_update_profile_submit_enabled(), "Expected Update Profile disabled with GST blank"
    admin_profile_page.profile_gst_input.fill(original)
    admin_profile_page.page.wait_for_timeout(300)
    admin_profile_page.close_dialog()


@pytest.mark.negative
@pytest.mark.admin_panel
def test_admin_profile_009_update_profile_form_has_gst_field_bug(admin_profile_page, config):
    """Regression pin for Bug #113 -- the Update Profile form's GST field
    pre-fills with a garbage value (not the account's real GST number),
    and Country renders blank, because the GST input and Country dropdown
    both incorrectly share formcontrolname="country". Confirmed live
    2026-09-21, 2x independent sessions."""
    admin_profile_page.open(config["base_url"])
    real_gst = admin_profile_page.labeled_value("GST Number")
    admin_profile_page.open_update_profile()
    form_gst_value = admin_profile_page.profile_gst_input.input_value()
    admin_profile_page.close_dialog()
    assert form_gst_value != real_gst, (
        f"Update Profile's GST field now matches the real GST ({real_gst!r}) -- "
        "this bug may be fixed; update this test to assert the real match"
    )


@pytest.mark.negative
@pytest.mark.admin_panel
def test_admin_profile_010_required_address(admin_profile_page, config):
    """ADM-186: Required current-address fields block Update Profile."""
    admin_profile_page.open(config["base_url"])
    admin_profile_page.open_update_profile()
    address_input = admin_profile_page.dialog().get_by_placeholder("Enter address")
    original = address_input.input_value()
    address_input.fill("")
    admin_profile_page.page.wait_for_timeout(500)
    assert not admin_profile_page.is_update_profile_submit_enabled(), "Expected Update Profile disabled with Address blank"
    address_input.fill(original)
    admin_profile_page.page.wait_for_timeout(300)
    admin_profile_page.close_dialog()


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_profile_011_update_mobile_form_loads(admin_profile_page, config):
    """ADM-188: Update Mobile opens an OTP-request form for the current
    mobile number."""
    admin_profile_page.open(config["base_url"])
    admin_profile_page.open_update_mobile()
    assert "Update Mobile Number" in admin_profile_page.dialog().inner_text()
    button = admin_profile_page.send_otp_to_mobile_button()
    assert button.count() == 1 and button.is_enabled()
    admin_profile_page.close_dialog()


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_profile_012_update_email_form_loads(admin_profile_page, config):
    """ADM-189: Update Email opens an OTP-request form for the current
    email address."""
    admin_profile_page.open(config["base_url"])
    admin_profile_page.open_update_email()
    assert "Update Email Address" in admin_profile_page.dialog().inner_text()
    button = admin_profile_page.send_otp_to_email_button()
    assert button.count() == 1 and button.is_enabled()
    admin_profile_page.close_dialog()


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_profile_013_change_password_form_loads(admin_dashboard_page, admin_profile_page):
    """ADM-191/192/193: Change Password is OTP-gated ("Receive OTP via
    Email/Mobile"), not a plain current/new-password form -- ADM-192
    (reject incorrect current password) and ADM-193 (confirmation
    mismatch) both assume fields that don't exist in the real flow and
    can't be exercised without completing OTP verification, which this
    suite has no way to receive. Verified instead: the form loads with
    both delivery options, and the working (Mobile) path's Send OTP
    control is enabled. The Email path is confirmed separately broken
    (Bug #114) and pinned in its own test below, not asserted as working
    here."""
    admin_dashboard_page.profile_menu.open()
    admin_dashboard_page.profile_menu.go_to_change_password()
    admin_dashboard_page.page.wait_for_timeout(1200)
    assert admin_profile_page.change_password_email_radio().count() == 1
    assert admin_profile_page.change_password_mobile_radio().count() == 1
    admin_profile_page.change_password_mobile_radio().click()
    # Confirmed live: the button's enabled state after switching delivery
    # method settles inconsistently (500ms and 1000ms flat waits both
    # occasionally still read disabled) -- poll instead of trusting one
    # fixed-delay snapshot.
    button = admin_profile_page.send_otp_button()
    enabled = False
    for _ in range(5):
        admin_profile_page.page.wait_for_timeout(500)
        if button.is_enabled():
            enabled = True
            break
    assert button.count() == 1 and enabled, "Expected Send OTP enabled once a real Mobile number is shown"
    admin_profile_page.close_dialog()


@pytest.mark.negative
@pytest.mark.admin_panel
def test_admin_profile_013b_change_password_email_otp_unavailable(admin_dashboard_page, admin_profile_page):
    """Regression pin for Bug #114 -- Change Password's default-selected
    "Email" OTP option shows "Not available" for this account's real,
    valid email (confirmed present elsewhere: My Profile's Contact
    Information, and Update Email Address's own "Current Email Address"),
    leaving Send OTP disabled and that delivery method unusable."""
    admin_dashboard_page.profile_menu.open()
    admin_dashboard_page.profile_menu.go_to_change_password()
    admin_dashboard_page.page.wait_for_timeout(1200)
    assert admin_profile_page.change_password_email_radio().is_checked(), "Expected Email to be the default-selected option"
    dialog_text = admin_profile_page.dialog().inner_text()
    admin_profile_page.close_dialog()
    assert "Not available" in dialog_text, (
        "Change Password's Email option now shows a real email address -- this bug may be fixed; "
        "update this test to assert the real value and an enabled Send OTP"
    )


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_profile_014_support_link_opens(admin_dashboard_page):
    """ADM-194: Support & Complain opens the real ticket page."""
    admin_dashboard_page.profile_menu.open()
    admin_dashboard_page.profile_menu.go_to_support()
    admin_dashboard_page.page.wait_for_timeout(1200)
    assert admin_dashboard_page.page.url.rstrip("/").endswith("/admin/ticket")


@pytest.mark.negative
@pytest.mark.admin_panel
def test_admin_profile_015_social_channel_links_are_placeholders(admin_profile_page, config):
    """ADM-190: Regression pin for Bug #115 -- all 4 social channel links
    are non-functional placeholders (href="#"), confirmed live 2026-09-21:
    clicking Instagram opens no new tab and causes no navigation."""
    admin_profile_page.open(config["base_url"])
    for name in ("Instagram", "Facebook", "LinkedIn", "Twitter"):
        href = admin_profile_page.social_link(name).get_attribute("href")
        assert href == "#", (
            f"{name} link now points somewhere real ({href!r}) -- this bug may be fixed; "
            "update this test to assert the real destination"
        )

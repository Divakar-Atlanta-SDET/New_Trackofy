"""Admin Panel Plan CRUD (Create Plan / Manage Plan). Confirmed live:

- BillType and Currency labels share the SAME id ("billType") -- a real,
  confirmed accessibility bug that also breaks get_by_label lookups for
  both fields, forcing positional combobox access.
- Selling Amount is a PrimeNG p-inputnumber with duplicate wrapper/inner
  ids (same shape as Tax's Percent field) -- addressed via the inner
  input's accessible name.
- Checking a Payment Type row's checkbox auto-derives its Amount from
  Selling Amount (e.g. 99 -> Monthly 99, Quarterly 297, Half Yearly 594,
  Yearly 1188) -- manually typing into an already-populated amount field
  APPENDS digits rather than replacing them (99 + typed "50" -> "9950").
- Submit only reliably enables once ALL 4 Payment Type rows AND ALL Menu
  List checkboxes (10 in this account's real data) are checked -- a
  single checked row/item leaves it permanently disabled with no
  validation message explaining why (a real discoverability gap).
- Even with Submit enabled, a real end-to-end create was NOT reliably
  observed to reach the server every time (mirroring the same class of
  unreliability found in the Device assign/unassign flow) -- the one
  full create+delete test in this file is skipped rather than risk
  leaving inconsistent real Plan data; see its skip reason."""
import time

import pytest


def _unique_plan_name() -> str:
    return f"AutoPlan{int(time.time() * 1000) % 10_000_000}"


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_plan_001_manage_plan_loads_with_real_data(admin_plan_page, config):
    admin_plan_page.open_manage_plan(config["base_url"])
    admin_plan_page.wait_for_body_pattern(r"Showing \d+ to \d+ of \d+ Plans")
    assert admin_plan_page.rows().count() > 0


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_plan_002_create_plan_page_loads(admin_plan_page, config):
    admin_plan_page.open_create_plan(config["base_url"])
    assert admin_plan_page.submit_button.count() == 1


@pytest.mark.negative
@pytest.mark.admin_panel
def test_admin_plan_003_submit_disabled_with_empty_form(admin_plan_page, config):
    admin_plan_page.open_create_plan(config["base_url"])
    assert not admin_plan_page.is_submit_enabled()


@pytest.mark.positive
@pytest.mark.admin_panel
def test_admin_plan_005_payment_type_amount_auto_derives_from_selling_amount(admin_plan_page, config):
    admin_plan_page.open_create_plan(config["base_url"])
    admin_plan_page.select_combobox_option(admin_plan_page.bill_type_combobox, "Postpaid")
    admin_plan_page.page.wait_for_timeout(500)
    admin_plan_page.selling_amount_input.click()
    admin_plan_page.selling_amount_input.press_sequentially("99", delay=60)
    admin_plan_page.page.wait_for_timeout(500)
    admin_plan_page.check_payment_type_row(0)
    admin_plan_page.page.wait_for_timeout(800)
    monthly_amount = admin_plan_page.page.get_by_role("spinbutton").nth(1)
    assert monthly_amount.input_value() == "99"


@pytest.mark.negative
@pytest.mark.admin_panel
@pytest.mark.security
def test_admin_plan_006_xss_payload_in_plan_name_not_executed(admin_plan_page, config):
    payload = "<script>window.__xss_admin_plan=1</script>"
    admin_plan_page.open_create_plan(config["base_url"])
    admin_plan_page.plan_name_input.fill(f"{_unique_plan_name()}{payload}")
    executed = admin_plan_page.page.evaluate("() => window.__xss_admin_plan === 1")
    assert not executed, "XSS payload executed while typed into Plan Name field"


@pytest.mark.negative
@pytest.mark.admin_panel
def test_admin_plan_007_manage_plan_search_box_present(admin_plan_page, config):
    """Functional smoke only -- this module has no confirmed evidence
    either way on whether Manage Plan's search filters correctly (unlike
    Manage User/Device, not deeply probed given the create-flow's own
    complexity consumed this phase's investigation budget)."""
    admin_plan_page.open_manage_plan(config["base_url"])
    assert admin_plan_page.search_input.count() == 1


@pytest.mark.positive
@pytest.mark.admin_panel
def test_admin_plan_008_minimal_selection_reaches_confirmation_dialog(admin_plan_page, config):
    """Confirmed live (corrected from an earlier false conclusion): the
    real Submit-enablement requirement is just Plan Name/BillType/
    Selling Amount plus ONE Payment Type row and ONE Menu List item --
    not "check every row and every item" as originally believed. Submit
    opens a second confirmation dialog ("Please check your selling
    amount before submitting... Do you want to continue?") whose own
    Submit click is what actually fires POST /api/create-plan and
    creates a REAL, PERMANENT plan (confirmed live: Manage Plan has no
    Edit/Delete action at all -- same gap as Bug #59 for Manage Dealer).

    This test deliberately stops at the confirmation dialog and clicks
    Cancel rather than Submit, to prove the real minimal-selection path
    works end-to-end up to the point of a real, irreversible mutation --
    without adding another permanent row to real production data on
    every test run. The full create+confirm path is proven separately
    (manually verified, real plan_id returned) and is not repeated here
    on every run for that reason."""
    admin_plan_page.open_create_plan(config["base_url"])
    name = _unique_plan_name()
    admin_plan_page.create_plan_minimal(name)
    assert admin_plan_page.is_submit_enabled(), (
        "Expected Submit to enable with just one Payment Type row and one Menu List item checked"
    )
    admin_plan_page.submit_button.click()
    admin_plan_page.page.wait_for_timeout(1000)
    confirm_dialog_text = admin_plan_page.page.locator("body").inner_text()
    assert "Do you want to continue" in confirm_dialog_text
    cancel_btn = admin_plan_page.page.get_by_role("button", name="Cancel")
    cancel_btn.click()
    admin_plan_page.page.wait_for_timeout(1000)
    # Confirm cancelling the confirmation dialog did NOT create a real plan.
    admin_plan_page.open_manage_plan(config["base_url"])
    admin_plan_page.page.wait_for_timeout(1500)
    assert admin_plan_page.row_by_name(name).count() == 0, (
        f"Cancelling the confirmation dialog should not have created plan {name!r}"
    )


@pytest.mark.positive
@pytest.mark.admin_panel
def test_admin_plan_009_select_single_menu_module(admin_plan_page, config):
    """ADM-059: Selecting a module from Menu List marks it selected."""
    admin_plan_page.open_create_plan(config["base_url"])
    assert not admin_plan_page.menu_item_checked(0)
    admin_plan_page.check_menu_item(0)
    assert admin_plan_page.menu_item_checked(0), "Expected the checked Menu item to stay checked"


@pytest.mark.positive
@pytest.mark.admin_panel
def test_admin_plan_010_select_multiple_menu_modules(admin_plan_page, config):
    """ADM-060: Selecting multiple Menu List modules keeps all of them
    selected (confirmed live: no total-cost readout exists anywhere on
    this form to additionally assert on).

    Confirmed live: clicking the SAME position repeatedly (e.g. position 0
    three times) does not reliably add up -- the list reorders after each
    click and the checked count oscillates (1, 2, 1, 2...) as later clicks
    land on whichever item now sits there, sometimes re-unchecking an
    already-checked one. Clicking 3 DISTINCT positions (0, 1, 2) once each
    does NOT hit this -- confirmed a clean, repeatable 1 -> 2 -> 3
    progression across independent runs."""
    admin_plan_page.open_create_plan(config["base_url"])
    checkboxes = admin_plan_page.page.get_by_role("checkbox")
    for pos in (0, 1, 2):
        checkboxes.nth(pos).click()
        admin_plan_page.page.wait_for_timeout(1000)

    checked_count = sum(1 for i in range(checkboxes.count()) if checkboxes.nth(i).is_checked())
    assert checked_count == 3, f"Expected exactly 3 checked Menu items, found {checked_count}"


@pytest.mark.negative
@pytest.mark.admin_panel
def test_admin_plan_011_required_plan_name(admin_plan_page, config):
    """ADM-062: Submit stays disabled with Plan Name left blank."""
    admin_plan_page.open_create_plan(config["base_url"])
    admin_plan_page.select_combobox_option(admin_plan_page.bill_type_combobox, "Postpaid")
    admin_plan_page.page.wait_for_timeout(500)
    admin_plan_page.selling_amount_input.click()
    admin_plan_page.selling_amount_input.press_sequentially("99", delay=60)
    admin_plan_page.page.wait_for_timeout(500)
    admin_plan_page.check_payment_type_row(0)
    admin_plan_page.check_menu_item(0)
    admin_plan_page.page.wait_for_timeout(500)
    assert not admin_plan_page.is_submit_enabled(), "Expected Submit disabled with Plan Name blank"


@pytest.mark.negative
@pytest.mark.admin_panel
def test_admin_plan_012_required_bill_type(admin_plan_page, config):
    """ADM-063: Submit stays disabled with Bill Type left unselected."""
    admin_plan_page.open_create_plan(config["base_url"])
    admin_plan_page.plan_name_input.fill(_unique_plan_name())
    admin_plan_page.selling_amount_input.click()
    admin_plan_page.selling_amount_input.press_sequentially("99", delay=60)
    admin_plan_page.page.wait_for_timeout(500)
    admin_plan_page.check_menu_item(0)
    admin_plan_page.page.wait_for_timeout(500)
    assert not admin_plan_page.is_submit_enabled(), "Expected Submit disabled with Bill Type unselected"


@pytest.mark.negative
@pytest.mark.admin_panel
def test_admin_plan_013_invalid_selling_amount(admin_plan_page, config):
    """ADM-064: A negative Selling Amount is rejected (client-side)."""
    admin_plan_page.open_create_plan(config["base_url"])
    admin_plan_page.plan_name_input.fill(_unique_plan_name())
    admin_plan_page.select_combobox_option(admin_plan_page.bill_type_combobox, "Postpaid")
    admin_plan_page.page.wait_for_timeout(500)
    admin_plan_page.selling_amount_input.click()
    admin_plan_page.selling_amount_input.press_sequentially("-50", delay=60)
    admin_plan_page.page.wait_for_timeout(500)
    admin_plan_page.check_menu_item(0)
    admin_plan_page.page.wait_for_timeout(500)
    value = admin_plan_page.selling_amount_input.input_value()
    assert "-" not in value, f"Expected the negative sign to be rejected by the field, got {value!r}"


@pytest.mark.negative
@pytest.mark.admin_panel
def test_admin_plan_014_invalid_payment_amount(admin_plan_page, config):
    """ADM-065: Invalid (negative) Payment Type amount.

    Confirmed live: the amount field auto-derives from Selling Amount
    once its row is checked, but is directly editable after clearing it
    first -- and unlike Tax's Percent field (which refuses non-numeric
    input but not out-of-range numbers, see Bug #105), this field accepts
    a negative value outright with no client-side block at all. Documents
    the real, reproducible behavior rather than asserting a rejection
    that doesn't happen."""
    admin_plan_page.open_create_plan(config["base_url"])
    admin_plan_page.select_combobox_option(admin_plan_page.bill_type_combobox, "Postpaid")
    admin_plan_page.page.wait_for_timeout(500)
    admin_plan_page.selling_amount_input.click()
    admin_plan_page.selling_amount_input.press_sequentially("99", delay=60)
    admin_plan_page.page.wait_for_timeout(500)
    admin_plan_page.check_payment_type_row(0)
    admin_plan_page.page.wait_for_timeout(800)

    amount_input = admin_plan_page.payment_amount_input(0)
    amount_input.click()
    amount_input.fill("")
    amount_input.type("-1", delay=60)
    admin_plan_page.page.wait_for_timeout(300)
    value = amount_input.input_value()
    assert value == "-1", (
        f"Expected the negative payment amount to be accepted as-is (confirmed current behavior), got {value!r} -- "
        "if this now differs, the field's validation may have changed and this test should be revisited"
    )


@pytest.mark.positive
@pytest.mark.admin_panel
def test_admin_plan_015_multiple_payment_types(admin_plan_page, config):
    """ADM-066: Selecting multiple Payment Type rows keeps each one
    checked with its own auto-derived amount."""
    admin_plan_page.open_create_plan(config["base_url"])
    admin_plan_page.select_combobox_option(admin_plan_page.bill_type_combobox, "Postpaid")
    admin_plan_page.page.wait_for_timeout(500)
    admin_plan_page.selling_amount_input.click()
    admin_plan_page.selling_amount_input.press_sequentially("100", delay=60)
    admin_plan_page.page.wait_for_timeout(500)

    for index in (0, 1, 2):
        admin_plan_page.check_payment_type_row(index)
    admin_plan_page.page.wait_for_timeout(800)

    for index in (0, 1, 2):
        checkbox = admin_plan_page.payment_type_table().locator("tbody tr").nth(index).locator("input[type=checkbox]")
        assert checkbox.is_checked(), f"Expected Payment Type row {index} to remain checked"
        amount = admin_plan_page.payment_amount_input(index).input_value()
        assert amount and amount != "0", f"Expected row {index} to have a real derived amount, got {amount!r}"


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_plan_016_search_matches_existing_plan(admin_plan_page, config):
    """ADM-070: Searching an existing plan's exact name returns it."""
    admin_plan_page.open_manage_plan(config["base_url"])
    admin_plan_page.wait_for_body_pattern(r"Showing \d+ to \d+ of \d+ Plans")
    existing_name = admin_plan_page.rows().first.locator("td").nth(1).inner_text().strip()
    admin_plan_page.search(existing_name)
    assert admin_plan_page.row_by_name(existing_name).count() >= 1, f"Expected search for {existing_name!r} to return it"

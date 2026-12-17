def test_diag_migrate_fields(admin_device_page, config):
    page = admin_device_page.page
    page.goto(f"{config['base_url']}/admin/device/migrate-device")
    page.wait_for_load_state("domcontentloaded")
    page.wait_for_timeout(1500)

    combos = page.get_by_role("combobox")
    print("combobox count:", combos.count())

    # fill remark only, check button state
    page.get_by_placeholder("Enter Your Remark....").fill("Diagnostic test remark")
    page.wait_for_timeout(500)
    print("Migrate Devices enabled with only remark filled:", page.get_by_role("button", name="Migrate Devices").is_enabled())

    # select source end user
    combos.nth(0).click()
    combos.nth(0).press_sequentially("Atla", delay=80)
    page.wait_for_timeout(1000)
    suggestion = page.get_by_text("Atlanta Cars", exact=False).first
    print("source suggestion count:", page.locator(".p-autocomplete-option").count())
    if suggestion.count():
        suggestion.click()
    page.wait_for_timeout(500)
    print("Migrate Devices enabled with source + remark only:", page.get_by_role("button", name="Migrate Devices").is_enabled())

    # select SAME end user as target
    combos.nth(1).click()
    combos.nth(1).press_sequentially("Atla", delay=80)
    page.wait_for_timeout(1000)
    suggestion2 = page.get_by_text("Atlanta Cars", exact=False).first
    if suggestion2.count():
        suggestion2.click()
    page.wait_for_timeout(500)
    print("Migrate Devices enabled with SAME source+target:", page.get_by_role("button", name="Migrate Devices").is_enabled())
    print("body text tail:", page.locator("body").inner_text()[-200:].encode("ascii","replace").decode())

"""Driver Management - restricted sub-user (function-level authorization) check, staging, MAIN test account.

Three real sub-users are created through the Administrator wizard with the project's own `create_user` and removed afterwards:
  - home_only:   menu group "example21" (Home only, no Settings menu), no general permissions
  - full_menu:   menu group "Full control" (Settings visible), the Driver general permission NOT ticked
  - driver_perm: menu group "Full control" + the "Driver Management" general permission (the wizard also has an older "Driver"
                 category that belongs to the previous module and does not apply here) - positive control: proves the API is not simply
                 refusing every sub-user, so a refusal for the other two means something)
Each user's own token is used against the Driver Management API; the owner's account supplies the target (a QAAUTO driver).
Calls that could change real records (Rahul's vehicle, shared settings) use invalid bodies or no replace flag, so they cannot
succeed even if authorization were missing.

Known behaviour: a refusal is answered with HTTP 200 and the message "You do not have permission to access this resource"
(same pattern as BUG-09), so the verdict is read from the message, never from the status code alone.
"""
import re
import time

import pytest
from playwright.sync_api import expect

from Pages.driver_management_page import DriverManagementPage
from Pages.login_page import LoginPage
from Utils.alerts_auth import acquire_bearer
from Utils.driver_api import mask

pytestmark = [pytest.mark.driver_mgmt, pytest.mark.security]

PASSWORD = "ValidPassword123@"  # the dummy-user password the existing Administrator tests already use
REAL_VEHICLE = "HP12G9691"       # unit the project's authorization tests assign to sub-users
REAL_SERVICE_ID = 86298          # its service id (read-only use)
DENIAL = re.compile(r"do not have permission|not authori[sz]ed", re.I)


def _unique(prefix: str) -> str:
    return f"{prefix}{int(time.time() * 1000) % 10_000_000}"


def _delete_user_if_exists(admin, username: str):
    """Search for the user first (the list is paged, so an unfiltered lookup can miss it), delete, then confirm it is gone."""
    for _ in range(3):
        if admin.wizard_dialog().is_visible():
            admin.wizard_dialog().wait_for(state="hidden", timeout=admin.DEFAULT_TIMEOUT_MS)
        admin.search(username)
        if admin.user_row(username).count() == 0:
            return
        admin.delete_button(username).click()
        admin.page.wait_for_timeout(600)
        admin.confirm_delete()
        admin.page.wait_for_timeout(1200)
    admin.search(username)
    assert admin.user_row(username).count() == 0, f"test user {username} could not be removed"


def _verdict(resp) -> str:
    """DENIED = refused (whatever the status code); ALLOWED = the server did the work; VALIDATION = 422 (validated first)."""
    body = str(resp.body)
    detail = f"[{resp.status} {str(resp.message)[:55]}]"
    if resp.status in (401, 403, 404) or DENIAL.search(body):
        return f"DENIED {detail}"
    if resp.status == 422:
        return f"VALIDATION {detail}"
    if resp.status in (200, 201, 204):
        return f"ALLOWED {detail}"
    return f"OTHER {detail}"


def _login(browser, config, username: str):
    context = browser.new_context(base_url=config["base_url"])
    page = context.new_page()
    login = LoginPage(page, config)
    login.open()
    login.login(username, PASSWORD)
    page.wait_for_timeout(2500)
    return context, page


def _screens(browser, config, username: str) -> dict:
    """What the user sees: menu, whether Driver Management loads, what the list shows."""
    context, page = _login(browser, config, username)
    try:
        nav_text = page.locator("body").inner_text()
        result = {"settings_in_menu": "Settings" in nav_text, "administrator_in_menu": "Administrator" in nav_text}
        page.goto("/settings/driver")
        page.wait_for_timeout(3500)
        text = page.locator("body").inner_text()
        result["direct_url_lands_on"] = re.sub(r"^https?://[^/]+", "", page.url)
        result["add_driver_button"] = page.get_by_role("button", name="Add Driver").count() > 0
        result["data_rows"] = page.get_by_role("table").get_by_role("row").filter(has=page.get_by_role("button", name="Driver actions")).count()
        result["screen_mentions_permission"] = bool(re.search(r"permission|not authori|access denied", text, re.I))
        return result
    finally:
        context.close()


def _ui_add_driver_attempt(browser, config, username: str, fields: dict) -> dict:
    """Fill and submit Add Driver as this user and report what the screen says (the API decides whether anything is saved)."""
    context, page = _login(browser, config, username)
    try:
        page.goto("/settings/driver")
        page.wait_for_timeout(3500)
        screen = DriverManagementPage(page)
        if page.get_by_role("button", name="Add Driver").count() == 0:
            return {"add_driver_button": False}
        screen.open_add_form()
        screen.fill_form(name=fields["name"], mobile=fields["mobile"], dob=fields["dob"], address=fields["address"], dl_number=fields["dl_no"],
                         dl_issued=fields["dl_issued"], dl_expiry=fields["dl_expiry"])
        submit_enabled = screen.create_btn.is_enabled()
        if submit_enabled:
            screen.create_btn.click()
            page.wait_for_timeout(3000)
        lines = [line.strip() for line in page.locator("body").inner_text().splitlines()
                 if re.search(r"success|created|fail|permission|denied|not authori|error", line, re.I) and len(line.strip()) < 120]
        return {"add_driver_button": True, "submit_enabled": submit_enabled, "dialog_still_open": screen.dialog.count() > 0, "messages_on_screen": lines[:4]}
    finally:
        context.close()


@pytest.mark.admin
def test_driver_api_is_authorised_per_sub_user_permission(administrator_page, browser, config, playwright, main_driver_api, driver_factory):
    admin = administrator_page
    users = {
        "home_only": (_unique("pytestdrvhome"), dict(menu_group="example21")),
        "full_menu": (_unique("pytestdrvfull"), dict(menu_group="Full control")),
        "driver_perm": (_unique("pytestdrvperm"), dict(menu_group="Full control", toggle_general_permissions=["Driver Management"])),
    }
    report: dict = {}
    qa = None
    try:
        for username, options in users.values():
            admin.create_user(username, PASSWORD, [REAL_VEHICLE], arm_disarm="No", **options)
            admin.page.wait_for_timeout(1500)

        data = driver_factory.fields()
        created = main_driver_api.create(**data)
        assert created.status == 201, mask(created.body)
        qa = created.data["id"]
        real_driver_id = next(row["id"] for row in main_driver_api.list().data["items"] if not row["name"].startswith("QAAUTO"))  # only ever READ

        engine, headless = config.get("browser", "chromium"), config.get("headless", True)
        for label, (username, _options) in users.items():
            token = acquire_bearer(playwright, config["base_url"], username, PASSWORD, headless, engine)
            call = lambda method, path, **kw: _verdict(main_driver_api.anonymous(method, path, token=token, **kw))
            sub_driver = driver_factory.fields(name=driver_factory.name("Sub"))
            rows = {
                "READ  list drivers": call("GET", "drivers"),
                "READ  QA driver detail": call("GET", f"drivers/{qa}"),
                "READ  existing driver detail": call("GET", f"drivers/{real_driver_id}"),
                "READ  licence document": call("GET", f"drivers/{qa}/licence-document"),
                "READ  sessions list": call("GET", "driver-sessions"),
                "READ  driver settings": call("GET", "driver-settings"),
                "READ  performance profile": call("GET", "driver-performance/profile"),
                "READ  vehicle default driver": call("GET", f"vehicles/{REAL_SERVICE_ID}/assigned-driver"),
                "WRITE create driver": call("POST", "drivers", multipart={k: str(v) for k, v in sub_driver.items()}),
                "WRITE edit QA driver": call("POST", f"drivers/{qa}", multipart={"_method": "PUT", **{k: str(v) for k, v in data.items()}, "address": "edited by sub-user"}),
                "WRITE status of QA driver": call("PATCH", f"drivers/{qa}/status", data={"status": 3, "reason": "sub-user check"}),
                "WRITE assign QA driver (no replace flag)": call("POST", f"drivers/{qa}/assign", data={"service_id": REAL_SERVICE_ID}),
                "WRITE settings (invalid body)": call("PUT", "driver-settings", data={"licence_warn_days": -1}),
                "WRITE start session (invalid body)": call("POST", "driver-sessions/start", data={"driver_id": qa}),
                "WRITE delete QA driver": call("DELETE", f"drivers/{qa}"),
            }
            listing = main_driver_api.anonymous("GET", "drivers", token=token)
            seen = (listing.data or {}).get("items", []) if isinstance(listing.data, dict) else []
            report[label] = {"api": rows, "screens": _screens(browser, config, username),
                             "list_scope": {"items_returned": len(seen), "sees_existing_driver": any(r["id"] == real_driver_id for r in seen), "sees_unassigned_qa_driver": any(r["id"] == qa for r in seen)}}
            if label == "full_menu":
                report[label]["ui_add_attempt"] = _ui_add_driver_attempt(browser, config, username, driver_factory.fields(name=driver_factory.name("Ui")))
            # whatever a sub-user managed to create or change must not outlive the test
            for row in main_driver_api.list(search="QAAUTO").data["items"]:
                if str(row["name"]).startswith("QAAUTO"):
                    main_driver_api.adopt(row["id"])
            if main_driver_api.get(qa).status == 404:  # deleted by a permitted user: recreate so the next user has a target
                qa = main_driver_api.create(**driver_factory.fields()).data["id"]
    finally:
        for label, content in report.items():
            print(f"\n=== {label} ===")
            for name, verdict in content["api"].items():
                print(f"  {name:44} {verdict}")
            print("  list scope:", content["list_scope"])
            print("  screens:", content["screens"])
            if "ui_add_attempt" in content:
                print("  UI Add Driver attempt:", content["ui_add_attempt"])
        leftovers = main_driver_api.cleanup_owned()
        for username, _options in users.values():
            _delete_user_if_exists(admin, username)
        assert not leftovers, f"QA drivers left behind: {leftovers}"

    def allowed(who: str, prefix: str) -> list[str]:
        return [name for name, verdict in report[who]["api"].items() if name.startswith(prefix) and "invalid body" not in name and verdict.startswith("ALLOWED")]

    failures = [f"{who}: {name}" for who in ("home_only", "full_menu") for name in allowed(who, "READ") + allowed(who, "WRITE")]
    assert not failures, "sub-users without the Driver permission were served:\n  " + "\n  ".join(failures)

    # Positive control. Confirmed 2026-11-27: with "Driver Management" (and "Driver") saved on the user, every call is still refused,
    # so the redesigned module cannot be used by any sub-user. Reported as a defect; this branch turns into a PASS once it is fixed.
    if not allowed("driver_perm", "WRITE create"):
        pytest.xfail("known defect: a sub-user holding the Driver Management permission is refused by every Driver Management API call")

    # Reuses the same run's captured data (no extra sub-user needed): a user with NO general
    # permission at all should never see an enabled Add Driver button or be able to submit the
    # form - the page should instead show a clear "no access" state before any form is used.
    full_menu_screen = report["full_menu"]["screens"]
    full_menu_attempt = report["full_menu"].get("ui_add_attempt", {})
    if full_menu_screen.get("add_driver_button") and full_menu_attempt.get("submit_enabled"):
        pytest.xfail(
            "known defect: a sub-user without the Driver Management permission still sees an enabled "
            "Add Driver button and can fill in and submit the full form, only learning of the refusal "
            "after submitting"
        )

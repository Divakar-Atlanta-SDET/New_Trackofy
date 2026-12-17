"""Standalone maintenance script (not a pytest test) that scans for, and
optionally deletes, leftover records matching this framework's
established automated-test naming prefixes -- across both the Admin
Panel and the main Trackofy app.

WHY THIS EXISTS: every test in this suite is written to clean up after
itself (create -> assert -> delete, usually in a try/finally). Leftovers
only happen when a test crashes before reaching its own cleanup, or from
ad-hoc manual/diagnostic scripts run outside the test suite (both have
happened during this engagement -- see Bug_Report.md's Configuration
batch notes). This script is a safety net for that, not a replacement
for each test's own cleanup.

SAFE BY DEFAULT:
- Dry run (report only, deletes nothing) unless --apply is passed.
- Hard-excludes this framework's own real, load-bearing test accounts by
  exact name/email (see EXCLUDED_IDENTIFIERS below) -- a prefix match
  never overrides this.
- Only *deletes* in modules with a confirmed, real delete action already
  used by this test suite. Modules with no delete action in the app
  itself (Manage Plan, Manage Dealer, Manage Brand, Manage Model) are
  scanned and reported only -- deletion is never attempted there.

Usage:
    python cleanup_automation_test_data.py                  # dry run, all modules
    python cleanup_automation_test_data.py --apply           # actually delete
    python cleanup_automation_test_data.py --apply --module tax,category
    python cleanup_automation_test_data.py --list-modules
"""
import argparse
import os
import re
import sys

from dotenv import load_dotenv
from playwright.sync_api import sync_playwright

load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

from Pages.login_page import LoginPage
from Pages.admin_tax_page import AdminTaxPage
from Pages.admin_configuration_page import AdminConfigurationPage
from Pages.settings_page import SettingsSideMenu
from Pages.driver_page import DriverPage
from Pages.vehicle_group_page import VehicleGroupPage
from Pages.location_control_page import LocationControlPage
from Pages.route_page import RouteManagementPage
from Pages.alert_config_page import GeofenceAlertPage

BASE_URL = "https://staging.trackofy.com"

# Never touch these, even if a prefix would otherwise match. These are
# this framework's own real, load-bearing test accounts, not disposable
# test-data traces.
EXCLUDED_IDENTIFIERS = {
    "amit@atlantasys.com",
    "asinha@atlantasys.com",
    "atlanta systems",
    "atlanta system pvt ltd",
}


def _is_excluded(text: str) -> bool:
    lowered = text.lower()
    return any(excluded in lowered for excluded in EXCLUDED_IDENTIFIERS)


def _extract_matches(rows_locator, prefix: str) -> list[str]:
    """Reads every visible matching row's full name token, skipping
    anything that hits the exclusion list.

    Confirmed live: Admin Panel names are one continuous token (prefix +
    trailing alnum/underscore, e.g. "AutoTax1234567"), but the main app's
    Settings modules (Driver/Vehicle Group/Location Control/Route) all
    generate names as "{prefix} {LETTERSUFFIX}" -- prefix, a literal
    space, then a 6-letter suffix (see each test file's own
    _unique_name() helper; Name-field validation there is
    alphabets-and-spaces only, no digits). A digit/word-only regex
    truncates at that space and collapses every distinct name down to
    the bare prefix -- confirmed live this happened for Route (4 real,
    distinct routes all extracted as the identical string "AutoRoute"),
    which would have made --apply target the wrong/ambiguous rows.
    Matching an optional " WORD" suffix avoids that."""
    names = []
    for i in range(rows_locator.count()):
        text = rows_locator.nth(i).inner_text()
        if _is_excluded(text):
            continue
        m = re.search(rf"{re.escape(prefix)}[\w]*(?: [A-Za-z]+)?", text)
        if m:
            names.append(m.group(0))
    return names


class Report:
    def __init__(self):
        self.entries = []

    def add(self, module: str, name: str, action: str, detail: str = ""):
        self.entries.append((module, name, action, detail))

    def print_summary(self):
        if not self.entries:
            print("\nNo matching automation-test-data traces found anywhere scanned.")
            return
        print(f"\n{'=' * 70}\nSUMMARY ({len(self.entries)} item(s))\n{'=' * 70}")
        for module, name, action, detail in self.entries:
            line = f"[{module}] {name} -- {action}"
            if detail:
                line += f" ({detail})"
            print(line)


# ------------------------------------------------------------- Admin Panel modules

def cleanup_admin_tax(page, prefix: str, apply: bool, report: Report):
    tax_page = AdminTaxPage(page)
    tax_page.open(BASE_URL)
    tax_page.table.search(prefix)
    page.wait_for_timeout(1500)
    names = _extract_matches(tax_page.table.rows, prefix)
    for name in names:
        if not apply:
            report.add("Tax", name, "would delete (dry run)")
            continue
        tax_page.table.clear()
        tax_page.table.search(name)
        page.wait_for_timeout(800)
        row = tax_page.row_by_name(name)
        if row.count() == 0:
            report.add("Tax", name, "skipped", "no longer present")
            continue
        tax_page.delete_icon(row).click()
        page.wait_for_timeout(500)
        tax_page.confirm_delete()
        tax_page.wait_for_text_absent(name)
        report.add("Tax", name, "deleted")


def cleanup_admin_category(page, prefix: str, apply: bool, report: Report):
    cfg = AdminConfigurationPage(page)
    cfg.open_documentation(BASE_URL)
    cfg.category_table.search(prefix)
    page.wait_for_timeout(1500)
    names = _extract_matches(cfg.category_table.rows, prefix)
    for name in names:
        if not apply:
            report.add("Category", name, "would delete (dry run)")
            continue
        cfg.category_table.clear()
        cfg.category_table.search(name)
        page.wait_for_timeout(800)
        row = cfg.row_by_category_name(name)
        if row.count() == 0:
            report.add("Category", name, "skipped", "no longer present")
            continue
        cfg.delete_category_icon(row).click()
        page.wait_for_timeout(1200)
        # A category with subcategories shows one checkbox per tree item --
        # select all of them (parent + every child) so the whole tree goes
        # together, same fix already established for this dialog.
        dlg = cfg.dialog()
        checkboxes = dlg.get_by_role("checkbox")
        for i in range(checkboxes.count()):
            checkboxes.nth(i).click()
            page.wait_for_timeout(300)
        confirm_btn = dlg.get_by_role("button").last
        if confirm_btn.is_enabled():
            confirm_btn.click()
            page.wait_for_timeout(2000)
            report.add("Category", name, "deleted")
        else:
            report.add("Category", name, "FAILED", "confirm button stayed disabled")
            if page.get_by_role("dialog").count() > 0:
                page.keyboard.press("Escape")
                page.wait_for_timeout(500)


def cleanup_admin_menu(page, prefix: str, apply: bool, report: Report):
    cfg = AdminConfigurationPage(page)
    cfg.open_menu_list(BASE_URL)
    cfg.menu_table.search(prefix)
    page.wait_for_timeout(1500)
    names = _extract_matches(cfg.menu_table.rows, prefix)
    for name in names:
        if not apply:
            report.add("Menu", name, "would delete (dry run)")
            continue
        cfg.menu_table.clear()
        cfg.menu_table.search(name)
        page.wait_for_timeout(800)
        row = cfg.row_by_menu_name(name)
        if row.count() == 0:
            report.add("Menu", name, "skipped", "no longer present")
            continue
        cfg.confirm_delete_menu(row, name)
        report.add("Menu", name, "deleted")


ADMIN_MODULES = {
    "tax": ("Tax", "AutoTax", cleanup_admin_tax),
    "category": ("Category", "AutoConfig", cleanup_admin_category),
    "menu": ("Menu", "AutoConfig", cleanup_admin_menu),
}


# ------------------------------------------------------------- Main app modules

def cleanup_driver(page, prefix: str, apply: bool, report: Report):
    menu = SettingsSideMenu(page)
    menu.open_driver()
    driver_page = DriverPage(page)
    driver_page.search_and_wait(prefix)
    names = _extract_matches(driver_page.table.locator("tbody tr"), prefix)
    for name in names:
        if not apply:
            report.add("Driver", name, "would delete (dry run)")
            continue
        driver_page.clear_search_and_wait()
        driver_page.search_and_wait(name)
        if driver_page.row_containing(name).count() == 0:
            report.add("Driver", name, "skipped", "no longer present")
            continue
        driver_page.delete_driver(name)
        report.add("Driver", name, "deleted")


def cleanup_vehicle_group(page, prefix: str, apply: bool, report: Report):
    menu = SettingsSideMenu(page)
    menu.open_vehicle_group()
    group_page = VehicleGroupPage(page)
    group_page.search_and_wait(prefix)
    names = _extract_matches(group_page.table.locator("tbody tr"), prefix)
    for name in names:
        if not apply:
            report.add("Vehicle Group", name, "would delete (dry run)")
            continue
        group_page.clear_search_and_wait()
        group_page.search_and_wait(name)
        if group_page.row_containing(name).count() == 0:
            report.add("Vehicle Group", name, "skipped", "no longer present")
            continue
        group_page.delete_group(name)
        report.add("Vehicle Group", name, "deleted")


def cleanup_location_control(page, prefix: str, apply: bool, report: Report):
    menu = SettingsSideMenu(page)
    menu.open_location_control()
    loc_page = LocationControlPage(page)
    loc_page.search_and_wait(prefix)
    names = _extract_matches(loc_page.table.locator("tbody tr"), prefix)
    for name in names:
        if not apply:
            report.add("Location Control", name, "would delete (dry run)")
            continue
        loc_page.clear_search_and_wait()
        loc_page.search_and_wait(name)
        if loc_page.row_containing(name).count() == 0:
            report.add("Location Control", name, "skipped", "no longer present")
            continue
        loc_page.delete_location(name)
        report.add("Location Control", name, "deleted")


def cleanup_route(page, prefix: str, apply: bool, report: Report):
    menu = SettingsSideMenu(page)
    menu.open_route_management()
    route_page = RouteManagementPage(page)
    route_page.search_and_wait(prefix)
    names = _extract_matches(route_page.table.locator("tbody tr"), prefix)
    for name in names:
        if not apply:
            report.add("Route", name, "would delete (dry run)")
            continue
        route_page.clear_search_and_wait()
        route_page.search_and_wait(name)
        if route_page.row_containing(name).count() == 0:
            report.add("Route", name, "skipped", "no longer present")
            continue
        route_page.delete_route(name)
        report.add("Route", name, "deleted")


def cleanup_geofence(page, prefix: str, apply: bool, report: Report):
    menu = SettingsSideMenu(page)
    menu.open_alert("Geofence Alert")
    geo_page = GeofenceAlertPage(page)
    geo_page.search_and_wait(prefix)
    names = _extract_matches(geo_page.table.locator("tbody tr"), prefix)
    for name in names:
        if not apply:
            report.add("Geofence Alert", name, "would delete (dry run)")
            continue
        geo_page.clear_search_and_wait()
        geo_page.search_and_wait(name)
        if geo_page.row_containing(name).count() == 0:
            report.add("Geofence Alert", name, "skipped", "no longer present")
            continue
        geo_page.delete_alert(name)
        report.add("Geofence Alert", name, "deleted")


MAIN_APP_MODULES = {
    "driver": ("Driver", "AutoDrv", cleanup_driver),
    "vehicle_group": ("Vehicle Group", "AutoGroup", cleanup_vehicle_group),
    "location_control": ("Location Control", "AutoLoc", cleanup_location_control),
    "route": ("Route", "AutoRoute", cleanup_route),
    "geofence": ("Geofence Alert", "AutoGeofenceTest", cleanup_geofence),
}

# Modules confirmed to have NO delete action anywhere in the app --
# scan-and-report only, deletion is never attempted here even with --apply.
REPORT_ONLY_NOTES = [
    ("Manage Plan (Admin Panel)", "AutoPlan", "no delete action exists on this page (confirmed Batch 4)"),
    ("Manage Dealer (Admin Panel)", "AutoQA", "no delete action exists on this page (confirmed Batch 4)"),
    ("Manage Brand (Admin Panel)", "AutoConfig", "no delete action exists on this page (confirmed Batch 6) -- also, this suite always Cancels before submitting, so none expected"),
    ("Manage Model (Admin Panel)", "AutoConfig", "no delete action exists on this page (confirmed Batch 6) -- also, this suite always Cancels before submitting, so none expected"),
]


def run(selected_modules: list[str], apply: bool):
    report = Report()
    admin_username = os.getenv("ADMIN_TEST_USERNAME")
    admin_password = os.getenv("ADMIN_TEST_PASSWORD")
    main_username = os.getenv("TEST_USERNAME")
    main_password = os.getenv("TEST_PASSWORD")

    admin_to_run = {k: v for k, v in ADMIN_MODULES.items() if k in selected_modules}
    main_to_run = {k: v for k, v in MAIN_APP_MODULES.items() if k in selected_modules}

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)

        if admin_to_run:
            context = browser.new_context(base_url=BASE_URL)
            page = context.new_page()
            login = LoginPage(page, {"base_url": BASE_URL})
            login.open()
            login.login(admin_username, admin_password)
            page.wait_for_timeout(3000)
            for key, (label, prefix, fn) in admin_to_run.items():
                print(f"Scanning Admin Panel > {label} for {prefix!r}...")
                fn(page, prefix, apply, report)
            context.close()

        if main_to_run:
            context = browser.new_context(base_url=BASE_URL)
            page = context.new_page()
            login = LoginPage(page, {"base_url": BASE_URL})
            login.open()
            login.login(main_username, main_password)
            page.wait_for_timeout(3000)
            for key, (label, prefix, fn) in main_to_run.items():
                print(f"Scanning {label} for {prefix!r}...")
                fn(page, prefix, apply, report)
            context.close()

        browser.close()

    report.print_summary()

    if not apply and report.entries:
        print(
            "\nThis was a DRY RUN -- nothing was deleted. "
            "Re-run with --apply to actually delete the items listed above."
        )

    print(f"\nNot scanned by this script (no delete action available -- report only):")
    for module, prefix, note in REPORT_ONLY_NOTES:
        print(f"  [{module}] pattern {prefix!r} -- {note}")


def main():
    all_modules = list(ADMIN_MODULES.keys()) + list(MAIN_APP_MODULES.keys())
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--apply", action="store_true", help="Actually delete matches (default: dry run, report only)")
    parser.add_argument(
        "--module",
        type=str,
        default=None,
        help=f"Comma-separated list of modules to scan (default: all). Choices: {', '.join(all_modules)}",
    )
    parser.add_argument("--list-modules", action="store_true", help="List available module keys and exit")
    args = parser.parse_args()

    if args.list_modules:
        print("Admin Panel modules (delete-capable):", ", ".join(ADMIN_MODULES.keys()))
        print("Main app modules (delete-capable):", ", ".join(MAIN_APP_MODULES.keys()))
        print("Report-only (no delete action in the app):", ", ".join(m for m, _, _ in REPORT_ONLY_NOTES))
        return

    selected = args.module.split(",") if args.module else all_modules
    invalid = [m for m in selected if m not in all_modules]
    if invalid:
        print(f"Unknown module(s): {invalid}. Use --list-modules to see valid choices.")
        sys.exit(1)

    if args.apply:
        print("Running in APPLY mode -- matching records WILL be deleted.\n")
    else:
        print("Running in DRY RUN mode -- nothing will be deleted, report only.\n")

    run(selected, args.apply)


if __name__ == "__main__":
    main()

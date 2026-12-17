import os
import re
import time
from pathlib import Path

import allure
import pytest
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright

from config.settings import load_config
from components.navbar import Navbar
from Pages.login_page import LoginPage
from Pages.forgot_password_page import ForgotPasswordPage
from Pages.unit_page import UnitPage
from Pages.unit_settings_page import UnitSettingsPage
from Pages.tracking_page import TrackingPage
from Pages.settings_page import SettingsSideMenu
from Pages.driver_page import DriverPage
from Pages.driver_performance_page import DriverPerformancePage
from Pages.vehicle_group_page import VehicleGroupPage
from Pages.vehicle_performance_page import VehiclePerformancePage
from Pages.location_control_page import LocationControlPage
from Pages.alert_config_page import AlertConfigPage, GeofenceAlertPage, AisAlertPage
from Pages.route_page import RouteManagementPage
from Pages.trip_management_page import TripManagementPage
from Pages.cost_configuration_page import CostTypesPage
from Pages.reports_page import ReportsPage
from Pages.home_page import HomePage
from Pages.administrator_page import AdministratorPage
from Pages.account_menu_page import AccountMenuPage
from Pages.profile_page import ProfilePage
from Pages.downloads_page import DownloadsPage
from Pages.support_page import SupportPage
from Pages.change_password_page import ChangePasswordPage
from Pages.help_center_page import HelpCenterPage
from Pages.feedback_page import FeedbackPage
from Pages.video_telematics_dashboard_page import VideoTelematicsDashboardPage
from Pages.video_telematics_alert_page import VideoTelematicsAlertPage
from Pages.video_telematics_playback_page import VideoTelematicsPlaybackPage
from Pages.video_telematics_report_page import VideoTelematicsReportPage
from Pages.admin_dashboard_page import AdminDashboardPage
from Pages.admin_user_page import AdminUserPage
from Pages.admin_device_page import AdminDevicePage
from Pages.admin_plan_page import AdminPlanPage
from Pages.admin_tax_page import AdminTaxPage
from Pages.admin_configuration_page import AdminConfigurationPage
from Pages.admin_profile_page import AdminProfilePage
from Pages.can_dashboard_page import CanDashboardPage
from Pages.can_unit_page import CanUnitPage
from Pages.can_trends_page import CanTrendsPage
from Pages.can_report_page import CanReportPage
from Pages.can_alerts_page import CanAlertsPage
from Pages.can_settings_page import CanSettingsPage


load_dotenv()

# Advanced Alerts fixtures + markers (API client, QA-record guard/cleanup) live in their own module.
pytest_plugins = ["Utils.alerts_fixtures", "Utils.driver_fixtures", "Utils.route_fixtures", "Utils.trip_fixtures"]

AUTH_STATE_DIR = Path(__file__).parent / ".auth"
AUTH_STATE_MAX_AGE_SECONDS = 30 * 60


def _track_server_errors(page):
    """Record any 5xx response from an XHR/fetch call so the test fails with
    the response logged, instead of silently continuing past a real API error."""
    errors = []

    def _on_response(response):
        if response.request.resource_type not in ("xhr", "fetch") or response.status < 500:
            return
        try:
            body = response.text()
        except Exception:
            body = "<body unavailable>"
        errors.append(f"{response.request.method} {response.url} -> {response.status}\n{body}")

    page.on("response", _on_response)
    return errors


def _assert_no_server_errors(request, errors):
    if request.node.get_closest_marker("allow_server_error"):
        return
    assert not errors, "Application API returned Internal Server Error during test:\n\n" + "\n\n".join(errors)


@pytest.hookimpl(tryfirst=True, hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """Stash each phase's result on the item so fixture teardowns (which run
    after the test body but can't see its outcome any other way) can tell
    whether the test failed and attach Allure evidence accordingly."""
    outcome = yield
    rep = outcome.get_result()
    setattr(item, f"rep_{rep.when}", rep)


def _attach_failure_evidence(request, page):
    """Best-effort Allure screenshot/URL/console-log attachment for a failed
    test. Called from every page-yielding fixture's teardown, right before
    context.close() -- centralized here so each fixture stays a one-liner
    instead of duplicating capture logic five times."""
    failed = getattr(request.node, "rep_call", None) is not None and request.node.rep_call.failed
    if not failed:
        return
    try:
        allure.attach(page.screenshot(full_page=True), name="failure-screenshot", attachment_type=allure.attachment_type.PNG)
        allure.attach(page.url, name="failure-url", attachment_type=allure.attachment_type.TEXT)
    except Exception:
        pass


class NetworkMonitor:
    def __init__(self, page):
        self.page = page
        self._events = []
        self._enabled = False
        self.page.on("response", self._handle_response)

    def _handle_response(self, response):
        if not self._enabled:
            return
        self._events.append(
            {
                "method": response.request.method,
                "resource_type": response.request.resource_type,
                "status": response.status,
                "url": response.url,
            }
        )

    def start(self):
        self._enabled = True

    def stop(self):
        self._enabled = False

    def clear(self):
        self._events.clear()

    def response_events(self, method=None, status=None, resource_type=None):
        events = self._events
        if method is not None:
            events = [event for event in events if event["method"] == method]
        if status is not None:
            events = [event for event in events if event["status"] == status]
        if resource_type is not None:
            events = [event for event in events if event["resource_type"] == resource_type]
        return events

    def discard_issues(self, method=None, status=None, url_contains=None):
        self._events = [
            event
            for event in self._events
            if not (
                (method is None or event["method"] == method)
                and (status is None or event["status"] == status)
                and (url_contains is None or url_contains in event["url"])
            )
        ]


def pytest_addoption(parser):
    parser.addoption(
        "--env",
        action="store",
        default="staging",
        help="Environment to run tests against",
    )
    parser.addoption(
        "--session-mode",
        action="store",
        choices=["fresh", "single"],
        default="fresh",
        help=(
            "fresh (default): every test logs in via the UI from scratch, matching "
            "current/existing behavior. single: all tests share one cached login "
            "session (one real UI login per worker, reused) -- faster, but less "
            "representative of a real per-user session. Applies to every test via "
            "the `page` and `authenticated_page` fixtures, with no per-test changes "
            "needed."
        ),
    )
    parser.addoption(
        "--browser-engine",
        action="store",
        choices=["chromium", "firefox", "webkit"],
        default=None,
        help=(
            "Playwright engine to launch. Defaults to the environment yaml's "
            "`browser:` key (itself defaulting to chromium) -- previously this key "
            "was declared in every environments/*.yaml but never actually read, so "
            "the suite silently only ever ran on Chromium regardless of config."
        ),
    )


@pytest.fixture(scope="session")
def session_mode(request) -> str:
    return request.config.getoption("--session-mode")


def pytest_configure(config):
    config.addinivalue_line("markers", "functional: functional workflow tests")
    config.addinivalue_line("markers", "positive: positive scenario tests")
    config.addinivalue_line("markers", "negative: negative scenario tests")
    config.addinivalue_line("markers", "edgecase: edge case boundary tests")
    config.addinivalue_line("markers", "reports: reports module tests")
    config.addinivalue_line("markers", "report_generation: report generation tests")
    config.addinivalue_line("markers", "home: home module tests")
    config.addinivalue_line("markers", "admin: administrator module tests")
    config.addinivalue_line("markers", "misc: miscellaneous pages module tests")
    config.addinivalue_line("markers", "video_telematics: video telematics module tests")
    config.addinivalue_line("markers", "admin_panel: admin (back-office SaaS) panel module tests")
    config.addinivalue_line("markers", "can: CAN module tests")
    config.addinivalue_line("markers", "dashboard: dashboard module tests")
    config.addinivalue_line("markers", "smoke: smoke tests")
    config.addinivalue_line("markers", "security: security-focused tests (authz, IDOR, injection, direct-URL access)")
    config.addinivalue_line("markers", "login: login and authentication page tests")
    config.addinivalue_line("markers", "accessibility: accessibility smoke checks")
    config.addinivalue_line("markers", "responsive: responsive-viewport smoke checks")
    config.addinivalue_line(
        "markers", "allow_server_error: test intentionally mocks/triggers a server error, skip the global 5xx check"
    )
    config.addinivalue_line(
        "markers", "slow: run only deliberately (exclude with -m 'not slow') - leaves permanent, non-reversible account state"
    )



@pytest.fixture(scope="session")
def playwright():
    with sync_playwright() as p:
        yield p


@pytest.fixture(scope="session")
def config(request):
    environment = request.config.getoption("--env")

    return load_config(environment)


@pytest.fixture(scope="session")
def browser(request, playwright, config):
    engine_name = request.config.getoption("--browser-engine") or config.get("browser", "chromium")
    engine = getattr(playwright, engine_name)
    browser = engine.launch(
        headless=config["headless"]
    )

    yield browser

    browser.close()


@pytest.fixture
def page(request, browser, config, session_mode):
    from Utils.download_helper import attach_download_handler

    context_kwargs = {"base_url": config["base_url"], "accept_downloads": True}
    if session_mode == "single":
        # Lazily resolve auth_storage_state only in single-session mode, so
        # fresh mode (the default) never pays for the throwaway login that
        # fixture performs on its first use each session.
        auth_storage_state = request.getfixturevalue("auth_storage_state")
        context_kwargs["storage_state"] = str(auth_storage_state)

    context = browser.new_context(**context_kwargs)

    page = context.new_page()
    attach_download_handler(page)
    errors = _track_server_errors(page)

    yield page

    _attach_failure_evidence(request, page)
    context.close()
    _assert_no_server_errors(request, errors)


@pytest.fixture(scope="session")
def auth_storage_state(request, worker_id, playwright, config, credentials):
    """One real UI login per pytest-xdist worker, cached to a worker-specific
    file so tests reuse the session instead of logging in through the UI every
    time. Keyed by worker_id (xdist gives each worker its own process/file, so
    there's no shared-file race -- 'master' when not running under xdist).
    """
    AUTH_STATE_DIR.mkdir(exist_ok=True)
    state_path = AUTH_STATE_DIR / f"state_{worker_id}.json"

    if state_path.exists() and time.time() - state_path.stat().st_mtime < AUTH_STATE_MAX_AGE_SECONDS:
        return state_path

    engine_name = request.config.getoption("--browser-engine") or config.get("browser", "chromium")
    browser = getattr(playwright, engine_name).launch(headless=config["headless"])
    context = browser.new_context(base_url=config["base_url"])
    page = context.new_page()
    login_page = LoginPage(page, config)
    login_page.open()
    login_page.login(credentials["username"], credentials["password"])
    page.wait_for_url(re.compile(rf"{re.escape(config['base_url'])}/home/?$"), timeout=15000)
    context.storage_state(path=str(state_path))
    browser.close()
    return state_path


@pytest.fixture
def authenticated_page(request, browser, config, credentials, session_mode):
    from Utils.download_helper import attach_download_handler

    context_kwargs = {"base_url": config["base_url"], "accept_downloads": True}
    if session_mode == "single":
        auth_storage_state = request.getfixturevalue("auth_storage_state")
        context_kwargs["storage_state"] = str(auth_storage_state)

    context = browser.new_context(**context_kwargs)
    page = context.new_page()
    attach_download_handler(page)
    errors = _track_server_errors(page)

    if session_mode == "fresh":
        # This fixture's contract is "already logged in" -- in fresh mode
        # there's no cached storage_state to provide that, so log in for
        # real here instead of leaving callers to do it themselves.
        login_page = LoginPage(page, config)
        login_page.open()
        login_page.login(credentials["username"], credentials["password"])
        page.wait_for_url(re.compile(rf"{re.escape(config['base_url'])}/home/?$"), timeout=15000)

    yield page

    _attach_failure_evidence(request, page)
    context.close()
    _assert_no_server_errors(request, errors)


@pytest.fixture(scope="session")
def adas_credentials():
    return {
        "username": os.getenv("ADAS_TEST_USERNAME"),
        "password": os.getenv("ADAS_TEST_PASSWORD"),
    }


@pytest.fixture
def vt_authenticated_page(request, browser, config, adas_credentials):
    """Video Telematics tests use a dedicated ADAS account (richer
    Video Telematics data than the main test account, per the user) --
    always a real, fresh UI login, independent of --session-mode's
    cached storage state (which is keyed to the main account)."""
    from Utils.download_helper import attach_download_handler

    context = browser.new_context(base_url=config["base_url"], accept_downloads=True)
    page = context.new_page()
    attach_download_handler(page)
    errors = _track_server_errors(page)

    login_page = LoginPage(page, config)
    login_page.open()
    login_page.login(adas_credentials["username"], adas_credentials["password"])
    page.wait_for_url(re.compile(rf"{re.escape(config['base_url'])}/home/?$"), timeout=15000)

    yield page

    _attach_failure_evidence(request, page)
    context.close()
    _assert_no_server_errors(request, errors)


@pytest.fixture
def unit_settings(authenticated_page):
    """Log in, open the Unit List, and open Settings for the first unit.

    Returns (unit_page, unit_settings_page), both ready to use -- replaces the
    per-file `login_and_open_unit_settings(page, config, credentials)` helper
    duplicated across every Unit test file.
    """
    unit_page = UnitPage(authenticated_page)
    unit_settings_page = UnitSettingsPage(authenticated_page)
    unit_page.open_unit_list()
    unit_page.open_unit_settings_by_index(0)
    unit_settings_page.wait_for_modal_open()
    return unit_page, unit_settings_page


@pytest.fixture
def tracking(authenticated_page):
    """Log in and open the Tracking module, defaulted to the Live Tracking tab.

    Replaces the per-file `login_and_open_tracking(page, config, credentials)`
    helper duplicated across every Tracking test file.
    """
    tracking_page = TrackingPage(authenticated_page)
    tracking_page.open_tracking_page()
    tracking_page.switch_to_live_tracking()
    return tracking_page


@pytest.fixture
def settings_menu(authenticated_page):
    """Log in and open the Settings module. Returns the SettingsSideMenu,
    ready to navigate to any submodule (open_driver(), open_alert(...), etc.).

    Routes through the nav-bar link, not page.goto("/settings") -- confirmed
    live (2026-09-13) that a direct goto to /settings (bare, no sub-path)
    also hits NEW-1 (retest_bug_report.md) and silently bounces to /home,
    same as every other module's direct-URL case.
    """
    menu = SettingsSideMenu(authenticated_page)
    Navbar(authenticated_page).go_to("Settings")
    menu.wait_for_visible(menu.driver_management_btn)
    return menu


@pytest.fixture
def driver_page(settings_menu):
    """Log in, open Settings, and land on the Driver list."""
    settings_menu.open_driver()
    page = DriverPage(settings_menu.page)
    page.wait_for_visible(page.heading)
    # The table body can be present-but-still-empty for a moment while the
    # SPA populates it (confirmed live -- reading rows right after the
    # container becomes visible was flaky), so give it a beat to settle.
    page.page.wait_for_timeout(1000)
    # A raw page.reload() hits NEW-1 (retest_bug_report.md) and bounces to
    # /home -- tests that need a real reload call page.reopen() afterward
    # to recover via the settings nav instead of a second raw reload/goto.
    page.reopen = settings_menu.open_driver
    return page


@pytest.fixture
def driver_performance_page(settings_menu):
    """Log in, open Settings, and land on the Driver Performance list.

    The table can briefly still hold the previous route's content right
    after navigating (confirmed live -- a table read immediately after
    open_driver_performance() occasionally returned Driver's own table),
    so wait for the real table body before handing the page back.
    """
    settings_menu.open_driver_performance()
    page = DriverPerformancePage(settings_menu.page)
    page.wait_for_visible(page.table.locator("tbody"))
    # A 1s wait here was still occasionally flaky (confirmed live -- read
    # the table before Angular finished populating it); this page in
    # particular needs more settle time than Driver's does.
    page.page.wait_for_timeout(3000)
    # See driver_page's reopen comment -- same NEW-1 workaround.
    page.reopen = settings_menu.open_driver_performance

    # Category is a fixed 4-value enum (Poor/Average/Good/Excellent) --
    # "Configure Driver" correctly disables once all 4 already have a
    # configuration (confirmed live: this is real, intentional behavior,
    # not a bug), which blocks any test that needs to open the Add form.
    # Accumulated prior test runs left this account with all 4 configured;
    # free POOR for the test and restore its original values afterward.
    freed_poor = False
    if not page.add_btn.is_enabled() and page.row_containing("POOR").count() > 0:
        page.delete_configuration("POOR")
        freed_poor = True

    yield page

    if freed_poor:
        # Best-effort restore: the table displays the category in all caps
        # ("POOR") via CSS, but the dropdown option's real text is title
        # case ("Poor") -- select_category needs the latter. Wrapped so a
        # restore hiccup leaves a data-cleanup debt, not a broken test run.
        try:
            page.close_dialog()  # the test itself may have left its own dialog open
            page.reopen()
            page.wait_for_loading_to_finish()
            if page.row_containing("POOR").count() == 0:
                page.open_configure_form()
                page.select_category("Poor")
                page.select_parameter("Overspeed Limit")
                page.configure_parameter("Overspeed Limit", Limit="80", Count="2")
                page.save_btn.click()
                page.wait_for_dialog_closed()
        except Exception:
            pass


@pytest.fixture
def vehicle_group_page(settings_menu):
    """Log in, open Settings, and land on the Vehicle Group list."""
    settings_menu.open_vehicle_group()
    page = VehicleGroupPage(settings_menu.page)
    page.wait_for_visible(page.heading)
    page.page.wait_for_timeout(1500)
    # See driver_page's reopen comment -- same NEW-1 workaround.
    page.reopen = settings_menu.open_vehicle_group
    return page


@pytest.fixture
def vehicle_performance_page(settings_menu):
    """Log in, open Settings, and land on the Vehicle Performance list."""
    settings_menu.open_vehicle_performance()
    page = VehiclePerformancePage(settings_menu.page)
    page.wait_for_visible(page.heading)
    page.page.wait_for_timeout(1500)
    # See driver_page's reopen comment -- same NEW-1 workaround.
    page.reopen = settings_menu.open_vehicle_performance

    # Same fixed 4-value Category enum as Driver Performance -- see that
    # fixture's comment. Free POOR if all 4 are already configured, restore
    # its original values (Distance 0-1000, Halt/Idle/Running Time 0-24)
    # afterward.
    freed_poor = False
    if not page.add_btn.is_enabled() and page.row_containing("POOR").count() > 0:
        page.delete_configuration("POOR")
        freed_poor = True

    yield page

    if freed_poor:
        # Best-effort restore -- see driver_performance_page's matching
        # comment on the all-caps-table vs title-case-dropdown mismatch.
        try:
            page.close_dialog()  # the test itself may have left its own dialog open
            page.reopen()
            page.wait_for_loading_to_finish()
            if page.row_containing("POOR").count() == 0:
                page.open_configure_form()
                page.select_category("Poor")
                page.set_range("distance", 0, 1000)
                page.set_range("halt time", 0, 24)
                page.set_range("idle time", 0, 24)
                page.set_range("running time", 0, 24)
                page.create_btn.click()
                page.wait_for_dialog_closed()
        except Exception:
            pass


@pytest.fixture
def location_control_page(settings_menu):
    """Log in, open Settings, and land on the Location Control list."""
    settings_menu.open_location_control()
    page = LocationControlPage(settings_menu.page)
    page.wait_for_visible(page.heading)
    page.page.wait_for_timeout(1500)
    # See driver_page's reopen comment -- same NEW-1 workaround.
    page.reopen = settings_menu.open_location_control
    return page


@pytest.fixture
def alert_page(settings_menu):
    """Log in, open Settings, and land on the given alert type's list.
    Usage: alert_page("Speed Alert") -> a ready AlertConfigPage."""
    def _open(alert_type: str) -> AlertConfigPage:
        settings_menu.open_alert(alert_type)
        page = AlertConfigPage(settings_menu.page, alert_type)
        page.wait_for_visible(page.heading)
        page.page.wait_for_timeout(1500)
        # See driver_page's reopen comment -- same NEW-1 workaround.
        page.reopen = lambda: settings_menu.open_alert(alert_type)
        return page
    return _open


@pytest.fixture
def geofence_alert_page(settings_menu):
    """Log in, open Settings, and land on the Geofence Alert list."""
    settings_menu.open_alert("Geofence Alert")
    page = GeofenceAlertPage(settings_menu.page)
    page.wait_for_visible(page.heading)
    page.page.wait_for_timeout(1500)
    return page


@pytest.fixture
def ais_alert_page(settings_menu):
    """Log in, open Settings, and land on the AIS Alert list."""
    settings_menu.open_alert("AIS Alert")
    page = AisAlertPage(settings_menu.page)
    page.wait_for_visible(page.heading)
    page.page.wait_for_timeout(1500)
    return page


@pytest.fixture
def route_page(settings_menu):
    """Log in, open Settings, and land on the Route Management list."""
    settings_menu.open_route_management()
    page = RouteManagementPage(settings_menu.page)
    page.wait_for_visible(page.heading)
    page.page.wait_for_timeout(1500)
    # See driver_page's reopen comment -- same NEW-1 workaround.
    page.reopen = settings_menu.open_route_management
    return page


@pytest.fixture
def trip_management_page(settings_menu):
    """Log in, open Settings, and land on the Trip Management list."""
    settings_menu.open_trip_management()
    page = TripManagementPage(settings_menu.page)
    page.wait_for_visible(page.heading)
    page.page.wait_for_timeout(1500)
    page.reopen = settings_menu.open_trip_management
    return page


@pytest.fixture
def cost_types_page(settings_menu):
    """Log in, open Settings, and land on the Cost Configuration (Cost Types) list."""
    settings_menu.open_cost_configuration()
    page = CostTypesPage(settings_menu.page)
    page.wait_for_visible(page.heading)
    page.page.wait_for_timeout(1500)
    page.reopen = settings_menu.open_cost_configuration
    return page


@pytest.fixture
def reports_page(authenticated_page):
    """Log in and open the Reports module, defaulted to the Standard tab.

    Replaces the per-file `login_and_open_reports(page, config, credentials)`
    helper duplicated across every Reports test file.
    """
    reports_page = ReportsPage(authenticated_page)
    reports_page.go_to_reports()
    return reports_page


@pytest.fixture
def login_page(page, config):
    """Open the public login page (always logged out -- `page` is a
    fresh, unauthenticated context/page from pytest-playwright)."""
    login_page = LoginPage(page, config)
    login_page.open()
    login_page.wait_for_visible(login_page.heading)
    return login_page


@pytest.fixture
def forgot_password_page(login_page, config):
    """Open the login page, then navigate to Forgot Password."""
    forgot_password_page = ForgotPasswordPage(login_page.page)
    forgot_password_page.open(config["base_url"])
    return forgot_password_page


@pytest.fixture
def home_page(authenticated_page, config):
    """Log in and open the Home module (fleet monitoring dashboard)."""
    home_page = HomePage(authenticated_page)
    home_page.open(config["base_url"])
    return home_page


@pytest.fixture
def administrator_page(authenticated_page, config):
    """Log in and open the Administrator module (sub-user management)."""
    administrator_page = AdministratorPage(authenticated_page)
    administrator_page.open(config["base_url"])
    # A raw page.reload() hits NEW-1 (retest_bug_report.md) and bounces to
    # /home -- same workaround as every other module's .reopen pattern.
    # AdministratorPage.open() is already NEW-1-safe (goes via /home + the
    # nav-bar link, never a direct goto to /administrator), so it doubles
    # as the re-entry point after any test-triggered reload.
    administrator_page.reopen = lambda: administrator_page.open(config["base_url"])
    return administrator_page


@pytest.fixture
def account_menu(authenticated_page, config):
    """Log in and land on /home, ready to open the Account menu."""
    authenticated_page.goto(f"{config['base_url']}/home")
    menu = AccountMenuPage(authenticated_page)
    menu.wait_until_ready()
    # A fresh login shows a "Login successful" toast that can still be
    # settling/overlapping the top-right nav icons right after load
    # (confirmed live: the menu trigger intermittently failed to open when
    # this fixture is the very first thing a test does) -- give it a beat.
    authenticated_page.wait_for_timeout(1000)
    return menu


@pytest.fixture
def profile_page(authenticated_page, config):
    """Log in and open My Profile (/profile)."""
    profile_page = ProfilePage(authenticated_page)
    profile_page.open(config["base_url"])
    return profile_page


@pytest.fixture
def downloads_page(authenticated_page, config):
    """Log in and open Downloads (/profile/downloads)."""
    downloads_page = DownloadsPage(authenticated_page)
    downloads_page.open(config["base_url"])
    return downloads_page


@pytest.fixture
def support_page(authenticated_page, config):
    """Log in and open Support Management (/profile/support)."""
    support_page = SupportPage(authenticated_page)
    support_page.open(config["base_url"])
    return support_page


@pytest.fixture
def change_password_page(authenticated_page, config):
    """Log in and open Change Password (/profile/change-password)."""
    change_password_page = ChangePasswordPage(authenticated_page)
    change_password_page.open(config["base_url"])
    return change_password_page


@pytest.fixture
def help_center_page(authenticated_page, config):
    """Log in and open Help Center (/help-center)."""
    help_center_page = HelpCenterPage(authenticated_page)
    help_center_page.open(config["base_url"])
    return help_center_page


@pytest.fixture(scope="session")
def admin_credentials():
    return {
        "username": os.getenv("ADMIN_TEST_USERNAME"),
        "password": os.getenv("ADMIN_TEST_PASSWORD"),
    }


@pytest.fixture
def admin_authenticated_page(request, browser, config, admin_credentials):
    """Admin Panel tests use a dedicated back-office admin account -- a
    genuinely separate app (/admin/*) from the main fleet-management SPA,
    always a real, fresh UI login, independent of --session-mode's cached
    storage state (which is keyed to the main account)."""
    context = browser.new_context(base_url=config["base_url"])
    page = context.new_page()
    errors = _track_server_errors(page)

    login_page = LoginPage(page, config)
    login_page.open()
    login_page.login(admin_credentials["username"], admin_credentials["password"])
    page.wait_for_url(re.compile(rf"{re.escape(config['base_url'])}/admin/dashboard/?$"), timeout=15000)

    yield page

    _attach_failure_evidence(request, page)
    context.close()
    _assert_no_server_errors(request, errors)


@pytest.fixture
def admin_dashboard_page(admin_authenticated_page, config):
    admin_dashboard_page = AdminDashboardPage(admin_authenticated_page)
    admin_dashboard_page.open(config["base_url"])
    return admin_dashboard_page


@pytest.fixture
def admin_user_page(admin_authenticated_page, config):
    admin_user_page = AdminUserPage(admin_authenticated_page)
    admin_user_page.open(config["base_url"], path="manage-user")
    return admin_user_page


@pytest.fixture
def admin_dealer_page(admin_authenticated_page, config):
    admin_dealer_page = AdminUserPage(admin_authenticated_page, entity="dealers")
    admin_dealer_page.open(config["base_url"], path="manage-dealer")
    return admin_dealer_page


@pytest.fixture
def admin_device_page(admin_authenticated_page):
    return AdminDevicePage(admin_authenticated_page)


@pytest.fixture
def admin_plan_page(admin_authenticated_page):
    return AdminPlanPage(admin_authenticated_page)


@pytest.fixture
def admin_configuration_page(admin_authenticated_page):
    return AdminConfigurationPage(admin_authenticated_page)


@pytest.fixture
def admin_profile_page(admin_authenticated_page):
    return AdminProfilePage(admin_authenticated_page)


@pytest.fixture
def admin_tax_page(admin_authenticated_page, config):
    admin_tax_page = AdminTaxPage(admin_authenticated_page)
    admin_tax_page.open(config["base_url"])
    return admin_tax_page


@pytest.fixture(scope="session")
def can_credentials():
    return {
        "username": os.getenv("CAN_TEST_USERNAME"),
        "password": os.getenv("CAN_TEST_PASSWORD"),
    }


@pytest.fixture
def can_authenticated_page(request, browser, config, can_credentials):
    """CAN module tests use a dedicated account with the CAN module
    enabled (the main TEST_USERNAME account has no CAN nav entry) --
    always a real, fresh UI login, independent of --session-mode's
    cached storage state (which is keyed to the main account)."""
    from Utils.download_helper import attach_download_handler

    context = browser.new_context(base_url=config["base_url"], accept_downloads=True)
    page = context.new_page()
    attach_download_handler(page)
    errors = _track_server_errors(page)

    login_page = LoginPage(page, config)
    login_page.open()
    login_page.login(can_credentials["username"], can_credentials["password"])
    page.wait_for_url(re.compile(rf"{re.escape(config['base_url'])}/home/?$"), timeout=15000)

    yield page

    _attach_failure_evidence(request, page)
    context.close()
    _assert_no_server_errors(request, errors)


@pytest.fixture
def can_dashboard_page(can_authenticated_page, config):
    """Log in (CAN account) and open CAN Dashboard (/can/dashboard)."""
    can_dashboard_page = CanDashboardPage(can_authenticated_page)
    can_dashboard_page.open(config["base_url"])
    return can_dashboard_page


@pytest.fixture
def can_unit_page(can_authenticated_page, config):
    """Log in (CAN account) and open CAN Unit list (/can/units)."""
    can_unit_page = CanUnitPage(can_authenticated_page)
    can_unit_page.open(config["base_url"])
    return can_unit_page


@pytest.fixture
def can_trends_page(can_authenticated_page, config):
    """Log in (CAN account) and open CAN Trends (/can/trends)."""
    can_trends_page = CanTrendsPage(can_authenticated_page)
    can_trends_page.open(config["base_url"])
    return can_trends_page


@pytest.fixture
def can_report_page(can_authenticated_page, config):
    """Log in (CAN account) and open CAN Reports (/can/report)."""
    can_report_page = CanReportPage(can_authenticated_page)
    can_report_page.open(config["base_url"])
    return can_report_page


@pytest.fixture
def can_alerts_page(can_authenticated_page, config):
    """Log in (CAN account) and open CAN Alerts (/can/alerts)."""
    can_alerts_page = CanAlertsPage(can_authenticated_page)
    can_alerts_page.open(config["base_url"])
    return can_alerts_page


@pytest.fixture
def can_settings_page(can_authenticated_page, config):
    """Log in (CAN account) and open CAN Settings (/can/settings)."""
    can_settings_page = CanSettingsPage(can_authenticated_page)
    can_settings_page.open(config["base_url"])
    return can_settings_page


@pytest.fixture
def vt_dashboard_page(vt_authenticated_page, config):
    """Log in (ADAS account) and open Video Telematics Dashboard
    (/video_telematics/dashboard)."""
    vt_dashboard_page = VideoTelematicsDashboardPage(vt_authenticated_page)
    vt_dashboard_page.open(config["base_url"])
    vt_dashboard_page.reopen = lambda: vt_dashboard_page.open(config["base_url"])
    return vt_dashboard_page


@pytest.fixture
def vt_alert_page(vt_authenticated_page, config):
    """Log in (ADAS account) and open Video Telematics Alert Configuration
    (/video_telematics/alert)."""
    vt_alert_page = VideoTelematicsAlertPage(vt_authenticated_page)
    vt_alert_page.open(config["base_url"])
    vt_alert_page.reopen = lambda: vt_alert_page.open(config["base_url"])
    return vt_alert_page


@pytest.fixture
def vt_playback_page(vt_authenticated_page, config):
    """Log in (ADAS account) and open Video Telematics Playback
    (/video_telematics/playback)."""
    vt_playback_page = VideoTelematicsPlaybackPage(vt_authenticated_page)
    vt_playback_page.open(config["base_url"])
    vt_playback_page.reopen = lambda: vt_playback_page.open(config["base_url"])
    return vt_playback_page


@pytest.fixture
def vt_report_page(vt_authenticated_page, config):
    """Log in (ADAS account) and open Video Telematics Report
    (/video_telematics/report)."""
    vt_report_page = VideoTelematicsReportPage(vt_authenticated_page)
    vt_report_page.open(config["base_url"])
    vt_report_page.reopen = lambda: vt_report_page.open(config["base_url"])
    return vt_report_page


@pytest.fixture
def feedback_prompt(authenticated_page, config):
    """Log in and open the Feedback prompt. Confirmed live: the
    persistent floating "FEEDBACK" nav button that triggers it lives on
    /profile/* pages, not /home."""
    authenticated_page.goto(f"{config['base_url']}/profile/change-password")
    authenticated_page.wait_for_timeout(1500)
    feedback_page = FeedbackPage(authenticated_page)
    feedback_page.open_prompt()
    return feedback_page


@pytest.fixture
def feedback_form(feedback_prompt):
    """Log in and open the full Feedback form (via the prompt's Give
    Feedback link)."""
    feedback_prompt.open_form_from_prompt()
    return feedback_prompt


@pytest.fixture
def network_monitor(request):
    # Every real caller drives its interactions through authenticated_page
    # (or a page fixture built on top of one), not the bare `page` fixture --
    # each of those creates its OWN separate browser context/tab. Watching
    # `page` while the test acts on a different page silently captures zero
    # events. Attach to whichever page-like fixture the test actually asked
    # for instead of assuming `page`.
    for fixture_name in ("authenticated_page", "can_authenticated_page", "vt_authenticated_page", "page"):
        if fixture_name in request.fixturenames:
            target_page = request.getfixturevalue(fixture_name)
            break
    else:
        target_page = request.getfixturevalue("page")
    monitor = NetworkMonitor(target_page)
    yield monitor
    monitor.stop()


@pytest.fixture(scope="session")
def credentials():
    return {
        "username": os.getenv("TEST_USERNAME"),
        "password": os.getenv("TEST_PASSWORD"),
    }


@pytest.fixture
def cleanup_downloads():
    """
    Fixture that cleans up the root downloads/ folder after a test completes.
    Use this fixture in tests that trigger file downloads to ensure downloaded
    files are removed once assertions have been verified.

    Usage:
        def test_something(page, config, credentials, cleanup_downloads):
            ...
    """
    from Utils.download_helper import DOWNLOADS_DIR

    yield  # test runs here

    # Teardown: delete all files in downloads/ after the test
    if DOWNLOADS_DIR.exists():
        deleted = []
        for f in DOWNLOADS_DIR.iterdir():
            if f.is_file():
                f.unlink()
                deleted.append(f.name)
        if deleted:
            print(f"\n[cleanup_downloads] Removed {len(deleted)} file(s) from downloads/: {deleted}")


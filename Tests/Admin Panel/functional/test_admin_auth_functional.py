"""Admin Panel auth & RBAC boundary tests. Confirmed live: the admin
account (ADMIN_TEST_USERNAME/ADMIN_TEST_PASSWORD) logs in through the same
/  login form as the main app but routes to /admin/dashboard, a distinct
back-office SaaS-admin UI (PrimeNG-based), not /home."""
import pytest

from Pages.login_page import LoginPage
from components.toast_notifcations import ToastNotifications


def _error_text(page) -> str:
    toast = ToastNotifications(page)
    return toast.error_toast.inner_text() if toast.error_toast.count() else ""


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_001_login_routes_to_admin_dashboard(admin_dashboard_page):
    assert admin_dashboard_page.is_on_path("/admin/dashboard")


@pytest.mark.functional
@pytest.mark.admin_panel
@pytest.mark.security
@pytest.mark.negative
@pytest.mark.parametrize(
    "path",
    [
        "/admin/dashboard",
        "/admin/user/manage-user",
        "/admin/user/manage-dealer",
        "/admin/device/add-device",
        "/admin/device/unassign-device",
        "/admin/device/manage-device",
        "/admin/plan/create-plan",
        "/admin/plan/manage-plan",
        "/admin/tax",
    ],
)
def test_admin_002_unauthenticated_direct_url_access_denied(browser, config, path):
    """Opening an /admin/* URL directly, with no session, must not show
    real admin content -- it should redirect to login."""
    ctx = browser.new_context(base_url=config["base_url"])
    page = ctx.new_page()
    try:
        page.goto(f"{config['base_url']}{path}")
        page.wait_for_timeout(2000)
        assert page.get_by_role("heading", name="Sign in to y", exact=False).count() > 0 or "/admin" not in page.url, (
            f"Expected unauthenticated access to {path!r} to redirect to login, url={page.url!r}"
        )
    finally:
        ctx.close()


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_003_nav_reaches_all_in_scope_pages(admin_dashboard_page, config):
    """Sanity check: each in-scope nav link actually navigates to its real
    destination path (confirmed live via a[href*='/admin/'] extraction)."""
    admin_dashboard_page.goto_manage_user()
    assert admin_dashboard_page.is_on_path("/admin/user/manage-user")

    admin_dashboard_page.open(config["base_url"])
    admin_dashboard_page.goto_manage_dealer()
    assert admin_dashboard_page.is_on_path("/admin/user/manage-dealer")


@pytest.mark.functional
@pytest.mark.admin_panel
@pytest.mark.negative
def test_admin_004_reject_invalid_password(page, config, admin_credentials):
    """ADM-002: A valid admin username with an incorrect password must not
    reach /admin/dashboard. Mirrors the main app's LOGIN-009 -- same
    login form, same known raw-error shape (Bug #50, fixed 2026-09-14),
    reused here rather than duplicated."""
    login_page = LoginPage(page, config)
    login_page.open()
    login_page.login(admin_credentials["username"], "TotallyWrongAdminPass999!")
    page.wait_for_timeout(2000)
    assert "/admin/dashboard" not in page.url, f"Expected login to be rejected, landed on {page.url!r}"
    error_text = _error_text(page)
    assert "Http failure response" not in error_text and "trackofy_api_new" not in error_text, (
        f"Bug #50 regression: expected no raw technical error text -- got {error_text!r}"
    )


@pytest.mark.functional
@pytest.mark.admin_panel
@pytest.mark.negative
def test_admin_005_reject_invalid_username(page, config, admin_credentials):
    """ADM-003: An invalid/nonexistent admin username must not reach
    /admin/dashboard. Mirrors the main app's LOGIN-007."""
    login_page = LoginPage(page, config)
    login_page.open()
    login_page.login("totally_invalid_admin_user_xyz", admin_credentials["password"])
    page.wait_for_timeout(2000)
    assert "/admin/dashboard" not in page.url, f"Expected login to be rejected, landed on {page.url!r}"
    error_text = _error_text(page)
    assert "Http failure response" not in error_text and "trackofy_api_new" not in error_text, (
        f"Bug #50 regression: expected no raw technical error text -- got {error_text!r}"
    )


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_006_required_login_fields_validated(page, config):
    """ADM-004: Sign in stays disabled with blank credentials -- no login
    request is ever submitted. Mirrors the main app's LOGIN-010/011/012."""
    login_page = LoginPage(page, config)
    login_page.open()
    assert not login_page.login_btn.is_enabled(), "Sign in should be disabled with both fields empty"
    login_page.password_input.fill("SomePass123!")
    assert not login_page.login_btn.is_enabled(), "Sign in should be disabled with only password filled"
    login_page.password_input.fill("")
    login_page.username_input.fill("someuser")
    assert not login_page.login_btn.is_enabled(), "Sign in should be disabled with only username filled"


@pytest.mark.functional
@pytest.mark.admin_panel
@pytest.mark.negative
def test_admin_007_session_expiry_forces_reauth(admin_dashboard_page):
    """ADM-006: An invalidated session must not allow continued access.

    Corrupts the REAL `token` value in localStorage (not a mocked network
    401 -- a network-level mock was tried for this exact scenario earlier
    in the main app's Tracking module, produced a false positive later
    retracted after the user's own manual test contradicted it, and root
    caused to the mock not resembling this backend's real auth-failure
    shape).

    Confirmed live 2026-09-17, and important scoping: the SPA does NOT
    re-validate the token on every in-app route change once it's already
    running (a tampered token followed directly by a nav click sometimes
    still reached the destination page -- the running app instance keeps
    using its in-memory auth state). The auth guard genuinely fires on the
    next full app bootstrap: a tampered token followed by page.reload()
    correctly and deterministically (3/3 live runs) clears the bad token
    and redirects to login. That's what this test exercises -- "an
    invalidated token is rejected on the next authentication check", not
    literally "caught mid-action while already in a live session", which
    this SPA's architecture doesn't do (same shape as the retracted
    Tracking-module finding, not re-litigated here)."""
    page = admin_dashboard_page.page
    page.evaluate("() => localStorage.setItem('token', 'INVALID_TAMPERED_ADMIN_TOKEN')")

    page.reload()
    page.wait_for_timeout(3000)

    assert "/admin" not in page.url, f"Expected a tampered session to force re-authentication, still on {page.url!r}"
    assert page.get_by_placeholder("Enter username or email").count() > 0, (
        "Expected the login form after an invalidated session"
    )

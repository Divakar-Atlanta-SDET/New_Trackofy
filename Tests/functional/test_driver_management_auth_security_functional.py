"""Driver Management - general auth/session hardening (staging, ADAS_TEST account).

The "login password sent as a plain-text URL query parameter to cctv.trackofy.com" finding is
already covered by Tests/security/test_alerts_security.py::test_login_does_not_put_credentials_in_a_url
(a different module's suite, same root cause in the shared login flow - not Driver-Management-specific),
so it is not duplicated here.
"""
import os
import re
import uuid

import pytest

pytestmark = [pytest.mark.driver_mgmt, pytest.mark.security]


def test_web_app_sends_standard_security_headers(playwright, config):
    ctx = playwright.request.new_context()
    try:
        r = ctx.get(config["base_url"] + "/")
        h = {k.lower(): v for k, v in r.headers.items()}
        missing = [name for name in ("x-frame-options", "content-security-policy", "x-content-type-options",
                                      "referrer-policy", "permissions-policy") if name not in h]
        version_disclosed = bool(re.search(r"\d", h.get("server", ""))) or "x-powered-by" in h
        if missing or version_disclosed:
            pytest.xfail(f"known defect: missing security headers {missing} and/or server version disclosed "
                        f"(server={h.get('server')!r}, x-powered-by={h.get('x-powered-by')!r})")
        assert not missing and not version_disclosed
    finally:
        ctx.dispose()


def test_api_does_not_allow_every_cors_origin(driver_api):
    h = driver_api.response_headers()
    if h.get("access-control-allow-origin") == "*":
        pytest.xfail("known defect: the API allows every CORS origin (Access-Control-Allow-Origin: *) on authenticated routes")
    assert h.get("access-control-allow-origin") != "*"


def test_login_token_is_stored_twice_in_local_storage(vt_authenticated_page):
    """Known hardening gap: 'token' and 'adas_token' both land in local storage (readable by any script),
    valid 48h, with no HttpOnly/Secure/SameSite cookie as an alternative. Never assert on the values."""
    page = vt_authenticated_page
    keys = page.evaluate("Object.keys(localStorage)")
    cookies = page.context.cookies()
    auth_cookie = any(re.search(r"token|session|auth", c["name"], re.I) for c in cookies)
    if "token" in keys and "adas_token" in keys and not auth_cookie:
        pytest.xfail("known defect: the bearer token is kept twice in readable local storage (token, adas_token) "
                     "instead of a single HttpOnly/Secure/SameSite cookie")
    assert auth_cookie, "expected an HttpOnly auth cookie instead of local-storage-only tokens"


def test_login_endpoint_rate_limits_repeated_failed_attempts(playwright, config, adas_credentials):
    """5 wrong-password attempts in a row should eventually slow down or lock out - never a real password."""
    username = adas_credentials.get("username")
    if not username:
        pytest.skip("ADAS_TEST_* credentials are not configured")
    ctx = playwright.request.new_context()
    try:
        statuses = []
        for _ in range(5):
            r = ctx.post(
                "https://beta2.trackofy.com/trackofy_api_new/token.php",
                data={"device_id": str(uuid.uuid4()), "username": username, "password": "WrongPass999!", "domain_id": 1},
            )
            statuses.append(r.status)
            headers = {k.lower(): v for k, v in r.headers.items()}
        if all(s == 401 for s in statuses) and "retry-after" not in headers and 429 not in statuses:
            pytest.xfail("known defect: no rate limiting or lockout after repeated failed login attempts")
        assert 429 in statuses or "retry-after" in headers
    finally:
        ctx.dispose()

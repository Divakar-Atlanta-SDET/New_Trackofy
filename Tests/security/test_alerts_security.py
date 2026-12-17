"""Advanced Alerts - security tests (read-only against shared data).

Covers the positive controls P1-P4/P10 of Advanced_Alerts_API_Security_Report.md and pins the confirmed defects
(D18, D22, D24, D25) as xfail(strict) tests written to the INTENDED behaviour: when a defect is fixed the test
flips to XPASS and fails the run on purpose, so the marker gets removed deliberately.
"""
import re

import pytest

from Pages.login_page import LoginPage
from Utils.alerts_api import ENDPOINTS

pytestmark = [pytest.mark.alerts, pytest.mark.alerts_security]


# ------------------------------------------------------------------ P1-P3: authentication on every endpoint
@pytest.mark.alerts_smoke
@pytest.mark.parametrize("endpoint", ENDPOINTS)
def test_missing_token_is_rejected(adas_api, endpoint):
    status, body = adas_api.anonymous(endpoint)
    assert status == 401, f"{endpoint}: expected 401 without a token, got {status}"
    assert body.get("status") is False


@pytest.mark.alerts_smoke
@pytest.mark.parametrize("endpoint", ENDPOINTS)
def test_garbage_token_is_rejected(adas_api, endpoint):
    status, _ = adas_api.anonymous(endpoint, authorization="Bearer not-a-real-token")
    assert status == 401, f"{endpoint}: expected 401 for an invalid token, got {status}"


@pytest.mark.parametrize("endpoint", ENDPOINTS)
def test_get_is_not_allowed(adas_api, endpoint):
    assert adas_api.get_probe(endpoint) == 405, f"{endpoint}: GET must be 405"


# ------------------------------------------------------------------ P4: cross-account isolation (read-only)
def _rules(api):
    return api.post("alert_rules_list", {"page": 1, "page_size": 100}).data or []


def _detail_call(row):
    """Detail endpoint, body and id for a row of alert_rules_list - the list mixes the three rule families."""
    if row.get("source") == "can":
        return "can_rule_detail", {"can_rule_id": row["can_rule_id"]}, row["can_rule_id"]
    if row.get("source") == "adas":
        return "adas_rule_detail", {"adas_rule_id": row["adas_rule_id"]}, row["adas_rule_id"]
    return "alert_rule_detail", {"alert_rule_id": row["alert_rule_id"]}, row["alert_rule_id"]


@pytest.mark.alerts_smoke
@pytest.mark.parametrize("owner, intruder", [("can_api", "adas_api"), ("adas_api", "can_api")])
def test_rules_of_another_account_cannot_be_read(request, owner, intruder):
    owner_api, intruder_api = request.getfixturevalue(owner), request.getfixturevalue(intruder)
    own_ids = {(call[0], call[2]) for call in map(_detail_call, _rules(intruder_api))}   # ids the intruder legitimately owns
    checked = 0
    for row in _rules(owner_api)[:8]:
        endpoint, body, rid = _detail_call(row)
        if (endpoint, rid) in own_ids:
            continue                                  # same id exists in both accounts: not a foreign record
        resp = intruder_api.post(endpoint, body)
        assert resp.status == 404 and not resp.data, f"{endpoint} {rid} readable across accounts (HTTP {resp.status})"
        checked += 1
    if checked == 0:
        pytest.skip("no foreign rule ids available to probe")


# ------------------------------------------------------------------ P10: CORS
def test_foreign_origin_gets_no_cors_allowance(adas_api):
    origin = "https://example.invalid"
    _, headers = adas_api.preflight("alert_types", origin)
    assert headers.get("access-control-allow-origin") not in (origin, "*")


def test_content_type_sniffing_is_disabled(adas_api):
    assert adas_api.response_headers().get("x-content-type-options") == "nosniff"


# ------------------------------------------------------------------ D22 (Low): banners and headers
@pytest.mark.known_defect
@pytest.mark.xfail(strict=True, reason="D22: Server and X-Powered-By expose nginx/PHP versions")
def test_server_versions_are_not_disclosed(adas_api):
    h = adas_api.response_headers()
    assert not re.search(r"\d", h.get("server", "")) and "x-powered-by" not in h


@pytest.mark.known_defect
@pytest.mark.xfail(strict=True, reason="D22: no Strict-Transport-Security / Cache-Control on authenticated responses")
def test_transport_and_cache_headers_are_present(adas_api):
    h = adas_api.response_headers()
    assert "strict-transport-security" in h and "no-store" in h.get("cache-control", "")


# ------------------------------------------------------------------ D25: token storage
@pytest.mark.known_defect
@pytest.mark.xfail(strict=True, reason="D25: the bearer token is kept in localStorage under the key 'token'")
def test_bearer_token_is_not_readable_from_page_scripts(authenticated_page):
    authenticated_page.wait_for_timeout(1500)
    present = authenticated_page.evaluate("() => window.localStorage.getItem('token') !== null")
    assert present is False


# ------------------------------------------------------------------ D18: credentials in URLs
@pytest.mark.known_defect
@pytest.mark.xfail(strict=True, reason="D18: login sends account and password in a URL query string to cctv.trackofy.com")
def test_login_does_not_put_credentials_in_a_url(page, config, credentials):
    urls = []
    page.on("request", lambda r: urls.append(r.url))
    login = LoginPage(page, config)
    login.open()
    login.login(credentials["username"], credentials["password"])
    page.wait_for_url(re.compile(r"/home/?$"), timeout=30000)
    leaking = sorted({re.sub(r"^https?://([^/]+).*", r"\1", u) for u in urls if "password=" in u.lower()})
    count = len(leaking)
    # never print the URL itself: it contains the password
    assert count == 0, f"{count} host(s) receive credentials in the URL query string: {leaking}"


# ------------------------------------------------------------------ D24: role enforcement on the API (opt-in)
@pytest.mark.known_defect
@pytest.mark.xfail(strict=True, reason="D24: alert APIs accept the token of a user with no Advanced Alerts / Settings access")
@pytest.mark.parametrize("endpoint, body", [
    ("alert_analytics", {"days": 7, "top": 5}),
    ("alert_events_list", {"page": 1, "page_size": 1}),
    ("alert_rules_list", {"page": 1, "page_size": 1}),
    ("alert_rules_eligible_vehicles", {}),
])
def test_restricted_user_token_is_rejected(restricted_api, endpoint, body):
    assert restricted_api.post(endpoint, body).status in (401, 403)

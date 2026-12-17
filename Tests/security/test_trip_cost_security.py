"""Trip Management + Cost Configuration cross-cutting security checks
(report cases TL-08, EX-07). Mirrors the Admin Panel's search-injection
pattern (test_admin_security_functional.py) and the positive suite's own
remark-escaping check -- kept here too under the `security` marker so it
runs with the rest of this engagement's security-tagged suite.
"""
import pytest

XSS_PAYLOAD = "<img src=x onerror=window.__xss_trip_search=1>"
SQLI_PAYLOADS = ["' OR '1'='1", "'; DROP TABLE trips;--"]
DB_ERROR_MARKERS = ("SQLSTATE", "SqlException", "syntax error", "ORA-")


@pytest.mark.negative
@pytest.mark.trip_management
@pytest.mark.security
@pytest.mark.parametrize("payload", [XSS_PAYLOAD] + SQLI_PAYLOADS)
def test_trip_search_injection_handled_safely(trip_management_page, payload):
    trip_management_page.search.search_input.fill(payload)
    trip_management_page.search.search_input.press("Enter")
    trip_management_page.page.wait_for_timeout(1200)

    executed = trip_management_page.page.evaluate("() => window.__xss_trip_search === 1")
    assert not executed, f"XSS payload executed: {payload!r}"

    body_text = trip_management_page.visible_text()
    assert not any(marker in body_text for marker in DB_ERROR_MARKERS), (
        f"Raw database error leaked into the page after search payload {payload!r}"
    )
    trip_management_page.clear_search_and_wait()


@pytest.mark.negative
@pytest.mark.cost_configuration
@pytest.mark.security
@pytest.mark.parametrize("payload", [XSS_PAYLOAD] + SQLI_PAYLOADS)
def test_cost_type_search_injection_handled_safely(cost_types_page, payload):
    cost_types_page.search.search_input.fill(payload)
    cost_types_page.search.search_input.press("Enter")
    cost_types_page.page.wait_for_timeout(1200)

    executed = cost_types_page.page.evaluate("() => window.__xss_trip_search === 1")
    assert not executed, f"XSS payload executed: {payload!r}"

    body_text = cost_types_page.visible_text()
    assert not any(marker in body_text for marker in DB_ERROR_MARKERS), (
        f"Raw database error leaked into the page after search payload {payload!r}"
    )
    cost_types_page.clear_search_and_wait()

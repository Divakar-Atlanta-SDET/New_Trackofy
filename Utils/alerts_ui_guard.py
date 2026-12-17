"""Browser-level safety net for every Advanced Alerts UI test.

The API client guards its own calls; this guards the calls the BROWSER makes. Every request to a mutating alert-module
endpoint (rule create/update/status/delete, ADAS/CAN save, and the event read/acknowledge/resolve calls) passes the same
`AlertsApi.check_mutation` rules: only QA_AUTO_* records, created disabled and App-only, or records this run owns. Anything
else is ABORTED before it leaves the browser and recorded in `violations`, and the fixture fails the test afterwards.

Side benefit: opening an unread alert's detail panel makes the page call alert_event_read (which marks the event read on
shared data). With this guard that call is aborted, so even a page-object bug cannot change a real event.
"""
import json
import re

from Utils.alerts_api import MUTATING_ENDPOINTS, AlertsApi, QaRegistry, UnsafeMutation

_PATTERN = re.compile(r"alert-module/api/(" + "|".join(MUTATING_ENDPOINTS) + r")\.php")


def install_ui_mutation_guard(page, registry: QaRegistry, account: str) -> list[str]:
    """Install the guard on `page` and return the (live) list of violations."""
    violations: list[str] = []
    checker = AlertsApi(account, request_context=None, token_provider=lambda force=False: "", registry=registry)

    def handler(route):
        endpoint = _PATTERN.search(route.request.url).group(1)
        try:
            body = json.loads(route.request.post_data or "{}")
        except ValueError:
            body = {}
        try:
            checker.check_mutation(endpoint, body if isinstance(body, dict) else {})
        except UnsafeMutation as problem:
            violations.append(f"{endpoint}: {problem}")
            route.abort()
            return
        route.continue_()

    page.route(_PATTERN, handler)
    return violations

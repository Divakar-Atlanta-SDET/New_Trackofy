"""Route Management API client (Playwright APIRequestContext).

Unlike DriverApi, this is NOT a REST resource API -- confirmed live
(2026-12-04) it's a single method-dispatch endpoint:
    POST https://beta2.trackofy.com/trackofy_api_new/route_trip_api.php
    body: {"method": "get_routes" | "get_route" | "get_activity_types" | ..., ...params}
with the same `Authorization: Bearer <token>` scheme as DriverApi (token read
from this account's own localStorage on login).

Confirmed live (2026-12-04, via a real UI create/edit/archive on a disposable
QA route, captured method-by-method): `save_route` handles both create
and edit (no separate method), and `set_route_status` with
`{"route_id": ..., "status": "ARCHIVED"}` handles archive. `save_route`'s full
body includes nested origin/destination/stop encoding not fully captured (the
capture trimmed each body to 300 chars) -- route creation/editing stays
UI-driven (Pages/route_page.py) rather than guessing that shape; only
`set_route_status` is implemented here for API-level archive/cleanup, since
its body is fully confirmed.
"""
import time
from dataclasses import dataclass

DEFAULT_BASE = "https://beta2.trackofy.com/trackofy_api_new/route_trip_api.php"
# Plain "QAAUTO" (letters only, no brackets/hyphens) -- deliberately NOT
# "[QA-AUTO]": the module silently strips brackets/hyphens from route names
# (see test_route_management_bugs_functional.py's bracket-stripping
# regression), which would mangle a bracketed prefix on every save.
QA_PREFIX = "QAAUTO"


class UnsafeMutation(AssertionError):
    """Raised BEFORE sending: the call would touch a route this run does not own."""


@dataclass
class RouteResponse:
    status: int
    body: object
    ms: int

    @property
    def data(self):
        return self.body.get("data") if isinstance(self.body, dict) else None

    @property
    def message(self):
        return self.body.get("msg") if isinstance(self.body, dict) else None


class RouteApi:
    def __init__(self, label: str, context, token_provider, base: str = DEFAULT_BASE):
        self.label = label
        self._ctx = context
        self._token = token_provider
        self._base = base
        self._owned: dict[int, str] = {}  # route id -> name, created (or adopted after verification) by this run

    # ---------------------------------------------------------------- plumbing
    def _call(self, method: str, **params) -> RouteResponse:
        headers = {"Accept": "application/json", "Content-Type": "application/json", "Authorization": f"Bearer {self._token()}"}
        started = time.time()
        resp = self._ctx.fetch(
            self._base, method="POST", headers=headers,
            data={"method": method, **params}, max_redirects=0, fail_on_status_code=False,
        )
        raw = resp.body().decode("utf-8", "replace")
        try:
            body = resp.json()
        except Exception:
            body = raw
        return RouteResponse(resp.status, body, int((time.time() - started) * 1000))

    def anonymous(self, method: str, **params) -> RouteResponse:
        """A request WITHOUT this account's token (security tests)."""
        headers = {"Accept": "application/json", "Content-Type": "application/json"}
        started = time.time()
        resp = self._ctx.fetch(
            self._base, method="POST", headers=headers,
            data={"method": method, **params}, max_redirects=0, fail_on_status_code=False,
        )
        try:
            body = resp.json()
        except Exception:
            body = resp.body().decode("utf-8", "replace")
        return RouteResponse(resp.status, body, int((time.time() - started) * 1000))

    @property
    def token(self) -> str:
        return self._token()

    # ------------------------------------------------------------------ guard
    def _check_mutation(self, route_id: int):
        if route_id not in self._owned:
            raise UnsafeMutation(f"route {route_id} was not created by this run - refusing to modify it")

    def owns(self, route_id: int) -> bool:
        return route_id in self._owned

    def adopt(self, route_id: int):
        """Take ownership of a route created through the UI - only after verifying it really is a QA route."""
        resp = self.get_route(route_id)
        name = (resp.data or {}).get("route_name", "") if resp.status == 200 else ""
        if name.startswith(QA_PREFIX):
            self._owned[route_id] = name
        else:
            raise UnsafeMutation(f"route {route_id} is not a {QA_PREFIX} route - not adopting it")

    # ------------------------------------------------------------------- reads
    def get_routes(self, **params) -> RouteResponse:
        return self._call("get_routes", **params)

    def get_route(self, route_id: int) -> RouteResponse:
        return self._call("get_route", route_id=route_id)

    def get_activity_types(self) -> RouteResponse:
        return self._call("get_activity_types")

    def find_by_name(self, name: str) -> dict | None:
        rows = self.get_routes().data or []
        return next((r for r in rows if r.get("route_name") == name), None)

    # --------------------------------------------------------------- mutations
    def set_route_status(self, route_id: int, status: str) -> RouteResponse:
        self._check_mutation(route_id)
        return self._call("set_route_status", route_id=route_id, status=status)

    def archive_route(self, route_id: int) -> RouteResponse:
        return self.set_route_status(route_id, "ARCHIVED")

    def cleanup_owned(self) -> list[int]:
        """Archive every route this run still owns (best-effort). Returns ids that couldn't be archived."""
        leftovers = []
        for route_id in list(self._owned):
            resp = self.archive_route(route_id)
            if resp.status == 200:
                self._owned.pop(route_id, None)
            else:
                leftovers.append(route_id)
        return leftovers

    def sweep_orphans(self) -> list:
        """Archive any QA route left ACTIVE by a previously aborted run (found by name, never by id guesswork)."""
        removed = []
        for row in (self.get_routes().data or []):
            name = row.get("route_name", "")
            if name.startswith(QA_PREFIX) and row.get("status") == "ACTIVE":
                self._owned[row["id"]] = name
                if self.archive_route(row["id"]).status == 200:
                    removed.append(row["id"])
        return removed

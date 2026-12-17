"""Driver Management API client (Playwright APIRequestContext) with a built-in safety guard.

Same rules as the Advanced Alerts client:
- Thin client, no business logic. Returns DriverResponse(status, body, ms).
- Tokens live in memory only; nothing sensitive is ever returned for reports (see `mask`).
- Every MUTATING call goes through `_check_mutation` first: only QAAUTO* drivers created by this run may be created,
  changed or deleted. Pre-existing drivers (and their vehicle assignments / sessions) can never be touched by accident.
- `anonymous()` is the one deliberate exception: it sends a request WITHOUT a token, for the security tests.
"""
import re
import time
from dataclasses import dataclass

DEFAULT_BASE = "https://beta2.trackofy.com/api/"
QA_PREFIX = "QAAUTO"  # driver names accept letters and spaces only, so the prefix has no underscore

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_SENSITIVE = {"mobile", "email", "emergency_contact_no", "dl_no", "dob", "address", "authorization", "token"}


class UnsafeMutation(AssertionError):
    """Raised BEFORE sending: the call would touch a driver this run does not own."""


@dataclass
class DriverResponse:
    status: int
    body: object
    ms: int

    @property
    def data(self):
        return self.body.get("data") if isinstance(self.body, dict) else None

    @property
    def message(self):
        return self.body.get("message") if isinstance(self.body, dict) else None

    @property
    def errors(self) -> dict:
        data = self.data
        return (data.get("errors") or {}) if isinstance(data, dict) else {}


def mask(obj):
    """Copy of obj with personal data masked - used for report attachments."""
    if isinstance(obj, dict):
        return {k: ("<masked>" if k.lower() in _SENSITIVE and obj[k] not in (None, "") else mask(v)) for k, v in obj.items()}
    if isinstance(obj, list):
        return [mask(x) for x in obj]
    if isinstance(obj, str):
        return _EMAIL.sub("<email>", obj)
    return obj


class DriverApi:
    def __init__(self, label: str, context, token_provider, base: str = DEFAULT_BASE):
        self.label = label
        self._ctx = context
        self._token = token_provider
        self._base = base
        self._owned: dict[int, str] = {}  # driver id -> name, created (or adopted after verification) by this run

    # ---------------------------------------------------------------- plumbing
    def _send(self, method: str, path: str, headers: dict | None = None, **kwargs) -> DriverResponse:
        started = time.time()
        # staging answers 503 "Database busy ... Please retry" intermittently: retry only calls that are safe to repeat
        attempts = 3 if method in ("GET", "DELETE") else 1
        for attempt in range(attempts):
            resp = self._ctx.fetch(self._base + path, method=method, headers=headers or {}, max_redirects=0, fail_on_status_code=False, **kwargs)
            if resp.status != 503 or attempt == attempts - 1:
                break
            time.sleep(3)
        raw = resp.body().decode("utf-8", "replace")
        try:
            body = resp.json()
        except Exception:
            body = raw
        return DriverResponse(resp.status, body, int((time.time() - started) * 1000))

    def _call(self, method: str, path: str, **kwargs) -> DriverResponse:
        headers = {"Accept": "application/json", "Authorization": f"Bearer {self._token()}"}
        return self._send(method, path, headers, **kwargs)

    def anonymous(self, method: str, path: str, token: str | None = None, **kwargs) -> DriverResponse:
        """A request WITHOUT this account's token (security tests). `token` lets a test present somebody else's."""
        headers = {"Accept": "application/json"}
        if token is not None:
            headers["Authorization"] = f"Bearer {token}"
        return self._send(method, path, headers, **kwargs)

    @property
    def token(self) -> str:
        """Only for the cross-account security test (presenting this account's token to another account's API)."""
        return self._token()

    # ------------------------------------------------------------------ guard
    def _check_mutation(self, driver_id: int):
        if driver_id not in self._owned:
            raise UnsafeMutation(f"driver {driver_id} was not created by this run - refusing to modify it")

    def owns(self, driver_id: int) -> bool:
        return driver_id in self._owned

    def adopt(self, driver_id: int):
        """Take ownership of a driver created through the UI - only after verifying it really is a QA driver."""
        resp = self.get(driver_id)
        if resp.status == 200 and str(resp.data["name"]).startswith(QA_PREFIX):
            self._owned[driver_id] = resp.data["name"]
        else:
            raise UnsafeMutation(f"driver {driver_id} is not a {QA_PREFIX} driver - not adopting it")

    # ------------------------------------------------------------------- reads
    def list(self, **params) -> DriverResponse:
        return self._call("GET", "drivers", params={"per_page": 100, **params})

    def get(self, driver_id: int) -> DriverResponse:
        return self._call("GET", f"drivers/{driver_id}")

    def find_by_name(self, name: str) -> dict | None:
        rows = self.list(search=name).data["items"]
        return next((r for r in rows if r["name"] == name), None)

    def licence_document(self, driver_id: int) -> DriverResponse:
        return self._call("GET", f"drivers/{driver_id}/licence-document")

    # --------------------------------------------------------- assignment / vehicles
    def vehicle_assigned_driver(self, service_id: int) -> DriverResponse:
        return self._call("GET", f"vehicles/{service_id}/assigned-driver")

    def vehicle_assigned_driver_at(self, service_id: int, at: str) -> DriverResponse:
        return self._call("GET", f"vehicles/{service_id}/assigned-driver-at", params={"at": at})

    def status_impact(self, driver_id: int) -> DriverResponse:
        return self._call("GET", f"drivers/{driver_id}/status-impact")

    # ------------------------------------------------------------------ sessions
    def sessions_list(self, **params) -> DriverResponse:
        return self._call("GET", "driver-sessions", params={"per_page": 50, **params})

    def session_detail(self, session_id: int) -> DriverResponse:
        return self._call("GET", f"driver-sessions/{session_id}")

    # -------------------------------------------------------- performance profile
    # The profile is a SINGLE shared, non-driver-scoped resource on the account (exactly one
    # per account today, confirmed 2026-12-01) - these calls deliberately do NOT go through
    # _check_mutation (there is no driver id to check against). A test that mutates the draft
    # (PUT a bad body to trigger a validation error, etc.) must restore the original body
    # afterward and verify via GET - drafts cannot be deleted through the API (405).
    def performance_profile(self) -> DriverResponse:
        return self._call("GET", "driver-performance/profile")

    def performance_versions(self) -> DriverResponse:
        return self._call("GET", "driver-performance/profile/versions")

    def performance_version(self, version_id: int) -> DriverResponse:
        return self._call("GET", f"driver-performance/profile/versions/{version_id}")

    def performance_update_version(self, version_id: int, **body) -> DriverResponse:
        return self._call("PUT", f"driver-performance/profile/versions/{version_id}", data=body)

    def performance_create_version(self) -> DriverResponse:
        return self._call("POST", "driver-performance/profile/versions")

    def performance_publish(self, version_id: int) -> DriverResponse:
        return self._call("POST", f"driver-performance/profile/versions/{version_id}/publish")

    def performance_effective(self, at: str) -> DriverResponse:
        return self._call("GET", "driver-performance/profile/effective", params={"at": at})

    # ------------------------------------------------------------------ raw headers (security)
    def response_headers(self, path: str = "drivers") -> dict:
        """Lowercased response headers for a read endpoint - mirrors AlertsApi.response_headers()."""
        headers = {"Accept": "application/json", "Authorization": f"Bearer {self._token()}"}
        r = self._ctx.fetch(self._base + path, method="GET", headers=headers, max_redirects=0, fail_on_status_code=False)
        return {k.lower(): v for k, v in r.headers.items()}

    # ------------------------------------------------------------------ writes
    def create(self, **fields) -> DriverResponse:
        name = fields.get("name", "")
        if not str(name).startswith(QA_PREFIX):
            raise UnsafeMutation(f"refusing to create a driver named {name!r}: QA drivers must start with {QA_PREFIX}")
        resp = self._call("POST", "drivers", multipart={k: str(v) for k, v in fields.items() if v is not None})
        if resp.status == 201:
            self._owned[resp.data["id"]] = name
        return resp

    def update(self, driver_id: int, **fields) -> DriverResponse:
        self._check_mutation(driver_id)
        # multipart bodies are not parsed on PUT: like the app itself, send POST with Laravel's _method override
        return self._call("POST", f"drivers/{driver_id}", multipart={"_method": "PUT", **{k: str(v) for k, v in fields.items() if v is not None}})

    def set_status(self, driver_id: int, status: int, reason: str | None = None) -> DriverResponse:
        self._check_mutation(driver_id)
        return self._call("PATCH", f"drivers/{driver_id}/status", data={"status": status, **({"reason": reason} if reason else {})})

    def set_status_raw(self, driver_id: int, status, reason: str | None = None) -> DriverResponse:
        """Like set_status, but accepts any JSON value for `status` (type-fuzzing, e.g. a bool)."""
        self._check_mutation(driver_id)
        return self._call("PATCH", f"drivers/{driver_id}/status", data={"status": status, **({"reason": reason} if reason else {})})

    def assign(self, driver_id: int, service_id: int, reason: str | None = None, replace_existing: bool | None = None,
               effective_time: str | None = None) -> DriverResponse:
        self._check_mutation(driver_id)
        body = {"service_id": service_id}
        if reason is not None:
            body["reason"] = reason
        if replace_existing is not None:
            body["replace_existing"] = replace_existing
        if effective_time is not None:
            body["effective_time"] = effective_time
        return self._call("POST", f"drivers/{driver_id}/assign", data=body)

    def unassign(self, driver_id: int, reason: str | None = None) -> DriverResponse:
        self._check_mutation(driver_id)
        return self._call("POST", f"drivers/{driver_id}/unassign", data={**({"reason": reason} if reason else {})})

    def start_session(self, driver_id: int, service_id: int, reason: str | None = None) -> DriverResponse:
        self._check_mutation(driver_id)
        return self._call("POST", "driver-sessions/start", data={"driver_id": driver_id, "service_id": service_id, **({"reason": reason} if reason else {})})

    def end_session(self, session_id: int, reason: str | None = None) -> DriverResponse:
        return self._call("POST", f"driver-sessions/{session_id}/end", data={**({"reason": reason} if reason else {})})

    def correct_session(self, session_id: int, reason: str, **fields) -> DriverResponse:
        """A single endpoint handles both corrections and cancellation (confirmed live 2026-12-01:
        the UI's own 'Cancel Session' dialog PATCHes this same route with status=3)."""
        return self._call("PATCH", f"driver-sessions/{session_id}/correct", data={"reason": reason, **fields})

    def cancel_session(self, session_id: int, reason: str) -> DriverResponse:
        return self.correct_session(session_id, reason, status=3)

    def delete(self, driver_id: int) -> DriverResponse:
        self._check_mutation(driver_id)
        resp = self._call("DELETE", f"drivers/{driver_id}")
        if resp.status in (200, 404):
            self._owned.pop(driver_id, None)
        return resp

    def cleanup_owned(self) -> list:
        """Delete every driver this run still owns; returns whatever could not be removed (should be empty)."""
        leftovers = []
        for driver_id in list(self._owned):
            resp = self.delete(driver_id)
            if resp.status not in (200, 404):
                leftovers.append((driver_id, resp.status))
        return leftovers

    def sweep_orphans(self) -> list:
        """Remove QAAUTO drivers left by an earlier aborted run (found by name, never by id guesswork)."""
        removed = []
        for row in self.list(search=QA_PREFIX).data["items"]:
            if str(row["name"]).startswith(QA_PREFIX):
                self._owned[row["id"]] = row["name"]
                if self.delete(row["id"]).status == 200:
                    removed.append(row["id"])
        return removed

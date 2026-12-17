"""Advanced Alerts API client (Playwright APIRequestContext) with a built-in safety guard.

Design rules (see Advanced_Alerts_Automation_Strategy.md):
- One thin client, no business logic. Returns ApiResponse(endpoint, status, body, ms).
- Tokens live in memory only and are masked before anything is attached to a report.
- Every MUTATING call passes `check_mutation` first: only QA_AUTO_* records created by this run may be
  created, changed or deleted, always disabled / App-only on creation. Pre-existing rules and real events
  can never be touched by accident.
"""
import json
import re
import time
from dataclasses import dataclass

DEFAULT_BASE = "https://beta2.trackofy.com/trackofy_api_new//alert-module/api/"
QA_PREFIX = "QA_AUTO_"
MAX_BULK = 2  # an ADAS save creates alarms x units rules; never more than this in one QA call

READ_ENDPOINTS = (
    "alert_analytics", "alert_events_list", "alert_rules_list", "alert_rule_detail", "alert_types",
    "alert_type_conditions", "severities", "notification_channels", "alert_rules_vehicle_groups",
    "alert_rules_eligible_vehicles", "adas_catalogue", "adas_rules_list", "adas_rule_detail",
    "can_protocols", "can_protocol_metrics", "can_protocol_vehicles", "can_rules_list", "can_rule_detail",
)
MUTATING_ENDPOINTS = (
    "alert_event_ack", "alert_event_read", "alert_event_resolve",
    "alert_rule_create", "alert_rule_update", "alert_rule_status", "alert_rule_delete",
    "adas_rule_save", "adas_rule_update", "adas_rule_status", "adas_rule_delete",
    "can_rule_save", "can_rule_update", "can_rule_status", "can_rule_delete",
)
ENDPOINTS = READ_ENDPOINTS + MUTATING_ENDPOINTS  # 33
CREATE_ENDPOINTS = ("alert_rule_create", "adas_rule_save", "can_rule_save")
UPDATE_ENDPOINTS = ("alert_rule_update", "adas_rule_update", "can_rule_update")
FAMILY_OF = {"alert": "fleet", "adas": "adas", "can": "can"}

_SENSITIVE_KEYS = {"emails", "mobiles", "email", "mobile", "authorization", "token", "password"}
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")


class UnsafeMutation(AssertionError):
    """Raised BEFORE sending: the call would touch a record this run does not own."""


@dataclass
class ApiResponse:
    endpoint: str
    status: int
    body: dict
    ms: int

    @property
    def data(self):
        return self.body.get("data") if isinstance(self.body, dict) else None

    @property
    def errors(self) -> list:
        return (self.body.get("errors") or []) if isinstance(self.body, dict) else []


@dataclass(frozen=True)
class QaRecord:
    family: str      # fleet | adas | can
    record_id: int
    name: str
    account: str


class QaRegistry:
    """Rules created (or adopted after verification) by this run."""

    def __init__(self):
        self._records: list[QaRecord] = []
        self._events: set[int] = set()

    def add(self, family: str, record_id, name: str, account: str):
        rec = QaRecord(family, int(record_id), name, account)
        if rec not in self._records:
            self._records.append(rec)
        return rec

    def discard(self, family: str, record_id):
        self._records = [r for r in self._records if not (r.family == family and r.record_id == int(record_id))]

    def add_event(self, event_id: int):
        """Seeded QA-owned events (e.g. inserted by the dev team) that may be acknowledged."""
        self._events.add(int(event_id))

    def records(self, account: str | None = None) -> list[QaRecord]:
        return [r for r in self._records if account is None or r.account == account]

    def owns(self, endpoint: str, body: dict) -> bool:
        if endpoint in ("alert_event_ack", "alert_event_read", "alert_event_resolve"):
            try:
                return int(body.get("event_id")) in self._events
            except (TypeError, ValueError):
                return False
        family = FAMILY_OF[endpoint.split("_")[0]]
        owned = {r.record_id for r in self._records if r.family == family}
        ids = []
        for key in ("alert_rule_id", "adas_rule_id", "adas_rule_ids", "can_rule_id", "can_rule_ids"):
            value = body.get(key)
            if value is None:
                continue
            ids.extend(value if isinstance(value, list) else [value])
        try:
            ids = [int(i) for i in ids]
        except (TypeError, ValueError):
            return False
        return bool(ids) and all(i in owned for i in ids)


def mask(obj):
    """Copy of obj with recipients/tokens masked - used for report attachments."""
    if isinstance(obj, dict):
        return {k: ("<masked>" if k.lower() in _SENSITIVE_KEYS and obj[k] not in (None, [], "", False) else mask(v)) for k, v in obj.items()}
    if isinstance(obj, list):
        return [mask(x) for x in obj]
    if isinstance(obj, str):
        return _EMAIL.sub("<email>", obj)
    return obj


def _attach(label: str, payload):
    try:
        import allure
        allure.attach(json.dumps(mask(payload), indent=1, default=str)[:20000], name=label, attachment_type=allure.attachment_type.JSON)
    except Exception:
        pass


class AlertsApi:
    def __init__(self, account: str, request_context, token_provider, registry: QaRegistry | None = None, base: str = DEFAULT_BASE):
        self.account = account
        self._rc = request_context
        self._provider = token_provider           # callable(force=False) -> raw token; never logged
        self._registry = registry or QaRegistry()
        self._base = base

    @property
    def registry(self) -> QaRegistry:
        return self._registry

    # ------------------------------------------------------------------ headers
    @staticmethod
    def _bearer(token: str) -> str:
        return token if token.lower().startswith("bearer ") else f"Bearer {token}"

    def _headers(self, force_refresh: bool = False) -> dict:
        return {"Content-Type": "application/json", "Authorization": self._bearer(self._provider(force_refresh))}

    # ------------------------------------------------------------------ guard
    def check_mutation(self, endpoint: str, body: dict):
        """Raise UnsafeMutation unless this call only touches QA_AUTO_ records owned by this run."""
        body = body or {}
        if endpoint in ("alert_event_ack", "alert_event_read", "alert_event_resolve"):
            if not self._registry.owns(endpoint, body):
                raise UnsafeMutation(f"{endpoint}: event {body.get('event_id')!r} is not a seeded QA event")
            return
        if endpoint in CREATE_ENDPOINTS:
            name = str(body.get("name", ""))
            if not name.startswith(QA_PREFIX):
                raise UnsafeMutation(f"{endpoint}: name must start with {QA_PREFIX}")
            if body.get("is_active") is not False:
                raise UnsafeMutation(f"{endpoint}: QA rules must be created disabled (is_active=False)")
            if len(body.get("vehicle_ids") or []) * max(1, len(body.get("alert_master_ids") or [1])) > MAX_BULK:
                raise UnsafeMutation(f"{endpoint}: bulk size above {MAX_BULK}")
        else:
            if not self._registry.owns(endpoint, body):
                raise UnsafeMutation(f"{endpoint}: target is not a rule created by this run: {body}")
        self._check_channels(endpoint, body)

    @staticmethod
    def _check_channels(endpoint: str, body: dict):
        if endpoint.endswith("_status") or endpoint.endswith("_delete"):
            return
        if "notification" in body:  # fleet / can
            if (body["notification"] or {}).get("channels") != ["app"] or (body["notification"] or {}).get("emails") or (body["notification"] or {}).get("mobiles"):
                raise UnsafeMutation(f"{endpoint}: QA rules must use the App channel only, no recipients")
        if endpoint.startswith("adas"):
            if body.get("email_enabled") or body.get("whatsapp_enabled"):
                raise UnsafeMutation(f"{endpoint}: QA ADAS rules must be App only")

    # ------------------------------------------------------------------ calls
    def post(self, endpoint: str, body: dict | None = None, *, token: str | None = None) -> ApiResponse:
        body = {} if body is None else body
        if endpoint in MUTATING_ENDPOINTS and token is None:
            self.check_mutation(endpoint, body)
        elif endpoint in MUTATING_ENDPOINTS:
            raise UnsafeMutation("mutating calls with a foreign token are not allowed; use anonymous() for auth probes")
        resp = self._send(endpoint, body, token)
        if resp.status == 401 and token is None:           # token expired mid-run: refresh once
            resp = self._send(endpoint, body, None, force_refresh=True)
        self._after(endpoint, body, resp)
        _attach(f"{endpoint} -> {resp.status} ({resp.ms} ms)", {"request": body, "response": resp.body})
        return resp

    def _send(self, endpoint, body, token, force_refresh=False) -> ApiResponse:
        headers = self._headers(force_refresh) if token is None else {"Content-Type": "application/json", "Authorization": self._bearer(token)}
        t0 = time.perf_counter()
        r = self._rc.post(f"{self._base}{endpoint}.php", headers=headers, data=json.dumps(body))
        ms = int((time.perf_counter() - t0) * 1000)
        try:
            payload = r.json()
        except Exception:
            payload = {"_raw": r.text()[:200]}
        return ApiResponse(endpoint, r.status, payload, ms)

    def anonymous(self, endpoint: str, authorization: str | None = None, method: str = "POST") -> tuple[int, dict]:
        """Authentication probe: EMPTY body, never a valid token. Safe on mutating endpoints."""
        headers = {"Content-Type": "application/json"}
        if authorization:
            if authorization == self._provider(False) or authorization == self._bearer(self._provider(False)):
                raise UnsafeMutation("anonymous() must not be given a valid token")
            headers["Authorization"] = authorization
        r = self._rc.fetch(f"{self._base}{endpoint}.php", method=method, headers=headers, data="{}" if method == "POST" else None)
        try:
            payload = r.json()
        except Exception:
            payload = {}
        return r.status, payload

    def post_raw(self, endpoint: str, raw: str | None, content_type: str | None = "application/json") -> ApiResponse:
        """Send a raw (possibly malformed) body to a READ endpoint with the valid token - for input-handling tests."""
        if endpoint not in READ_ENDPOINTS:
            raise UnsafeMutation("post_raw() is for read endpoints only")
        headers = {"Authorization": self._bearer(self._provider(False))}
        if content_type:
            headers["Content-Type"] = content_type
        t0 = time.perf_counter()
        r = self._rc.post(f"{self._base}{endpoint}.php", headers=headers, data=raw)
        ms = int((time.perf_counter() - t0) * 1000)
        try:
            payload = r.json()
        except Exception:
            payload = {"_raw": r.text()[:200]}
        return ApiResponse(endpoint, r.status, payload, ms)

    def get_probe(self, endpoint: str) -> int:
        """GET with a valid token and no body (nothing can be mutated); expected 405."""
        return self._rc.get(f"{self._base}{endpoint}.php", headers=self._headers()).status

    def response_headers(self, endpoint: str = "alert_types") -> dict:
        if endpoint not in READ_ENDPOINTS:
            raise UnsafeMutation("response_headers() is for read endpoints only")
        r = self._rc.post(f"{self._base}{endpoint}.php", headers=self._headers(), data="{}")
        return {k.lower(): v for k, v in r.headers.items()}

    def preflight(self, endpoint: str, origin: str) -> tuple[int, dict]:
        r = self._rc.fetch(f"{self._base}{endpoint}.php", method="OPTIONS", headers={
            "Origin": origin, "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "authorization,content-type"})
        return r.status, {k.lower(): v for k, v in r.headers.items()}

    # ------------------------------------------------------------------ bookkeeping
    def _after(self, endpoint: str, body: dict, resp: ApiResponse):
        """Auto-register anything a create/save call produced - even a call a test expected to FAIL."""
        if endpoint not in CREATE_ENDPOINTS or not 200 <= resp.status < 300:
            return
        name, data = body.get("name", ""), resp.data
        if endpoint == "alert_rule_create" and isinstance(data, dict) and data.get("alert_rule_id") is not None:
            self._registry.add("fleet", data["alert_rule_id"], name, self.account)
        elif endpoint == "adas_rule_save" and isinstance(data, list):
            for row in data:
                self._registry.add("adas", row.get("adas_rule_id") or row.get("rule_id"), name, self.account)
        elif endpoint == "can_rule_save" and isinstance(data, list):
            for row in data:
                self._registry.add("can", row["can_rule_id"], name, self.account)

    def cleanup_owned(self) -> list[str]:
        """Delete every record this run created in this account. Returns problems (empty list = clean)."""
        problems = []
        for rec in self._registry.records(self.account):
            try:
                if rec.family == "fleet":
                    d = self.post("alert_rule_detail", {"alert_rule_id": rec.record_id})
                    if d.status == 404:
                        self._registry.discard(rec.family, rec.record_id)
                        continue
                    if not str(d.data.get("name", "")).startswith(QA_PREFIX):
                        problems.append(f"fleet {rec.record_id}: name no longer QA_AUTO_, NOT deleted")
                        continue
                    r = self.post("alert_rule_delete", {"alert_rule_id": rec.record_id, "row_version": d.data["row_version"]})
                elif rec.family == "adas":
                    d = self.post("adas_rule_detail", {"adas_rule_id": rec.record_id})
                    if d.status == 404:
                        self._registry.discard(rec.family, rec.record_id)
                        continue
                    if not str(d.data.get("name", "")).startswith(QA_PREFIX):
                        problems.append(f"adas {rec.record_id}: name no longer QA_AUTO_, NOT deleted")
                        continue
                    r = self.post("adas_rule_delete", {"adas_rule_ids": [rec.record_id]})
                else:
                    d = self.post("can_rule_detail", {"can_rule_id": rec.record_id})
                    if d.status == 404:
                        self._registry.discard(rec.family, rec.record_id)
                        continue
                    if not str(d.data.get("name", "")).startswith(QA_PREFIX):
                        problems.append(f"can {rec.record_id}: name no longer QA_AUTO_, NOT deleted")
                        continue
                    r = self.post("can_rule_delete", {"can_rule_ids": [rec.record_id]})
                if r.status == 200:
                    self._registry.discard(rec.family, rec.record_id)
                else:
                    problems.append(f"{rec.family} {rec.record_id}: delete returned {r.status}")
            except Exception as exc:  # keep going: one failure must not hide the others
                problems.append(f"{rec.family} {rec.record_id}: {type(exc).__name__}: {exc}")
        return problems

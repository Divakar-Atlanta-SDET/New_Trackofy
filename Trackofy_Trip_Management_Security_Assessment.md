# Trackofy – Trip Management Module
## Security Assessment Report

| | |
|---|---|
| Target (UI) | `https://staging.trackofy.com` (Settings → Trip Management) |
| Target (API) | `https://beta2.trackofy.com/trackofy_api_new/route_trip_api.php` (legacy RPC) and `https://beta2.trackofy.com/api/trip-management/*` (newer REST) |
| Scope authorised by | Divakar (both hosts, non-production; "also craft direct API requests") |
| Test type | Authenticated grey-box + unauthenticated probing, manual, low-volume, non-destructive |
| Test account | `sys_username` tarun_01, `user_id` 2999, `service_id` 66611 (synthetic/QA account) |
| Date | 08 Dec 2026 (IST) |
| Method | Requests issued from the authenticated browser session (same auth the app uses) and crafted direct calls. All test data created was removed. No DoS, no bulk data harvesting, no third-party records retained. |

> **Responsible-testing note:** The unauthenticated data-exposure issue (SEC-01) was proven using the tester's **own** `user_id` only. Account enumeration was limited to 8 ids to demonstrate the parameter is honoured; no other users' personal data was collected or stored.

---

## 1. Executive summary

The legacy RPC endpoint (`route_trip_api.php`) is, on the whole, **well defended**: it enforces JWT signature verification, object-level authorization (tenant isolation) on every method tested, strict integer validation on `trip_id`, and parameterised queries (no SQL injection). Those controls are called out in §5 as confirmed-good.

However, the assessment found **one High-severity flaw and several Medium-severity issues**, most of them on the **newer `/api/trip-management/*` surface** and in error/financial handling:

| ID | Finding | Severity |
|---|---|---|
| **SEC-01** | `/api/trip-management/list` returns a user's trips with **no authentication**, keyed off a client-supplied `user_id` (enumerable; exposes vehicle reg, locations, routes) | **High** |
| SEC-02 | Verbose errors: malformed JWT triggers an uncaught PHP exception with full stack trace and absolute server paths | Medium |
| SEC-03 | Server trusts client-supplied `fx_rate` when saving expenses → arbitrary control of recorded INR cost | Medium |
| SEC-04 | No server-side sanitisation of free-text fields (`invoice_no`, `remark`) → stored-XSS / CSV-injection sink | Medium |
| SEC-05 | No rate limiting observed on the unauthenticated list endpoint (amplifies SEC-01) | Medium |
| SEC-06 | JWT (and `adas_token`) stored in `localStorage` with a 48 h lifetime | Low |
| SEC-07 | `Authorization` accepted with or without the `Bearer ` prefix | Info |
| SEC-08 | Application/exception errors returned with HTTP 200 | Low |
| SEC-09 | `user_id` accepted in request bodies (ignored when a token is present) — inconsistent identity model | Low |
| SEC-10 | Oversized numeric `amount` (1e308) → generic `server_error` | Low |

**Not tested from this environment (recommended manual follow-up):** CORS policy (arbitrary-origin reflection), TLS configuration, and raw security response headers (HSTS, CSP, X-Frame-Options, X-Content-Type-Options) — the cloud egress proxy blocks the API host for `curl`, and browser JavaScript cannot spoof `Origin` or read raw cross-origin headers. See §6.

---

## 2. Scope and method

- **In scope:** Trip Management UI and its two API surfaces on `beta2.trackofy.com`. Authorised for direct API requests, non-production only.
- **Approach:** Mapped the API by instrumenting `fetch`/XHR in the authenticated session, then issued controlled requests (missing/invalid/forged tokens, IDOR by object id and by `user_id`, SQL/NoSQL/type payloads on parameters, free-text injection markers, mass-assignment fields, boundary values, a small rate-limit burst).
- **Safety:** Benign marker payloads only (`alert(1)`, `OR '1'='1'` as literals). Writes were made only to the tester's own trip (`TR-000017`, id 17) and **deleted afterwards** (verified 0 remaining). No deletes against existing data, no high-volume traffic.

### API model discovered
- **Legacy RPC:** `POST /trackofy_api_new/route_trip_api.php` with JSON `{ "trip_id": <int>, "method": "<name>", … }` and header `Authorization: <JWT>`. Methods observed: `get_trips`, `get_trip`, `get_trip_expenses`, `get_trip_cost_estimate`, `get_trip_cost_variance`, `get_trip_confirmation`, `get_expense_categories`, `save_trip_expense`, `delete_trip_expense`.
- **Newer REST:** `POST /api/trip-management/list` (Laravel-style validation: returns `422` with an `errors` object).
- **Auth token:** JWT, `HS256`, claims `{iat, exp, sys_username, user_id, is_r}`, ~48 h lifetime, held in `localStorage` (keys `token`, `adas_token`).

---

## 3. Findings (detailed)

### SEC-01 — Unauthenticated trip-data exposure via client-supplied `user_id` (Broken Object/Function-Level Authorization)
**Severity: High** (OWASP API1:2023 BOLA + API2 Broken Authentication). Likelihood high (no credentials needed, parameter trivially enumerable); impact high (confidential fleet data for any account).

**Affected asset:** `POST https://beta2.trackofy.com/api/trip-management/list`

**Preconditions / role:** None. No authentication token required.

**Steps to reproduce:**
1. Send, with **no `Authorization` header and no cookies** (`credentials:'omit'`):
   ```
   POST /api/trip-management/list
   Content-Type: application/json

   {"user_id": 2999}
   ```
2. Observe `HTTP 200` and a full trip list for that user.
3. Change `user_id` to another value (e.g. `1`) → `{"status":true,...,"No trip found."}` for empty accounts, i.e. the supplied id is honoured and enumerable.

**Evidence (sanitised, tester's own id only):**
```
no token + {user_id:2999}  -> 200, status:true, 2 trips, first trip_id "116"
no token + {user_id:2998}  -> 200, 0 trips
no token + {user_id:1}     -> 200, "No trip found."
(credentials omitted -> no cookie/session involved; identity came only from the body)
```
Fields returned per trip include: `trip_name`, `veh_reg` (vehicle registration), `route_name`, `origin`, `destination`, `source/destination_geofence_name`, `service_id`, `user_id`, `start_time`/`end_time`, `total_distance`, `fuel_consumption`, `overspeed`, `challan_no`.

**Expected vs actual:** Expected `401/403` without a valid token and identity derived from the token. Actual: data returned unauthenticated, keyed off the request body.

**Security impact:** Any unauthenticated internet client can enumerate `user_id` values and harvest every account's trip operational data — vehicle registrations, named locations/routes, schedules and distances. Cross-tenant confidentiality breach.

**Root cause:** The route derives identity from a request parameter instead of the authenticated principal, and the auth middleware that protects the legacy endpoint is not applied here.

**Remediation:**
- Require a valid token on this route (apply the same auth middleware as `route_trip_api.php`).
- Derive `user_id`/`service_id` **server-side from the token**; never accept it from the client. Ignore/reject a body `user_id`.
- Add an authorization check that the resolved principal may only read its own `service_id` scope.
- Audit **all** `/api/trip-management/*` (and sibling `/api/*`) routes for the same pattern.

**Retest:** Open.

---

### SEC-02 — Verbose error / stack-trace disclosure on malformed JWT
**Severity: Medium** (OWASP API8 Misconfiguration). 

**Affected asset:** `route_trip_api.php` auth layer (`auth.php`, Firebase `php-jwt`).

**Steps:** Send any request with a malformed `Authorization` value, e.g. `Authorization: Bearer abc.def.ghi` or an empty bearer.

**Evidence (sanitised):**
```
HTTP 200
<b>Fatal error</b>: Uncaught DomainException: Syntax error, malformed JSON in
E:\Application\htdocs\trackofy_api_new\vendor\firebase\php-jwt\src\JWT.php:524 ...
#1 E:\Application\htdocs\trackofy_api_new\auth.php(148): Firebase\JWT\JWT::decode('', ...)
```
(The `alg:none` and tampered-payload tests produced the same uncaught exception rather than a clean `401`.)

**Impact:** Discloses OS (Windows), absolute web-root path (`E:\Application\htdocs\trackofy_api_new\...`), library/vendor in use and version path, and internal file/line structure — valuable reconnaissance for an attacker. Returned with HTTP 200, so it is not even flagged as an error by middleboxes.

**Remediation:** Wrap `JWT::decode` in try/catch; on any decode failure return a generic `401 {"message":"invalid token"}`. Disable `display_errors` in production/staging; log full traces server-side only. Set `ini_set('display_errors','0')` and a global exception handler.

**Retest:** Open.

---

### SEC-03 — Client-controlled FX rate corrupts recorded expense cost (Mass Assignment / BOPLA)
**Severity: Medium** (OWASP API3 Broken Object Property Level Authorization; financial integrity).

**Affected asset:** `route_trip_api.php` method `save_trip_expense`.

**Steps (on tester's own trip 17, then deleted):**
1. `save_trip_expense` with `{"amount":5,"currency_code":"USD","fx_rate":0.0001, ...}`.
2. Read it back with `get_trip_expenses`.

**Evidence:**
```
stored: amount 5 USD, fx_rate ".00010000", base_amount ".00"
(server computed base_amount = amount × client fx_rate = 5 × 0.0001 ≈ 0.00)
```

**Impact:** A user can set an arbitrary FX rate on any non-INR expense, making the recorded INR `base_amount` arbitrarily low or high. This directly corrupts trip cost totals, cost-variance and any accounting/reporting built on the module (e.g., understating spend to hide it, or inflating reimbursements).

**Root cause:** The server persists and trusts the client-supplied `fx_rate` instead of looking it up server-side.

**Remediation:** Resolve `fx_rate` server-side from an authoritative source for `(currency_code, expense_date)`; reject or ignore a client-supplied rate. Validate `base_amount` server-side; never accept it from the client. Add sane bounds on `fx_rate` and `amount`.

**Retest:** Open.

---

### SEC-04 — No server-side sanitisation of free-text fields (stored-XSS / CSV-injection sink)
**Severity: Medium** (OWASP API8 / injection). Current web UI escapes on render, so this is defence-in-depth + export risk.

**Affected asset:** `save_trip_expense` fields `invoice_no`, `remark` (and likely other free-text fields such as trip/stop notes).

**Steps:** Save an expense with `remark = QA_Claude'"><img src=x onerror=alert(1)> OR '1'='1` and `invoice_no = QA'"<b>x</b>--`.

**Evidence:** The API stored and echoed the values **verbatim**:
```
"invoice_no":"QA'\"<b>x</b>--",
"remark":"QA_Claude'\"><img src=x onerror=alert(1)> OR '1'='1"
```
- In the Angular UI the value renders as inert text (framework auto-escaping) — **no XSS in the current web client**.
- The SQL marker was stored as literal data — **no SQL injection** (parameterised queries).

**Impact:** The data is persisted unsanitised. Any consumer that does **not** auto-escape — CSV/Excel export (formula injection via a leading `=`,`+`,`-`,`@`), PDF/HTML report generation, email, a future/native client, or an admin dashboard — would execute or mis-handle it. The module already exposes Excel/CSV/PDF export buttons.

**Remediation:** Normalise/encode on output per context; for CSV, prefix fields beginning with `= + - @ \t \r` with `'`. Consider input allow-listing for `invoice_no`. Keep the Angular escaping, but do not rely on it as the only control.

**Retest:** Open.

---

### SEC-05 — No rate limiting observed on the unauthenticated list endpoint
**Severity: Medium** (amplifies SEC-01).

**Evidence:** 15 concurrent unauthenticated `POST /api/trip-management/list` requests → **15 × HTTP 200, no 429**, in ~5.4 s. (Volume was deliberately kept low; this is indicative, not a full throttling test.)

**Impact:** With no authentication (SEC-01) and no throttling, `user_id` space can be enumerated at speed to harvest all accounts' trip data.

**Remediation:** Apply per-IP/global rate limiting and anomaly detection on `/api/*`, especially before auth is fixed. After SEC-01 is fixed, keep rate limiting as defence-in-depth.

**Retest:** Open.

---

### SEC-06 — JWT and `adas_token` stored in `localStorage`; long token lifetime
**Severity: Low.** Tokens in `localStorage` are readable by any JavaScript, so any XSS (see SEC-04 sinks / third-party scripts) yields full account-token theft. The JWT also has a ~48 h validity with no evidence of server-side revocation.

**Remediation:** Prefer `HttpOnly`, `Secure`, `SameSite` cookies for the session token; if `localStorage` must stay, shorten lifetime, add refresh-token rotation and server-side revocation, and tighten CSP to limit script injection.

---

### SEC-07 — Lax `Authorization` scheme parsing *(Informational)*
The API accepts the token **with or without** the `Bearer ` prefix (`Authorization: <jwt>` and `Authorization: Bearer <jwt>` both succeed). Not exploitable on its own; tighten to a single expected format.

### SEC-08 — Application errors returned as HTTP 200 *(Low)*
Logical errors (`trip_access_denied`, `unknown_method`, `server_error`) and even uncaught exceptions (SEC-02) return HTTP 200. This hinders monitoring/WAF logic and masks failures. Use appropriate 4xx/5xx codes.

### SEC-09 — `user_id` accepted in request bodies *(Low)*
On `/api/trip-management/list`, when a valid token is present the body `user_id` is **ignored** (good), but it is still accepted; when the token is absent it is **trusted** (SEC-01). Remove client `user_id` from identity decisions entirely so there is one consistent, token-derived identity model.

### SEC-10 — Oversized numeric input → generic `server_error` *(Low)*
`save_trip_expense` with `amount: 1e308` returns `{"status":0,"msg":"server_error"}` (likely a DB range error caught generically — no stack trace leaked here, unlike SEC-02). Add explicit numeric range validation and a precise error.

---

## 4. Tests performed (coverage matrix)

| Area | Test | Result |
|---|---|---|
| AuthN | No token (legacy) | `401 Authorization header missing` ✅ |
| AuthN | Malformed token | Uncaught exception + stack trace → **SEC-02** |
| AuthN | `alg:none` forgery | Rejected ✅ |
| AuthN | Tampered payload, original signature | Rejected ✅ |
| AuthN | No token (new list endpoint) | Data returned → **SEC-01** |
| AuthZ (object) | `get_trip`/expenses/cost/confirmation with foreign `trip_id` | `trip_access_denied` ✅ |
| AuthZ (write) | `save_trip_expense` to foreign `trip_id` | `trip_access_denied` ✅ |
| AuthZ (BOLA) | `list` with arbitrary `user_id` (+token) | Body id ignored ✅ / (no token) honoured → **SEC-01** |
| Injection | `trip_id` = SQLi strings, `'`, `UNION`, `;--`, array, `{$ne}` | All `trip_id_required` ✅ |
| Injection | `method` unknown / missing | `unknown_method` / `400` ✅ |
| Injection | Malformed JSON body | `400` ✅ |
| Injection | SQL marker in `remark`/`invoice_no` | Stored as literal (no SQLi) ✅ / unsanitised → **SEC-04** |
| Mass assignment | client `fx_rate`/`base_amount` | Trusted → **SEC-03** |
| Validation | negative / zero `amount` | `amount_required` ✅ |
| Validation | overflow `amount` (1e308) | `server_error` → **SEC-10** |
| Abuse | 15× unauth burst | No 429 → **SEC-05** |
| Config | Stack-trace/path disclosure | **SEC-02** |
| Token handling | `localStorage` storage, lifetime | **SEC-06** |
| CORS / TLS / headers | — | **Not tested here (see §6)** |

---

## 5. Controls confirmed working (positives)

- **JWT integrity:** `alg:none` and payload-tampering both rejected; signature verification is sound.
- **Object-level authorization / tenant isolation** on the legacy endpoint: every read and the write (`save_trip_expense`) returns `trip_access_denied` for objects outside the caller's `service_id`.
- **Strong `trip_id` validation:** strictly integer; SQLi strings, arrays and NoSQL operator objects are all rejected before any query.
- **No SQL injection:** injection markers are stored as literal data (parameterised queries).
- **Server-side amount validation:** zero/negative amounts rejected.
- **Missing-auth handling** on the legacy endpoint returns `401`.
- **Angular output escaping** neutralises the stored markers in the current web UI.

---

## 6. Not tested / recommended follow-up

The cloud testing environment's egress proxy blocks `beta2.trackofy.com` for command-line tools, and browser JavaScript cannot set the `Origin` header or read raw cross-origin response headers. The following were therefore **not** assessed and should be checked manually (curl/Burp from an unrestricted host):

1. **CORS policy** — whether `Access-Control-Allow-Origin` reflects an arbitrary `Origin` (and whether `Allow-Credentials` is set). The app does allow `staging.trackofy.com → beta2` cross-origin reads; confirm it is a strict allow-list, not reflection/`*`.
2. **Security headers** — `Strict-Transport-Security`, `Content-Security-Policy`, `X-Frame-Options`/frame-ancestors, `X-Content-Type-Options`, `Referrer-Policy`, and removal of `Server`/`X-Powered-By`.
3. **TLS configuration** — protocol/cipher support, certificate validity.
4. **Full `/api/*` route inventory** — enumerate sibling routes (detail, create, update, cost, export) and retest each for the SEC-01 pattern.
5. **Cross-account BOLA on writes** and status-transition tampering — verify with **two synthetic accounts** (not attempted here to avoid touching third-party data). **Partially retested 2026-12-08 — see §6a.** Reads and `save_trip_expense` confirmed denied both directions with a real second account; status-transition tampering still not covered (no safe, confirmed method name for a status-change call was available this pass).
6. **File upload** on expense attachments — type/size/content validation, path handling, AV (not exercised).
7. **Formal rate-limiting / brute-force** testing in a controlled window.

---

## 6a. Follow-up retest — cross-account BOLA (2026-12-08)

A second synthetic account (`ADAS_TEST_USERNAME`, `user_id` 36410, genuinely separate `service_id`/tenant from the original `user_id` 2999 account — confirmed via each account's own JWT and its own distinct trip list, 85 trips vs. 2) was provisioned to close item 5 above as far as it safely could be closed.

**Method:** real UI login as each account, bearer token read from `localStorage` for each, then direct calls to `route_trip_api.php` swapping tokens and `trip_id`s across the two accounts. No third-party data involved — both accounts are tester-controlled.

**Reads, both directions:**
```
adas token -> main trip_id (get_trip)            -> 403 {"status":0,"msg":"trip_access_denied"}
adas token -> main trip_id (get_trip_expenses)   -> 403 {"status":0,"msg":"trip_access_denied"}
main token -> adas trip_id (get_trip)            -> 403 {"status":0,"msg":"trip_access_denied"}
```

**Write, both directions** (`save_trip_expense` against the other account's real `trip_id`, full field set incl. `amount`/`currency_code`/`fx_rate`/`invoice_no`/`remark`):
```
adas token -> save_trip_expense on main trip_id  -> 403 {"status":0,"msg":"trip_access_denied"}
main token -> save_trip_expense on adas trip_id  -> 403 {"status":0,"msg":"trip_access_denied"}
```

The access check rejects the call before any field validation runs, on every path tried, in both directions. **No rollback was needed — nothing was written.**

**Verdict:** Object-level authorization on the legacy RPC endpoint holds under a real cross-account test, for every method tried (reads + `save_trip_expense`). This upgrades the §5 "confirmed-good" control from single-account/unspecified-second-party testing to a genuine two-tenant confirmation.

**Still open:** status-transition tampering (e.g. a cross-account cancel/status-change call) was not tested — no mutating status-change method name was confirmed this pass, and guessing at method names against a live write endpoint was judged too risky to do blindly. This remains a real, narrow gap, not a resolved item.

---

## 7. Prioritised remediation

1. **Now (High):** Put `/api/trip-management/list` (and all `/api/*`) behind authentication; derive identity from the token; stop trusting body `user_id` (**SEC-01, SEC-09**). Add rate limiting (**SEC-05**).
2. **Next (Medium):** Server-side FX lookup and `base_amount` computation (**SEC-03**); disable verbose errors / generic 401s with server-side logging (**SEC-02**); output-encoding + CSV-injection defence on free-text (**SEC-04**).
3. **Then (Low/Info):** Move tokens to `HttpOnly` cookies or harden lifetime/revocation (**SEC-06**); correct HTTP status codes (**SEC-08**); strict `Authorization` parsing (**SEC-07**); numeric range validation (**SEC-10**); complete the §6 follow-ups.

---

## 8. Test-data cleanup
All artefacts created during testing were removed:
- Expenses added to trip `TR-000017` (ids 38, 39) → **deleted** (`get_trip_expenses` confirms 0 remaining).
- No trips, cost types, rates or configuration were created or modified in this session.

*Evidence in this report is sanitised: JWT/token values masked, only the tester's own account (`user_id 2999`) data referenced. Severities reflect observed impact and exploitability on staging; confirm business impact and any CVSS scoring with the product owner.*

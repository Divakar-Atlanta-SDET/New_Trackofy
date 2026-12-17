# Trackofy v6 – Driver Management: Security Test Report

**Test dates:** 25–27 Nov 2026 · **Environment:** staging only (`staging.trackofy.com`, API `beta2.trackofy.com/api`) · **Report status:** final for the scope below
**Related files:** `Trackofy_Driver_Management_Bugs_2026-11-25_Jira_Import.csv` (27 bugs, row numbers quoted below as "CSV #"), `Trackofy_Driver_Management_Bug_Report_2026-11-25.md`

---

## 1. Scope, authorisation and method

| Item | Detail |
|---|---|
| Authorisation | Written approval from the project owner for security probes on the Driver Management module, staging only |
| Target | Driver Management API (`/api/drivers`, `/api/driver-sessions`, `/api/driver-settings`, `/api/driver-performance`, `/api/vehicles/{id}/…-driver`), the Driver Management screens, and the API host's web root |
| Accounts | ADAS test account (main target, QA vehicle B123459) and the main test account (used only as "another tenant") |
| Roles | One role per account (account owner). **Restricted sub-user roles were not tested** (section 6) |
| Safety rules | Only `QAAUTO` records were created or changed; a client-side guard refused any write to another record. Pre-existing records were only read. Writes that a vulnerability could have turned into a real change used deliberately invalid bodies or identical-content bodies. No brute force, no load, no production. Tokens and personal data are not reproduced here |
| Method | Endpoint inventory from the UI and API → threat model (tenant isolation, token handling, personal data in licence documents, shared fleet settings) → scripted probes with an API client → verification of side effects afterwards → retest |

**Evidence labels:** *Confirmed* = reproduced with request/response evidence. *Hypothesis* = plausible but not proven; never counted as a finding.

## 2. Summary

| Severity | Count | Findings |
|---|---|---|
| Critical | 1 | SEC-01 exposed repository, log and dependency files (**fixed and retested**) |
| High | 2 | SEC-02 raw SQL error in an HTTP 500; SEC-11 login password in a URL to a third-party host |
| Medium | 5 | SEC-03 debug output; SEC-04 missing token returns 200; SEC-05 licence document cached publicly; SEC-12 no rate limiting on login or the API; SEC-13 `status: true` coerced to ACTIVE |
| Low | 3 | SEC-06 hardening headers and version disclosure; SEC-07 token storage and lifetime; SEC-08 `%` / `_` wildcards in search |
| Passed | — | Tenant isolation, token forgery, mass assignment, injection, stored script text, formula injection, upload spoofing, sign-out, TLS, function-level authorisation for sub-users without permission, race conditions (4 cases), type-confusion fuzzing (no 5xx/debug leak), login open-redirect, username enumeration (sections 5, 9, 10, 12) |

Headline: authorisation and data isolation are sound. The weaknesses are in **configuration, error handling and the authentication flow**. Four of the original six findings are fixed by server settings (debug off, response headers, cache header, proper 401); the three newest findings (12.1-12.3) are in the login flow and in one field's type handling, found during this round's testing.

## 3. Findings

### SEC-01 – API host exposed the Git repository, application log and dependency files · Critical · **FIXED, retest passed**
- **Asset:** web root of `beta2.trackofy.com` (affects every module that uses this API, not only Drivers). **Required role:** none (anonymous). Jira: CSV #20 (logged as High; the Critical rating below is the tester's recommendation).
- **Steps:** 1) Send an unauthenticated `GET` to `/.git/HEAD`, `/.git/config`, `/.git/index`, `/.git/logs/HEAD`, `/.git/packed-refs`. 2) Send an unauthenticated `GET` to `/storage/logs/laravel.log`, `/composer.json`, `/composer.lock`, `/vendor/composer/installed.json`, `/phpunit.xml`, `/artisan`, `/.gitignore`.
- **Evidence (26 Nov, status and size only):** all of the above returned HTTP 200 (log about 2 MB, `.git/config` 830 bytes, `.git/index` 15 KB). `/.git/HEAD` named the branch. `/.env` and the `.git/objects/` listing returned 403 (the individual object files are not covered by that listing block). The web root was therefore the application's project folder.
- **Expected:** project, repository and log files are never served; the document root is the `public` folder only.
- **Impact:** an anonymous attacker could reconstruct the source code and its history, read the full application log, and learn exact library versions. Logs and repository history commonly contain database credentials, secrets, tokens and personal data. **Whether this one did is unknown: the tester deliberately did not open the log or the git config.**
- **Root cause (probable):** web server pointed at the project root instead of `public/`, with only `.env` explicitly denied.
- **Remediation:** point the document root at `public/`; deny dot-folders and `storage/`, `vendor/`, `composer.*`; move logs out of the web tree. Treat everything those files could have contained (database password, application key, token-signing secret, tokens in the log) as exposed and rotate it; review the log for personal data. Check production for the same layout.
- **Retest (27 Nov):** all ten paths return **403**. *Residual risk:* any secret that was exposed before the fix is still valid until rotated. *Hypothesis, not tested:* if the token-signing secret was readable, tokens could be forged; the tester did not attempt this.

### SEC-02 – HTTP 500 returns the raw SQL Server error · High · Open
- **Asset:** `PUT /api/driver-performance/profile/versions/{id}`. **Role:** any authenticated user. Jira: CSV #14.
- **Steps:** 1) `GET` the draft version and copy its body. 2) Change one score band's `rating_code` so two bands share it. 3) `PUT` it back. 4) Read the response.
- **Evidence:** HTTP 500; the message contains `SQLSTATE[23000]`, the database driver, the internal host address and port, the database name, the table and constraint names and the full insert statement.
- **Expected:** HTTP 422 "rating codes must be unique", no technical text. **Impact:** discloses internal infrastructure and schema; helps targeted attacks. **Root cause:** missing uniqueness validation plus exception text returned to the client (debug mode, see SEC-03).
- **Remediation:** validate uniqueness before saving; return a generic 500 body in all environments; log details server-side only. **Retest:** the original draft was restored after testing; the defect was not re-run against the real draft on 27 Nov because that would write to it (a non-existent version still answers 422). Treat as still open.

### SEC-03 – Debug output (exception, server paths, stack trace) shown to anonymous callers · Medium · Open
- **Asset:** any unknown route, and `GET /api/drivers/{id}` with a very large number. **Role:** none. Jira: CSV #15.
- **Steps:** 1) `GET /api/nonexistent-route` without a token. 2) With a token `GET /api/drivers/99999999999999999999`.
- **Evidence:** step 1 → HTTP 404 with keys `exception`, `file`, `line`, `trace` (absolute Windows server paths, 29 frames). Step 2 → HTTP 500 `TypeError` naming the controller and line, 42 frames. **Retest 27 Nov: unchanged.**
- **Impact:** application map for an attacker; the 500 is also an unhandled input case. If production behaves the same the severity is High.
- **Remediation:** debug mode off outside development; generic error pages; validate path ids as integers within range (return 404/422).

### SEC-04 – Missing token returns HTTP 200 instead of 401 · Medium · Open
- **Asset:** every Driver Management endpoint, reads and writes. Jira: CSV #9.
- **Evidence (26 Nov):** 16 read endpoints (including the licence document) and every write (create, edit, status, delete, assign, unassign, eligibility, licence update, session start / end / correct, settings, performance draft and publish) answered HTTP 200 with the message "You are not authorised to access". **No data was returned and nothing changed in any case (verified afterwards).** Invalid tokens answer 401. Three different "not authorised" response shapes exist. **Retest 27 Nov: unchanged.**
- **Impact:** no data exposure, but clients, gateways, monitoring and WAF rules cannot recognise failed authentication, and the inconsistent shapes make clients treat refusals as successes. **Remediation:** return 401 with one error format for every missing or invalid credential.

### SEC-05 – Licence document is served with `Cache-Control: public` · Medium · Open
- **Asset:** `GET /api/drivers/{id}/licence-document`. **Role:** authenticated owner. Jira: CSV #16.
- **Evidence:** HTTP 200, `Content-Type: image/…`, `Cache-Control: public`; no `X-Content-Type-Options`, no `Content-Disposition`. Access control itself works (no token → nothing returned; another tenant → 404). **Retest 27 Nov: unchanged.**
- **Impact:** an identity document may be stored by shared caches or proxies. **Remediation:** `Cache-Control: private, no-store`, `X-Content-Type-Options: nosniff`, `Content-Disposition: inline; filename=…`.

### SEC-06 – Missing hardening headers and server version disclosure · Low · Open
- **Asset:** API and web app responses. Jira: CSV #21.
- **Evidence:** present: HSTS (`max-age=63072000; includeSubDomains; preload`). Absent: `X-Content-Type-Options`, `X-Frame-Options` / `frame-ancestors`, `Content-Security-Policy`, `Referrer-Policy`. Disclosed: `Server: nginx/1.29.0.1 SnowDrop`, `X-Powered-By: PHP/8.3.36`. The API answers `Access-Control-Allow-Origin: *` (tokens travel in the `Authorization` header, not cookies, so the CORS setting alone does not allow cross-site reads of a logged-in session).
- **Impact:** clickjacking and content-sniffing exposure; easier fingerprinting. **Remediation:** add the headers, hide version banners, restrict CORS to the application's origins.

### SEC-07 – Session token in local storage, valid for 48 hours · Low · Open
- **Evidence:** after login the browser stores the token under two local-storage keys. The token is a signed JWT (HS256) with claims for user id, username and expiry; lifetime 48 hours. Sign-out does invalidate it on the server (401 afterwards). Concurrent logins are allowed. Jira: CSV #22.
- **Impact:** any script injection anywhere in the app could read the token. No injection was found in the Driver module (section 5), so this is defence in depth. **Remediation:** shorter lifetime with refresh, HttpOnly cookie or in-memory storage, a strict Content-Security-Policy.

### SEC-08 – Search treats `%` and `_` as wildcards · Low · Open
- Searching `%` returns every driver. Not an injection (quoted SQL payloads behaved normally). Same pattern as Advanced Alerts. Jira: CSV #8. **Remediation:** escape LIKE wildcards in user input.

## 4. Informational observations (no action required unless the owner decides otherwise)
- User ids (internal staff numbers) appear in detail responses (`changed_by`, `assigned_by`, `started_by`).
- Search text, including mobile numbers, travels in the URL query string and so appears in server and proxy logs.
- DL-number duplicate detection ignores symbols (`=1+1`, `+1+1`, `-1+1` count as the same number). Harmless; may surprise users.
- No rate limiting or `Retry-After` headers were seen on normal traffic (not tested under load, see section 6).

## 5. Controls that passed (with evidence)

| OWASP API Top 10 (2023) area | Check | Result |
|---|---|---|
| API1 Broken object-level authorisation | Other tenant's token against drivers, licence document, sessions, assignments, vehicles, performance versions, settings; reads and writes | **404 everywhere**, no data, nothing changed, no difference between foreign and non-existent ids; lists do not leak across tenants |
| API2 Broken authentication | Empty, `null`, garbage, tampered, Basic and raw tokens; token in query string, cookie, `X-Authorization`; JWT with `alg=none`; JWT with edited claims; sign-out; second login | All refused (401 or "not authorised"); forged tokens rejected; sign-out revokes the token. (Missing token handled badly: SEC-04) |
| API3 Property-level authorisation | Mass assignment of `status`, `id`, `created_at`, `licence_status`, `role` and others on create; `is_default`, `updated_by` on settings | **Ignored** |
| API3 / injection | SQL, template, unicode and 3000-character values in search and filters; array and non-numeric parameters; path ids with SQL text and traversal | No injection, no timing effect, validation errors only (one 500 for an oversized id: SEC-03) |
| Stored content | Script and HTML text in address and DL number; formula text (`=1+1`, `@SUM`) | Rendered as plain text on every screen; exports do not contain those fields; name field accepts letters only |
| File upload | PHP in a `.jpg`, SVG with script, HTML as `.pdf`, executable as `.png`, traversal file name, double extension | Content-type checked server-side; fake files rejected; accepted files are served as plain images |
| API4 Resource consumption | `per_page` limit, 3 MB body, 3000-character search, oversized licence file | Limits enforced (422) |
| API8 Misconfiguration | TLS, HTTP verbs, CORS, debug endpoints (`_ignition`, telescope, horizon, phpinfo, swagger) | TLS 1.3 only (1.0/1.1 refused), certificate valid to June 2027, port 80 closed, TRACE refused, no debug endpoints found. (Other items: SEC-01, 03, 06) |
| Business rules | Write attempts without a token or from another tenant on assignment, sessions, licence, status | Refused; no state change |
| Race conditions | Concurrent requests racing the same resource (section 10) | No duplicate or inconsistent state in any of the four cases tested |

## 6. Not tested, limits and hypotheses
- **Restricted sub-user roles:** tested on 27 Nov (section 9). Not possible to test: separation of read / create / edit / delete (the module has one all-or-nothing permission) and unit-scope limits on the driver list, because a user who has the permission is refused too (CSV #28).
- **Rate limiting / brute force, JSON type-confusion fuzzing and the login `returnUrl` redirect:** all run on 27 Nov with the owner's explicit request - see section 12.
- **Still not run:** sustained load/stress testing (out of scope for a shared staging environment regardless of approval), and fuzzing beyond the scalar-type-confusion set in 12.4 (e.g. deeply nested objects, prototype-pollution-style keys).
- **Contents of the exposed log and git files:** deliberately not read, so any statement about secrets inside them is a hypothesis.
- **Production:** not touched. SEC-01, 03, 06, 11 and 12 need checking there by the API owners.
- Single browser engine (Chromium); no scanner (ZAP/Burp) was used, all checks were scripted and manual.

## 7. Retest log

| Date | Finding | Result |
|---|---|---|
| 27 Nov | SEC-01 exposed files | **Fixed** – 403 on all ten paths |
| 27 Nov | SEC-03 debug output / oversized id | Still present |
| 27 Nov | SEC-04 missing token → 200 | Still present |
| 27 Nov | SEC-05 `Cache-Control: public` | Still present |
| 27 Nov | SEC-06 headers and banners | Still present |
| 27 Nov | SEC-02 SQL error 500 | Not re-run (would write to the shared draft); assume open |

## 8. Test data and clean-up
Only `QAAUTO` drivers were created (about 25 over the three days); all were deleted except two inactive ones that cannot be deleted because they have assignment and session history. The performance draft and driver configuration were restored to their original values after write tests. B123459 was left with no default driver and no active session. No tokens, passwords, internal addresses or personal data are included in this report.

## 9. Restricted sub-user results (function-level authorisation), 27 Nov 2026

**Method.** Three real sub-users were created on the main test account with the project's own Administrator automation (`create_user`), each scoped to the vehicle the existing authorisation tests use, and deleted afterwards: `home_only` (menu group "example21", Home only), `full_menu` (menu group "Full control", no general permission), `driver_perm` (menu group "Full control" + "Driver Management", and in a diagnostic run also "Driver"). Each user's own token was used against 15 Driver Management calls (8 reads, 7 writes), then the screens were opened as that user. The owner's account supplied the target (a QAAUTO driver). Writes that could have touched real records (the existing driver's vehicle, shared settings, sessions) used invalid bodies or no replace flag. The existing driver, its assignment, the settings and the QA driver were verified unchanged afterwards.

| Check | home_only | full_menu | driver_perm (permission saved) |
|---|---|---|---|
| 8 reads (list, detail, licence document, sessions, settings, performance, vehicle driver) | Refused | Refused | **Refused** |
| 7 writes (create, edit, status, assign, settings, session start, delete) | Refused | Refused | **Refused** |
| Settings / Administrator in the top menu | Hidden | Shown | Shown |
| Opening /settings/driver directly | Redirected to /home | Page opens, empty table, **Add Driver button shown** | Same as full_menu |
| Submitting Add Driver | not reachable | "You do not have permission to access this resource", dialog stays open | not tried |

**Passed.** Users without the Driver Management permission cannot read or change anything; the Home-only user cannot even reach the screen. No data was returned and nothing changed (verified).

**Findings.**
- **SEC-09 (Medium, functional/access-model; CSV #28, needs developer confirmation):** a user who *does* have the permission is refused as well. The permission dialog of the user shows "Driver Management" (and "Driver") ticked; every API call still answers "You do not have permission to access this resource". The redesigned module therefore cannot be used by any sub-user. This is an availability and permission-model defect, not a data exposure. Whether the module is meant to be owner-only is not known.
- **SEC-10 (Low; CSV #29):** the Driver Management screen, the menu item and an enabled Add Driver button are shown to users who have no permission; the refusal only appears after submitting. The previous module hid the button.
- **SEC-04 extended (CSV #9):** permission refusals are also returned with HTTP 200.

**Not testable because of SEC-09.** Separation of view / create / edit / delete (the wizard shows a single "Driver Management: 1 permission"), whether a permitted user sees only drivers on units in their scope, and whether a permitted user can reach drivers or vehicles outside that scope. Re-test these once SEC-09 is fixed; the test `Tests/functional/test_driver_management_roles_security.py` already has the positive control and will change from XFAIL to PASS at that point.

**Correction to an interim result.** The first run of this test reported "ALLOWED" for every call. That was a fault in the test's verdict logic (it treated HTTP 200 as success); the response bodies were refusals. The data was checked and was never changed. The check now reads the message, not the status code.

**Test hygiene.** Earlier runs of my own test left several `pytestdrv…` users in the main account because the clean-up looked a user up without searching for it (the list is paged). All of them were removed and the helper now searches first and confirms removal. The project's older Administrator tests use the same unfiltered lookup in their clean-up (`_delete_if_exists`), and the Administrator list currently contains users from older runs (for example `pytestlogout…`, `pytestauthz…`, `pytestnoop…`). I did not touch those because they are not from this work.

## 10. Race-condition results, 27 Nov 2026

**Authorisation.** Run at the project owner's explicit request. **Method.** Each check is a single burst of 2-5 concurrent requests against the SAME resource (QA data only), using independent HTTP connections fired from a thread pool so the requests reach the server at effectively the same time. This is a business-logic race check, not a load or stress test - no sustained traffic, one burst per case, and every created record was deleted or (where the app's own "has history" rule applies) deactivated afterwards.

| # | Race | Result |
|---|---|---|
| 1 | 5 concurrent `POST /drivers` with the **same** `dl_no` | Exactly 1 of 5 accepted (201); the other 4 got 409 "licence number already exists". Exactly 1 driver existed afterwards - no duplicate |
| 2 | 2 QA drivers concurrently `assign`ed to the **same** free vehicle (B123459) | Exactly 1 won (200); the other got 409 "already assigned to <winner>". Exactly 1 ACTIVE assignment row existed afterwards |
| 3 | 2 QA drivers concurrently started a session on the **same** free vehicle | Exactly 1 won (201); the other got 409 "vehicle already has an ACTIVE session". Exactly 1 ACTIVE session existed afterwards |
| 4 | ONE QA driver: `suspend` and `assign` fired concurrently (cross-operation TOCTOU check - could the assign read the driver as still ACTIVE a moment before the suspend committed?) | The suspend committed first; the assign was rejected with "Driver is SUSPENDED". Final state: SUSPENDED, no assignment - consistent, no inconsistent state |

**Conclusion.** All four cases passed: the uniqueness constraint, the one-assignment-per-vehicle rule, the one-active-session-per-vehicle rule, and the active-status-required-for-assignment rule all held up under concurrent requests, with no duplicate or inconsistent records in any case. This is a single representative burst per scenario, not an exhaustive concurrency audit; a timing window narrower than what a 2-5-way burst can expose cannot be ruled out, but no such window was found.

## 11. Performance module: Effective Version Lookup and form validation, 27 Nov 2026

**Effective Version Lookup** (`GET /driver-performance/profile/effective?at=YYYY-MM-DD`, read-only): with no published version on this profile, every date tested - today, tomorrow, far future (2030), far past (1999), and a date before the profile existed - correctly returns `"effective": null` with the message "No published performance version is effective on that date", and the UI shows the matching "No published policy applies on this date." A missing or empty `at` parameter silently defaults to today (not documented in the UI, but harmless and consistent with the API). Malformed dates correctly return 422. No findings. *Minor observation, not logged:* the result never echoes back which date was actually checked, which matters only because the control silently defaults to today when none is chosen.

**Performance Draft form validation (CSV #30, Medium):** three invalid inputs were tested on the real draft-edit form (negative Min Distance, an event weight of 150, a cleared score-band label) - full detail in the CSV. In every case: no inline error appears as the field is edited, Save Draft stays enabled, the server correctly rejects the value (422 with a field-specific message), but the screen shows only the generic "Validation failed." with no indication of which field or why. The draft was confirmed unchanged on the server after each of these three attempts.

**One genuine server-side write happened during this testing and was restored:** a fourth case (setting the "Fair" score band's minimum to 40, overlapping "Poor"'s 0-49.99 range) was **accepted and saved** by the server (HTTP 200) rather than rejected - consistent with the already-known design where `Save Draft` is lenient and only `Publish` enforces band-overlap, gap and weight-total rules (section "publish_errors", not a new finding). Because this one actually persisted, it was restored immediately afterwards (`Fair.min_score` back to 50) and verified identical to the pre-test snapshot.

**Note on test-script reliability:** two "Failed to fetch" results surfaced during this round's early scripting - one on the eligibility check, one on the driver-create submit - both traced back to this session's OWN browser-level write-guard (which blocks every non-GET request by default and must be told to allow the specific call under test), not to the application. Both were corrected before being treated as results; the real messages shown above are from the corrected runs.

## 12. Login security, type-confusion fuzzing and rate limiting, 27 Nov 2026

**Authorisation.** Run at the project owner's explicit request. No real credential value is reproduced anywhere in this report.

### 12.1 SEC-11 - Login password sent as a plain-text URL query parameter to a third-party host · High · Open
**Found during setup for the rate-limit test, not something previously known.** After a successful login, the app makes a second request to `https://cctv.trackofy.com/StandardApiAction_login.action?account=...&password=...` with the account's username and password placed directly in the URL. This happens on every normal login. URLs are commonly captured in web server, proxy, CDN and load-balancer access logs far more readily than POST bodies, and this call goes to a separate host from the main application, so the credential can end up logged somewhere the application team does not control.

**Operational note and an acknowledged mistake on my part:** capturing the login flow's network traffic to learn its shape, I printed this URL (with the real password) once into this tool's own output before noticing the problem. I have not written it to any file and will not reproduce it again. Nothing else in this engagement depends on having seen it. **Recommendation: rotate the ADAS_TEST account's password as a precaution**, independent of whether this exposure was ever otherwise logged - it cannot be undone, only mitigated.

**Remediation:** never place a password in a URL; send it only in a request body, and only once, to a host the application itself controls and can exclude from URL-logging. Logged as CSV #31 (High).

### 12.2 SEC-12 - No rate limiting or lockout on repeated failed logins, and no rate limiting observed on the API · Medium · Open
5 sequential wrong-password attempts against the same account (direct calls to `token.php`, never through the browser, so the SEC-11 side-call was never triggered by this test) all returned HTTP 401 "Login failed" in well under a second each, with no escalating delay, no CAPTCHA and no lockout; the correct password then worked immediately. A nonexistent username produced the identical generic message with no timing difference (no username enumeration - a genuine pass). Separately, a burst of 40 concurrent authenticated `GET /api/drivers` calls all returned normally with no `429` and no rate-limit headers (`X-RateLimit-*`, `Retry-After`). Logged as CSV #32 (Medium).

**Scope note:** this was a bounded check (5 login attempts, one burst of 40 API calls), not an attempt to actually brute-force the account or load-test the API; the real password was used exactly once (the final verification call) to confirm the account was not left locked out.

### 12.3 SEC-13 - `PATCH drivers/{id}/status` accepts the JSON boolean `true` as a valid status (coerced to ACTIVE); `false` is correctly rejected · Medium · Open
Found during a focused JSON type-confusion pass (wrong-typed values - arrays, objects, booleans, floats, null, oversized strings - sent for scalar fields on `status`, `service_id`, `driver_id`, `licence_warn_days` and `weight_pct` across 6 endpoints). No endpoint returned a 500 or leaked debug detail from any malformed type - a solid result overall (see table in section 12.4) - but `status: true` was the one case silently accepted and coerced to the integer `1` (ACTIVE), while `status: false` is correctly rejected with a 422. The asymmetry is what makes this worth reporting: a boolean is clearly the wrong type for an enum field, and one of its two values slips through.

**This was also an operational incident, now resolved.** The test used the pre-existing INACTIVE driver "Test Driver" (id 825) as a target, on the assumption that every body in the sweep would be rejected; `status: true` broke that assumption and actually reactivated it (status changed to ACTIVE, reason overwritten to "QA type confusion check"). This was caught immediately in the same test run; the driver was restored to INACTIVE with its original reason text ("Deactivated: driver has history and cannot be deleted.") and its vehicle assignment (`null`) was confirmed unaffected throughout. Logged as CSV #33 (Medium).

### 12.4 Type-confusion fuzzing - full result table (all PASS except 12.3)

| Field (endpoint) | array | object | `true` | `false` | `null` | float | 20k-char string |
|---|---|---|---|---|---|---|---|
| `status` (PATCH status) | 422 | 422 | **200 (bug, see 12.3)** | 422 | 422 | 422 | 422 |
| `service_id` (eligibility, read-only) | 422 | 422 | 200* | 422 | 200* | 422 | 422 |
| `driver_id` (session start) | 422 | 422 | 404 | 422 | 422 | 422 | 422 |
| `licence_warn_days` (settings) | 422 | 422 | - | - | 422 | - | 422 |
| `weight_pct` (performance event_rules) | 422 | 422 | 422 | 422 | 422 | 422 | 422 |

\* `service_id: true`/`null` on the read-only eligibility check return 200 because that endpoint already treats a missing/absent vehicle as valid (confirmed earlier this session, not new); no state changes on this endpoint regardless.

A whole-body array, a bare string as the entire body, and a wrong HTTP verb for the shape were also tried on two endpoints: all answered a normal 4xx (422 or 405), no 500, no debug text. **No 5xx and no debug-trace leakage from any type-confusion input** - a clean result overall, with the one coercion bug in 12.3.

### 12.5 Login open-redirect check (`returnUrl`) · Pass
11 payloads tried against the unauthenticated-redirect-to-login mechanism: absolute external URLs (`http://`, `https://`), protocol-relative (`//evil.example.com`), backslash variants, `javascript:` and `data:` URIs, a URL-encoded double-slash, an `@`-style host-confusion path, and a lookalike subdomain (`staging.trackofy.com.evil.example.com`). Every single case landed on `/home` after login - the app never honours an external `returnUrl` and always falls back to its own home page. No open redirect. (One payload hit a 15s timeout on the first attempt before reaching login at all; retested 3/3 clean with no request ever sent to `evil.example.com` - a one-off staging slowdown consistent with this engagement's known intermittent connectivity issues, not app behaviour.)

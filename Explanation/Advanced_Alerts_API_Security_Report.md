# Trackofy Advanced Alerts -- API Security Report (Phase 5)

| | |
|---|---|
| **Date / environment** | 2026-11-20, staging (`staging.trackofy.com`, API on `beta2.trackofy.com`), authorised QA accounts only |
| **Scope chosen by the product owner** | (1) a dummy restricted-user test, then (2) a report written from the evidence collected. **No further active testing was run for this report.** |
| **Sources** | Phase 1/4 observation and read-only API probe; dummy sub-user test (this phase) |
| **Secrets** | No token, cookie, password or e-mail address appears in this report |

## 1. Method, limits and safety record

| Item | Fact |
|---|---|
| Accounts | `ADAS_TEST`, `CAN_TEST` (both ours), main test account `TEST_USERNAME` for Administrator |
| Dummy users | **Two** sub-users were created through Administrator (menu group Home-only, one unit), used for read calls only, and **deleted** (user count 33 before and after; user absent). The second run repeated the first because run 1 captured no token |
| Mutations | **None** against alert data. No rule create/update/delete, no acknowledge, no resolve was sent during Phase 4/5 beyond the approved earlier QA records (all deleted) |
| Foreign IDs | Five rule IDs of the other account, sent to **read-only** detail endpoints |
| Injection | Only two benign search inputs (`'` and `%`) on a read-only list. No time-based, stacked or destructive payloads, no load, no DoS, no credential attacks |
| Production | Never touched |

**Status vocabulary.** *Confirmed* = reproduced with evidence. *Observation* = seen, but impact unproven. *Not tested* = deliberately not run. An odd status code alone is never reported as a vulnerability.

## 2. Summary

| Severity | Count | Findings |
|---|---|---|
| High | 3 | F1 alert APIs have no role check (reads); F3 credentials in a URL; F8 future-dated events (data integrity) |
| Medium | 3 | F2 token in `localStorage`; F4 no Advanced Alerts permission; F9 server-side validation missing (speed range, name length) |
| Low | 3 | F5 version disclosure / missing headers; F6 `%` wildcard in search; F7 lenient input handling |
| Positive controls | 11 | Section 4 |
| Not tested | 13 | Section 5 |

Overall: **authentication is solid, account isolation held for every check that was run, and unit scope is enforced; authorisation by role is enforced in the browser only.** Large parts of the planned security scope (injection, mass assignment, mutating authorisation, session lifecycle) were **not executed** and must not be read as passed.

## 3. Findings

### F1 -- Alert APIs accept the token of a user who has no Advanced Alerts access (D24)
| Field | Detail |
|---|---|
| Endpoints | `alert_analytics`, `alert_events_list`, `alert_rules_list`, `alert_rules_eligible_vehicles`, `adas_catalogue` (reads); all 33 share one authentication layer |
| Type | Broken function-level authorisation (OWASP API5) |
| Test | Dummy sub-user with menu Home + Tracking only; logged in; own token used on the endpoints above |
| Expected | 403 for a user whose menu group excludes Settings/Advanced Alerts |
| Actual | **HTTP 200** on every call. Data was empty for rules/units/events only because the user's unit scope applies (0 rules and 0 units vs 2 and 10 for the full-access control account) |
| UI evidence | The same user is redirected to `/home` from all four Advanced Alerts routes (in-app and direct URL); the control account is not. So the UI guard works and the API does not mirror it |
| Status | **Confirmed for reads. Writes (create, delete, acknowledge) not tested** |
| Severity | **High** (could become Critical if writes also succeed) |
| Recommendation | Enforce the same permission server-side on every `alert-module` endpoint; return 403; add a regression test per endpoint family |

### F2 -- Bearer token is kept in `localStorage` (D25)
| Field | Detail |
|---|---|
| Type | Sensitive data exposure to scripts (OWASP API2 / session handling) |
| Evidence | After login the storage key `token` held a value accepted by the alert API (checked for both the dummy and the control account; value not recorded) |
| Expected | Session credential in an HttpOnly, Secure, SameSite cookie, or documented risk acceptance |
| Actual | Readable by any script on the page |
| Status | **Confirmed.** Exploitability depends on an XSS flaw; stored/reflected XSS was **not tested** |
| Severity | **Medium** |
| Recommendation | HttpOnly cookie or short-lived tokens with rotation; strict CSP |

### F3 -- Credentials sent in a URL query string to a third-party host (D18)
| Field | Detail |
|---|---|
| Endpoint | `https://cctv.trackofy.com/StandardApiAction_login.action?account=...&password=...` (called by the web app during sign-in) |
| Type | Credential exposure in transit logs (OWASP API2) |
| Expected | Credentials in an HTTPS request body or header |
| Actual | Account and password appear in the URL. Query strings reach server logs, proxies and browser history |
| Status | **Confirmed (observed in the browser network log).** Whether the value is the user's real password was not checked |
| Severity | **High** |
| Recommendation | POST the credentials in the body; rotate any password that may have been logged |

### F4 -- No Advanced Alerts permission exists (D19)
| Field | Detail |
|---|---|
| Location | Administrator > Create new user (menu group, General Permission, Unit Permission) |
| Expected | A way to grant or deny Advanced Alerts independently of other Settings pages |
| Actual | None. The module follows Settings menu access only. General Permission categories listed: Driver, Driver Management, Route Management, User, Sensor Configuration, Alert Configuration, Vehicle Group, Video Telematics |
| Status | **Confirmed** (wizard) and consistent with the product owner's report |
| Severity | **Medium** (design gap; becomes more serious with F1) |
| Recommendation | Add a permission (view / manage / acknowledge) and enforce it in UI and API |

### F5 -- Information disclosure and missing headers (D22)
| Field | Detail |
|---|---|
| Evidence | Response headers of an authenticated call: `server: nginx/1.29.0.1 SnowDrop`, `x-powered-by: PHP/8.3.36`; `x-content-type-options: nosniff` present; **no** `strict-transport-security`, **no** `cache-control` |
| Status | **Confirmed** (one endpoint sampled; assumed common) |
| Severity | **Low** |
| Recommendation | Hide version banners; send HSTS and `Cache-Control: no-store` on authenticated JSON |

### F6 -- Search treats `%` as a wildcard (D21)
| Field | Detail |
|---|---|
| Endpoint | `alert_rules_list` `search` |
| Evidence | `%` matched all 8 rules; `'` returned 0 rows with HTTP 200 and no error text |
| Status | **Confirmed wildcard behaviour. This is NOT evidence of SQL injection**: the quote was handled safely; deeper injection testing was not performed |
| Severity | **Low** |
| Recommendation | Escape `%` and `_` in LIKE patterns |

### F7 -- Lenient input handling (D17, observation)
| Field | Detail |
|---|---|
| Evidence | `alert_analytics` returns 200 with default data for non-JSON, form-encoded, `[]`, `null`, empty and truncated bodies; unknown parameters (`status`, `alert_type_id`) are ignored without error; `is_active:"yes"` is coerced to true; `severity:"bogus"` returns 200 |
| Relevance | Hides client bugs and may let unexpected fields through. **Whether extra fields are accepted on write calls (mass assignment) is untested** |
| Status | **Observation** |
| Severity | **Low** |
| Recommendation | Strict schema validation with 400/422 for unknown or mistyped input |

### F8 -- Future-dated events (D20, data-integrity)
Four events dated 2070/2080 on the CAN account distort ordering and totals. Integrity rather than confidentiality; included because untrusted device data reaches the Feed unvalidated. **Confirmed. Severity High (data integrity).** Recommendation: validate device timestamps at ingestion.

### F9 -- Server-side validation is missing for some fields (D26, D27)
| Field | Detail |
|---|---|
| Endpoint | `alert_rule_create` |
| Type | Improper input validation (client-side-only limits) |
| Test | Automated 2026-11-21 on a disabled, App-only `QA_AUTO_` rule on the QA unit; records deleted by the fixture |
| Expected | HTTP 422 for a Speed value outside 1-200 km/h and for a name over 120 characters (the UI limits) |
| Actual | **HTTP 201** for speed 0, 201 and -5 and for a 133-character name. Cooldown (-1, 1441, text), severity and an empty unit list **are** rejected, so validation is partial |
| Status | **Confirmed** |
| Severity | **Medium** (speed range) / Low (name length) |
| Recommendation | Enforce every UI limit on the server; share one validation schema between UI and API |

## 4. Positive controls (verified)

| # | Control | Evidence |
|---|---|---|
| P1 | Authentication on every endpoint | 33/33 endpoints: no token → 401, garbage token → 401 |
| P2 | Method restriction | 33/33 answer `GET` with 405 |
| P3 | Authentication precedes validation | 401 returned before any 422 |
| P4 | Cross-account read isolation | 5 rule IDs of another account → 404 "not found", no data (3 CAN, 2 Fleet) |
| P5 | Unit scope for sub-users | Dummy: 0 rules / 0 units; control account: 2 / 10 |
| P6 | UI route guard | Restricted user redirected from all four routes; `/administrator` by URL also redirected (Bug #29 appears fixed) |
| P7 | Input validation returns 422, never 5xx | No 5xx seen anywhere |
| P8 | Event-ID validation | Invalid and unknown IDs rejected with 422; nothing mutated |
| P9 | Idempotent acknowledge | Second acknowledge keeps the original `acked_at` |
| P10 | CORS | Foreign `Origin` preflight returned no `Access-Control-Allow-Origin` |
| P11 | Destructive confirmations | Delete asks for confirmation on all three rule families; Fleet updates require `row_version` |

## 5. Not tested (do not read as passed)

| CSV ID | Area | Why not run |
|---|---|---|
| SEC-002 | Cross-account **update/delete** of a QA rule | mutating; not approved this round |
| SEC-003 | Cross-account acknowledge/resolve | would change real test data |
| SEC-018 | Create/delete/acknowledge **as the restricted user** | mutating; needs explicit approval (decides whether F1 is High or Critical) |
| SEC-005 | Mass assignment on create/update | would create records |
| SEC-006 | Enum and type tampering on write calls | would create records if accepted |
| SEC-007 | Stored XSS / spreadsheet formula injection | needs a QA rule with payloads |
| SEC-008 | SQL injection beyond `'` and `%` | out of the agreed scope |
| SEC-009 | Type confusion on id parameters | not run |
| SEC-010/011 | Token tampering, expiry, logout invalidation | not run |
| SEC-020 | Rate limiting | no load testing |
| SEC-021 | Recipient/header injection | needs a QA rule |
| SEC-023 | Oversized payloads | not run |
| SEC-004 | ID enumeration | only 5 IDs probed; no sequence scan |

## 6. Risk view

| Risk | Driver | Priority |
|---|---|---|
| A user denied Advanced Alerts reads alert data through the API | F1 | 1 |
| Password exposure through logs | F3 | 1 |
| Token theft through any XSS | F2 | 2 |
| Cannot restrict the module per user | F4 | 2 |
| Version disclosure, missing headers, wildcard search | F5, F6 | 3 |

## 7. Retest plan

1. Fix F1; rerun the dummy-user test (CSV SEC-016/017) **and** SEC-018 with explicit approval.
2. Run SEC-005..011 and SEC-021/023 against `QA_AUTO_*` records (disabled, App only) once approved.
3. Keep P1..P11 as a permanent smoke set in the automation suite (Phase 6).
4. Raise F1-F9 in Jira (the import file `Trackofy_Advanced_Alerts_Bugs_2026-11-20_Jira_Import.csv` already contains them).

## 8. Mapping

| Finding | Defect ID | Jira row (Summary starts with) |
|---|---|---|
| F1 | D24 | "Alert APIs accept the token of a user who has no access" |
| F2 | D25 | "Session bearer token is stored in localStorage" |
| F3 | D18 | "Login sends the account name and password in the URL" |
| F4 | D19 | "Advanced Alerts has no permission of its own" |
| F5 | D22 | "Advanced Alerts API responses disclose the web server" |
| F6 | D21 | "Alert List search treats '%' as a wildcard" |
| F7 | D17 | "Advanced Alerts APIs validate input inconsistently" |
| F8 | D20 | "Future-dated alert events" |
| F9 | D26, D27 | "Create Alert API accepts speed values outside the UI range"; "Create Alert API accepts a rule name longer than the 120-character UI limit" |

## 9. Update after the automated runs (2026-11-21)

- The positive controls P1-P4 and P10 and the defects D18, D22, D25 are now **automated** (`Tests/security/test_alerts_security.py`); defects are pinned `xfail(strict)` and flip red when fixed.
- Guarded automation created and deleted `QA_AUTO_*` rules on the QA units (Fleet and ADAS on B123459, CAN on DL1PD-8096-Nangloi Depot); the orphan sweep reported none left. This is the only mutation of alert data besides the earlier approved lifecycle records and one approved acknowledge.
- **Still not run:** the restricted-user tests (opt-in fixture never executed), SEC-005 mass assignment, XSS and formula injection, SQL injection depth, type confusion, token tamper/expiry/logout, rate limiting, recipient injection, oversized payloads, ID enumeration, cross-account writes. They need written approval (test plan section 19).
- SEC-006 is only partly covered: severity `ultra` and an empty unit list were rejected; other enums and types were not tried.

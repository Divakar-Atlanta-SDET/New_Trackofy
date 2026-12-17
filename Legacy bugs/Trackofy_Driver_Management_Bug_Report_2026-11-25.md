# Trackofy v6 – Driver Management: Initial Functional Testing and Bug Report

**Date:** 2026-11-25 (round 1) and 2026-11-26 (round 2) · **Environment:** Staging (`staging.trackofy.com`, API `beta2.trackofy.com/api`) · **Accounts:** main test account (round 1); ADAS test account with QA vehicle B123459 (round 2)
**Basis:** `Trackofy_Driver_Management_Initial_Testing_README.md`, cross-verified against the live application.
**Jira file:** `Trackofy_Driver_Management_Bugs_2026-11-25_Jira_Import.csv` (22 bugs, strict Jira template; **not uploaded** – to be verified and imported by you). **Round 2 findings are in section 10**; sections 1–9 are the round 1 text, with the items that round 2 resolved corrected in place.

---

## 1. Summary

| Item | Result |
|---|---|
| README accuracy | Mostly accurate; 10 corrections/additions listed in section 3 |
| Bugs found (verified, reproducible) | **22** – 2 High, 8 Medium, 12 Low (round 1: 12; round 2: 7 new; security pass: 3 new) |
| Items that need a product decision before they can be called bugs | 7 (section 5) |
| Areas still not tested | see section 6 (most round 1 gaps were closed in round 2) |
| QA data left behind | **None** (see section 7) |

**Most important findings**
1. **Who Is Driving? > Default Assignment shows N/A** for a vehicle that has an active default driver, while the API and the driver list both show the assignment (BUG-01, Medium). Related contradiction in Session Details (BUG-02).
2. **Email is silently cut at 30 characters and Name at 20** with no message (BUG-03, Medium).
3. **DL number rules exist only in the browser**; the API stores values the form rejects (BUG-05, Medium).
4. **Requests without a token get HTTP 200** (with a "not authorised" body) instead of 401, while an invalid token gets 401 (BUG-09, Medium). No data was exposed.

The core flows work as designed: list, search, filters, paging, export, create, edit, status change, remove, sessions list, configuration validation. Server-side validation of required fields, field lengths, dates, duplicate licence numbers (HTTP 409) and file types is solid.

---

## 2. What was executed

Testing was done with exploratory scripts against the live UI plus direct API calls (read-only unless stated). Pass/fail is per check; there is no automated suite for the new module yet.

| Area | Checks | Result |
|---|---|---|
| Navigation and layout | Settings opens `/settings/driver`; header, count, toolbar, table columns | Pass |
| Driver list vs API | 11 rows UI = API, columns, licence status, assigned unit | Pass |
| Rows per page and paging | 5 / 10 / 20 / 50; walked all pages, 11 unique rows | Pass |
| Search | Name, DL no., mobile, email (case-insensitive, trimmed), no-match message | Pass |
| Search wildcards `%` `_` | Return every driver | **Fail** (BUG-08) |
| Filters | Status, Licence, Assignment, combined – UI count = API count; filters apply instantly (no Apply button) | Pass |
| Export | CSV, Excel, PDF download correctly and match the list (5 columns) | Pass |
| Copy table | Showed "Failed to copy table" in a headless browser without clipboard permission | **Not verified** (section 6) |
| Add Driver – form | Defaults, required fields, enable/disable logic, limits, upload types and size | Pass with BUG-03, 04, 07, 11, 12 |
| Add Driver – API validation | 30 cases (missing fields, lengths, formats, dates, duplicates, long text) | Pass with BUG-05, 06 |
| Create / View / Edit | Create via UI (201), edit persists (`updated_at` set, licence unchanged) | Pass |
| Change Status | Active / Inactive / Suspended; reason required for Inactive and Suspended in UI and API; invalid values 422; unknown driver 404 | Pass |
| Remove Driver | Cancel keeps the driver; Delete returns "Driver deleted." and the record is gone | Pass |
| Sessions list | 26 of 26 rows match the API (times, vehicle, status); source shown as "Automatic → Automatic" | Pass (durations are truncated, see section 5) |
| Who Is Driving? | Both tabs open, Look Up disabled without a vehicle, correct API calls | **Fail** (BUG-01, 02) |
| Configuration (validation only) | Every field's range message and Save disabled when invalid; nothing saved | Pass (see section 5 for Alert Days) |
| API robustness | Paging, filter and enum validation return 422 with clear messages | Pass |
| API authentication | Missing token | **Fail** (BUG-09) |
| Accessibility | Names of dialog buttons | **Fail** (BUG-10) |

---

## 3. README cross-verification

| README statement | Live result |
|---|---|
| Three areas: Driver Management, Sessions, Performance, plus Configuration | **Confirmed** |
| Main screen: count, buttons, rows per page, export, filter, search, table | **Confirmed.** Five export buttons: Excel, CSV, PDF, Print, Copy. Rows per page 5/10/20/50 (default 20) |
| Row actions: View, Manage Vehicle, Change Status, Edit, Remove | **Confirmed** |
| View Driver "displays profile and licence" | **Different:** opens a full page (`/settings/driver/<id>`) with Profile, Licence (View Document, Update Licence), Default Vehicle, Driving Now, and Driving Sessions / Licence History / Assignment History sections |
| Edit Driver edits profile and licence | **Different:** Edit covers the profile only. Licence changes are made through **Update Licence** on the driver page ("Licence changes are managed separately") |
| Add Driver fields and 5 MB upload | **Confirmed**; additional facts: button is disabled until valid; limits Name 20, Email 30, Mobile 10 digits, Emergency contact 10 digits, DL number 20; Address up to 500 (server); Name letters and spaces only |
| Filter options not listed | Status: Active / Inactive / **Suspended**. Licence: Valid / Expiring Soon / Expired / Unknown. Assignment: Assigned / Unassigned |
| Change Status "lifecycle not established" | Active / Inactive / Suspended. Reason is **required** for Inactive and Suspended (also enforced by the API, max 255 characters) |
| Remove Driver | Confirmation: "A driver with assignment or session history is deactivated instead of deleted." A driver without history is deleted (verified). The "deactivated" branch was not tested |
| Sessions: unknown actions and Start Session fields | Row actions are **View session details, Correct session, Cancel session**. Start Session fields: Driver, Select Vehicle, Effective Date/Time (optional), Reason (if required). Status filter: Active / Closed / Cancelled |
| Who Is Driving? two tabs with the same inputs | **Confirmed** (Date/Time are optional; Look Up needs a vehicle) |
| Configuration values and ranges | **Confirmed** exactly: 30, 30,7,1, 48, expired alerts on, auto start on, grace 10, movement 30, fallback on |
| Performance profile form (Eligibility, Event Rules, Score Bands) | **Not reached.** The page is a **versioned policy**: Current Policy, Version History, Effective Version Lookup and a **Create Draft** button; 0 versions exist. The form in the README is presumably behind Create Draft (not opened, see section 6). The "Bad" band label question is still open |

---

## 4. Bugs (all verified; details and exact steps are in the CSV)

| ID | Severity | Summary |
|---|---|---|
| BUG-01 | Medium | Who Is Driving? > Default Assignment tab shows N/A for a vehicle that has an active default driver (API `GET /api/vehicles/86298/assigned-driver` returns the ACTIVE assignment) |
| BUG-02 | Low | Actual Driver result and Session Details show "Default driver: N/A" (and "Matched") although a default driver exists |
| BUG-03 | Medium | Add Driver silently cuts Name at 20 and Email at 30 characters (`qa.long.address.example@testdomain.co.in` becomes `qa.long.address.example@testdo`) |
| BUG-04 | Low | Name rejects hyphens, apostrophes and accented letters (Ana-Maria, O'Brien, José Álvarez) – needs product confirmation |
| BUG-05 | Medium | DL number format is checked only in the browser; the API accepts `AB` and `MH12/2020/0001` that the form rejects |
| BUG-06 | Low | API accepts a licence issue date in the future (2099-01-01) and marks the licence VALID |
| BUG-07 | Low | Add Driver silently disables with no message when the date of birth is in the future or the issue date is after the expiry |
| BUG-08 | Low | Driver search treats `%` and `_` as wildcards and returns every driver (same pattern as Advanced Alerts D21) |
| BUG-09 | Medium | Missing token returns HTTP 200 "You are not authorised to access"; an invalid token correctly returns 401 |
| BUG-10 | Low | Icon text leaks into button names ("save Update Status", "play_circle Start Session", "badgeOpen Driver") |
| BUG-11 | Low | Only "Address" is marked `*` although seven fields are required |
| BUG-12 | Low | Licence upload accepts a 0-byte file; server errors show raw field names (`dl_copy: …`) |

---

## 5. Observations that need a product decision (not logged as bugs)

| # | Observation | Question |
|---|---|---|
| O-1 | API accepts a **duplicate mobile number** (DL number duplicates are blocked with 409) | Must mobile numbers be unique? (README question 3) |
| O-2 | API accepts a **mobile number starting with 1** (`1000000117`) | Must it start with 6–9? |
| O-3 | A one-letter name and `a@b` as an email are accepted | Minimum name length? Email format rule? |
| O-4 | Licence Alert Days accepts `999`, `30,30` and 11 values, but rejects `30, 7, 1` (spaces after commas, the usual way people type it) | Allowed range, duplicates, maximum count, spaces? |
| O-5 | Session durations are truncated to whole minutes (24m 32s is shown as "24m", while the times 01:36 → 02:01 read as 25 minutes) | Truncate or round? |
| O-6 | Search matches name, DL number, mobile and email but **not the assigned unit** | Should unit be searchable? |
| O-7 | CSV export "Licence" column shows "Expired" without the date the list shows; PDF file name has no date while CSV/Excel names do | Intended? |

---

## 6. Not tested / still open (after round 2)

| Item | Status |
|---|---|
| Security round 2 (mass assignment, stored script payloads, other accounts' records, no-token access) | **Done in round 2 with written approval** – results in section 10.2 |
| Configuration Save, Performance draft, Manage Vehicle, Start / Correct / End / Cancel Session | **Done in round 2** on the ADAS account with QA vehicle B123459 – section 10.3 |
| Historical Who Is Driving? (date and time) | **Verified in round 2**: Actual Driver tab correct; Default Assignment tab always N/A (extends BUG-01) |
| Copy table | **Verified**: works when the browser allows clipboard access (the round 1 failure was a headless permission artefact, not a bug) |
| Remove driver with history, Update Licence, Licence History, View Document | **Done in round 2** – deactivation leaves the assignment active (BUG-13); licence update, history and document work |
| Performance **Publish** | **Not done on purpose** – publishing is irreversible. Publish validation was checked through the `publish_errors` list instead |
| Expiring Soon / Unknown licence buckets | Not tested: needs QA drivers with a licence expiring inside the warning period |
| Brute-force / rate-limit and account lockout, load | Not tested on purpose (would lock the shared test accounts) |
| Production environment | Not touched; every finding is staging. Debug-mode and header findings should be checked on production by the team that owns it |

## 7. Test data and safety (round 1)

- Only drivers whose name starts with `QAAUTO` were created (11 created in total: 2 through the UI form, 9 through API validation checks; the other attempts were rejected by the server and created nothing). **All were deleted; the list is back to the single pre-existing driver.**
- The pre-existing driver, its vehicle assignment, its sessions, the driver configuration and the performance policy were **not changed**.
- Every write request was limited by a browser/API guard to the QA record being tested.
- No tokens, passwords or personal data appear in this report or in the CSV. The only e-mail-like text is a made-up sample address in BUG-03.

---

## 8. Automation (round 2)

The old tests (`test_settings_driver_*`) still fail at their first step because the "Driver" sub-menu no longer exists; they were left untouched because other tests import the old page object. New regression automation for the redesigned module:

| File | Purpose |
|---|---|
| `Pages/driver_management_page.py` | Page objects: list, Add/Edit/Status/Remove dialogs, details page (role/label locators; waits for the server response) |
| `Utils/driver_api.py` | API client with a safety guard: only QAAUTO drivers can be created, changed or deleted; retries `503 Database busy` on reads and deletes |
| `Utils/driver_fixtures.py` | Fixtures: guarded API, QA driver factory, UI page, cleanup and orphan sweep (loaded from `conftest.py`) |
| `Tests/functional/test_driver_management_crud_functional.py` | 21 tests: list vs API, create / view / edit / status / remove through the UI with the API as oracle, API CRUD round trip, input validation, 5 security checks (2 `xfail(strict)` for known defects) |

Run: `python -m pytest Tests/functional/test_driver_management_crud_functional.py --env staging -m crud`. Result: 18–19 passed and 2 expected failures on every run; the only other failures were staging faults (`503 Database busy`, a login timeout), not test defects. Only CRUD was automated, as requested.

## 9. API reference discovered (all under `https://beta2.trackofy.com/api`)

`GET /drivers` (page, per_page ≤ 100, search, status, licence_status, assignment_status) · `POST /drivers` (multipart; file field `dl_copy`) · `GET|DELETE /drivers/{id}` · `PATCH /drivers/{id}/status` (`status` 1/2/3, `reason`) · `GET /drivers/{id}/status-impact` · `GET /drivers/{id}/current-assignment` · `GET /drivers/{id}/assignment-history` · `GET /drivers/{id}/licence-history` · `GET /drivers/{id}/sessions` · `GET /driver-sessions` · `GET /driver-settings` · `GET /driver-performance/profile` and `/profile/versions` · `GET /vehicles/{service_id}/assigned-driver` and `/active-driver`.
Status codes seen: 200, 201, 404 (JSON "Driver not found."), 409 (duplicate DL number), 422 (field errors). Paging and enum validation on the list endpoint is consistent and clear.

---

## 10. Round 2 – ADAS account, QA vehicle B123459, security round (2026-11-26)

Approved scope: security probes (no token, bad token, other account, stored payloads, upload spoofing) and all remaining scenarios, using vehicle B123459 on the ADAS test account. Only QAAUTO records were created; pre-existing records were only read (exceptions are listed in 10.5).

### 10.1 New bugs (details and steps are in the CSV)

| ID | Severity | Summary |
|---|---|---|
| BUG-13 | Medium | Removing a driver with history only deactivates them; their default vehicle assignment stays active and the vehicle keeps giving them automatic sessions and compliance issues |
| BUG-14 | **High** | Performance API returns HTTP 500 with the raw SQL Server error (database host, port, database and table names) when two score bands share a rating code |
| BUG-15 | Medium | Laravel debug output (exception class, absolute server paths, stack trace) is shown to anonymous callers on any unknown route; an oversized driver id returns HTTP 500 |
| BUG-16 | Medium | Licence document is served with `Cache-Control: public` |
| BUG-17 | Medium | Default performance policy: best score band (85–100) is labelled "Bad"; default weights total 98% so the policy cannot be published as shipped |
| BUG-18 | Low | Assign Vehicle shows raw API wording ("requires replace_existing=true and a reason") |
| BUG-19 | Low | Edit Driver opens empty and is filled in later; text typed in between is overwritten and the old values are saved |

| BUG-20 | **High in the CSV, recommended Critical** | The API host serves the `.git` repository, the 2 MB application log and dependency files (`composer.json/lock`, `phpunit.xml`, `artisan`) to anyone without login; application PHP files also answer directly. Verified by status code, size and first bytes only; the log, git config and history were not read or downloaded. Staging only |
| BUG-21 | Low | No X-Frame-Options / CSP / X-Content-Type-Options / Referrer-Policy; `Server` and `X-Powered-By` versions shown; CORS `*` (clickjacking not tested in a browser) |
| BUG-22 | Low | Token kept in local storage twice (`token`, `adas_token`), valid 48 hours |

BUG-01 now also covers the historical lookup; BUG-09 now covers every endpoint and all writes. BUG-20 to BUG-22 come from the security pass of 2026-11-26. Remaining hardening observations are in 10.4. Not done: race-condition and request-burst tests, JSON type fuzzing, the login `returnUrl` redirect check and restricted sub-user roles.

### 10.2 Security results

| Check | Result |
|---|---|
| No token, 16 read endpoints incl. licence document | **No data returned**; HTTP 200 "not authorised" instead of 401 (BUG-09) |
| No token, every write (create, edit, status, delete, assign, unassign, eligibility, licence, session start/end/cancel, settings, performance draft and publish) | **Refused, nothing changed** (verified afterwards); same HTTP 200 issue |
| Bad credentials (empty, `Bearer null`, garbage, tampered real token, Basic, raw token, other scheme) | All 401. Token in query string, cookie or `X-Authorization`: not accepted (good) |
| Other account's token against this account's drivers, licence document, sessions, vehicles, assignments, performance version, settings | **404 for every read and write**, no data, nothing changed, no "existence oracle" (same answer for foreign and non-existent ids). Driver lists do not leak across accounts |
| Mass assignment (`status`, `id`, `created_at`, `licence_status`, `role`, … on create; `is_default`, `updated_by` on settings) | **Ignored** |
| Injection in search, filters, ids (SQL, template, unicode, 3000 characters, array parameters) | No injection, no timing effect, validation answers 422 (the `%` / `_` wildcard defect BUG-08 remains) |
| Stored script text in address and DL number; formula text (`=1+1`, `@SUM`) | Rendered as plain text everywhere; exports contain neither field, so no formula injection. Name field only accepts letters |
| Upload spoofing (PHP in .jpg, SVG with script, HTML as .pdf, EXE as .png) | Rejected by content check. Traversal filename and double extension accepted but served as a plain image; PNG header + PHP tail accepted (served as image, not executed) – low risk |
| Sign-out | Token is invalidated on the server (401 afterwards) and the app returns to login |
| Transport | Port 80 closed; HTTPS only, with HSTS |
| Error handling | HTTP 500 with SQL text (BUG-14); debug output (BUG-15); no other 5xx from malformed bodies, a 3 MB body or bad JSON |

### 10.3 Functional results on B123459

| Area | Result |
|---|---|
| Assign Vehicle through the UI (two-step replace), Manage Vehicle, Assignment History tab, Unassign through the UI | Pass. History records `REPLACED_BY_OTHER_DRIVER` and `UNASSIGNED` with reasons |
| Assignment rules (API) | Pass: same driver again is idempotent; replace needs `replace_existing` and a reason (409 / 422); back-dating beyond 48 hours and future times rejected; inactive and suspended drivers cannot be assigned; unknown and other-account vehicles 404 |
| Manual sessions: start, end, correct, cancel | Pass: one active session per vehicle (409), a driver is not started twice, start in the future and end before start rejected, overlap with another session rejected, cancelled sessions cannot be corrected, closed sessions cannot be ended again, status filters match the API |
| Update Licence (number, expiry, reason, document), Licence History, View Document | Pass; history keeps the reason and the new document |
| Configuration Save (`PUT driver-settings`) | Pass; server ranges are enforced (warning days 0–365, backdate hours 0–720, grace 0–240, movement 0–3600) |
| Performance draft save | Server rejects negative and out-of-range values; permissive for overlap, gaps, missing bands and weights at save time, but `publish_errors` catches them (SCORE_BAND_OVERLAP / GAP / INCOMPLETE / COVERAGE_INVALID, WEIGHTS_TOTAL_INVALID, NO_ENABLED_EVENT) |
| Who Is Driving? historical lookup | Actual Driver tab correct at both test times; Default Assignment tab N/A at every time (BUG-01) |
| Copy table | Pass with clipboard permission |

### 10.4 New observations (need a product or platform decision)

| # | Observation |
|---|---|
| O-8 | Server information is visible: `Server: nginx/1.29.0.1 SnowDrop`, `X-Powered-By: PHP/8.3.36`; no `X-Content-Type-Options`, `X-Frame-Options` or `Content-Security-Policy`; `Access-Control-Allow-Origin: *` on the authenticated API (tokens travel in headers, so this is lower risk) |
| O-9 | The app keeps the token in browser local storage (same pattern as Advanced Alerts D25); a script injection anywhere would expose it |
| O-10 | Three different "not authorised" response shapes exist (see BUG-09) |
| O-11 | The assignment eligibility check without a vehicle answers `eligible: true`; session correction with an unknown session id answers 422 before 404 |
| O-12 | A performance draft accepts a 1999 start date, 99 minimum driving hours and a speed trigger of 99999 with no publish error |
| O-13 | The settings API accepts `30, 7, 1` (spaces) while the UI rejects it |
| O-14 | The Change Status dialog shows the active session and assignment but does not say what happens to them when the driver is deactivated (see BUG-13) |
| O-15 | A pre-existing inactive driver ("Test Driver") had an ACTIVE assignment and three open compliance issues; the compliance mechanism works as designed, but this is a symptom of BUG-13 |

### 10.5 Test data and what changed on shared records

- **Created and removed:** about 25 QAAUTO drivers over both rounds (API and UI); all deleted. **Two remain, inactive, by design:** `QAAUTO Assign One` and `QAAUTO Assign Two` (ids 876, 877). A driver with assignment or session history cannot be deleted, only deactivated.
- **B123459:** it had "Test Driver" as default driver (assignment 6) and an automatic session running (#196). Assignment 6 was **ended by replacing it** (`REPLACED_BY_OTHER_DRIVER`) and session #196 was **ended manually** (`MANUAL`) so manual sessions could be tested. "Test Driver" is inactive and the assignment rules do not allow an inactive driver to be assigned again, so **B123459 now has no default driver**. To restore the old state, re-activate "Test Driver" and assign it again (a new assignment record would be created).
- **Restored exactly:** driver configuration values (only the `updated_at` timestamp changed) and the performance draft Version 1 (identical to the snapshot taken before the tests; never published).
- **Not touched:** driver "bbbbbbbbbbbbbbbbbbbb" (created during the session), the main account's driver Rahul Singh, any vehicle other than B123459.
- No tokens, passwords or personal data appear in this report or in the CSV.

---

## 11. Sessions tab (2026-11-26/27)

**Covered:** layout, columns, status / driver / vehicle filters, From / To date filters (single, combined, with status), clearing a filter, Refresh, paging, View session details, Start Session, End session, Change active driver, Correct session, Cancel session, all compared with the API.

**Results:** counts, rows and filters match the API in every case. Date filters send `from` / `to`; Refresh keeps the active filters; End, Change driver and Start create linked sessions correctly (a driver change closes the old session and starts a new one that points back to it).

### 11.1 New bugs (CSV #23 to #27)

| CSV # | Severity | Summary |
|---|---|---|
| 23 | Medium | Cancelled sessions are shown as ACTIVE (no end time) or CLOSED (with end time), keep a running duration, still offer End session, and appear in later date ranges |
| 24 | Low | Start Session lists inactive drivers; choosing one gives only a generic "not eligible" message |
| 25 | Low | Correct Session cannot be saved when the session started and ended in the same minute, even for a driver-only change |
| 26 | Low | Reasons for corrections and cancellations, and who performed a manual action ("By: N/A"), are never shown |
| 27 | Low | When From is later than To the API answers 422 but the screen silently keeps old rows with no message |

### 11.2 Observation
Column headers on the Sessions table are not sortable (clicking sends no request and changes nothing); the list is always newest first. Not logged as a bug because no specification says sorting is expected.

### 11.3 Security
The formal security report is `Trackofy_Driver_Management_Security_Report_2026-11-27.md`.

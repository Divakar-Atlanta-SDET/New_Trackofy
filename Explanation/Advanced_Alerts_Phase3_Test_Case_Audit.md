# Advanced Alerts -- Phase 3: Test Case Audit

Input: `Trackofy_Advanced_Alerts_Test_Cases.csv` (v1, **216** cases, backup in `Advanced_Alerts_Originals/`).
Output: `Trackofy_Advanced_Alerts_Test_Cases.csv` (v2, **346** cases = 216 audited + 130 new, 11 columns; 10 of the new cases `INV-*` and several status updates were added after the Phase 4 evidence, see §9).
Evidence base: Phase 1 report (incl. §9) and Explanation v2. Nothing was executed in this phase.

## 1. Classification used

| Code | Automation Type | Meaning |
|---|---|---|
| A | Playwright | UI only |
| B | API | Direct API call (Playwright `APIRequestContext`; `requests` is not installed) |
| C | Hybrid | UI value compared with API data, or UI action verified through the API |
| D | Manual | Needs a device/event generator, a person, or visual judgement |
| E | N/A / Clarify | Expected result cannot be defined until product/developer answers |

**Validation Status** says how far the *expected result* is proven (not whether the test passed):
`Verified` (observed in the app/API) · `Partially Verified` · `Not Yet Verified` (executable, not yet run) · `Known Defect` (observed behaviour contradicts the expected result; write the test to the intended behaviour and mark xfail) · `Corrected` (wording was wrong, fixed) · `Needs Clarification` · `Blocked`.

## 2. Result in numbers

| | Audited (216) | New (130) | Total (346) |
|---|---|---|---|
| A Playwright | 65 | 25 | 90 |
| B API | 7 | 47 | 54 |
| C Hybrid | 99 | 49 | 148 |
| D Manual | 36 | 1 | 37 |
| E Clarify | 9 | 8 | 17 |
| Verified | 70 | 41 | 111 |
| Partially Verified | 39 | 12 | 51 |
| Not Yet Verified | 37 | 35 | 72 |
| Known Defect | 7 | 24 | 31 |
| Corrected | 14 | 0 | 14 |
| Needs Clarification | 16 | 11 | 27 |
| Blocked | 33 | 7 | 40 |

**283 of 346 cases are automatable today** (A/B/C and not blocked); 156 of them have a verified or partly verified expected result. 40 are Blocked, 27 need an answer first.

The original suite was almost entirely UI/manual (only 7 API cases). The new cases are mostly API and security because CLAUDE.md asks for API-level data validation and equal weight for security.

## 3. Incorrect or misleading original cases (corrected in the CSV)

| ID | Problem | Fix |
|---|---|---|
| LIST-009 | Says "Active or Disabled" | The product says **Inactive** |
| CRT-006 | Expects a validation message | Create Alert is **disabled** until a type is chosen; no message exists |
| CRT-002 | Assumes one fixed list of types | Catalogue is per account (68 vs 16 types) |
| FEED-009 | "Message matches triggering event" | Only message-vs-API is checkable; trigger match is end-to-end (blocked) |
| FEED-010 | Assumes indicators show delivery | They show channel selection while `delivery.state=SKIPPED` (D3) -> known defect |
| FEED-011/012 | Assume times agree | Table, panel and message differ by 5 h 30 min (D1, D13); relative time also differs (D2) |
| FEED-028 | "Location displayed on map" | Opens the same side panel at Unit & location; "Full map" untested |
| FEED-030/031 | Only snapshots | Evidence includes video; button is disabled without evidence |
| ANA-015 | Tooltip shows severity breakdown | It shows date and total only (D5) |
| ANA-013 | Lists BMS counts | BMS has no data on either account, cannot be verified |
| LIST-018/019 | "Eligible / stops generating events" | UI/API state is testable; engine behaviour is not (D14) |
| CRT-025 | "Negative speed" only | Documented range is 1-200 km/h; test both bounds, UI and API |
| CRT-032/036/037/038/049 | Mix configuration with runtime behaviour | Split: persisted configuration (testable) vs behaviour (blocked INT) |
| CRT-051/052 | Misplaced in Create Alert | Event actions; belong with Feed / Acknowledgement (ACK-*) |
| INT-001/003 | Assume Speed fires at/above threshold | Default operator is `=` (D7); semantics unknown -> E |
| NEG-016 | "Another user's restricted alert" | No such ownership concept observed; replaced by SEC-001/002/018 |
| NF-002 | "Thousands of records" | Feed never renders more than 500 rows (D4) |

## 4. Duplicates and overlaps

| Cases | Resolution |
|---|---|
| NEG-001 = CRT-006 | Keep CRT-006 |
| NEG-002 = CRT-016 | Keep CRT-016 |
| NEG-005 = CRT-009 | Keep CRT-009 (UI) + SEC-023 (server) |
| NEG-010 ~ CRT-054 / CRT-019 | Keep CRT-054, parametrise per type |
| NF-006 = NEG-015 | Keep NEG-015, SEC-016..018 |
| NF-008 = NEG-003/004/018 | Keep NEG-004/018, SEC-007/008 |
| NF-010 = UI-012 | Keep UI-012 |
| NF-011 ~ LIST-017 / CRT-058 | Kept as a field-loss regression check |
| CRT-051 = INT-034 = FEED-014 (partly) | Keep ACK-001; INT-035 = ACK-002 |
| ANA-007/008/009, FEED-003/004/005 | One parametrised test each in code |

Duplicates stay in the CSV with a note so IDs are not lost; implement one test.

## 5. Missing coverage added (130 new cases)

| Area | New IDs | Why it was missing |
|---|---|---|
| Analytics | ANA-021..024 | Acknowledgement card, Units with Most Alerts, error state, Critical KPI source |
| Alerts Feed | FEED-034..041 | 500-row cap, per-dimension filters, search scope, export above cap and columns, timeline |
| Alert List | LIST-023..028 | Mixed families, per-account categories, toggle accessibility, empty/no-match states, escalation view |
| Create (Fleet) | CRT-059..077 | Default severities, severity bands, value boundaries, Main Power All/Any, Panic safety, interval/cooldown ranges, recipients, escalation, summary sentence, contract |
| **ADAS** | ADAS-001..011 | Whole flow was absent (alarm x unit expansion, upsert, MDVR units) |
| **CAN** | CAN-001..012 | Whole flow was absent (protocol, metrics, modes, boundary) |
| Acknowledgement | ACK-001..008 | Ack, idempotency, validation, read, resolve |
| API contract | API-001..017 | Auth on every endpoint, schemas, paging, versioning, time zones, types, evaluator flag |
| Time zone | TZ-001..002 | D13, schedule zone |
| Negative | NEG-019..023 | Unicode, bad URLs, deleted-rule races, midnight |
| UI | UI-016..019 | axe scan, subtitles, loading/error states, toasts |

## 6. Missing security coverage (equal priority per CLAUDE.md)

The original suite had 4 security-flavoured cases (NEG-015..018, NF-006..008). Added **SEC-001..023**:

- **Authorisation / IDOR / BOLA:** cross-account rule read (SEC-001), mutate (SEC-002, QA-created record only), event ack (SEC-003, blocked pending approval), ID enumeration (SEC-004).
- **Role-based access:** SEC-016..019 using a dummy user (approved) without Settings access; **D19**: no Advanced Alerts permission exists in Administrator and the feature is visible to everyone (reported by the product owner, unverified).
- **Input handling:** mass assignment (005), enum/type tampering (006), stored XSS and spreadsheet formula injection (007), SQL-injection probes on read-only endpoints (008), type confusion on ids (009, read-only only), recipient/header injection (021), oversized payloads (023).
- **Authentication/session:** token tampering and expiry (010), logout invalidation (011), credentials in a URL (012, **D18**), token storage (013).
- **Platform:** CORS/headers (014), error leakage (015), rate-limit observation (020), recipient disclosure (022).

Execution rules (carried into Phase 5): injection and foreign-ID probes use **read-only endpoints** only; mutating endpoints (ack, delete, status accept ID arrays) get only QA-owned records created by the test; no time-based/stacked SQL payloads, no load testing, tokens never logged.

## 7. Cases that cannot be written yet (need an answer)

| Question | Blocks |
|---|---|
| Is the rule engine live for Fleet/CAN (D14)? | all INT-*, CRT-035/041/042/048, CAN-008, API-016 |
| Speed operator semantics (D7) | INT-001/003, CRT-066 |
| Cooldown and Alert/Hour scope (Q1, Q2) | INT-016..022, CRT-041/042 |
| Name mandatory / unique (Q29) | CRT-007/008 |
| All channels off (Q) | CRT-047 |
| Overnight / equal schedule boundaries, time zone (Q11) | CRT-030/031, TZ-001 |
| Which API field feeds Critical KPI | ANA-003, ANA-024 |
| Export above 500 rows (Q25) | FEED-037 |
| Performance SLA | ANA-020, NF-001, API-008 |
| Resolve (Q22) | ACK-007 |

## 8. Assumptions and limits

- Expected results marked `Verified` come from executed observations on 2026-11-19/20 on staging; `Not Yet Verified` rows are **specifications**, not results.
- No test was run in this phase. Data is live, so counts in notes are examples, not fixtures.
- Phase 4 will turn the `B` and `C` rows into captured request/response examples.
- All new rows that write data use `QA_AUTO_*` names, App-only channels, disabled rules and teardown by captured id and name. Recipients use `example.invalid`.

## 9. Update after Phase 4 (2026-11-20)

The read-only API probe changed several expected results:

- **The Fleet rule engine is live** (Speed, Ignition, Main Power events observed on unit B123459). INT-001, 004, 005, 006, 016, 017, 021, 024 and 032 are now *Partially Verified* by **observation** of existing events; they still cannot be **driven** on demand, so the "absence" and boundary cases stay Blocked. Their notes no longer cite the stale `NOT_IMPLEMENTED` flag as the blocker (D14 downgraded; API-016 is now a Known Defect).
- **Cooldown** suppresses the notification (state `SKIPPED`) but the event is still recorded; it is per rule/type. INT-016/017 expected results were rewritten accordingly.
- **D1 (time mismatch) no longer reproduces**: FEED-011 is Verified and kept as a regression test.
- **D3** is narrowed to ADAS events (FEED-010, INT-032 notes).
- **D20 future-dated events** (CAN account) is covered by new cases `INV-003`, `INV-004`, `INV-005`.
- **10 new `INV-*` cases** (module "Event Stream Invariants") are read-only API checks on the live event stream and need no test data.

## 10. Update after Phase 5, option 1 (dummy sub-user test)

NEG-015, NF-006 and SEC-016 are now Verified (UI route guard works). SEC-017 and SEC-013 are Known Defects (D24 API accepts the token; D25 token in localStorage). SEC-019 is a Known Defect (no Advanced Alerts permission). SEC-018 (mutations as the restricted user) stays Not Yet Verified and needs approval. New case SEC-024 (unit scope enforced) is Verified.

## 11. Update after the first automation run (2026-11-21)

11 test-case statuses moved to Verified / Known Defect after the automated API suites ran (API-001..005, API-008, API-011, ADAS-005, SEC-001, SEC-014, CRT-009/025/039/063/070, NEG-005/007, SEC-006). New defects: **D26** (API accepts speed values outside 1-200) and **D27** (API accepts a name over 120 characters).

## 12. Update after UI automation increment 1 (2026-11-21)

12 event-dependent cases (ACK-001/002/006/007/008, SEC-003, INT-033..037, CRT-051) were set to Blocked/Deferred at the product owner's request; 21 Analytics cases moved to Verified / Partially Verified through the new UI and hybrid tests. A copy of the CSV before this change is in `Advanced_Alerts_Originals/Trackofy_Advanced_Alerts_Test_Cases.before_ui_automation.csv`.

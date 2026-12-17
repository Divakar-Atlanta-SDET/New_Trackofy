# Advanced Alerts -- Final Deliverables Index and Executive Summary (Phase 8)

Date: 2026-11-21 | Environment: staging only | Module: Settings > Advanced Alerts (Analytics, Alerts Feed, Alert List, Fleet/ADAS/CAN rule forms, 33 API endpoints)

## 1. The six requested deliverables

| Requested deliverable | File in the repo | Version | What it contains |
|---|---|---|---|
| Updated Advanced Alerts Explanation.md | `Trackofy_Advanced_Alerts_Explanation.md` | **v2.1** (original kept in `Advanced_Alerts_Originals/`) | Module explained from the running app; every statement tagged **[V]** verified, **[U]** UI-inferred, **[?]** needs developer confirmation; corrections table; 30+ open questions; defects D1-D27 |
| Updated Advanced Alerts Test Cases.csv | `Trackofy_Advanced_Alerts_Test_Cases.csv` | **346 cases** (216 audited originals with their IDs kept, 130 new) | The 11 requested columns, automation class A-E, feasibility, validation status |
| Advanced Alerts Test Plan.md | `Advanced_Alerts_Test_Plan.md` | 1.0 | 20 sections, 16 measurable exit criteria, schedule 2026-11-23 to 12-11, 12 risks |
| Advanced Alerts API Documentation.md | `Advanced_Alerts_API_Documentation.md` | 1.0 | 33 endpoints with real captured examples (read-only probe plus QA lifecycle captures), schemas, paging, filtering, timing, errors, CRUD, isolation |
| Advanced Alerts API Security Report.md | `Advanced_Alerts_API_Security_Report.md` | 1.0 | 9 findings, 11 positive controls, 13 items explicitly **not tested** |
| Automation Strategy.md | `Advanced_Alerts_Automation_Strategy.md` | 1.0 + implementation status | Architecture, locator catalogue, API framework, data/cleanup, suites, rollout |

The files keep the project's underscore naming. The two documents that existed before (Explanation, Test Cases) are updated **in place**; the originals are preserved untouched in `Advanced_Alerts_Originals/`.

**Supporting files**

| File | Purpose |
|---|---|
| `Advanced_Alerts_Phase1_Observation_Report.md` | Phase 1 observation report (with a banner listing the three statements later evidence changed) |
| `Advanced_Alerts_Phase3_Test_Case_Audit.md` | Incorrect, duplicate and missing cases; security gaps |
| `Trackofy_Advanced_Alerts_Bugs_2026-11-20_Jira_Import.csv` | 25 prepared bugs in the strict Jira template (not yet raised; D23 added 2026-11-23) |
| `Advanced_Alerts_Evidence/screenshots/` | 34 screenshots (two that show a personal e-mail were deliberately excluded) |
| `Utils/alerts_*.py`, `Tests/**/test_alerts_*.py` | The automation (section 4) |

## 2. Executive summary

**What was done.** The module was explored in the real application (UI and network), its documentation was corrected, 216 existing test cases were audited and 130 added, 33 API endpoints were documented and validated, security tests were designed and the read-only and guarded parts executed, an automation framework was built, and a test plan was written. Nothing was taken from the screen alone: every displayed number was compared with the API.

**What is verified and works**
- Authentication: all 33 endpoints answer 401 without a token and 405 to GET.
- Account isolation: rule ids of the other account are not readable (404, no data) in both directions.
- Unit scope is enforced for sub-users; the Alerts UI is blocked for a user without Settings access.
- Analytics totals equal the events API for the same window; paging is complete, unique and newest first (ADAS account).
- The Fleet rule engine **is live**: Speed, Ignition and Main Power rules produce events; Speed events always exceed the limit; the cooldown suppresses the notification (state SKIPPED), not the event.
- Fleet, ADAS and CAN rule create / edit / toggle / delete work; stale writes are rejected for Fleet (`row_version`); ADAS re-save updates instead of duplicating.

**What is wrong (25 prepared defects: 3 High, 10 Medium, 12 Low)**

| Severity | Defects |
|---|---|
| **High** | **D18** login sends account and password in a URL query string to a third-party host; **D20** future-dated events (2070/2080) on the CAN account distort order and totals; **D24** alert APIs accept the token of a user with no Advanced Alerts access (reads confirmed) |
| Medium | D3 ADAS delivery shown as "Yes" though SKIPPED; D4 Feed shows only 500 rows; D7 Speed operator defaults to `=`; D13 inconsistent timestamp formats; D14 stale NOT_IMPLEMENTED metadata; D15 no `row_version` on ADAS/CAN; D19 no permission for Advanced Alerts; D25 token in `localStorage`; D26 API accepts speed values outside 1-200 |
| Low | D5, D6, D8, D9, D10, D11, D12, D16, D17, D21, D22, D27 |

D1 (Feed vs panel time) was fixed by a backend change during the engagement and is kept as a regression test; D2 awaits a re-check.

**What is NOT proven (said plainly)**
- **Security round 2** has not run: restricted-user create/delete/acknowledge, mass assignment, stored XSS and formula injection, SQL-injection depth beyond two benign inputs, type confusion, token tamper/expiry/logout, cross-account writes, rate limiting, recipient injection. D24 is therefore confirmed for **reads only**.
- Event-driven behaviour (INT cases) can be **observed** on the live stream but not **driven**; absence/boundary cases are unproven until the dev team inserts alerts.
- Resolve was never exercised (no resolvable event); BMS has no data; CAN and non-Speed Fleet rule evaluation is unconfirmed.
- UI automation (page objects, UI smoke, CI) is not built: only the API, security, invariant and CRUD layers exist.

**Release readiness.** Not ready for release sign-off today. Against the plan's exit criteria: X4 (no open Critical) is met; **X5 is not met** (three High defects open: D18, D20, D24) and **X8 is not met** (13 security items unexecuted). Both can be closed by fixes or written waivers plus the approved security round.

## 3. Phase status

| Phase | Result |
|---|---|
| 1 Exploration and observation report | Done |
| 2 Validated explanation (v2.1) | Done |
| 3 Test-case audit (346 cases) | Done |
| 4 API discovery and validation | Done (resolve success payload not captured) |
| 5 Security testing and report | **Partly executed** (read-only, dummy-user access test, automated controls); round 2 awaits approval |
| 6 Automation strategy | Done; steps 1-2 implemented |
| 7 Test plan | Done |
| 8 Final deliverables | Done (this index) |

## 4. Automation at a glance

| Item | Value |
|---|---|
| Suites | offline guard/helper unit tests (36), security, contract/data accuracy, rule CRUD (Fleet, ADAS, CAN), create validation, live-stream invariants, smoke selector |
| Final run | `pytest -m alerts` on 2026-11-21: **231 passed, 4 skipped (opt-in restricted-user tests), 24 expected failures (known defects), 0 failed**; no `QA_AUTO_` records left in either account. This run took **51 minutes** against about 2.5 minutes for the previous run; the slowdown was not investigated (staging latency is the likely cause) and would trip exit criterion X11 if it persisted |
| Known defects | pinned as `xfail(strict)` with their defect id: `pytest -m known_defect` |
| Safety | the client refuses any mutation that is not a `QA_AUTO_*` record created by the run; creates are disabled, App-only; fixtures delete everything; `python -m Utils.alerts_cleanup` reports orphans (dry run by default) |
| QA units | B123459 (ADAS account); DL1PD-8096-Nangloi Depot (CAN account) |

Commands (from the project root, venv active)

```
pytest -m alerts --env staging            # everything automated for the module
pytest -m alerts_smoke --env staging      # fast set
pytest -m alerts_invariant --env staging  # read-only checks on the live event stream
pytest -m known_defect --env staging      # defects pinned to intended behaviour
python -m Utils.alerts_cleanup            # orphan report (add --apply to delete)
```

Opt-in: `ALERTS_RUN_RESTRICTED_USER=1` allows the restricted-user tests to create and delete one dummy sub-user (the fixture has not been executed yet).

## 5. Open items and approvals

| # | Item | Owner |
|---|---|---|
| 1 | Approve plan, scope, exit criteria | QA lead / product owner |
| 2 | Written approval for security round 2 on QA-owned records | QA lead |
| 3 | Dev team to insert dummy alerts in the database; send the event ids to register them | Developers |
| 4 | Answers to the blocking questions (test plan section 20) | Developers / product owner |
| 5 | Decide fix or written waiver for D18, D20, D24 | Product owner |
| 6 | Raise the 25 prepared bugs in Jira (or upload the CSV) | QA lead |
| 7 | Build UI page objects and UI smoke (strategy steps 3-6) | QA automation |
| 8 | Exploration scripts used in Phases 1-5 lived in a temporary session folder and were not saved; the framework in the repo supersedes them. Tell me if you want any of them recreated | QA lead |

## 6. Honesty notes

- Counts such as 279, 914, 300, 935 were true when measured; the data is live and shared.
- The last full run was 20 times slower than the earlier one with no code change; treat run time as an environment signal to watch.
- Environment changed during the engagement (event timestamps gained an offset; rules on the CAN account were changed by someone else). Defects were re-verified before being reported.
- Items marked **[U]** or **[?]** in the Explanation must not be used as expected results until confirmed.
- All QA records created were disabled, App-only, named `QA_AUTO_*`, and deleted; one real event (3035002) was acknowledged with your approval and cannot be reverted from the UI.

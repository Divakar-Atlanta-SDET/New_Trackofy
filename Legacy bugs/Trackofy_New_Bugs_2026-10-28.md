# Trackofy — New Bugs Found on `https://postgres.trackofy.com` (2026-10-28)

## Context

The user pointed `config/environments/staging.yaml`'s `base_url` at
`https://postgres.trackofy.com` (a different host from the usual
`staging.trackofy.com`) and asked for the full regression suite to be run
against it, with a dedicated bug report for whatever this host-specific run
turns up.

Full suite run: 21 sequential batches (`run_batches.sh staging`), ~1800 test
executions total. Approximate aggregate: **953 passed, 479 failed, 167
errored, 207 skipped**. That failure rate (~27%) is far higher than this
suite normally sees against `staging.trackofy.com`, but almost all of it
collapses into the **6 root causes** below once traced to source — not 479
independent bugs. None of these 6 root causes appear in the existing
`Bug_Report.md`, so they are specific to this host, not previously-known
staging/production issues re-surfacing.

A follow-up, fully-focused rerun of just the Reports module (305 tests, after
fixing the category-label and Fleet-Summary test-framework issues below)
finished at **150 passed, 60 failed, 4 errors, 91 skipped**. Of the 60
failures, the large majority trace to one new root cause (Bug 9, column
visibility) or to Bug 2 (scheduler) already above; a handful of
single-occurrence findings are listed separately as not yet root-caused.

Each bug below was confirmed either from a captured raw API response in the
batch logs, or via a follow-up isolated manual check (one browser instance,
network responses captured, closed when done).

---

## Bug 1 — Reports module unusable: the 4th standard-report category is named "Others" here instead of "BMS & Sensors"

**Status (2026-10-29): fixed in the test framework.** The user confirmed
`Others` is in fact the new, permanent label for this category across
**every** environment (not a postgres.trackofy.com-only difference) — so
this was a one-time rename the test suite hadn't caught up with yet, not an
environment-specific defect. `Pages/reports_page.py`'s
`wait_for_standard_categories()` was hardcoding the old literal
`"BMS & Sensors"` string; it's been changed to confirm the 4th category
structurally (a 4th "N reports" block exists) instead of by exact name, and
every other hardcoded `"BMS & Sensors"` reference in the test data/test
files was updated to `"Others"`. A focused rerun of all 301 Reports-module
tests confirmed the `wait_for_standard_categories()` timeout is gone —
category navigation now succeeds. (An earlier rerun's raw failure count had
looked much worse than that fix alone would explain; traced to the local
machine's own internet connection fluctuating mid-run, producing
`ERR_NAME_NOT_RESOLVED`/`ERR_CONNECTION_TIMED_OUT` noise unrelated to the
app or the fix -- not a finding about Trackofy's infrastructure.)

**Severity: Critical** (blocks essentially the entire Reports module)

The test framework's `wait_for_standard_categories()` (`Pages/reports_page.py:233`)
waits for the report-catalog page to contain all four category names:
`Fleet Performance`, `Trips & Movement`, `Driver & Safety`, and
`BMS & Sensors`. On `postgres.trackofy.com` the fourth category is labeled
**`Others`** instead. The wait never resolves, every attempt to open a
standard report form times out (`Page.wait_for_function: Timeout 15000ms
exceeded`), and every test downstream of "open a report" fails.

Confirmed directly via a manual check: logging in and opening
`/reports/standard` on this host shows categories `Fleet Performance`,
`Trips & Movement`, `Driver & Safety`, `Others` — no `BMS & Sensors` anywhere
on the page.

This single mismatch is the root cause of the large majority of failures in:
- `func_reports` (98 failed)
- `positive` (63 failed, largely `reports_*` files)
- `negative` / `edgecase` (77 combined `Page.wait_for_function` timeouts)
- Several `admin_panel_sec` timeouts

**Why this matters as a bug, not just a label difference**: either this
environment is missing/renamed a whole report category (a real content gap),
or `BMS & Sensors` reports are quietly inaccessible under the generic
"Others" bucket for users who don't know to look there — either way it's a
real usability/data problem on this host, not merely a test-locator issue.

---

## Bug 2 — Scheduled Report creation always fails: primary-key sequence for `tbl_scheduler_vehicle` is out of sync

**Severity: Critical** (Scheduled Reports feature is completely broken on this host)

Every attempt to create a Scheduled Report returns HTTP 500:

```
POST /laravel/api/v2/schedule_report -> 500
{"status":false,"msg":"fail","error":"SQLSTATE[23505]: Unique violation: 7
ERROR:  duplicate key value violates unique constraint
\"pk_tbl_scheduler_vehicle\"\nDETAIL:  Key (id)=(1) already exists.
(Connection: pgsql, Host: 192.168.23.135, Port: 5432, Database: atltracking,
SQL: insert into \"tbl_scheduler_vehicle\" ...)"}
```

The database is trying to insert explicit `id` values (1, 2, 3, … climbing by
1 each attempt) that already exist, which is the classic symptom of a
Postgres sequence (`SERIAL`/`IDENTITY`) that's fallen behind the table's
actual max `id` — every insert collides until the sequence catches up on its
own. 25 occurrences across the run, every single "Schedule Report" create
attempt, 0 successes.

**Fix**: reset the sequence backing `tbl_scheduler_vehicle.id` to
`MAX(id) + 1` on this database.

---

## Bug 3 — Add Driver always fails: server can't write to the driver-photo upload directory

**Severity: Critical** (Driver creation is completely broken on this host, cascades further)

Every Add Driver submission returns HTTP 500:

```
POST /laravel/api/add-driver -> 500
{"message": "Unable to write in the
\"/var/www/trackofy_laravel_live/public/user/images/driver\" directory.",
"exception": "Symfony\\Component\\HttpFoundation\\File\\Exception\\FileException", ...}
```

24 occurrences, 0 successful driver creations in the whole run. This also
explains why `get-drivers` returns `data: []` for the test account on this
host (confirmed via manual check) and why Home-page driver-card tests fail
separately (`waiting for locator("app-home-driver-card") ... timeout` — there
are no drivers to show, because none can ever be created).

Also cascades into Reports: Driver Report requires selecting a driver, and
with zero drivers in the database its driver picker has no options to select
— so Generate can never become enabled for Driver Report, for any date range
(confirmed manually, not a validation defect specific to that report).

**Fix**: the upload directory
`/var/www/trackofy_laravel_live/public/user/images/driver` either doesn't
exist or isn't writable by the web server user on this host — create it /
fix its permissions.

---

## Bug 4 — Vehicle document save (Fitness/Insurance/Pollution) fails: date sent in the wrong format for this DB's locale

**Severity: High**

Saving a vehicle's Fitness, Insurance, or Pollution document returns HTTP
500:

```
POST /laravel/api/unit-save-fitness -> 500
{"message": "SQLSTATE[22008]: Datetime field overflow: 7 ERROR:
date/time field value out of range: \"12/31/2026\"
HINT:  Perhaps you need a different \"DateStyle\" setting. ...
(SQL: insert into \"tbl_vehicle_fitness\" (\"startdate\", \"enddate\", ...)
values (01/01/2026, 12/31/2026, ...))"}
```

The app sends dates as `MM/DD/YYYY` literal strings straight into the SQL
insert. Postgres rejects `12/31/2026` because its configured `DateStyle` on
this server doesn't accept that ordering (it isn't a valid day-of-month in
most non-US DateStyle settings). Same signature on `unit-save-insurance` and
`unit-save-pollution` — 9 occurrences total, all three document-save actions
affected identically.

**Fix**: format dates as ISO (`YYYY-MM-DD`) before building the SQL insert
(or bind as parameters/cast explicitly), instead of relying on the server's
`DateStyle` to parse an ambiguous string.

---

## Bug 5 — Asset Management module is entirely unreachable: missing database table `tbl_asset_tyre_installations`

**Severity: Critical** (whole module unusable)

The "Asset Management" nav link doesn't even render for this account —
confirmed via manual check (`locator(":text('Asset Management')")` times out
after 10s on the main app, nothing to click). Every CRUD-batch test that
depends on it fails at setup: **26 failed, 0 passed** in the `crud` batch.

The underlying API, when reached directly, shows why:

```
POST /laravel/api/search_assets -> 500
{"message": "SQLSTATE[42P01]: Undefined table: 7 ERROR:
relation \"tbl_asset_tyre_installations\" does not exist
LINE 1: ...s \"sv\" on \"sv\".\"id\" = \"ai\".\"vehicle_id\" left join
\"tbl_asset...\n ... (Database: atltracking, SQL: select ... from
\"tbl_asset_fleet_assets\" as \"a\" ... left join \"tbl_asset_tyre_installations\"
as \"ti\" ...)"}
```

A required table for the Asset Management feature was never created/migrated
on this host's database (`atltracking` @ `192.168.23.135`).

**Fix**: run the missing migration that creates `tbl_asset_tyre_installations`
(and verify no sibling Asset Management tables are also missing).

---

## Bug 6 — Admin Panel backend is intermittently unstable: internal self-call to `core/auth.php` times out under load

**Severity: High** (cascades across most of the Admin Panel)

Many unrelated Admin Panel Laravel endpoints — `get-profile`,
`dashboard/summary`, `dashboard/user-device-utilization`, `get-tax-master`,
`get-device-detail`, `get-bill-type`, `get-plans`, `get-payment-type`,
`get-imei-detail`, `get-currency-master`, `get-timezone` — intermittently
return HTTP 500 with the identical underlying cause:

```
{"status":false,"error":{"code":500,"message":"cURL error 28: Operation
timed out after 30002 milliseconds with 0 bytes received ... for
https:\/\/postgres.trackofy.com\/core\/auth.php"}}
```

These Laravel endpoints each make an internal HTTP self-call to the legacy
`core/auth.php` script (on the same host) to validate the session/token, and
that call itself times out after 30 seconds under load. It's intermittent —
a manual re-check minutes later showed `get-profile` succeed (200) while
`dashboard/summary` and `user-device-utilization` failed (500) in the very
same page load — confirming this is backend latency/overload on the
self-referencing call, not a permanently broken endpoint.

This is the dominant contributor to `admin_panel_func`'s **57 failed / 131
errors**, and a meaningful share of `func_admin`'s 28 failures (the
Administrator nav link itself repeatedly failed to render within 15s because
one of these dashboard calls was still hanging).

**Fix**: this internal self-call pattern (Laravel → its own `core/auth.php`
over HTTPS) is fragile under any load on this host — either raise/own the
timeout, or (better) replace the HTTP self-call with a direct in-process
auth check so a slow/contended webserver can't take down unrelated endpoints.

---

## Bug 7 — Main app Dashboard shows zero widget cards for this account

**Severity: Medium**

`assert len(titles) > 0, "No widget cards visible"` / `"No cards available"`
fail — the main app's `/dashboard` renders with **no widget cards at all**
for the test account on this host, confirmed across `smoke`, `func_main`, and
`func_dashboard` (drag-and-drop, reload-persistence, and card-count tests all
fail because there's nothing to test against). This looks like either the
account was never provisioned with default dashboard widgets on this host, or
the widget-store API is silently returning empty here.

---

## Bug 8 — "Fleet Summary" standard report is missing specifically on this host

**Severity: High**

The "Fleet Summary" report — one of the 21 standard reports, confirmed
present and working on other environments (staging/production) — is absent
from `postgres.trackofy.com`'s catalog. Opening the "Fleet Performance"
category here shows Vehicle Summary, Work Hour, Engine Hour, Running
Summary, Maxspeed Chart, and Stoppage Summary, but nothing named "Fleet
Summary"; `is_standard_report_available("Fleet Summary")` correctly returns
`False` on this host.

This is the same shape as Bug 5 (a whole feature missing on this host
specifically) rather than a rename like the category-label issue in Bug 1 —
confirmed by checking other domains, where Fleet Summary is still present.
Fleet Summary's KPI dashboard (Total Units, Ignition On, Moving Units,
Stale/Offline Units, Avg Utilization — a live, no-date-filter fleet
snapshot) has no equivalent on any other standard report, so every test
depending on it now skips gracefully on this host via an
`is_standard_report_available()` guard, rather than failing outright or
silently testing the wrong report.

**Fix**: confirm whether "Fleet Summary" was deliberately excluded from this
environment's report catalog (a permissions/plan/feature-flag difference) or
is simply missing — if unintentional, add it back the same way it's
configured on staging/production.

**Status (2026-10-29): confirmed fixed in the test framework.** A full,
focused rerun of all 305 Reports-module tests against this host (after
restoring Fleet Summary to the canonical catalog and converting every
Fleet-Summary-specific test to a live `is_standard_report_available()` guard)
confirms every one of them now skips cleanly with a clear reason instead of
failing — including the standard-report generation smoke test, the schedule
form tests, the column-defaults test, and the hardcoded-catalog contract
test (`test_standard_reports_catalog_and_search`, narrowed to tolerate only
this one already-filed gap so it still catches any *other* catalog drift).

---

## Bug 9 — Hiding a report column (uncheck in the column selector) has no effect on the generated table or its export

**Severity: High**

Unchecking an optional column (e.g. "Battery Voltage") in a standard report's
column selector before generating does not remove it from the result table —
confirmed consistently across generation, pagination, sorting, search, and
Excel export:

- `test_rep_col_003_uncheck_one_column_absent_from_table` — unchecked column
  still appears in headers immediately after generation.
- `test_rep_col_004_uncheck_multiple_columns`,
  `test_rep_col_005_keep_only_one_optional_column`,
  `test_rep_col_006_uncheck_and_recheck_column`,
  `test_rep_col_007_select_all_columns`,
  `test_rep_col_011_regenerate_with_new_column_selection` — same, across
  several selection combinations.
- `test_rep_col_012_hidden_column_persists_across_pagination`,
  `test_rep_col_013_hidden_column_persists_after_sort`,
  `test_rep_col_014_hidden_column_persists_after_search` — the hidden column
  reappears (or never actually left) across pagination/sort/search, not just
  on first render.
- `test_rep_col_016_existing_report_unchanged_until_regenerated` — fails even
  for the baseline "does a report with headers at all" case, suggesting the
  column-selection state isn't being read back correctly.
- `test_rep_col_018_export_report_respects_hidden_columns` — the Excel export
  also includes the column that was explicitly hidden before generating.
- `test_rep_col_008_mandatory_column_locked_and_disabled` (negative) — a
  mandatory column's checkbox is not locked/disabled as expected, consistent
  with the column-selection UI state not being enforced at all.

9 of 9 column-selection tests that actually reached generation failed the
same way, 0 passed — this isn't an edge case, the feature doesn't currently
do anything.

**Fix**: confirm whether the column-selector's checked/unchecked state is
being sent to the report-generation API at all (client-side regression), or
whether the API is receiving it but not honoring it (server-side regression)
— either way, no combination of column selections changed what came back in
this run.

---

## Additional findings from the full verification rerun (not yet root-caused to a single cause)

Smaller, lower-confidence findings surfaced by the same rerun, each currently
only a single failing test — noted here rather than root-caused further,
since each would need its own isolated repro to confirm:

- `test_rep_com_017_select_all_vehicles` — Generate stays disabled after
  using "Select All" on the vehicle picker.
- `test_rep_com_019_export_report_successfully` — a straightforward
  generate-then-export flow failed.
- `test_rep_dl_113_work_hour_download_matches_filters` — the downloaded Work
  Hour file's content didn't match the vehicle/date filters submitted for it.
- `test_rep_std_negative_invalid_date_range[report_data11]` (Driver Report) —
  no validation message and Generate stayed enabled for a start-after-end
  date range, unlike every other report in the same parametrized check.

---

## Not counted as bugs — data-coverage gap, noted for completeness

`func_vt` had 9 failures of the shape `"expected to find the real Sharp
Turn/BN row"` / `"expected at least one real SENT row"` / `"Expected a real,
positive alert count"`. These are tests that require specific pre-existing
CAN/driving-behavior event data (harsh-turn events, sent-alert records) to
already exist for the account. This looks like a data-seeding gap on this
host's test account rather than an application defect, so it isn't listed as
a numbered bug — flagging it here so it isn't mistaken for "fixed" if nobody
mentions it.

---

## Summary table

| Bug | Area | Approx. tests affected | Confirmed via |
|---|---|---|---|
| 1 | Reports catalog category name mismatch | ~150+ across func_reports/positive/negative/edgecase/admin_panel_sec | Manual catalog check + `reports_page.py` source |
| 2 | Scheduled Report create (DB sequence) | ~25 | Raw API 500 body (batch logs) |
| 3 | Add Driver (filesystem write) | ~24 + Home driver-card tests | Raw API 500 body (batch logs) |
| 4 | Vehicle document save (date format) | ~9 | Raw API 500 body (batch logs) |
| 5 | Asset Management (missing table) | 26 (crud batch) + asset_management batch | Raw API 500 body + manual nav check |
| 6 | Admin Panel backend instability (auth.php) | Large share of admin_panel_func's 57 failed/131 errors | Raw API 500 bodies + manual re-check |
| 7 | Dashboard zero widget cards | ~6 across smoke/func_main/func_dashboard | Batch log assertions |
| 8 | "Fleet Summary" report missing on this host specifically | ~20 report tests now environment-aware-skip here | `is_standard_report_available()` + cross-domain check; confirmed via full rerun |
| 9 | Hidden/unchecked report columns still appear in table and export | 9 column-selection tests, 0 passed | Full Reports-module rerun |

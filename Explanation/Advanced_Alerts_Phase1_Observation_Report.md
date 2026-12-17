# Trackofy v6 – Advanced Alerts: Phase 1 Observation Report

> **Superseded notes (added in Phase 8, 2026-11-21).** Later evidence changed three statements in this report; the current state is in `Trackofy_Advanced_Alerts_Explanation.md` v2.1: **D1** (Feed vs panel time) no longer reproduces after a backend change; **D3** (delivery "Yes" vs SKIPPED) applies to ADAS events only; **D14** (`NOT_IMPLEMENTED`) is stale metadata - Fleet Speed/Ignition/Main Power events are produced live. Defects D13-D27 are documented in the Explanation, section 11.


| Item | Value |
|---|---|
| Environment | `https://staging.trackofy.com` (frontend) |
| Account | ADAS test account (`ADAS_TEST_*` in `.env`; credentials not recorded here) |
| Date of exploration | 2026-11-19 |
| Method | Playwright (Python, headless Chromium) driving the real UI, with XHR/fetch capture. Auth headers/cookies/tokens redacted at capture time. |
| Location in app | **Settings → Advanced Alerts** → Analytics / Alerts Feed / Alert List (not in the top nav) |
| Routes | `/settings/advanced-alerts/analytics`, `/feed`, `/rules`, `/rules/new`, `/rules/{id}`, `/rules/{id}/edit` |

**Legend – confidence:** ✅ Verified (observed in UI **and** API) · 👁 Observed in UI only · ❓ Needs developer/product confirmation · 🐞 Candidate defect (reproducible, needs triage)

**Data caveat:** this account has only 5 eligible units, 1 unit group (`test`, 51 vehicles), 8 pre-existing `test_*` rules, and 279 (7d) / 914 (30d) events — almost all ADAS events on unit B123459. Several behaviours (CAN, BMS, Low severity, Resolved status, snapshot evidence on recent rows) could not be exercised with this data.

**Safety record:** Exactly one record was created by me (`QA_AUTO_1795071595`, rule id 17: Speed Alert, unit B123456, 199 km/h, App-only, created disabled), edited, toggled and **deleted again** (verified gone). No pre-existing `test_*` rule and no alert event was modified. **Acknowledge was deliberately not clicked** (see §6).

---

## 1. Navigation & module structure

| Feature | Observed Behaviour | Existing Documentation | Discrepancy | Evidence |
|---|---|---|---|---|
| Entry point | Lives under **Settings → Advanced Alerts** (expandable, 3 children). Settings sidebar is separate from top nav and *persists a collapsed icon-only state* between visits. | Doc says "Advanced Alerts → Analytics / Alerts Feed / Alert List" with no path. | Path not documented. Legacy **Settings → Alert Configuration** also exists alongside it. | `05_adv_alerts_expanded.png` ✅ |
| Home alerts widget | Home has "Alerts & Notifications" (Alerts / Acknowledged tabs, "View all alerts" → `/notifications`). Separate legacy page. | Not mentioned. | Relationship to Advanced Alerts unclear (❓ same data source?). | Home screenshot (not retained) 👁 |
| API host | UI on `staging.trackofy.com` but all alert APIs go to **`beta2.trackofy.com/trackofy_api_new//alert-module/api/*.php`** (note double slash). Auth is `Authorization: Bearer …`. | N/A | ❓ Is staging UI intentionally wired to the *beta2* backend? Test-data isolation depends on this. | Network capture ✅ |

## 2. Analytics

| Feature | Observed Behaviour | Existing Documentation | Discrepancy | Evidence |
|---|---|---|---|---|
| Date ranges | 7 / 14 / 30 days; each click = one `alert_analytics.php {"days":N,"top":5}` call. Window is **calendar days inclusive of today** (7d = 13→19 Nov). Default 7d. | 7/14/30 | None. | API ✅ |
| KPI cards | Total Alerts, Critical (+%), Today ("since midnight"), Units with Alerts, Most Frequent Type (count + name). UI values == API `summary` for all 3 ranges (7d 279, 14d 279, 30d 914; units 1/1/2). Header badge "N alerts" tracks range. | Same 5 KPIs | None on values. API also returns `unread` (270) and `needs_ack` (0) that the UI shows only indirectly. | `06_Analytics.png`, `09_analytics_Last_30_days.png` ✅ |
| KPI "Critical" source | API has `critical_open` (1) *and* `by_severity.critical` (1). Identical in current data, so which one feeds the card and %-base is unknown. | "Number and percentage of critical alerts" | ❓ If a critical alert is acknowledged/resolved the two may diverge. | API ✅ / ❓ |
| Alerts by Severity | Donut + legend Critical/High/Medium/Low with count·%; auto-generated sentence. Counts == API (1/3/275/0 → 279). | As documented | None. | ✅ |
| Alerts by System | CAN/ADAS/BMS/Fleet = 0/275/0/4 == API `by_source`. Subtitle says **"CAN and ADAS alert sources"** though four systems are shown. | "CAN, ADAS, BMS, Fleet" | 🐞 Cosmetic: subtitle inaccurate. | `06_Analytics.png` ✅ |
| Alert Trend | Bar per day; sum of bars == total (279/279, 914/914). | "by severity… hover shows a breakdown" | 🐞 **Chart is single-series (one blue colour) and the tooltip shows only "Alerts: 272 / Total: 272" – no severity breakdown**, contradicting its own subtitle ("by severity. Hover a bar for the breakdown"). API `trend[]` also has only `date`,`count` (no per-severity data). | `10_analytics_trend_tooltip.png` ✅ |
| Top Alert Types | Top-5 bar chart (API `top_types`, `top:5`); labels truncated ("Forward Collisi…") with no visible full-label fallback other than hover. | Mentioned | Minor: label truncation (UI-006-style). | `06_Analytics.png` 👁 |
| **Acknowledgement card** | Donut + Acknowledged 7 / Unacknowledged 272 / All 279; footnote *"Unacknowledged counts every alert without an acknowledgement, whether or not the alert requires one."* Also "Resolved 0" and "Need acknowledgement 0". | **Not documented** | New feature. Note `unread`=270 ≠ unacknowledged 272 – different concepts. | `06_Analytics.png`, API `funnel` ✅ |
| **Units with Most Alerts** | Table S.No / Unit / Alerts / Share (API `top_vehicles`). | **Not documented** | New feature. | ✅ |
| Refresh | Icon button → re-issues same API call; counts did not double. | "Refresh" | None. | ✅ |
| Empty/loading | Not reachable with this data (always ≥1 alert in 7d). | — | Untested. | — |

## 3. Alerts Feed

| Feature | Observed Behaviour | Existing Documentation | Discrepancy | Evidence |
|---|---|---|---|---|
| Date filters | Today / 7d / 30d (default **Today**). Each issues `alert_events_list.php {"page","page_size":100,"occurred_after":"<local-midnight ISO>"}` repeatedly until all pages are fetched (3 calls for 279, 5 for 914). | As documented | **Pagination is client-side.** `occurred_after` is sent without timezone; no upper bound. | API ✅ |
| 🐞 **500-row cap** | For 30 days, banner: *"Showing the newest 500 of 914 alerts for this range. Choose a shorter range to see all of them."* Counter "500 of 500 alerts". | **Not documented** | Hard UI cap; Analytics says 914 while Feed can show only 500. Does export honour the cap? (7d export = 279 rows, so ✅ below cap; 30d export ❓ not run). | `12_feed_Last_30_days.png`, `13_feed_filter_panel.png` ✅ |
| Columns | Sr No, Category, Unit, Alert Type, Details, App, Email, WhatsApp, Time, Severity, Status, Actions. | Same 12 | None. | ✅ |
| Category values | `Fleet` (rules engine) and `ADAS`. | "Fleet or ADAS" | Subtitle says *"Alerts raised by your CAN and ADAS configurations"* yet Fleet rows dominate the top → 🐞 cosmetic. | `07`/`13` ✅ |
| Status values | **Open / Acknowledged** seen; filter also offers **Resolved**. | "Acknowledged" etc. | "Open" and "Resolved" states undocumented. | ✅ |
| Details | Fleet: full notification text ("Dear Customer, your vehicle … exceeded the speed limit of 30 km/hr…"); ADAS: just the alarm name. Truncated with "…" | "Alert message" | Inconsistent detail richness between sources (👁 observation). | ✅ |
| Search | Placeholder "Search alerts…"; **client-side only** (0 API calls); no-match shows empty state. | "Search" | Searches only loaded (≤500) rows. | ✅ |
| Filters | Dialog "Filter alerts": **System** (All/CAN/ADAS/BMS/Fleet), **Severity**, **Status** (All/Acknowledged/Unacknowledged/Resolved), **Alert Type** (dynamic list of types present in data, 17 entries). Reset / Apply. | "Filter" (undefined) | Filter dimensions now defined. Alert Type list is *data-driven*, not the 68-type catalogue. | `13_feed_filter_panel.png` ✅ |
| Pagination | Rows 10/25/50/100 (default 25), first/prev/next/last, "1–25 / 279". | "Rows-per-page and pagination" | None. | ✅ |
| Export | Buttons: **Excel (.xlsx)**, **CSV**, **PDF**, **Print**. Files: `Advanced_Alerts_Feed_(YYYY-MM-DD).xlsx/.csv`, `Advanced_Alerts_Feed.pdf`. CSV columns: `Time, System, Alert, Severity, Unit, Details, Status, Latitude, Longitude`; 279 rows == API total; newest-first; severity split 275/3/1 == Analytics. | "Export controls" (unspecified) | **Export omits App/Email/WhatsApp delivery columns** that the table shows. | downloads captured ✅ |
| Ordering | Newest-first (verified on UI, CSV and API). | ✔ | None. | ✅ |
| 🐞 **Time vs. detail-panel time** | Same event (Alert ID 9304): table Time **18/11/2026 11:52:40**; panel "Raised" **17:22:40**, ack **17:23:40**; message text says "at 17:22". Offset is exactly +5:30. Table time == raw API `occurred_at`. ADAS Alert 3041802: table 12:52:16 vs panel 18:22:16. | "Time = relative and/or absolute" | **Two different time zones inside one feature, no TZ label.** (See repo `Trackofy_Timezone_Investigation_2026-09-28.md` for prior related finding.) | `07`, `17_feed_detail_ack.png` ✅ |
| 🐞 **Relative time** | Same event: table "**1 d ago**", panel "**18 h ago**". | — | Inconsistent calculation/rounding. | `17_feed_detail_ack.png` ✅ |
| 🐞 **Delivery indicators** | API `delivery` = `{"state":"SKIPPED","app":true,"email":true,"whatsapp":false}` for **all 79** ADAS events inspected, yet UI shows **App Yes / Email Yes**. UI "Yes/No" reflects *channel selection*, not delivery outcome; `state` is never shown. | Doc raised exactly this concern (selected ≠ dispatched ≠ delivered). | **Confirmed**: indicators can say "Yes" when delivery state is SKIPPED. | Feed API ✅ |
| View (👁) | Opens right-hand **side panel** (not modal): severity/status/system chips, title, unit, relative time, ack banner, Message, **Status timeline** (Raised → Acknowledged with timestamps), **Delivery** chips, **Alert information** (type, system, severity, occurred, **Alert ID, Log ID, Acknowledgement required, Read**), **Unit & location** (unit, Unit ID, coordinates, "Full map"). No extra API call (data from list). | "detail panel" | Matches broadly; Alert ID/Log ID/Read/ack-required are new. | `17`, `18` ✅ |
| Location (📍) | Opens the **same side panel** scrolled to *Unit & location*; no separate map view. "Full map" button inside panel (not exercised). | "opens the alert location" | Minor wording. | ✅ |
| Evidence (🖼) | Button label **"View alert evidence"**; **disabled** for rows without evidence (all 25 on page 1). API carries `evidence_snapshot_url(s)` and `evidence_video_url`: 37/79 older ADAS rows have snapshots, 36 have video. Viewer behaviour **not exercised** (needs navigating to older rows). | "image/snapshot" | Also covers **video**. | API ✅ / UI ❓ |
| Acknowledge | **Acknowledge** button appears in panel for Open rows, *including alerts with "Acknowledgement required: No"*. Fleet "Speed Alert" row was Acknowledged with ack timestamp. | "Acknowledgement… roles unknown" | Ack allowed even if not required. **Not executed** (irreversible on shared data). Endpoint exists: `alert_event_ack.php`; also `alert_event_read.php`, `alert_event_resolve.php`. | `18_feed_detail_open.png` 👁 |
| Empty state (Today) | "No alerts in this period – Try a longer date range". Counter "0 of 0 alerts". | "empty states" | Documented now. | `07_Alerts_Feed.png` ✅ |

## 4. Alert List

| Feature | Observed Behaviour | Existing Documentation | Discrepancy | Evidence |
|---|---|---|---|---|
| Columns | Sr No, Category, Alert Type (with icon), Alert Name, Units, WhatsApp, Email, App, Cooldown ("15 min"), Alerts/Hour ("—" when none), Severity, Status, Actions (toggle, view, edit, delete). Header badge "8 alerts". | Same | None. | `08_Alert_List.png` ✅ |
| List API | `alert_rules_list.php {"page":1,"page_size":10}` (**server-side** paging/search – each search term = new call). Rows carry `source` (`fleet` \| `adas`) and `row_version`. | — | Unlike Feed (client-side). | ✅ |
| Status values | **Active / Inactive**. | "Active or other"; CSV says "Disabled" | CSV LIST-009 wording must change to *Inactive*. | Filter dialog ✅ |
| Filter | Category (All/Fleet/ADAS), Severity, Status (Active/Inactive). | "Filter" | Defined. | ✅ |
| Row actions | Toggle (**no accessible name** – `switch` with null label 🐞 a11y), `View alert details`, `Edit alert`, `Delete alert`. | ✔ | A11y gap affects automation + screen readers. | DOM ✅ |
| View | Route `/rules/{id}` ("Details" page, Edit button): Overview (type, name, created/updated), units, Conditions (summary text), Schedule, Delivery (mode, Max per hour), Notifications (channels, emails, mobiles), **Escalation** (after N min, emails, mobiles). API `alert_rule_detail.php {"alert_rule_id":16}`. | Not described | New read-only detail page incl. Escalation. | ✅ |
| Edit | Route `/rules/{id}/edit`, same form pre-populated; buttons **Cancel / Save changes**; calls `alert_rule_update.php` with `row_version` (optimistic concurrency). Edit persisted (cooldown 15→20, Alert/Hour →3). | "Edit" | `row_version` stale-write behaviour ❓ untested yet. | CRUD run ✅ |
| Enable/disable | Row toggle → `alert_rule_status.php {"alert_rule_id","is_active","row_version"}`; `row_version` rotates on every change. | ✔ | None. | ✅ |
| Delete | Confirm dialog: *Are you sure you want to delete the alert "NAME" (Speed Alert)? This action cannot be undone.* [Cancel] [Delete]. Cancel leaves row. Confirm → `alert_rule_delete.php {"alert_rule_id","row_version"}` → "Alert rule deleted". | ✔ | None. | `35_delete_confirm.png` ✅ |
| Existing rules | 8 `test_*` rules, all Fleet, 1 unit, cooldown 15, notif App+Email (WhatsApp No), all Active. Existing rule payloads include `escalation:{enabled:true, after_minutes:5}` and `ack_required:true` on some. | — | Treated as customer/test data: untouched. | ✅ |

## 5. New Alert form (`/rules/new`)

| Feature | Observed Behaviour | Existing Documentation | Discrepancy | Evidence |
|---|---|---|---|---|
| Initial state | Only **section 1 "Alert type"** is shown: Select Alert Type (required), Alert Name (`maxlength=120`), Severity (default Medium); **Create Alert disabled**. Remaining sections appear **after** a type is picked. | All 7 sections described as one form | Form is **progressive/dynamic**. | `21_newalert_default.png` ✅ |
| Alert types offered | 15 Fleet types: AC, AIS, Door, Geofence, Harsh Driving (GPS), Humidity, Idle, Ignition, Main Power, Panic, Speed, Tamper, Temperature, Tow, Vehicle Odometer (Service) — **plus "ADAS Alert Configuration"** entry. `alert_types.php` returns **68** types (15 fleet + **53 ADAS catalogue alarms**, `source:"adas_catalogue"`). | 8 types listed "may be larger" | 7 types missing from doc; ADAS flow entirely undocumented. | `23_alert_type_dropdown.png`, API ✅ |
| Default severity per type | AC/AIS/Door/Harsh/Humidity/Idle = Medium; Geofence/Ignition/Main Power/Tamper = High; Speed/Temperature/Panic/Tow = Critical; Odometer = Low. Changing type resets severity to that default. Severities: Low/Medium/High/Critical (rank 1–4). | "Severity" | Defaults not documented. | ✅ |
| **Section count / numbering** | Up to **9 sections**: 1 Alert type, 2 Select Unit, 3 Conditions, **4 Severity bands (only Speed & Temperature)**, 5 Schedule, 6 Delivery, 7 Notifications, 8 Acknowledgement, **9 Escalation (appears only when "Require acknowledgement" is ON)**. Numbering is *not* re-flowed when 4 is absent → 3 → 5 jump. | 7 sections; notes "numbering jumps 3→5" | 🐞 Jump explained: hidden section 4 keeps its number. Severity bands & Escalation undocumented. | `22_type_*`, ack toggle ✅ |
| Select Unit | Radio: **Specific units** / **Unit group**. Specific units (multi-select): 5 options for this account: `864349055583989`, `B123456`, `B123459`, `DL1PD2308`, `DL1PD9300-ADAS` (API `alert_rules_eligible_vehicles.php`). Groups: 1 group "test" (51 vehicles, compatible: fleet) (`alert_rules_vehicle_groups.php`). Unit group + no selection → inline "Select a unit group". Scope sent as `"scope":"vehicle"`. | ✔ | A unit with no registration shows its raw IMEI. | `26_unit_options.png` ✅ |
| Conditions (per type) | **Speed**: Speed [Operator, Value km/h **1–200**] + add *Sustained duration, Geofence, Load weight, Driver*. **Geofence**: Geofence [Operator `inside`, Geofence select] + add *Dwell duration, Speed, Driver*. **Temperature**: Operator `outside`, From/To °C **−40…100** + add *Sustained duration, Load weight, Ignition, Geofence*. **Idle**: Idle time > Value (min **1–1440**) + *Ignition, POI, AC state*. **Humidity**: > Value % **0–100** + *Sustained duration, Geofence*. **Odometer**: Service interval `every` Value km **1–100000** + *Days since service, Engine hours*. **Main Power**: *All conditions / Any condition* toggle (default Any) + Main power state, + *Connectivity, GPS validity, Unit battery, Ignition, Geofence*. **Ignition/Door/AC/AIS**: Trigger `turns ON` (+ per-type extras). **Panic/Tow/Tamper/Harsh**: "no parameters". **Panic** requires a safety checkbox *"I understand extra conditions can delay or suppress a panic alert"* once any extra condition is added. | "Conditions depend on type; AND/OR unknown" | AND/OR: only **Main Power** exposes All/Any; others default ALL (`default_match_mode`, `supports_match_mode_toggle` flags). Full operator lists (esp. Speed `=`, Geofence inside/**outside**) ❓ not enumerated yet. | `22_type_*` ✅ |
| 🐞 Speed default operator | Default is **`=`** and is sent as `"operator":"="` in the create payload. A "Speed = 60" rule intuitively should not fire for 70 km/h → CSV INT-001 ("threshold 60, travel 70 ⇒ alert") may be wrong unless operator is `>`/`≥`. | INT-001/003 | ❓ confirm operator semantics with dev; at minimum a questionable default. | Create payload ✅ |
| Multiple conditions | Yes – "Add condition" chips add more (e.g. *Sustained duration* → "for at least (min)"). | "unknown" | Confirmed multi-condition; combine logic = ALL (✅ default) except Main Power. | ✅ |
| Severity bands | Speed/Temperature only. "Add band" adds Label/value row ("(1 band)"); escalates severity as value grows; optional. | Not documented | New. | ✅ |
| Schedule | Start/End time text inputs (`00:00`/`23:59` **defaults**), Mon–Sun checkboxes (all checked), "Every day". | Same | Defaults are now **verified** (doc said "not confirmed"). TZ ❓, overnight ❓. | ✅ |
| Delivery | **Real-time** (default) / **Interval** (adds `intervalMinutes` **1–1440**). **Cooldown (minutes)** default **15**, range **0–1440**. **Alert / Hour** `min=1`, blank placeholder "No limit". | Same | Ranges/defaults verified. `cooldown=0` allowed by control. | ✅ |
| Notifications | **App checked by default; Email, WhatsApp unchecked.** Email/WhatsApp require recipients (`requires_recipient:1`): email input `name@company.com`, "(1/5)" counter, add/remove; App needs none. Unchecking *all* channels does **not** disable **Create Alert** (server/submit validation ❓). | "channel checkboxes" | Recipient lists (max 5) & defaults undocumented. | `notification_channels.php` ✅ |
| Acknowledgement | Switch "Require acknowledgement" (default **off**); turning on reveals **section 9 Escalation** with "Enable escalation" switch (existing rules show `after_minutes:5`, recipient emails/mobiles). | Toggle only | Escalation is a whole undocumented feature. | ✅ |
| Enabled | Footer switch **Enabled** (default **on**) + live summary sentence, e.g. *"Speed Alert: when Speed = … on 0 units (critical severity)."* | "Enabled control and summary" | Summary reads awkwardly with empty value ("Speed = on 0 units"). Cosmetic 🐞. | ✅ |
| Validation (empty submit) | Button stays enabled; on click, inline errors appear (e.g. "Select a unit group", "Speed: enter a value", "Sustained duration: enter a value", "Band 1: enter a value"). Form not submitted (URL unchanged). Whether **Alert Name is mandatory** was not conclusively isolated ❓. | "validation" | Needs targeted test. | `27_validation_empty.png` ✅ |
| Create contract | `POST alert_rule_create.php` → **201** `{"status":true,"message":"Alert rule created","data":{"alert_rule_id":"17","row_version":"…","created_at":"…"}}`. Persisted values round-trip identically on `alert_rule_detail.php`. | — | `alert_rule_id` is a **string** in create response but an **int** elsewhere – type inconsistency 🐞. | ✅ |
| **ADAS Alert Configuration** | Separate flow: Select Units limited to **MDVR (dashcam) units with IMEI** (`eligible_vehicles {"is_mdvr":true}`); section 3 "ADAS Alarm Catalogue" (search, Select All, grouped ADAS/DRIVING/DSM…); **"Saving creates an alert for every alarm × unit selected — ADAS has no thresholds or conditions."** Uses `adas_catalogue.php`, `adas_rule_save/update/detail/delete/status`, `adas_rules_list` (bulk batches; `batch_id` on rules). | Not documented | Entire sub-feature missing from doc & CSV. Not executed (bulk-creates N×M records). | `29_adas_config.png` ✅ |

## 6. Items that were not explored initially (status updated 2026-11-20 after approvals)

| Item | Status |
|---|---|
| **Acknowledge action** | ✅ **Done – see §9.1.** One approved event (ID 3035002, ADAS, medium, unit B123459) acknowledged; payload, response, idempotency and error handling captured. |
| Read action | ✅ Captured (§9.1). Called on the same event only. |
| Resolve action | ⛔ **Not exercised.** Approval covered *acknowledge* only, and no event has `can_resolve=true`. Only a non-existent ID was sent (422). Needs a resolvable event + approval. |
| ADAS rule create/update/status/delete | ✅ **Done – see §9.2.** One alarm × one unit, created disabled/App-only, then deleted. |
| CAN rule create/update/status/delete | ✅ **Done – see §9.3** with the `CAN_TEST_*` account. |
| Evidence viewer, Full-map | ⏳ Still open (read-only; needs an older row with a snapshot). Will be covered in Phase 4 UI-vs-API checks. |
| Geofence list/operators | ⏳ Still open (read-only). |
| BMS alerts | ⛔ No BMS-capable unit in either account (`is_bms:false` everywhere). |
| Real event generation (speed/ignition/geofence…) | ⛔ **Confirmed unavailable** (no simulator). All end-to-end "rule → event → notification" cases (INT-*) stay **Manual / Blocked** until one exists. |

## 7. API inventory discovered (full detail goes in Phase 4 document)

`alert_analytics`, `alert_events_list`, `alert_event_ack`, `alert_event_read`, `alert_event_resolve`, `alert_rules_list`, `alert_rule_detail`, `alert_rule_create`, `alert_rule_update`, `alert_rule_status`, `alert_rule_delete`, `alert_types`, `alert_type_conditions`, `severities`, `notification_channels`, `alert_rules_vehicle_groups`, `alert_rules_eligible_vehicles`, `adas_catalogue`, `adas_rules_list`, `adas_rule_save`, `adas_rule_update`, `adas_rule_detail`, `adas_rule_status`, `adas_rule_delete` — all `POST`, JSON, `Bearer` auth, base `https://beta2.trackofy.com/trackofy_api_new//alert-module/api/`. Payloads for ack, read, ADAS save/update/detail/status/delete and the CAN family are now captured (§9); **resolve** remains uncaptured (not guessed). The CAN account adds a third rule family: `can_protocols`, `can_protocol_metrics`, `can_protocol_vehicles`, `can_rule_save/update/detail/status/delete`, `can_rules_list`. `alert_rules_list` returns all three families mixed (`source` = `fleet` \| `adas` \| `can`). Backend host confirmed intentional by the product owner (2026-11-20).

## 8. Candidate defects found so far (for triage; none yet raised in Jira)

| # | Candidate | Severity (proposed) | Confidence |
|---|---|---|---|
| D1 | Feed Time column and detail-panel times differ by +5:30 for same event (no TZ label) | High | ✅ 2 events |
| D2 | Relative time differs: row "1 d ago" vs panel "18 h ago" | Low | ✅ |
| D3 | Delivery App/Email show "Yes" while `delivery.state = SKIPPED` | High | ✅ (79 events) |
| D4 | Feed silently caps at 500 rows (Analytics 914) — banner only, export behaviour ❓ | Medium | ✅ |
| D5 | Analytics trend chart/tooltip has no severity breakdown despite subtitle | Low | ✅ |
| D6 | Section numbering skips 4 for non-banded types (3 → 5) | Low | ✅ |
| D7 | Default Speed operator `=` (semantically questionable) | Medium | ❓ |
| D8 | Alert List toggle has no accessible name | Low | ✅ |
| D9 | Subtitles wrong: Feed "CAN and ADAS configurations", Analytics "CAN and ADAS alert sources" | Low | ✅ |
| D10 | `alert_rule_id` string vs int across create/detail | Low | ✅ |
| D11 | Export omits delivery columns | Low | ✅ |
| D12 | Summary sentence malformed when value empty | Low | ✅ |

## 9. Addendum – approved follow-up exploration (2026-11-20)

Legend as above. Approvals given by the product owner: acknowledge **one** alert; create **one** ADAS alarm × one unit and delete it; use the CAN test account; staging backend host is intended; no event simulator exists.

### 9.1 Acknowledge / Read (ADAS account, one event)

| Aspect | Observation | Status |
|---|---|---|
| Target | Event **3035002** – "Car Distance Near Alarm Level Two Start", ADAS, medium, unit B123459, raised 17/11/2026 13:18:42. Chosen because it was low-severity, Open and `ack_required=false`. A network guard aborted any ack/read/resolve call whose body did not contain this ID. | ✅ |
| UI flow | Open the row's *View alert details* → side panel (`role=complementary`, **not** a dialog) → **Acknowledge** button. **No confirmation dialog.** Toast "Alert acknowledged." Panel flips to *Acknowledged on <time>*; Feed status becomes Acknowledged. | ✅ `37_ack_clicked.png` |
| Ack API | `POST alert_event_ack.php {"event_id":3035002}` → **200** `{"status":true,"message":"Acknowledged","data":{"event_id","is_ack":true,"acked_at","show_resolve":false}}`. Only `event_id` is sent; the actor is taken from the token. | ✅ |
| Idempotency | Second ack (and ack with the ID as a *string*) → 200, **same `acked_at` returned – original timestamp is not overwritten.** | ✅ good behaviour |
| Opening the panel | Does **not** call `alert_event_read` (row was already `is_read:true`). Which UI action marks an event read is still unknown. | ❓ |
| Read API | `POST alert_event_read.php {"event_id":N}` → 200 `{"data":{"marked":0,"already_read":1,"not_found":[]}}`. Unknown ID → **200** with `not_found:[N]`. | ✅ |
| Validation (ack) | `0`, `-1`, `null`, `1.5`, `"abc"`, `2^63`, missing, empty body, malformed JSON **and a non-existent ID (999999999)** → all **422** `{"errors":[{"field":"event_id","code":"required","message":"A valid event_id is required"}]}`. | ✅ |
| Authn (ack) | No header → **401** "Authorization header missing"; garbage Bearer → **401** "Unauthorized"; `GET` → **405**. | ✅ |
| Latency | 80–280 ms for all calls above. | ✅ |
| **Not tested (deliberately)** | Injection strings and other-tenant IDs on *mutating* endpoints (e.g. `"3035002 OR 1=1"` could ack every event if vulnerable). Those probes will use read-only endpoints in Phase 5. Resolve was not called on a real event. | — |

### 9.2 ADAS rule lifecycle (one record, id 833 – created and deleted)

| Step | Observation | Status |
|---|---|---|
| Pre-check | Account had **0** ADAS rules (`adas_rules_list` → total 0), so the form's *"Re-saving an existing alarm × unit updates it"* upsert could not overwrite anything. | ✅ |
| Data used | Alarm **Tyre Pressure** (`alert_master_id` 52) × unit **DL1PD9300-ADAS** (`vehicle_id` 81166). Name `QA_AUTO_ADAS_<ts>`. Channels **App only** (the catalogue default also ticked WhatsApp), **Enabled off**. | ✅ |
| Create | `POST adas_rule_save.php {"name","priority":"Warning","app_enabled","whatsapp_enabled","email_enabled","is_active","delivery_mode":"realtime","cooldown_minutes":15,"schedule":null,"max_alerts_per_hour":null,"escalation":null,"ack_required":false,"vehicle_ids":[81166],"alert_master_ids":[52]}` → **200** (not 201), message "ADAS rules saved", `data[]` one object per alarm×unit with `adas_rule_id`, `meta{created,updated,total}`. | ✅ |
| Detail / route | `/settings/advanced-alerts/rules/adas/{id}`; `POST adas_rule_detail.php {"adas_rule_id":N}`. | ✅ |
| Update | `POST adas_rule_update.php` (same body + `adas_rule_ids:[N]`) → 200 "ADAS alert updated", `updated_at` changes. Cooldown 15→20 persisted. | ✅ |
| Status | `POST adas_rule_status.php {"adas_rule_ids":[N],"is_active":bool}` → `{"not_found":[]}`. | ✅ |
| Delete | UI confirm dialog (cancel keeps the row). `POST adas_rule_delete.php {"adas_rule_ids":[N]}` → `{"deleted":1,"deleted_ids":[N],"not_found":[],"alerts_affected":0}`. | ✅ |
| **No `row_version`** | Unlike Fleet rules, ADAS update/status/delete send **no version token** → no optimistic concurrency (last write wins). Status and delete accept **arrays** of IDs. | ❓ design question (D15) |
| ID space | ADAS rule ID was **833** while Fleet IDs on the same account are ~17 → ADAS IDs look like a shared/global sequence (relevant to IDOR testing in Phase 5). | ❓ |
| Cleanup verified | `adas_rules_list` total 0; Fleet rules 8 (the pre-existing `test_*`), no `QA_AUTO*` left. | ✅ |

### 9.3 CAN account (`CAN_TEST_*`) – discovery and one rule lifecycle (id 100 – created and deleted)

| Aspect | Observation | Status |
|---|---|---|
| Type catalogue is **per account** | CAN account: **16 types** (15 Fleet + *CAN Parameter Alert*), no ADAS. ADAS account: 68 types. Alert-type availability follows unit capabilities (`is_can`, `is_bms`, `is_mdvr`). | ✅ API |
| Data | 16 CAN units; 6 CAN protocols (207 Photon R2, CV800 D032P AC, EEka, JBM BCS 210, JBM Coach, Skywell 2); 6 pre-existing rules (4 CAN, 2 Fleet); **1,260 events / 30 d** (CAN 1,249, Fleet 11; top "T2B Fault Code" 973; critical-open 1,011; needs-ack 10). | ✅ API |
| Form | Flow: type → name → **CAN protocol** → units that have data on it → conditions (*Metric*, *High / Low / Range*, limit) → schedule → delivery → notifications → acknowledgement/enabled. Notes: *"A value exactly on a limit does not alert"* (exclusive boundary). 76 metrics for protocol `207bcs R2`. | ✅ `44`–`47` |
| Lookups | `can_protocols.php {}`, `can_protocol_metrics.php {"protocol_code"}`, `can_protocol_vehicles.php {"protocol_code"}` (returns `last_data_at`). | ✅ |
| Create | `POST can_rule_save.php {"name","severity","notification{channels,emails,mobiles}","is_active","cooldown_minutes","max_alerts_per_hour","schedule","escalation","ack_required","conditions":[{"metric_code","min","max"}],"protocol_code","vehicle_ids":[id]}` → 200 "CAN rules saved"; `data[]` per unit with `can_rule_id`, `alert_group_id` (GUID). Data used: protocol `207bcs R2`, metric *T2B Ambient Temperature*, High 9999 °C (cannot be hit), App only, disabled. | ✅ |
| Update / status / delete | `can_rule_update.php` (+`can_rule_id`), `can_rule_status.php {"can_rule_id","is_active"}`, `can_rule_delete.php {"can_rule_ids":[N]}` → `{"deleted":1,"deleted_ids":[N],"not_found":[]}`. Again **no `row_version`**. Route `/rules/can/{id}`. | ✅ |
| Oddities | UI condition **High** (only `max`) came back as `"mode":"RANGE"`; `alert_type_name` in the list shows the metric / "Model" / "2 conditions" instead of the type; `updated_at` is `null` on create (ADAS sets it equal to `created_at`). | ❓ / 🐞 low (D17) |
| Cleanup verified | CAN account: 6 rules, no `QA_AUTO*` left. | ✅ |

### 9.4 New cross-cutting findings

| # | Finding | Evidence | Status |
|---|---|---|---|
| **Engine flag** | `alert_type_conditions.php` reports `"evaluator_supported":false,"evaluator_status":"NOT_IMPLEMENTED"` for **all 62 conditions of all 16 non-ADAS types** (Speed, Ignition, Geofence, Panic, CAN metric, …). Either the rules engine is not evaluating Fleet/CAN rules yet, or the metadata flag is stale. The UI gives no warning and lets users create such rules. Events of source *Fleet*/*CAN* do exist in the Feeds, so they may come from another pipeline. | API, both accounts | ❓ **Needs developer confirmation** – decides whether INT-* cases are even valid |
| **Mixed timestamps** | Same moment, different representations: ADAS `created_at` = `05:41:22` (UTC) vs CAN `created_at` = `11:16:47`, `acked_at` = `11:06:45`, `last_data_at` = `11:15:54` (all local time, UTC+5:30). Feed `occurred_at` carries no zone either. The UI prints the raw strings, which explains D1. | API + UI `42`,`47` | ✅ evidence / ❓ intended contract |
| **Credentials in URL** | During login the SPA calls `https://cctv.trackofy.com/StandardApiAction_login.action?account=…&password=…` – the **password travels in the query string** to a separate host (URL-encoded, so my redactor missed it; scrubbed from my evidence). Query strings land in access logs, proxies and browser history. Outside this module but surfaced while logging in. | login network trace | ✅ observed / ❓ whether it is the user's real password |
| Live data | Feed total moved 279 → 288 during the session; UI-vs-API comparisons must snapshot both in the same minute. | | ✅ |

### 9.5 Additional candidate defects

| # | Candidate | Severity (proposed) | Confidence |
|---|---|---|---|
| D13 | Timestamps from different endpoints use different time zones with no designator (UTC vs IST), so UI shows inconsistent times | High | ✅ evidence |
| D14 | All Fleet/CAN conditions advertise `NOT_IMPLEMENTED` evaluators while the UI allows creating those rules | Critical *if confirmed* | ❓ |
| D15 | ADAS/CAN update, status, delete have no `row_version` (lost-update risk); status/delete accept ID arrays | Medium | ❓ |
| D16 | Ack accepted (and button shown) for events with `ack_required=false` | Low | ❓ business rule |
| D17 | Error/contract inconsistencies: unknown event → 422 "required" (not 404), malformed JSON → 422 (not 400), `read` returns 200+`not_found` while `ack` returns 422; CAN `mode:"RANGE"` for a High-only rule; CAN list shows wrong "type" text; `updated_at` null vs equal on create | Low | ✅ |
| D18 | Login sends credentials in a URL query string to `cctv.trackofy.com` | High (security) | ✅ observed |

### 9.6 Safety record (cumulative)
Records created and **removed**: Fleet rule `QA_AUTO_1795071595` (id 17, ADAS account), ADAS rule `QA_AUTO_ADAS_1795153215` (id 833), CAN rule `QA_AUTO_CAN_1795153534` (id 100). All were App-only and created disabled. Verified afterwards: ADAS account has 8 pre-existing `test_*` rules and 0 ADAS rules; CAN account has its 6 original rules. **One state change remains by approval:** event 3035002 is now *Acknowledged* (cannot be reverted via the UI). No existing rule or other event was modified.

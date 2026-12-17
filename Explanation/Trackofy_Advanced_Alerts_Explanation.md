# Trackofy v6 -- Advanced Alerts Module (validated against the running application)

| | |
|---|---|
| **Version** | 2.1 (2026-11-20, after Phase 4) -- replaces the screenshot-based v1 (kept in `Advanced_Alerts_Originals/`). v2.1 corrects four statements of v2 that the live event stream disproved: see "Corrections in v2.1" below |
| **Validated on** | 2026-11-19 / 2026-11-20, `https://staging.trackofy.com` (alert APIs on `beta2.trackofy.com`, confirmed intended) |
| **Accounts used** | ADAS test account (68 alert types, MDVR units) and CAN test account (16 alert types, CAN units) |
| **Evidence** | `Advanced_Alerts_Phase1_Observation_Report.md` and `Advanced_Alerts_Evidence/screenshots/` |

## How to read this document

Every statement is tagged with how far it has been proven:

| Tag | Meaning |
|---|---|
| **[V] Verified** | Observed in the running app and cross-checked -- UI value compared with the API response, or an executed round trip (create → read back → edit → delete). |
| **[U] UI-inferred** | Taken from labels, help text or controls visible in the UI. The behaviour behind it was **not executed** or could not be cross-checked. Treat as a hypothesis. |
| **[?] Needs developer confirmation** | Behaviour is unknown, ambiguous or looks wrong. Do **not** write expected results for it until confirmed. |

**Not covered by any tag:** BMS alerts (no BMS-capable unit in either account), the *Resolve* action, and any rule-to-event evaluation (no device simulator exists -- see §5).

### Corrections in v2.1 (evidence: Phase 4 API probe, `Advanced_Alerts_API_Documentation.md`)

| v2 said | Now known |
|---|---|
| Rule evaluation cannot be proven; every Fleet/CAN condition is `NOT_IMPLEMENTED` (D14, "critical if confirmed") | **The Fleet engine is live.** Rule `test-speed` (Speed `>` 30) produced 16 Speed events (31-53 km/h), plus Ignition and Main Power events, several per hour. The `NOT_IMPLEMENTED` flag is **stale metadata** (D14 downgraded to Medium). CAN evaluation is still unconfirmed |
| Feed table time is +5:30 different from the panel (D1) | **No longer reproduces.** The API now sends `occurred_at` with `+05:30`; table, panel, message and API agree. Other timestamps still have no offset (D13) |
| Delivery cells show "Yes" while `delivery.state` is SKIPPED (D3) for all events | For **Fleet** events the flags are accurate (SKIPPED events show email = No) and `SKIPPED` means *notification suppressed by the cooldown*. The defect remains for **ADAS** events (719 of 910: email true, state SKIPPED) |
| Cooldown scope unknown (Q1) | Observed: cooldown suppresses the **notification**, not the event (event is still recorded, state SKIPPED); it is **per rule/type**, not per unit or global |
| "No simulator, so INT-* cases are unobservable" | A live unit (B123459) generates events; INT behaviour can be **observed read-only** on existing rules but not **driven** on demand |
| *(new)* | **D20** future-dated events (2070/2080) on the CAN account distort ordering and totals; D21-D23 in §11 |

### What changed from v1 (summary)

| Topic | v1 said | Validated reality |
|---|---|---|
| Location | Not stated | **Settings → Advanced Alerts** (not in the top navigation) [V] |
| Alert types | 8 "visible", list may be larger | **Account-dependent catalogue**: ADAS account 68 (15 Fleet + 53 ADAS alarms), CAN account 16 (15 Fleet + CAN Parameter) [V] |
| Rule families | One | **Three**: Fleet, ADAS, CAN -- different forms, endpoints, IDs [V] |
| New Alert form | 7 sections, numbering jumps 3→5 | Up to **9 sections**, shown **progressively**; the 3→5 jump is a hidden section 4 (severity bands) [V] |
| Defaults | "Not confirmed" | Verified (§4.3) |
| Alert List status | "Active or other" | **Active / Inactive** [V] |
| Event status | "Acknowledged etc." | **Open / Acknowledged / Resolved** [V] |
| Analytics | 5 KPIs + 4 charts | Also an **Acknowledgement** card and a **Units with Most Alerts** table [V] |
| Feed limit | Not mentioned | **500-row display cap** [V] |
| Escalation | Not mentioned | Whole feature (section 9) [V] |
| Delivery indicators | "Confirm what they mean" | They show **channel selection**, not delivery outcome (§3.2) [V] |
| Re-acknowledge | Open question | **Idempotent** [V] |

---

## 1. Purpose and overview

Advanced Alerts lets users configure alert rules for their units, view the alert events that were raised, and analyse alert activity.

Three submodules sit under **Settings → Advanced Alerts** [V]:

| Submodule | Route | Purpose |
|---|---|---|
| **Analytics** | `/settings/advanced-alerts/analytics` | Summary of events for 7 / 14 / 30 days |
| **Alerts Feed** | `/settings/advanced-alerts/feed` | Raised alert events, with detail panel and actions |
| **Alert List** | `/settings/advanced-alerts/rules` | Alert **configurations** (rules) -- create, view, edit, enable/disable, delete |

Other routes [V]: `/rules/new`, `/rules/{id}`, `/rules/{id}/edit` (Fleet), `/rules/adas/{id}[/edit]` (ADAS), `/rules/can/{id}[/edit]` (CAN), and filtered list views `/rules?source=adas|can`.

Related but separate screens [V]: the Home page "Alerts & Notifications" widget and a legacy **Settings → Alert Configuration** entry. Whether they share data with Advanced Alerts is **[?]**.

Backend: the alert APIs are `POST` + JSON + `Authorization: Bearer`, hosted at `https://beta2.trackofy.com/trackofy_api_new//alert-module/api/*.php` (note the double slash) [V]. Details are in the API documentation.

---

## 2. Concepts and distinctions

| Term | Meaning (validated) |
|---|---|
| **Alert configuration / rule** | A saved definition of *when* and *how* to alert. Listed in **Alert List**. |
| **Alert event** | An occurrence shown in **Alerts Feed** and counted in **Analytics**. |
| **System / source** | Origin of an event or rule: `fleet`, `adas`, `can`, `bms` [V]. |
| **Severity** | Low (rank 1), Medium (2), High (3), Critical (4) [V]. |
| **Rule status** | Active / Inactive [V]. |
| **Event status** | Open (not acknowledged), Acknowledged, Resolved [V]. |
| **Channel selection** | App / Email / WhatsApp ticked on a rule [V]. |
| **Delivery state** | Server-side outcome per event (`delivery.state`, e.g. `SKIPPED`) [V]. **Never shown in the UI** (§3.2). |
| **Read** | `is_read` flag on an event [V]. Which UI action sets it is **[?]**. |
| **Acknowledgement required** | Rule/event flag; the **Acknowledge** button is offered even when it is "No" [V]. |

Rule counts (Alert List) and event counts (Feed, Analytics) are different populations and are **not** expected to match [V].

---

## 3. Module structure

### 3.1 Analytics

- Ranges **Last 7 / 14 / 30 days**, default 7. Each click issues one `alert_analytics` call (`days`, `top:5`). The window is calendar days **including today** [V].
- **KPI cards**: Total Alerts, Critical (count and %), Today (since midnight), Units with Alerts, Most Frequent Type. UI equalled API `summary` for all three ranges [V].
- **Alerts by Severity** (donut, Critical/High/Medium/Low) and **Alerts by System** (CAN/ADAS/BMS/Fleet) -- counts equalled the API [V].
- **Alert Trend**: one bar per day; bar totals equal the Total KPI [V]. The subtitle promises a severity breakdown on hover but the chart is single-colour and the tooltip shows only a total; the API trend has no per-severity data [V] -- candidate defect.
- **Top Alert Types**: top 5 [V]; long labels are truncated [U].
- **Acknowledgement** card: Acknowledged / Unacknowledged / All, plus Resolved and Need-acknowledgement. Footnote: *"Unacknowledged counts every alert without an acknowledgement, whether or not the alert requires one."* [V]. `unread` is a different number from `unacknowledged` [V].
- **Units with Most Alerts**: table of unit, alerts, share (API `top_vehicles`) [V].
- Which API field feeds the **Critical** KPI (`critical_open` vs `by_severity.critical`) is **[?]**; they were equal in the data available. They may diverge once a critical alert is acknowledged or resolved (not tested).
- Empty and loading states could not be reached with the available data [?].

### 3.2 Alerts Feed

**Data and paging**
- Date filters **Today / 7 days / 30 days**, default **Today** [V]. The UI requests `alert_events_list` with `page_size: 100` and keeps fetching pages until finished, then pages **in the browser** [V].
- **Display cap of 500 rows** with a banner *"Showing the newest 500 of N alerts for this range…"* [V]. Analytics can therefore show more events than the Feed (914 vs 500 observed).
- `occurred_after` is sent as a local-midnight ISO string without a time zone and there is no upper bound [V].
- **Newest first**, verified on UI, CSV export and API [V].
- Counts change while testing (279 → 288 in one session) -- the data is live [V].

**Columns** (12): Sr No, Category, Unit, Alert Type, Details, App, Email, WhatsApp, Time, Severity, Status, Actions [V].
- *Details* is rich text for Fleet events (full notification sentence) but only the alarm name for ADAS events [V].

**Search / filter / paging**
- Search ("Search alerts…") is **client-side**, no API call, and covers only the loaded rows [V].
- Filter dialog "Filter alerts": **System** (All/CAN/ADAS/BMS/Fleet), **Severity**, **Status** (All/Acknowledged/Unacknowledged/Resolved), **Alert Type** (types present in the data, not the whole catalogue), Reset / Apply [V].
- Rows per page 10/25/50/100 (default 25) with first/prev/next/last [V].

**Export**: Excel, CSV, PDF and Print. CSV columns `Time, System, Alert, Severity, Unit, Details, Status, Latitude, Longitude`; for 7 days the 279 exported rows equalled the API total and the severity split equalled Analytics [V]. **Delivery columns (App/Email/WhatsApp) are not exported** [V]. Behaviour of a 30-day export above the 500 cap is **[?]**.

**Actions per row**
- *View alert details* opens a right-hand **side panel** (an `aside`, not a dialog): chips (severity, status, system), title, unit, relative time, Acknowledge button, message, **status timeline** (Raised → Acknowledged with times), **Delivery** chips, **Alert information** (type, system, severity, occurred, Alert ID, Log ID, Acknowledgement required, Read), **Unit & location** (unit, unit ID, coordinates, map, "Full map") [V].
- *View alert location* opens the **same** panel at the location block; there is no separate map page [V]. "Full map" was not exercised [U].
- *View alert evidence* (snapshot/video) is **disabled** when the event has no evidence [V]. The API carries `evidence_snapshot_url(s)` and `evidence_video_url`. The viewer itself has not been exercised [U].
- **Acknowledge**: one click, **no confirmation dialog**, toast "Alert acknowledged.", panel and Feed status switch to Acknowledged with a timestamp [V]. Calling it again returns the **original** acknowledgement time (idempotent) [V]. Who may acknowledge is **[?]**.

**Delivery indicators -- important** [V]
- The App / Email / WhatsApp "Yes / No" cells equal the API's `delivery.app/email/whatsapp` flags. `delivery.state` itself (`SENT` or `SKIPPED`) is **never displayed** [V].
- **Fleet events:** the flags are accurate. `SENT` events have email = true; `SKIPPED` events have email = false, and a `SKIPPED` event is one whose notification was suppressed by the rule's cooldown (all 9 observed SKIPPED Speed events came 1.7-12.4 min after the last SENT with a 15-minute cooldown) [V].
- **ADAS events:** 719 of 910 carry `email:true` with `state:"SKIPPED"`, and the UI shows "Email: Yes" although nothing was sent [V -- defect D3, now limited to ADAS]. Why ADAS events are SKIPPED (no rule exists on the ADAS account) is **[?]**.
- **CAN events:** `delivery` is `null`; how the UI renders it has not been inspected [?].

**Time display** [V]
- *2026-11-19:* the table showed the raw API time while the panel showed a time 5 h 30 min later (D1) and the relative time differed (D2).
- *2026-11-20 (re-tested):* the API now returns `occurred_at` with a `+05:30` offset and the table, panel, message text and API agree for the events checked (9304, 13684). **D1 no longer reproduces.** D2 (relative time) was not re-checked. `acked_at` and rule timestamps still have no offset (D13).
- **Future-dated events (D20):** on the CAN account 4 events are dated 2070/2080 (device clock). They sort to the top, are counted in the Analytics total but not in its trend, and make Feed "Today" (136) differ from Analytics today (132).

### 3.3 Alert List

- **Columns**: Sr No, Category, Alert Type (icon), Alert Name, Units, WhatsApp, Email, App, Cooldown, Alerts/Hour ("—" when none), Severity, Status, Actions (toggle, view, edit, delete) [V].
- **Paging and search are server-side** -- each search term or page triggers a new `alert_rules_list` call [V]. Search placeholder: "Search alert type or alert name…".
- **Filter**: Category, Severity, Status (Active/Inactive) [V]. Category offered All/Fleet/ADAS on the ADAS account; the CAN account lists CAN rules (`?source=can`) but its Category options were not enumerated [U].
- Row button names: `View alert details`, `Edit alert`, `Delete alert`. The **enable/disable switch has no accessible name** [V] (accessibility defect and an automation obstacle).
- **View** page: overview, units, conditions summary, schedule, delivery, notifications (channels, emails, mobiles), acknowledgement and **escalation** [V].
- **Edit** reuses the form, pre-filled, with Cancel / Save changes [V].
- **Enable/disable** from the row [V]. **Delete** asks for confirmation ("This action cannot be undone"); Cancel leaves the row [V].
- Fleet updates carry `row_version` (optimistic concurrency) [V]. **ADAS and CAN rules carry none** [V] -- intended? **[?]**.
- Rules of all three families appear in one list, identified by `source` [V].

---

## 4. Creating and editing an alert

### 4.1 Progressive form
The form opens with **only section 1** (Alert type). *Create Alert* stays disabled until a type is chosen; the remaining sections appear afterwards [V]. Changing the type resets the severity to that type's default [V].

| # | Section | Shown for |
|---|---|---|
| 1 | Alert type (type, name, severity) | all |
| 2 | Select Unit | all (CAN: protocol first; ADAS: MDVR units only) |
| 3 | Conditions | Fleet, CAN (ADAS: *alarm catalogue* instead) |
| 4 | **Severity bands** | **Speed and Temperature only** |
| 5 | Schedule | all |
| 6 | Delivery | all |
| 7 | Notifications | all |
| 8 | Acknowledgement | all |
| 9 | **Escalation** | **only when "Require acknowledgement" is on** |

Numbers are not re-flowed: when section 4 is absent the form shows 3 → 5 [V]. (The ADAS form renumbers its own sections: 1 type, 2 unit, 3 catalogue, 4 priority, 5 delivery, 6 hours, 7 notifications, 8 acknowledgement [V].)

### 4.2 Fleet alert types and their conditions [V]
15 types are offered: AC, AIS, Door, Geofence, Harsh Driving (GPS), Humidity, Idle, Ignition, Main Power, Panic, Speed, Tamper, Temperature, Tow, Vehicle Odometer (Service).

| Type | Primary condition and limits | Extra conditions you can add |
|---|---|---|
| Speed | Speed, operator, value **1–200 km/h** | Sustained duration, Geofence, Load weight, Driver |
| Geofence | Geofence operator (`inside` default) + geofence | Dwell duration, Speed, Driver |
| Temperature | Operator `outside`, From/To **−40…100 °C** | Sustained duration, Load weight, Ignition, Geofence |
| Idle | Idle time > value **1–1440 min** | Ignition, POI, AC state |
| Humidity | > value **0–100 %** | Sustained duration, Geofence |
| Vehicle Odometer | Service interval `every` value **1–100000 km** | Days since service, Engine hours |
| Main Power | Main power state, with an **All / Any** toggle (default Any) | Connectivity, GPS validity, Unit battery, Ignition, Geofence |
| Ignition / Door / AC / AIS | Trigger `turns ON` (+ type extras) | per type |
| Panic / Tow / Tamper / Harsh Driving | "No parameters" | Panic: extras need a safety checkbox *"I understand extra conditions can delay or suppress a panic alert"* |

- Multiple conditions are allowed. Only **Main Power** exposes an All/Any switch; every other type defaults to **ALL** (type metadata `default_match_mode`) [V].
- Complete operator lists (Speed, Geofence inside/outside) have **not** been enumerated [?]. **The Speed operator defaults to `=`** and is sent as `"="`; whether a rule "Speed = 60" fires at 70 km/h is **[?]**.
- Default severity per type: AC/AIS/Door/Harsh/Humidity/Idle = Medium; Geofence/Ignition/Main Power/Tamper = High; Speed/Temperature/Panic/Tow = Critical; Odometer = Low [V].
- **Severity bands** (Speed, Temperature): optional extra thresholds that raise the severity as the value grows [V].

### 4.3 Verified defaults and limits

| Control | Default | Range / rule |
|---|---|---|
| Severity | per type (above) | Low/Medium/High/Critical |
| Alert Name | empty | `maxlength` 120; whether it is mandatory is **[?]** |
| Schedule | 00:00 – 23:59, all days | UI help: *"A start later than the end is an overnight window"* [U]; time zone [?] |
| Delivery mode | **Real-time** | Interval adds `intervalMinutes` **1–1440** |
| Cooldown (minutes) | **15** | **0–1440**; CAN help text: *"0 notifies on every breach"* [U] |
| Alert / Hour | blank ("No limit") | min 1 (Fleet); max 1000 (CAN) |
| Channels | **App on**, Email off, WhatsApp off | Email/WhatsApp need recipients; counter shows **up to 5** per list on the Fleet form [V] but the CAN form text says **"up to 3 per list"** [U] -- inconsistent, **[?]**; App needs none |
| Require acknowledgement | off | on reveals Escalation |
| Enabled | **on** | |
| Unit scope | Specific units | Specific units or Unit group; group needs a selection ("Select a unit group") |

- Unchecking **all** channels does **not** disable *Create Alert*; what the server does is **[?]**. The ADAS form says: *"With none selected the alert is only recorded."* [U]
- Empty submit shows inline errors and does not submit [V].

### 4.4 ADAS alert flow [V]
- Choose **ADAS Alert Configuration**. Units are limited to **MDVR (dashcam) units that have a device IMEI**.
- Pick one or more alarms from a **catalogue of 53 alarms** (ADAS, DRIVING, DSM, BSD and DEVICE groups; searchable; *Select All*). There are **no thresholds or conditions**.
- **Saving creates one rule for every alarm × unit.** The form shows the count ("1 alarm(s) × 1 unit(s) = 1 alert(s)") and states *"Re-saving an existing alarm × unit updates it"* (**upsert**) [V/U].
- Fields: Priority (**Critical / Warning / Low**, stored as such, defaulted from the alarm), delivery, active hours, notifications, acknowledgement, enabled. Channel defaults come from the catalogue per alarm (some alarms pre-tick WhatsApp) [V].
- Recipients are **the account's own contacts**; there is no per-alert recipient list [V].
- The ADAS API returns HTTP 200 on save (Fleet returns 201) and identifies rules by `adas_rule_id` (no `row_version`).

### 4.5 CAN alert flow [V]
- Choose **CAN Parameter Alert** (offered only to accounts with CAN units).
- Select a **CAN protocol** first (6 on the test account), then the units that have data for that protocol, then **metric conditions**: *Metric*, **High** (goes above), **Low** (goes below) or **Range**, with limits. Several conditions can be added; "any one metric" triggers.
- UI help: *"A value exactly on a limit does not alert."* [U] (exclusive boundary -- not yet executed)
- Rules are identified by `can_rule_id` / `alert_group_id`; no `row_version`.
- A High-only rule came back from the API with `"mode":"RANGE"` [V] -- meaning **[?]**.

### 4.6 Escalation [V]
Turning on *Require acknowledgement* reveals an *Enable escalation* switch with a delay (existing rules use 5 minutes) and escalation e-mails/mobiles. Recipient e-mails belong to real people: never copy them into test data or reports.

---

## 5. Alert lifecycle -- what is proven and what is not

| Step | Status |
|---|---|
| 1. User creates a rule in Alert List | **[V]** executed for Fleet, ADAS and CAN; values round-trip identically through the detail API |
| 2. User edits / enables / disables / deletes | **[V]** executed for all three families |
| 3. System evaluates incoming data against the rule and schedule | **[V] for Fleet Speed, Ignition and Main Power** (observed, read-only): rule `test-speed` (`>` 30 km/h) produced 16 events, every one with a reported speed above 30. The metadata flag `evaluator_supported:false / NOT_IMPLEMENTED` (62 of 62 Fleet/CAN conditions) is therefore **stale** (D14). **[?]** for every other type, for CAN rules, schedules, severity bands and for the *absence* of an alert below a threshold -- these cannot be driven on demand (no controllable event source). |
| 4. An alert event is created and appears in the Feed | **[V]** for Fleet rules (events match the rule's unit, type and threshold). ADAS events exist although the ADAS account has no ADAS rules, so their origin is **[?]** |
| 5. Notification sent through selected channels | **[V] state only:** Fleet events show `SENT` (email flag true) or `SKIPPED` (cooldown). Whether the mail actually reached an inbox is **[?]** (not checked). ADAS events are all `SKIPPED` **[?]** |
| 6. If required, an authorised user acknowledges | **[V]** acknowledgement works and is idempotent; role rules **[?]** |
| 7. Resolve | **[?]** `can_resolve` / `show_resolve` were false on every event inspected and the *Resolve* action was not exercised. |
| 8. Analytics aggregates events | **[V]** Analytics equals the events API for all ranges |

This is a testing model, not a statement about the backend architecture.

---

## 6. Data and API facts that affect testing

- **Identifiers**: Fleet `alert_rule_id` (string in the create response, number elsewhere) + `row_version`; ADAS `adas_rule_id` (observed ID 833 vs Fleet ~17 on the same account -- looks like a global sequence); CAN `can_rule_id` + `alert_group_id`. Update, status and delete bodies differ per family [V].
- **Bulk-shaped endpoints**: ADAS status/delete and CAN delete accept **arrays of IDs** [V].
- **Time stamps are inconsistent** [V]: the same wall-clock moment appeared as `05:41:22` (ADAS `created_at`, UTC) and `11:16:47` (CAN `created_at`), `11:06:45` (`acked_at`), `11:15:54` (`last_data_at`) -- all local time, UTC+5:30, **without** an offset. Since 2026-11-20 event `occurred_at` **does** carry `+05:30` (it did not on 2026-11-19), which fixed the Feed/panel mismatch (D1). Which time zone is the contract for the other fields is **[?]**.
- **Error semantics** [V]: validation failures are **422** with `{"errors":[{"field","code","message"}]}`; missing/invalid token **401**; wrong method **405**; creation of a Fleet rule **201**. An unknown event ID gives **422 "A valid event_id is required"** (not 404), malformed JSON also **422**, while `alert_event_read` answers **200** with a `not_found` list.
- **Account-dependent catalogue** [V]: the same endpoint returns 68 or 16 types depending on the account's unit capabilities (`is_can`, `is_bms`, `is_mdvr`).

---

## 7. Main areas to validate

### Analytics
KPI maths and %; every card and chart for each range; severity/system totals against the events API; trend sum; top-5 ordering and ties; Critical KPI source; behaviour after acknowledge; empty state; refresh; time-zone boundaries around midnight.

### Alerts Feed
Newest-first; Today/7/30 windows incl. midnight and the 500 cap; search, each filter and their combinations; paging; export contents against the table and API (including the missing delivery columns); detail panel against the API record; location/evidence actions; acknowledge (single, repeated, concurrent, unauthorised); **table time vs panel time**; delivery indicators vs `delivery.state`.

### Alert List and the three forms
CRUD for Fleet, ADAS and CAN; per-type conditions, boundaries and operators; severity bands; schedule (all days, overnight, boundaries); real-time vs interval; cooldown 0 / 1440 / out-of-range; Alert/Hour limits; channel selection and recipient limits and formats; acknowledgement and escalation; unit vs group scope; ADAS alarm × unit expansion and upsert; CAN protocol → unit → metric dependency; stale-write (`row_version`) for Fleet and the *absence* of it for ADAS/CAN; persistence after reopen; validation messages and server-side validation.

### Security and data isolation (equal priority)
Authentication on every endpoint; token handling; cross-account access to rules and events by ID; mass-assignment on create/update (`severity`, `is_active`, IDs, `row_version`); input handling of name and recipients (XSS, injection) **using read-only paths or QA-owned records only**; privilege differences for acknowledge/delete; credentials in URLs; export content; rate limiting.

### End-to-end behaviour
Rule → event → notification → acknowledgement → analytics. **Blocked** until a simulator exists and the evaluator question (§5) is answered.

---

## 8. Example scenario (revised): CAN Parameter rule on a QA unit

The original Speed example cannot be executed end-to-end today (no simulator; evaluator status unknown). What **can** be executed and verified:

1. Sign in with the CAN test account and open **Settings → Advanced Alerts → Alert List → New Alert**.
2. Choose *CAN Parameter Alert*, name it with the prefix `QA_AUTO_`, choose a protocol and one unit, a metric, **High = a value the sensor can never reach**.
3. Keep **App only** and switch **Enabled off** so nothing can notify anyone.
4. Save; check the API response and the list row (type, units, channels, cooldown, severity, status Inactive).
5. Open *View* and *Edit*; confirm every value round-trips; change one value and save.
6. Toggle on and off; delete with the confirmation dialog; confirm it is gone from the list and the API.

Use only QA units and QA-prefixed records. **Do not** use real customer e-mails, mobile numbers or existing customer rules, and never acknowledge events you did not create.

---

## 9. Terminology

| Term | Explanation |
|---|---|
| Analytics / Alerts Feed / Alert List | Summary of events / list of raised events / list of rule configurations |
| System (source) | `fleet`, `adas`, `can`, `bms` |
| ADAS alarm | One of 53 dashcam alarms in the catalogue |
| MDVR | Dashcam recorder unit; required for ADAS rules |
| CAN protocol | Vehicle data protocol that determines which metrics exist |
| Specific units / Unit group | Rule scope: chosen units or a saved group |
| Geofence, Dwell duration | Boundary condition; time spent inside/outside it |
| Cooldown | Minutes before the same alert may notify again. Scope (per unit / per rule / per metric) **[?]**; CAN help says same unit **and** metric [U] |
| Alert / Hour | Hourly cap; whether it caps events or notifications **[?]** |
| Real-time / Interval | Send immediately / on a chosen interval (1-1440 min) |
| Severity band | Extra threshold that raises severity (Speed, Temperature) |
| Escalation | Notify further contacts when an alert stays unacknowledged |
| Acknowledge / Read / Resolve | Event states; Resolve not exercised |
| `row_version` | Optimistic-concurrency token on Fleet rules |

---

## 10. Open questions for the development / product team

**A. Answered by exploration** (no longer open)

| # | Original question | Answer |
|---|---|---|
| 9 | What do the App/Email/WhatsApp indicators mean? | Channel **selection**; `delivery.state` exists but is not shown [V] |
| 14 | Can an acknowledged event be acknowledged again? | Yes, idempotent, original time kept [V] |
| 15 | Which types per system? | Catalogue depends on the account's unit capabilities: 68 (ADAS account), 16 (CAN account); BMS not observed [V] |
| 4 | AND/OR for multiple conditions? | Default **ALL**; only Main Power offers All/Any [V] |
| 12 | Overnight schedules? | UI states a later start than end is an overnight window [U] -- behaviour untested |

**B. Still open (from v1)**

1. Cooldown scope: **partly answered** -- suppresses the notification (not the event) and is per rule/type, not shared across types on the same unit [V]; still open: per unit within a rule, and the interaction with *Alert / Hour*.
2. Does *Alert / Hour* limit events or notifications?
3. Meaning of **Interval** delivery (what is batched, what the minutes mean).
5. Exact operators and boundary rules for speed, dwell and geofence (and CAN "exactly on a limit does not alert").
6. Effect of unit-group membership changes on existing rules.
7. Does disabling a rule stop evaluation immediately?
8. Are historical events kept when a rule is deleted? (ADAS delete reports `alerts_affected`.)
10. Notification retries, and where failures are visible.
11. Which time zone governs schedules and timestamps?
13. Who may acknowledge/resolve; is there role-based restriction? *Product owner states there is currently no restriction: the feature is visible to every user (not yet verified by test -- see Q31).*

**C. New questions raised by this validation**

16. **Evaluator status**: Fleet Speed/Ignition/Main Power are evaluated (observed). Why does `alert_type_conditions` still say `NOT_IMPLEMENTED` for all 62 conditions, and are **CAN** rules (and the other Fleet types) evaluated?
17. `delivery.state = SKIPPED`: for Fleet it means cooldown suppression [V]; why are 719 ADAS events `SKIPPED` with email true?
18. Why do timestamps differ across endpoints (`occurred_at` +05:30; `acked_at` and rule times without offset; ADAS `created_at` appeared as UTC)?
19. Is the **Speed `=`** default intentional?
20. Why do ADAS and CAN rules have no `row_version`? Is last-write-wins acceptable?
21. Should *Acknowledge* be offered when "Acknowledgement required" is No?
22. Resolve: which events are resolvable (`is_resolvable`, `can_resolve`), and what does it do?
23. Which UI action marks an event **Read**? -- **answered 2026-11-21: opening the event's detail panel** (the panel's Read field flips to Yes and the API `is_read` becomes true for a previously unread event). There is no UI action to mark it unread again [V]. Whether this is intended is still open.
24. Where do Fleet/CAN/ADAS **events** come from if no rule exists (ADAS account has none)? Are rules and events linked?
25. Why is the Feed capped at 500 while Analytics counts all, and does export honour the cap?
26. Relationship to the Home alerts widget and the legacy *Alert Configuration* page.
27. ADAS save is an upsert; ADAS rule IDs look like a global sequence -- is isolation enforced server-side per account?
28. The login flow sends the user's credentials in a **URL query string** to `cctv.trackofy.com` -- intended?
29. Is the Alert Name mandatory, and are duplicate names allowed?
30. What is the real recipient limit per channel: 5 (Fleet form counter) or 3 (CAN form text)?
31. **Access control** -- *answered by test on 2026-11-20:* Advanced Alerts has no permission of its own and follows Settings menu access; the UI route guard works (dummy user with Home + Tracking only is redirected, the full-access control account is not). Still open: do the alert APIs enforce anything beyond a valid token for create/delete/acknowledge (reads do not -- D24), and is that intended?

---

## 11. Candidate defects found during validation (full detail in the Phase 1 report, §8-§9)

| ID | Summary | Proposed severity | Confidence |
|---|---|---|---|
| D1 | ~~Feed table time differs by +5:30 from detail panel/message time~~ -- **no longer reproduces (2026-11-20)** | -- | [V] fixed in backend; keep regression test |
| D2 | Relative time differs between table and panel | Low | [V] 2026-11-19; re-check |
| D3 | ADAS events: delivery shows "Yes" while `delivery.state` is `SKIPPED` (719/910). Fleet flags are accurate | Medium | [V] |
| D4 | 500-row Feed cap vs Analytics total | Medium | [V] |
| D5 | Trend chart/tooltip has no severity breakdown despite its subtitle | Low | [V] |
| D6 | Section numbering skips 4 | Low | [V] |
| D7 | Speed operator defaults to `=` | Medium | [?] |
| D8 | Alert List toggle has no accessible name | Low | [V] |
| D9 | Wrong subtitles (Feed, Analytics) | Low | [V] |
| D10 | `alert_rule_id` is a string in the create response | Low | [V] |
| D11 | Export omits delivery columns | Low | [V] |
| D12 | Summary sentence malformed when value empty | Low | [V] |
| D13 | Inconsistent timestamp formats: `occurred_at` has `+05:30`; `acked_at`, rule `created_at/updated_at`, `last_data_at` have no offset; ADAS `created_at` looked like UTC | Medium | [V] |
| D14 | `alert_type_conditions` reports `NOT_IMPLEMENTED` for all 62 Fleet/CAN conditions although Fleet events are produced -- stale/misleading metadata (CAN evaluation unconfirmed) | Medium | [V] metadata stale / [?] CAN |
| D15 | ADAS/CAN update/status/delete lack `row_version`; bulk ID arrays | Medium | [?] |
| D16 | Acknowledge offered/accepted when not required | Low | [?] |
| D17 | Inconsistent error/contract details (422 vs 404/400, `mode:"RANGE"`, list type text) | Low | [V] |
| D18 | Credentials sent in a URL query string to a third-party host | High (security) | [V] observed |
| D19 | No permission of its own for Advanced Alerts: Administrator → Create User cannot grant or deny it. Access follows Settings menu access only (verified: a user with only Home + Tracking is redirected from every Advanced Alerts route, by in-app navigation and by direct URL) | Medium | [V] |
| D20 | **Future-dated events** (2070/2080) on the CAN account: pinned to the top of the Feed, counted in Analytics total (1324) but not in the trend (1320), and Feed "Today" 136 vs Analytics 132 | High | [V] |
| D21 | Alert List search treats `%` as a wildcard (matches every rule) | Low | [V] |
| D22 | API discloses `nginx/1.29.0.1 SnowDrop` and `PHP/8.3.36`; no HSTS or cache-control | Low | [V] |
| D24 | **Alert APIs have no role/menu check**: a user without Settings access gets HTTP 200 with their own token from alert_analytics, alert_events_list, alert_rules_list, alert_rules_eligible_vehicles, adas_catalogue. Data was empty only because of the user's unit scope (unit scope IS enforced). Mutations not tested | High | [V] reads / [?] writes |
| D25 | Bearer token kept in `localStorage` under the key `token` | Medium | [V] |
| D26 | The API accepts Speed values outside the UI range 1-200 km/h (0, 201, -5 saved with HTTP 201); the range is enforced only in the browser. Cooldown, severity and unit list ARE validated server-side | Medium | [V] automated |
| D27 | The API accepts a rule name longer than the 120-character UI limit (133 characters saved) | Low | [V] automated |
| D23 | Feed filters/search in the browser and caps at 500 although the events API supports `severity`, `source`, `is_ack`, `vehicle_id` server-side (root-cause hint for D4) | Medium | [V] |

D17 is extended in the API documentation (inconsistent paging validation, silently ignored parameters, misleading error codes).

None of these has been raised in Jira yet.

---

## 12. Summary

Advanced Alerts is three submodules under Settings. **Analytics** and the **Alerts Feed** are verified to match the events API (with the display, time-zone and delivery-indicator defects listed above). **Alert List** manages three rule families -- Fleet, ADAS and CAN -- whose create/read/update/toggle/delete behaviour was executed and verified, while the **rule-evaluation and notification-delivery** part of the lifecycle is now **observed to work for Fleet Speed, Ignition and Main Power rules** (read-only analysis of live events; cooldown suppresses notifications, not events) but still cannot be **driven on demand**, and CAN/ADAS evaluation remains unconfirmed.

Release checks should therefore concentrate on: data accuracy between API and UI, time-zone consistency, rule CRUD integrity for all three families, input validation, authorisation and tenant isolation, acknowledgement behaviour, and clear marking of what the UI claims (delivery, "Yes" indicators) versus what the system actually did.

This document reflects only what was observed on the staging environment on the dates above. Items tagged **[U]** and **[?]** must not be used as expected results until confirmed.

---

## 13. Additional facts from UI automation (2026-11-21)

| Fact | Status |
|---|---|
| Alerts Feed Status label: Resolved > Acknowledged > **Unacknowledged** when acknowledgement is required > **Open** when it is not (the CSV export uses the same labels) | [V] |
| The Feed fetches page after page until it has the newest **500** events and stops; the header reads "N of N alerts" and a banner shows "Showing the newest 500 of M alerts" above the cap | [V] |
| Search is client-side (no request); the filter dialog fields are System, Severity, Status, Alert Type; the Alert Type list is data-driven | [V] |
| The detail panel shows message, status timeline, delivery list, alert information (type, system, severity, occurred, Alert ID, Log ID, acknowledgement required, read), unit, unit id, coordinates and a map; "Close alert details" and "Full map" buttons | [V] |
| Analytics header, KPI cards, legends, acknowledgement card, units table and trend tooltips equal the API response (automated) | [V] |
| A real zero-alert state exists on the main test account: "No alerts in this period / Try a longer date range." | [V] |
| Observed once on 2026-11-21 and gone ~2 hours later: a fifth event source `trip` (Route Deviation, Stop Skipped; `delivery` null) shown with a blank Category in the Feed, no System-filter option, and missing from the Analytics system legend while the chart summary sentence mentioned it. **Candidates C1-C3, unconfirmed, not raised**; the 8 events are now reported as `fleet` | [?] |

### Side effect of viewing an alert (found 2026-11-21 -- my own tests caused it)

Opening the detail panel (the eye icon or the location icon) of an **unread** alert marks it as read. While exploring and automating the Feed, my scripts and the first versions of the tests opened the panels of the newest rows, so **18 Fleet alerts on the ADAS test account (unit B123459) changed from unread to read** (they remain unacknowledged and unresolved). Nothing was acknowledged or resolved. The page object now refuses to open the panel of any unread event (`UnsafeMutation`), and the panel tests use only events that are already read. The Analytics "unread" figure on that account is lower by roughly that amount.
| Alert List: header says "1 alert" for one result; an empty result is one row "No alerts found / Create a new alert or change your search and filters"; search, filters and paging are server-side; Category filter on the ADAS account offers All / Fleet / ADAS | [V] |
| `alert_events_list` **without** `occurred_after` is about 7x slower than any dated call (median ~1,240 ms vs ~180 ms on 2026-11-23, ~460 ms on 2026-11-21); the Feed always sends a date. **Candidate P1, unconfirmed, not raised** | [V] measured / [?] cause |
| A multi-alarm ADAS rule (id 862, "adas", 53 alarms, unit B123459) was created by someone else on 2026-11-21; `alert_rules_list` rows therefore carry different id keys per family (`alert_rule_id`, `adas_rule_id`, `can_rule_id`) | [V] |


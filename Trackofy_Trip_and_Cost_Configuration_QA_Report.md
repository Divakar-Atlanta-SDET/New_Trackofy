# Trackofy – Trip Management & Cost Configuration
## Exploratory Test Report, Module Guide, Test Cases and Automation Candidates

| Item | Detail |
|---|---|
| Application | Trackofy web (Settings → Trip Management, Settings → Cost Configuration) |
| Environment | `https://staging.trackofy.com` (UI). Observed API host: `https://beta2.trackofy.com/trackofy_api_new/route_trip_api.php` (POST) |
| Build / version | TBD (not displayed in UI) |
| Browser / viewport | Google Chrome (desktop), viewport ≈ 1117 × 662 px |
| Tester | Divakar (exploratory session executed with Claude) |
| Session date | 07 Dec 2026 (IST) |
| Session type | Time-boxed exploratory testing (charter based) + documentation |
| Data rule agreed | Create & edit test data only (prefixed `QA_Claude`); no deletes of existing records |

---

## 1. Summary

**What was covered:** Trip list, Trip Configuration (detection/threshold rules), Create Trip, Edit Trip, Trip Details, trip lifecycle actions (Confirm as owner, Start/Cancel dialogs), Trip Cost (expenses), Cost Types list, Add/Edit Cost Type, Set Rate, Rate List, and the integration between configured rates and trip cost estimates.

**Headline results**

| # | Highest-impact observations |
|---|---|
| 1 | **Edit Trip cannot be saved.** Update shows an internal message: *"Trip changes cannot be saved yet. The existing-trip update API needs to be enabled."* (TM-01) |
| 2 | **Driver double-booking is allowed.** A second trip was created for the same driver in an overlapping window, while the equivalent *unit* conflict is correctly blocked. (TM-02) |
| 3 | **Rate history is overwritten.** Saving a second rate for the same unit and effective date silently replaced the first; the earlier ₹12.50/km record vanished from the Rate List (no audit trail). (CC-01) |
| 4 | **Search state bugs on Trips list.** Clearing search with ✕ leaves stale filtered rows; driver name is not searchable. (TM-04, TM-05) |
| 5 | **Trip Configuration accepts unsafe values** (GPS silence 0 s, depot exit 100,000 m, decimal seconds) while other fields enforce bounds. (TC-01 – TC-03) |
| 6 | **Trip cost card math/labels incomplete** – "Cost difference" stays "—", Fuel estimate missing from category breakdown, custom per-trip rate not in estimate. (TM-08, TM-09, CC-02) |

Totals: **45 observations** logged (2 High, 13 Medium, 25 Low, 5 Info/Question) and **112 test cases** written: **104 recommended for automation**, 7 partially automatable, 1 manual-only (see §7–§8).

> Severity is tester-assessed from observed impact; Priority is a proposal for triage. Both should be confirmed by the product owner.

---

## 2. Scope and approach

### 2.1 In scope (exercised)
- Settings → **Trip Management**: list, search, sort, rows-per-page, action buttons, Configuration page, Create Trip, Edit Trip, Trip Details, Trip Cost section, Confirm-as-owner, Start-trip dialog (validation only), Cancel-trip dialog (opened only).
- Settings → **Cost Configuration**: Cost Types list, search, filter, km/miles toggle, Add Cost Type, Edit Cost Type, Set Rate, Rate List.
- Integration: rate changes → trip estimated cost.

### 2.2 Not executed in this session (recommended next)
| Area | Reason |
|---|---|
| Excel / CSV / PDF export, Print, Copy | File downloads and print dialogs were not triggered in this session |
| Actually starting, completing or cancelling a trip | Would change live tracking state / may notify the driver; only dialogs were inspected |
| Saving Trip Configuration | Would change fleet-wide settings used by other testers |
| Stopping a rate (Stop toggle), deleting an expense | Not needed for discovery; leaves data intact for follow-up |
| Geofence-based trips | Create form showed only route-based trips; Type column shows "Route" only (TBD how geofence trips are created) |
| Roles / permissions | Only one account was available |
| Pagination beyond one page | Only 4–6 trips and 13 cost types exist |
| Responsive / mobile, cross-browser, API-level tests | Out of session time-box |

### 2.3 Exploratory charters executed
| Charter | Focus | Duration (approx.) |
|---|---|---|
| C1 | Trip list: search, sort, rows, action availability by status | 15 min |
| C2 | Trip Configuration: input validation, dependencies, unsaved-change handling | 15 min |
| C3 | Create Trip: required fields, journey types, rotation, schedule, conflicts | 30 min |
| C4 | Edit Trip, Trip Details, lifecycle dialogs | 15 min |
| C5 | Trip Cost: add expense, FX conversion, rounding, escaping | 15 min |
| C6 | Cost Types and Rates: CRUD, validation, overrides, history, estimate impact | 30 min |

### 2.4 Test data created (cleanup required)
| Record | Details | Status at end of session | Cleanup action |
|---|---|---|---|
| Trip **TR-000031** | Route `teststop`, unit `GCBL10536MHG26DG07507`, driver Rahul Singh, One Way, **Daily**, first run 08/12/2026 10:00 IST | Scheduled, confirmed as owner; 1 expense (Toll 123.456 USD @ 83.5, invoice `QA_Claude_INV1`) | **Cancel before 08 Dec 10:00 IST** (daily recurrence) |
| Trip **TR-000032** | Route `teststop`, unit `GCBL10536MHG023EG08923`, driver Rahul Singh, One Way, Custom, 08/12/2026 12:00 IST | Scheduled | **Cancel before 08 Dec 12:00 IST** |
| Cost type **QA_Claude Vehicle Wash v2** (`QA_CLAUDE_WASH`) | Custom, Applies To Trip, Per trip, Reports Under Other | Active | Deactivate/delete if a mechanism exists (none found in UI) |
| Rate – QA_CLAUDE_WASH | Unit `GCBL10536MHG26DG07507`, ₹150/trip from 2026-12-07 | In force | Stop via Rate List |
| Rate – Fuel | Unit `GCBL10536MHG26DG07507`, ₹15.00/km from 2026-12-07 (overwrote ₹12.50/km) | In force | Stop via Rate List |

> Driver Rahul Singh is also assigned to existing trips TR-000017 and TR-000002; please cancel the two QA trips so no real notifications are sent for 08 Dec.

---

## 3. Module guide – Trip Management

### 3.1 Purpose
Create, schedule and manage route-based (and, per page subtitle, geofence-based) trips for a unit and driver; monitor their lifecycle and capture trip costs against an estimate generated from Cost Configuration rates.

### 3.2 Navigation and URLs
| Screen | How to reach | URL |
|---|---|---|
| Trips list | Settings → Trip Management | `/settings/trip-management` |
| Trip Configuration | Trips list → **Configuration** | `/settings/trip/settings` |
| Create Trip | Trips list → **Add Trip** | `/settings/trip/create-trip` |
| Edit Trip | Row action **Edit trip** | `/settings/trip/create-trip` (no trip id in URL) |
| Trip Details | Row action **View trip details** | `/settings/trip-management?trip_id=<id>&trip_source=v2` |

### 3.3 Trips list
- **Header:** title "Trips", count badge (e.g., "5 trips"; reflects filtered count when searching), buttons **Configuration**, **Add Trip**.
- **Toolbar:** Rows per page (5 / 10 / 20 / 50, default 10), range text (e.g., "1–5 / 5"), first/previous/next/last page, Excel, CSV, PDF, Print, Copy, search box "Search trips...".
- **Columns:** Sr No, Trip Name, Unit, Driver, Journey, Frequency, Distance, Route / Geofence, Type, Start Time, End Time, Status, Trip Cost, Actions.
- **Sortable columns (aria-sort present):** Trip Name, Unit, Frequency, Route / Geofence, Type, Start Time, End Time, Status. Not sortable: Sr No, Driver, Journey, Distance, Trip Cost.
- **Search matches (observed):** trip name (case-insensitive), unit number fragment, route name, status text; leading/trailing spaces are trimmed. **Does not match driver name.**
- **Empty state:** "No trips found – Add a trip or change your search criteria".
- **Trip Name:** auto-generated `TR-000NNN` for new trips (no name field on the form). Legacy trips have free-text names (e.g., `akhiltest`, `test`).

**Row actions (aria-labels) and observed availability by status**

| Action (aria-label) | Icon | Scheduled | Completed | No status (legacy) |
|---|---|---|---|---|
| View trip details | eye | Enabled | Enabled | Enabled |
| Edit trip | pencil | Enabled | Disabled | Enabled |
| Start trip | play | Enabled | Disabled | Disabled |
| Confirm trip as owner | fact_check | Enabled | Disabled | Disabled |
| Complete trip | check | Disabled | Disabled | Disabled |
| Cancel trip | ✕ | Enabled | Disabled | Disabled |

Observed statuses: **Scheduled**, **Completed**, blank ("-"). Other statuses (Started/In progress, Cancelled) are expected but were not produced in this session (TBD names).

### 3.4 Create Trip (`/settings/trip/create-trip`)
Split layout: form on the left, Google map on the right (Map / Hybrid, layer tools, fullscreen, layout switcher at the bottom).

**Section 1 – Unit & Route**
| Field | Required | Behaviour observed |
|---|---|---|
| Select Route | Yes (\*) | Searchable dropdown of saved routes. On selection shows **Show Route** link and reveals Journey Type and Section 3. |
| Journey Type | Yes | One Way (default), Round Trip, Rotation Trip |
| Return Leg | Yes (Round/Rotation) | "Back to same way" (default) or "A different route" |
| Rotation | Yes (Rotation) | Default 2; min 2 ("Minimum 2 rotations are required."), max 20 ("Maximum 20 rotations.") |
| Gap (min) | Yes (Rotation) | Default 0; invalid value → "Rotation gap is required." |
| Select Unit | **Yes, but no asterisk** | Searchable; coloured status dot (green/amber, no legend). Error "Please select a unit." |
| Driver | Yes (\*) | Appears after unit selection. If unit has no default driver: toast "Driver – No default driver for this unit. Select one for the trip." and inline "Please select a driver for this trip." |

**Trip Feasibility card** (after unit selection): Route distance, Planned journey, Route category, Unit category; badge "Needs check" when categories are "Not configured / Not supplied".

**Section 2 – Schedule**
| Field | Custom frequency | Daily frequency |
|---|---|---|
| Frequency | Custom (default) | Daily |
| Date | "Trip Start Date (IST)\*" – error "Start Date is required" | "First Run Date (IST)" – **no asterisk, but required in practice** |
| Time | "Start Time (IST) \*" | "Starts At (IST) \*\*" – error "Start Time is required" |

- Date picker disables past dates; format DD/MM/YYYY.
- Time picker lists 15-minute slots and accepts typed HH:MM; invalid "25:99" is silently clamped to 23:59.

**Section 3 – Journey & stops (read-only)**
Route summary (revision, Distance, Travel, Stops, Planned = travel + stop dwell; "Outbound" label for Round Trip) and Route flow (Origin → stops with dwell → Destination). Text shown: "Read-only route defaults; edit later using trip stop APIs".

**Footer:** Cancel, Reset, **Create Trip**.

**Business rules confirmed**
| Rule | Evidence |
|---|---|
| Generic blocking toast when anything is invalid: "Information – Select a route, unit, supported journey and valid start schedule." | Empty submit; Daily with no First Run Date |
| Unit cannot be double-booked: "Warning – This unit already has a conflicting scheduled trip." | Second trip on unit …07507 at 12:00 while TR-000031 runs 10:00–00:57 |
| Driver **can** be double-booked | TR-000032 created for Rahul Singh overlapping TR-000031 (see TM-02) |
| Success toast: "Success – Trip TR-0000NN created successfully." and redirect to list | TR-000031, TR-000032 |
| End time = start + planned duration | TR-000031: 08 Dec 10:00 → 09 Dec 00:57 (14 h 57 m) |

### 3.5 Edit Trip
- Banner: "Only the scheduled start date and time can be changed here. Route, vehicle, driver and journey settings stay frozen."
- Route, Journey, Unit, Driver, Frequency are disabled; date and time editable.
- **Update Trip** currently fails with toast "Trip changes cannot be saved yet. The existing-trip update API needs to be enabled." (TM-01)
- **Reset** clears the whole form to an empty Create state (TM-06).

### 3.6 Trip Details
- Header: "Trip Details", status chip, trip id; Back, Refresh.
- **Trip Information:** Trip Type, Planned distance, Planned duration, Trip stops (counts origin + stops + destination), Trip Name, Unit, Route, Driver, Frequency, Journey, Start Time, End Time, Approx. Distance, Estimated Time.
- **Route Details & Map:** origin/destination, numbered stop list with Leg, status (Upcoming), Dwell, locate/edit icons; map with Map / Hybrid / Styled Map; Hide details; fullscreen.
- **Trip Cost:** status chip (e.g., "Actual cost matches / is above / is below the estimate"), Refresh, **Add Cost**, tiles Estimated / Actual cost / Cost difference / Expense review, category breakdown table (Sr No, Cost Category, Includes, Expenses, Estimated, Actual, Variance, State), and an expense list with delete icon.

### 3.7 Add Trip Cost dialog
| Field | Rule observed |
|---|---|
| Category\* | Toll, Fuel, Parking, Weighbridge fee, Permit, Border / customs fee, Loading / unloading charge, Fine / penalty, Repair, Driver allowance, Food, Other. Error "Select a category". Helper "Counts towards <category>". |
| Amount\* | number, min 0.01, step 0.01 (step not enforced). Error "Enter an amount greater than 0". |
| Currency\* | Default INR (trip base currency). List includes BYR, EUR, GBP, IDR, INR, JPY, USD (scrollable). |
| FX rate to INR\* | Shown only for non-INR; "Enter a rate greater than 0"; helper "Required because this is not INR". |
| Expense Date\* | DD/MM/YYYY, default today; accepts dates before trip start. |
| Invoice no. | Optional, max 64 chars |
| Remark | Optional, max 255 chars; HTML is escaped on display (good) |
| Attachment | "Choose File" (type/size limits TBD) |

Actual cost in INR = Amount × FX rate (123.456 × 83.5 = 10,308.58 ✔).

### 3.8 Lifecycle dialogs
| Action | Dialog content | Validation observed |
|---|---|---|
| Confirm trip as owner | "Confirm TR-000031 as OWNER? This records your acknowledgement. Trip starting is a separate action." | Success toast "Trip confirmed as owner." Button stays enabled afterwards. |
| Start trip | "Enter the unit's actual starting coordinates…" Latitude\*, Longitude\* | Lat −90…90, Long −180…180 with clear messages |
| Cancel trip | "Tell us why this trip is being cancelled…" Cancellation reason\*, 0/500 counter | Not submitted |

### 3.9 Trip Configuration (`/settings/trip/settings`)
- Header buttons: Back, Discard (native browser confirm), Save Settings (disabled until a valid change); "Unsaved Changes" badge.
- Info note: "Some settings are read-only for this scope and cannot be changed here." (dismissible).
- **Apply Configuration To:** dropdown "These apply to" – only *My whole fleet* available; chip "Inherited"; note "Showing inherited fleet settings. Save to create a local fleet override."
- Accordion sections (one open at a time) with summary chips and a red "Check values" chip when invalid.

| Section | Field | Default | Unit | Validation observed |
|---|---|---|---|---|
| Detection Rules | Monitor trips | On | toggle | – |
| | Detect going off route | On | toggle | – |
| | Detect skipped stops | On | toggle | – |
| | Allow stop optimisation | On | toggle | – |
| | Block undispatchable units | On | toggle | Read-only (disabled) |
| Leaving & Rejoining the Route | Off route after\* | 200 | m | required, min 1 |
| | Confirm for\* | 30 | sec | min 0, max 86400 |
| | Back on route within\* | 150 | m | min 0; must be **< Off route after** |
| | Confirm recovery for\* | 20 | sec | min 0 ("Must be at least 0."); decimals accepted |
| Arriving & Finishing | Arrived at a stop within\* | 100 | m | min 1 |
| | Confirm arrival for\* | 20 | sec | min 0 |
| | Left the depot after\* | 150 | m | min 1; **no max** |
| | Arrived at destination within\* | 100 | m | min 1, required |
| | Confirm completion for\* | 30 | sec | min 0 |
| Timing & GPS | May start this early\* | 30 | min | max 1440 |
| | Late start after\* | 15 | min | min 0 |
| | Notify before start\* | 30 | min | 0 disables |
| | Remind before start\* | 10 | min | 0 disables |
| | GPS silence becomes no data after\* | 600 | sec | min 0 (0 accepted) |

---

## 4. Module guide – Cost Configuration

### 4.1 Purpose
Define reusable cost types (standard and custom), and set rates per fleet / unit / driver / route with effective dates. Rates feed the **Estimated** cost of trips; trips already started keep the estimate they were given.

### 4.2 Cost Types list (`/settings/cost-configuration/cost-types`)
- Header: "Cost Configuration – Cost definitions, rates, vehicle ownership and driver compensation"; Refresh; **Add Cost Type**.
- Toolbar: Rows (default **20**), range, prev/next, Excel, CSV, PDF, Print, Copy, "Search cost types...", **Filter** (Category, Source, Rate; badge shows active filter count; Reset/Apply), **km / miles** toggle.
- Columns: Sr No, Cost Type (name + short code), Source, Category, Applies To, Rate Basis, Reports Under, Fleet Rate, Overrides, Actions.
- Actions: **Rate list of <name>**, **Set fleet rate for <name>**, and either **lock** ("<name> is a standard cost type, read only", disabled) or **Edit cost type <name>** for custom types.

**Standard cost types (seeded, read-only)**
| Cost Type | Code | Category | Applies To | Rate Basis | Reports Under |
|---|---|---|---|---|---|
| Fuel | FUEL_PER_KM | Operating | Unit | Per distance | Fuel |
| Tyres | TYRE_PER_KM | Operating | Unit | Per distance | Maintenance |
| Maintenance | MAINT_PER_KM | Operating | Unit | Per distance | Maintenance |
| Depreciation | DEPRECIATION_DAY | Ownership | Unit | Per day | Other |
| Insurance | INSURANCE_DAY | Ownership | Unit | Per day | Other |
| Lease or EMI | LEASE_DAY | Ownership | Unit | Per day | Other |
| Driver, hourly | DRIVER_HOUR | Driver / Labor | Driver | Per hour | Driver |
| Driver, per trip | DRIVER_TRIP | Driver / Labor | Driver | Per trip | Driver |
| Driver, daily | DRIVER_DAY | Driver / Labor | Driver | Per day | Driver |
| Tolls | TOLL_TRIP | Trip / Route | Route | Per trip | Toll |
| Permits | PERMIT_TRIP | Trip / Route | Route | Per trip | Other |
| Trip fee | TRIP_FEE | Trip / Route | Unit | Per trip | Other |

Tooltip on "Per day": "days the trip occupies, rounded up, never below one".

### 4.3 Add / Edit Cost Type dialog
| Field | Rule observed |
|---|---|
| Cost Type Name\* | max 120, pattern requires a non-space character; "Cost Type Name is required." |
| Short Code\* | max 50, pattern `^[A-Z0-9_]+$`; auto-uppercases and silently strips other characters; duplicate check (case-insensitive) "Short Code already exists."; editable after creation |
| Category\* | Ownership, Operating, Driver / Labor, Trip / Route, Custom |
| Applies To\* | Fleet, Unit, Driver, Route, Trip |
| Reports Under\* | Fuel, Toll, Driver, Maintenance, Other |
| Rate Basis\* | Per KM, Per Hour, Per Day, Per Trip, One-Time |

Created custom types show Source "Custom" and an Edit action; no delete/deactivate action found.

### 4.4 Set Rate dialog
| Field | Rule observed |
|---|---|
| Applies To\* | Whole fleet (default), Unit, Driver, Route (scope list does not include Trip, even for Trip-level cost types) |
| Unit / Driver / Route\* | Appears per scope; unit list has no visible search (40 units) |
| Rate /<basis> (INR)\* | Required; negative value shows "Rate is required."; 0 accepted |
| Effective From\* | DD/MM/YYYY, default today, past dates selectable |
| Reason\* | Required; whitespace-only rejected |
| Preview | "At this rate, 250 km is estimated ₹3,125.00." / "…one trip is estimated ₹150.00. Trips already started keep the estimate they were given." |

After save: snackbar "Rate saved successfully." (does not auto-dismiss); list shows Fleet Rate "No fleet rate" and Overrides "1 override".

### 4.5 Rate List dialog
Columns: Sr No, Applies To (e.g., "Unit · <unit>", "Whole fleet"), Rate (₹/km), From, Until ("In force" or date), Reason, **Stop** toggle (enabled only for in-force rows).

### 4.6 Integration: rates → trip estimate (observed)
| Step | Result |
|---|---|
| Fuel unit override ₹12.50/km → ₹15.00/km for unit …07507 from 07 Dec | TR-000031 (not started, 879.78 km) Estimated = **10,997.24 INR** (≈ 12.50 × 879.78, observed before the ₹15 change) |
| Custom QA_CLAUDE_WASH ₹150/trip unit override | **Not** included in TR-000031 estimate (CC-02) |
| Category breakdown | Shows only "Toll" (actual expense); Fuel estimate not listed (TM-09) |

---
## 5. Exploratory findings

Legend – Severity: High / Medium / Low / Info (question for product). Priority: P1 (fix now) – P3 (backlog). Repro: reproduced every time it was tried in this session unless noted.

### 5.1 Findings summary

| ID | Module / Area | Title | Severity | Priority |
|---|---|---|---|---|
| TM-01 | Trip – Edit | [Trip Management] Update Trip - save blocked with internal "update API needs to be enabled" message | High | P1 |
| TM-02 | Trip – Create | [Trip Management] Create Trip - same driver can be booked on overlapping trips | High | P1 |
| TM-03 | Trip – Create | [Trip Management] Daily trip - First Run Date required but not marked; generic error with no field highlight | Medium | P2 |
| TM-04 | Trip – List | [Trip Management] Clearing search with ✕ leaves stale filtered results | Medium | P2 |
| TM-05 | Trip – List | [Trip Management] Search does not match Driver name | Medium | P2 |
| TM-06 | Trip – Edit | [Trip Management] Reset on Edit Trip blanks all fields instead of restoring saved values | Medium | P2 |
| TM-07 | Trip – List | [Trip Management] Daily trip shows past start date (23 Nov) with status Scheduled | Medium | P2 |
| TM-08 | Trip – Cost | [Trip Cost] "Cost difference" shows "—" when estimate and actual both exist | Medium | P2 |
| TM-09 | Trip – Cost | [Trip Cost] Category breakdown omits estimated categories (Fuel) | Medium | P2 |
| TM-10 | Trip – Cost | [Trip Cost] Amount accepts 3 decimals; stored foreign amount and INR value are rounded differently | Low | P3 |
| TM-11 | Trip – Cost | [Trip Cost] Currency list contains obsolete code BYR | Low | P3 |
| TM-12 | Trip – Details | [Trip Details] Planned duration 14h 58m vs 14 hr 57 min in form and end time | Low | P3 |
| TM-13 | Trip – Details | [Trip Details] Stop count differs between Create (1) and Details (3) | Low | P3 |
| TM-14 | Trip – Details | [Trip Details] Distance shown as "879.8 km" and "879.78 KM" on same page | Low | P3 |
| TM-15 | Trip – Create | [Trip Management] Required-field indicators and messages inconsistent | Low | P3 |
| TM-16 | Trip – Create | [Trip Management] Blocking validation shown as blue "Information" toast | Low | P3 |
| TM-17 | Trip – Create | [Trip Management] Developer wording "edit later using trip stop APIs" visible to users | Low | P3 |
| TM-18 | Trip – Create | [Trip Management] Duplicate driver names in Driver dropdown are indistinguishable | Low | P3 |
| TM-19 | Trip – Create | [Trip Management] Round Trip does not update feasibility distance/duration | Info | P3 |
| TM-20 | Trip – Create | [Trip Management] Invalid Rotation Gap shows "is required" message | Low | P3 |
| TM-21 | Trip – Create | [Trip Management] Re-opening Unit dropdown clears selection and keeps old search text | Low | P3 |
| TM-22 | Trip – Lifecycle | [Trip Management] Confirm-as-owner stays enabled after confirmation; no visible state | Low | P3 |
| TM-23 | Trip – List | [Trip Management] FEEDBACK button overlaps Actions column; actions need horizontal scroll | Low | P3 |
| TM-24 | Trip – Edit | [Trip Management] Edit Trip URL has no trip id (create-trip) | Low | P3 |
| TM-25 | Trip – Lifecycle | Start trip requires manual latitude/longitude entry | Info | – |
| TM-26 | Trip – Cost | Expenses can be added to a not-started trip, dated before trip start, and auto-marked "Expenses checked" | Info | – |
| TM-27 | Trip – List | Empty values shown as "-" in some columns and "—" in others | Low | P3 |
| TC-01 | Trip Config | [Trip Configuration] Seconds fields accept decimals (1.5 s) despite step 1 | Medium | P2 |
| TC-02 | Trip Config | [Trip Configuration] "Left the depot after" accepts 1e5 (100,000 m) – no upper bound | Medium | P2 |
| TC-03 | Trip Config | [Trip Configuration] "GPS silence becomes no data after" accepts 0 sec | Medium | P2 |
| TC-04 | Trip Config | Remind-before-start can exceed Notify-before-start | Info | – |
| TC-05 | Trip Config | [Trip Configuration] Turning off "Monitor trips" leaves dependent toggles active | Low | P3 |
| TC-06 | Trip Config | [Trip Configuration] "Apply Configuration To" offers only fleet though text mentions unit/route | Low | P3 |
| TC-07 | Trip Config | [Trip Configuration] Discard uses native browser confirm dialog | Low | P3 |
| TC-08 | Trip Config | [Trip Configuration] No unsaved-changes prompt when leaving the page | Medium | P2 |
| CC-01 | Rates | [Cost Configuration] Saving a rate with same scope and date overwrites the old rate and erases its history | Medium | P1 |
| CC-02 | Rates → Trip | [Cost Configuration] Custom per-trip unit rate not included in trip estimate | Medium | P2 |
| CC-03 | Rates | [Cost Configuration] Negative rate shows "Rate is required." | Low | P3 |
| CC-04 | Rates | Effective From allows back-dated rates | Info | – |
| CC-05 | Cost Types | [Cost Configuration] Inconsistent terms: "Per KM" vs "Per distance", "Not set" vs "No fleet rate" | Low | P3 |
| CC-06 | Cost Types | [Cost Configuration] Short Code editable after creation | Low | P3 |
| CC-07 | Cost Types | [Cost Configuration] Short Code silently strips invalid characters | Low | P3 |
| CC-08 | Rates | [Cost Configuration] Unit selector in Set Rate has no visible search | Low | P3 |
| CC-09 | Cross-module | [UI] Success snackbars do not auto-dismiss; toast style differs between modules | Low | P3 |
| CC-10 | Cost Types | km / miles toggle not persisted across navigation | Low | P3 |

Count check: TM 27 + TC 8 + CC 10 = **45 observations** → High 2, Medium 13, Low 25, Info 5 (= 45).

### 5.2 Detailed, Jira-ready defects (High / Medium)

#### TM-01 – [Trip Management] Update Trip - save blocked with internal "update API needs to be enabled" message
- **Environment:** staging.trackofy.com, Chrome desktop, 07 Dec 2026
- **Preconditions:** A Scheduled trip exists (TR-000031, Daily, 08/12/2026 10:00).
- **Steps:**
  1. Settings → Trip Management.
  2. Click **Edit trip** on TR-000031.
  3. Change *Starts At (IST)* from 10:00 to 18:30.
  4. Click **Update Trip**.
- **Actual:** Toast "Information – Trip changes cannot be saved yet. The existing-trip update API needs to be enabled." Trip unchanged.
- **Expected:** Start time is updated, success message shown, list and details show 18:30 and recalculated end time.
- **Reproducibility:** 1/1 (only attempt)
- **Severity:** High – the Edit feature is visible and enabled for Scheduled trips but cannot complete; message exposes implementation detail.
- **Priority:** P1 (or hide/disable Edit until the API is enabled).
- **Evidence:** screenshot captured in session (Edit Trip with toast).

#### TM-02 – [Trip Management] Create Trip - same driver can be booked on overlapping trips
- **Preconditions:** TR-000031 exists: driver Rahul Singh, 08 Dec 10:00 → 09 Dec 00:57.
- **Steps:**
  1. Add Trip → Route `teststop`, One Way.
  2. Unit `GCBL10536MHG023EG08923` (different unit), Driver **Rahul Singh**.
  3. Frequency Custom, Trip Start Date 08/12/2026, Start Time 12:00.
  4. Create Trip.
- **Actual:** "Trip TR-000032 created successfully." Driver now has two overlapping trips on 08 Dec.
- **Expected:** Creation blocked (or explicit warning requiring confirmation) "This driver already has a conflicting scheduled trip", consistent with the unit-conflict rule (which correctly blocks: "This unit already has a conflicting scheduled trip.").
- **Severity:** High – leads to impossible schedules and wrong driver cost/compensation.
- **Priority:** P1

#### TM-03 – [Trip Management] Daily trip - First Run Date required but not marked; generic error with no field highlight
- **Steps:** Add Trip → route, unit, driver → Frequency **Daily** → leave *First Run Date (IST)* empty → Starts At 10:00 → Create Trip.
- **Actual:** Toast "Select a route, unit, supported journey and valid start schedule." No field is marked. Filling First Run Date (08/12/2026) makes the same submission succeed (TR-000031).
- **Expected:** Field shows required asterisk and inline error, or the system defaults the first run to the next valid date.
- **Severity / Priority:** Medium / P2

#### TM-04 – [Trip Management] Clearing search with ✕ leaves stale filtered results
- **Steps:** Trips list → type "TR-000031" (1 result) → click the ✕ in the search box → change Rows to 5.
- **Actual:** Search box is empty but grid still shows 1 row, range "1–1 / 1", header "1 trip". Only a page reload restores 5 trips.
- **Expected:** Clearing search reloads the unfiltered list (5 trips).
- **Severity / Priority:** Medium / P2

#### TM-05 – [Trip Management] Search does not match Driver name
- **Steps:** Trips list → search "rahul" and "Rahul Singh".
- **Actual:** "No trips found" although TR-000031, TR-000017, TR-000002 show driver Rahul Singh. Trip name, unit, route and status text are searchable.
- **Expected:** Driver column is included in search (or placeholder states searchable fields).
- **Severity / Priority:** Medium / P2

#### TM-06 – [Trip Management] Reset on Edit Trip blanks all fields
- **Steps:** Edit TR-000031 → change time → click **Reset**.
- **Actual:** Route, Unit, Driver become empty, Frequency switches to Custom (disabled), date/time empty; title still "Edit Trip".
- **Expected:** Form reverts to the trip's saved values.
- **Severity / Priority:** Medium / P2

#### TM-07 – [Trip Management] Daily trip shows past start date with status Scheduled
- **Observed:** TR-000017 (Daily) shows Start "23 Nov, 5:33 PM", End "23 Nov, 6:48 PM", status Scheduled, Start/Cancel enabled on 07 Dec.
- **Expected:** TBD with product – either next occurrence date is shown, or past occurrences move to a terminal status (Missed/Expired).
- **Severity / Priority:** Medium / P2 (data trust on the main list)

#### TM-08 – [Trip Cost] "Cost difference" shows "—" when estimate and actual both exist
- **Steps:** Open TR-000031 details → Trip Cost.
- **Actual:** Estimated 10,997.24 INR, Actual 10,308.58 INR, Cost difference "—". Status chip correctly says "Actual cost is below the estimate".
- **Expected:** Cost difference = Actual − Estimate = −688.66 INR.
- **Severity / Priority:** Medium / P2

#### TM-09 – [Trip Cost] Category breakdown omits estimated categories
- **Actual:** Breakdown lists only "Toll" (estimated —, actual 10,308.58, "No estimate set"). The Fuel estimate making up 10,997.24 INR is not listed.
- **Expected:** One row per category with an estimate and/or actual so totals reconcile.
- **Severity / Priority:** Medium / P2

#### TC-01 / TC-02 / TC-03 – [Trip Configuration] Numeric bounds not enforced consistently
- **Steps:** Configuration → expand sections → enter: *Confirm recovery for* = 1.5; *Left the depot after* = 1e5; *GPS silence becomes no data after* = 0. Blur each field.
- **Actual:** No error on any of these (inputs are `type=number step=1`, no max on distance fields, min 0 on GPS silence). Save would be enabled if no other field is invalid.
- **Expected:** Integers only for seconds/minutes/metres; sensible max for distances (similar to 86400 s and 1440 min elsewhere); GPS silence minimum > 0 (value TBD by product).
- **Severity / Priority:** Medium / P2 – fleet-wide detection behaviour can be broken by one entry.
- **Note:** Save was **not** performed; server-side validation is TBD.

#### TC-08 – [Trip Configuration] No unsaved-changes prompt when leaving the page
- **Steps:** Toggle *Monitor trips* off ("Unsaved Changes" badge appears) → navigate away (browser navigation / URL change).
- **Actual:** Page unloads without any prompt; changes lost.
- **Expected:** "You have unsaved changes" confirmation (beforeunload and in-app route guard).
- **Severity / Priority:** Medium / P2

#### CC-01 – [Cost Configuration] Saving a rate with same scope and date overwrites and erases history
- **Steps:**
  1. Cost Types → Fuel → **Set fleet rate** → Applies To Unit, unit `GCBL10536MHG26DG07507`, Rate 12.5, Effective 07/12/2026, Reason → Save.
  2. Repeat with Rate 15.
  3. Open **Rate list of Fuel**.
- **Actual:** Only "₹15.00/km 2026-12-07 In force" is listed; the ₹12.50 entry and its reason are gone. No overlap warning was shown before saving.
- **Expected:** Warn about an existing in-force override; keep both records (previous one ended/superseded) for audit.
- **Severity / Priority:** Medium / P1 (financial audit trail)

#### CC-02 – [Cost Configuration] Custom per-trip unit rate not included in trip estimate
- **Steps:** Create custom cost type `QA_CLAUDE_WASH` (Applies To Trip, Per Trip) → Set rate Unit `…07507` ₹150 from 07/12/2026 → open TR-000031 (unit …07507, not started).
- **Actual:** Estimated 10,997.24 INR = Fuel only; ₹150 not included.
- **Expected:** TBD – if the override applies, estimate should include ₹150; if a Trip-level type cannot take a Unit-scoped rate, the Set Rate scope list should not offer it.
- **Severity / Priority:** Medium / P2

### 5.3 Low / Info observations (short form)

| ID | Observation and evidence | Suggested expectation |
|---|---|---|
| TM-10 | Amount 123.456 USD accepted (input step 0.01). Expense line shows "123.46 USD" but INR = 123.456 × 83.5 = 10,308.58; from the displayed value it would be 10,308.91. | Restrict to 2 decimals or round before conversion. |
| TM-11 | Currency dropdown lists "BYR · p." – Belarusian ruble code replaced by BYN in 2016. | Use current ISO 4217 list. |
| TM-12 | Create form "Planned 14 hr 57 min"; Details "Planned duration 14h 58m", "898 min"; end time implies 14 h 57 m. | Single rounding rule. |
| TM-13 | Create "Stops 1 / 1 stop" vs Details "Trip stops 3". | Label as "Points" or count consistently. |
| TM-14 | Details shows "879.8 km" and "879.78 KM". | One format and unit casing. |
| TM-15 | Unit is required but has no asterisk; Custom "Start Time (IST)\*" shows no error when empty; Daily "Starts At (IST) \*\*" (double asterisk) with error "Start Time is required"; Driver error appears before user interacts; message casing differs ("Start Date is required" vs "Route selection is required."). | Consistent required markers and messages. |
| TM-16 | Blocking validation uses blue "Information" toast. | Use error/warning style. |
| TM-17 | "Read-only route defaults; edit later using trip stop APIs". | User-facing wording. |
| TM-18 | Driver list shows "testQA" twice. | Show phone/ID to disambiguate. |
| TM-19 | Round Trip keeps Trip Feasibility at one-way 879.78 km / 14 hr 57 min; summary label becomes "Outbound". | Confirm whether return leg should be included. |
| TM-20 | Gap "0-10" → "Rotation gap is required." | "Enter a valid number of minutes". |
| TM-21 | Opening Unit dropdown again clears selected unit and driver; previous search "07507" persists. | Keep selection until a new option is chosen; clear search on open. |
| TM-22 | After "Trip confirmed as owner." the action remains enabled; no indicator in list. | Show confirmed state; disable or make idempotent. |
| TM-23 | At ~1117 px width, the floating FEEDBACK button covers the Cancel-trip icon; Actions column is not sticky. | Sticky Actions column / move Feedback. |
| TM-24 | Edit Trip uses `/settings/trip/create-trip` without trip id. Refresh/deep-link behaviour TBD (not tested). | Use `/trip/<id>/edit`. |
| TM-25 | Start trip asks user to type coordinates ("Do not use sample coordinates"). | Product question – prefill from last GPS fix? |
| TM-26 | Expense added to a Scheduled trip, Expense Date 07/12 before trip start 08/12; review shows "Expenses checked" immediately. | Product question on rules. |
| TM-27 | Status and Trip Cost empty values use "-" and "—" respectively. | One placeholder. |
| TC-04 | Remind before start = 45 min accepted with Notify before start = 30 min. | Confirm intended relation. |
| TC-05 | With Monitor trips off, Detect going off route / skipped stops toggles stay enabled. | Disable/grey dependents. |
| TC-06 | Subtitle "Choose fleet defaults, one unit, or one saved route" but only "My whole fleet" offered. | Show unit/route options or explain scope. |
| TC-07 | Discard opens a native `confirm()` dialog. | In-app dialog for consistency. |
| CC-03 | Rate −5 → "Rate is required."; 0 accepted (historic ₹0.00/km override also exists). | "Rate must be greater than 0" (or confirm 0 is valid). |
| CC-04 | Effective From calendar allows past dates. | Confirm back-dating policy. |
| CC-05 | Form "Per KM / Per Hour / Per Day / Per Trip / One-Time" vs table "Per distance / Per hour…"; Fleet Rate "Not set" vs "No fleet rate". | Consistent terminology. |
| CC-06 | Short Code is editable on Edit Cost Type. | Lock once created if used by reports/integrations. |
| CC-07 | "qa claude-#1 é" becomes "QACLAUDE1" silently. | Show hint/validation message. |
| CC-08 | Set Rate → Unit list (40 units) without visible search; Trip form unit list has search. | Add search. |
| CC-09 | "Rate saved successfully." / "Cost Type saved successfully." stay until closed; Trip module uses top-right auto-hiding cards. | Consistent toast component. |
| CC-10 | Switching to "miles", leaving and returning resets to "km". | Persist user preference. |

### 5.4 Positive observations (working as expected)
- Unit-conflict detection on trip creation.
- Past dates disabled in trip date pickers.
- Start-trip latitude/longitude range validation with clear messages.
- Trip Configuration relational rule (Back-on-route must be smaller than Off-route), required/min/max messages, "Check values" chip on collapsed sections, Save disabled while invalid.
- Expense FX conversion arithmetic correct (123.456 × 83.5 = 10,308.58).
- HTML in remarks is escaped (`<i>…</i>` rendered as text) – no XSS on display.
- Search with SQL-like input (`zzz%' OR 1=1`) returns a clean empty state.
- Cost Type short-code uniqueness (case-insensitive) and auto-uppercase.
- Cost Types filter + search combine correctly (AND), filter badge shows active count.
- Rate preview text calculates correctly (12.5 × 250 = ₹3,125.00; 15 × 250 = ₹3,750.00).

---

## 6. Open questions for Product / Dev (TBD)
1. How are **geofence-based trips** created? The list column is "Route / Geofence" but the form only supports routes.
2. Should **driver conflicts** be blocked like unit conflicts (TM-02)?
3. For **Daily** trips, what should Start/End/Status show after the first occurrence (TM-07)?
4. Which **statuses** exist (Scheduled, Started/In progress, Completed, Cancelled, Missed?) and which actions are allowed in each?
5. Are **zero** and **back-dated** rates allowed (CC-03, CC-04)? What happens when a new rate overlaps an in-force one (CC-01)?
6. Which cost types/scopes contribute to a trip **estimate** (CC-02), and how are Round/Rotation trips estimated (TM-19)?
7. Expected bounds for every Trip Configuration field (TC-01 – TC-04).
8. Is there a way to deactivate/delete a **custom cost type**?
9. Role/permission matrix for "read-only for this scope" settings.

---
## 7. Test cases

**Columns:** *Exec* = result in this exploratory session (Pass / Fail → defect id / Not run). *Auto* = automation recommendation (Yes / Partial / No) with the preferred layer (UI = Playwright E2E, API = API test, Visual = screenshot/visual diff).
Common precondition for all cases: user logged in to staging with Settings access; Trip Management and Cost Configuration menus visible.

### 7.1 Trips list (TL)

| ID | Scenario | Preconditions | Test Data | Steps | Expected Result | Pri | Type | Exec | Auto (layer) |
|---|---|---|---|---|---|---|---|---|---|
| TL-01 | List loads with columns and count | ≥1 trip | – | 1. Open Settings → Trip Management | Columns Sr No…Actions shown; badge "N trips" equals range total "1–N / N" | High | Positive | Pass | Yes (UI) |
| TL-02 | Search by trip id is case-insensitive | TR-000031 exists | `tr-000031` | 1. Type in "Search trips..." | Exactly 1 row TR-000031 | High | Positive | Pass | Yes (UI) |
| TL-03 | Search by unit fragment | as above | `07507` | 1. Type value | Rows whose unit contains 07507 | Med | Positive | Pass | Yes (UI) |
| TL-04 | Search by route name | as above | `teststop` | 1. Type value | Rows with route teststop | Med | Positive | Pass | Yes (UI) |
| TL-05 | Search by driver name | Trips with driver Rahul Singh | `rahul`, `Rahul Singh` | 1. Type value | Trips with that driver listed | Med | Positive | Fail → TM-05 | Yes (UI) |
| TL-06 | Search trims spaces | – | `␣␣TR-000031␣␣` | 1. Type value | Same as TL-02 | Low | Boundary | Pass | Yes (UI) |
| TL-07 | No-match empty state | – | `zzzz` | 1. Type value | "No trips found" message; range 0–0 / 0 | Med | Negative | Pass | Yes (UI) |
| TL-08 | Special/SQL-like input is safe | – | `zzz%' OR 1=1` | 1. Type value | Empty state, no error, no extra rows | High | Security | Pass | Yes (UI + API) |
| TL-09 | Clearing search restores list | Search active | `TR-000031` | 1. Search 2. Click ✕ | Full list (all trips) shown | High | Regression | Fail → TM-04 | Yes (UI) |
| TL-10 | Rows per page & pagination | >10 trips (seed) | 5/10/20/50 | 1. Change Rows 2. Use next/last/prev/first | Correct row counts, range text and button enable states | Med | Positive | Not run (only 5–6 trips) | Yes (UI) |
| TL-11 | Sort by Trip Name | ≥2 trips | – | 1. Click Trip Name header twice | Asc then desc order; `aria-sort` updates | Med | Positive | Pass (asc) | Yes (UI) |
| TL-12 | Action availability by status | Trips in Scheduled, Completed, blank status | – | 1. Inspect each row's actions | Matches matrix in §3.3 | High | Regression | Pass | Yes (UI) |
| TL-13 | Actions not obscured | Viewport 1117 px and 1366 px | – | 1. Scroll grid right | All six action icons clickable, not covered by Feedback | Low | Usability | Fail → TM-23 | Partial (Visual) |
| TL-14 | Export/print/copy content | ≥1 trip | – | 1. Click Excel, CSV, PDF, Print, Copy | File/clipboard contains visible columns & rows; respects active search | Med | Positive | Not run | Partial (UI download check; content via parser) |
| TL-15 | Trip Cost column reflects expenses | TR-000031 with expense | – | 1. Add expense 2. Return to list | Trip Cost column = actual total (10,308.58 INR) | Med | Integration | Pass | Yes (UI/API) |

### 7.2 Create Trip (CT)

| ID | Scenario | Preconditions | Test Data | Steps | Expected Result | Pri | Type | Exec | Auto (layer) |
|---|---|---|---|---|---|---|---|---|---|
| CT-01 | Empty submit validation | On Create Trip | – | 1. Click Create Trip | Route, Unit, Start Date errors; blocking toast | High | Negative | Pass | Yes (UI) |
| CT-02 | Route selection reveals journey & summary | – | Route `teststop` | 1. Select route | Journey Type (One Way), Show Route, Section 3 summary appear | High | Positive | Pass | Yes (UI) |
| CT-03 | Planned = travel + dwell | Route with 1 stop, 15 min dwell | `teststop` | 1. Select route 2. Read summary | 14 hr 42 min + 15 min = 14 hr 57 min | Med | Positive | Pass | Yes (UI/API) |
| CT-04 | Unit without default driver | Unit has no default driver | `…07507` | 1. Select unit | Toast "No default driver…"; Driver field required | Med | Positive | Pass | Yes (UI) |
| CT-05 | Journey types & Return Leg | Route selected | Round Trip, Rotation Trip | 1. Switch types | Round: Return Leg (Back to same way / A different route). Rotation: + Rotation & Gap fields | Med | Positive | Pass | Yes (UI) |
| CT-06 | Rotation minimum | Rotation Trip | 0, 1, 2 | 1. Enter values 2. Blur | 0/1 → "Minimum 2 rotations are required."; 2 accepted | Med | Boundary | Pass (0) | Yes (UI) |
| CT-07 | Rotation maximum | Rotation Trip | 20, 21, 999 | 1. Enter values | 21/999 → "Maximum 20 rotations."; 20 accepted | Med | Boundary | Pass (999) | Yes (UI) |
| CT-08 | Rotation gap invalid | Rotation Trip | −10, blank | 1. Enter value | Specific error (not "required" for non-empty invalid) | Low | Negative | Fail → TM-20 | Yes (UI) |
| CT-09 | Custom schedule required fields | Custom | blank date/time | 1. Submit | Inline errors for Start Date and Start Time | High | Negative | Partial – time error missing (TM-15) | Yes (UI) |
| CT-10 | Daily requires First Run Date | Daily | blank date, 10:00 | 1. Submit | Field marked required with inline error | High | Negative | Fail → TM-03 | Yes (UI) |
| CT-11 | Past dates disabled | – | today = 07 Dec | 1. Open calendar | Dates < today disabled; today & future enabled | High | Boundary | Pass | Yes (UI) |
| CT-12 | Invalid typed time | – | `25:99`, `ab:cd` | 1. Type time 2. Tab | Validation message or clamp clearly communicated | Low | Negative | Observed clamp to 23:59 (silent) | Yes (UI) |
| CT-13 | Create One Way Custom trip (smoke) | Free unit & driver | route, unit, driver, tomorrow 12:00 | 1. Fill 2. Create | Toast "Trip TR-… created successfully."; row in list with entered values, status Scheduled | High | Positive | Pass (TR-000032) | Yes (UI + API cleanup) |
| CT-14 | Create Daily trip | Free unit | Daily, 08/12/2026 10:00 | 1. Fill 2. Create | Frequency Daily; End = start + planned (09 Dec 00:57) | High | Positive | Pass (TR-000031) | Yes (UI) |
| CT-15 | Unit conflict blocked | Unit has overlapping trip | same unit, overlapping time | 1. Create | Warning "This unit already has a conflicting scheduled trip."; no trip created | High | Negative | Pass | Yes (UI/API) |
| CT-16 | Driver conflict blocked | Driver has overlapping trip | different unit, same driver | 1. Create | Blocked/warned like unit conflict | High | Negative | Fail → TM-02 | Yes (UI/API) |
| CT-17 | Round trip feasibility | Round Trip | `teststop` | 1. Select Round Trip | Distance/duration include return leg (TBD) | Med | Positive | Question → TM-19 | Yes (UI) |
| CT-18 | Cancel/Back discards | Form partially filled | – | 1. Click Cancel or Back | Returns to list; no trip created | Med | Negative | Not run | Yes (UI) |
| CT-19 | Reset clears create form | Form filled | – | 1. Click Reset | All fields cleared, defaults restored (One Way, Custom) | Low | Positive | Not run | Yes (UI) |
| CT-20 | Required indicators consistent | – | – | 1. Inspect labels | Every required field has one asterisk; message text matches label | Low | Usability | Fail → TM-15 | Partial (UI/Visual) |
| CT-21 | Feasibility "Needs check" | Route/unit categories missing | `teststop`, `…07507` | 1. Select route+unit | Card shows categories "Not configured/Not supplied" and "Needs check" | Low | Positive | Pass | Yes (UI) |

### 7.3 Edit Trip (ET)

| ID | Scenario | Preconditions | Test Data | Steps | Expected Result | Pri | Type | Exec | Auto (layer) |
|---|---|---|---|---|---|---|---|---|---|
| ET-01 | Frozen fields on edit | Scheduled trip | TR-000031 | 1. Click Edit trip | Banner shown; Route/Journey/Unit/Driver/Frequency disabled; date/time editable | High | Positive | Pass | Yes (UI) |
| ET-02 | Update start time | Scheduled trip | 18:30 | 1. Change time 2. Update Trip | Success; list/details show 18:30 and new end time | High | Positive | Fail → TM-01 | Yes (UI/API) |
| ET-03 | Reset restores saved values | Edit open, time changed | – | 1. Click Reset | Saved values restored | Med | Regression | Fail → TM-06 | Yes (UI) |
| ET-04 | Edit not allowed after completion | Completed trip | TR-000002 | 1. Inspect Edit trip | Disabled | High | Negative | Pass | Yes (UI) |
| ET-05 | Edit deep-link/refresh | Edit open | – | 1. Refresh browser | Edit form reloads same trip (or safe redirect) | Low | Negative | Not run (risk TM-24) | Yes (UI) |

### 7.4 Trip Details (TD)

| ID | Scenario | Preconditions | Test Data | Steps | Expected Result | Pri | Type | Exec | Auto (layer) |
|---|---|---|---|---|---|---|---|---|---|
| TD-01 | Details match list | TR-000031 | – | 1. View trip details | Unit, route, driver, frequency, journey, start/end equal list values | High | Positive | Pass | Yes (UI) |
| TD-02 | Duration consistency | TR-000031 | – | 1. Compare form, details, end time | Same duration everywhere | Low | Regression | Fail → TM-12 | Yes (UI) |
| TD-03 | Stops list | Route with 1 stop | – | 1. Read stop list | Origin, Stop 1 (dwell 15 min), Destination with Leg/Upcoming | Med | Positive | Pass | Yes (UI) |
| TD-04 | Map controls | – | – | 1. Map/Hybrid/Styled 2. Hide details 3. Fullscreen | Map style switches; panel hides; fullscreen toggles | Low | Positive | Not run | No (manual; map canvas not DOM-assertable, low value) |
| TD-05 | Back navigation | On details | – | 1. Click Back | Returns to Trips list | Low | Positive | Pass | Yes (UI) |

### 7.5 Trip lifecycle (LC)

| ID | Scenario | Preconditions | Test Data | Steps | Expected Result | Pri | Type | Exec | Auto (layer) |
|---|---|---|---|---|---|---|---|---|---|
| LC-01 | Confirm trip as owner | Scheduled trip | – | 1. Confirm trip as owner 2. Confirm | Toast "Trip confirmed as owner."; confirmed state visible; action disabled or idempotent | Med | Positive | Partial → TM-22 | Yes (UI/API) |
| LC-02 | Start trip coordinate validation | Scheduled trip | lat 91, long −181; lat −90/90, long −180/180 | 1. Start trip 2. Enter values | Out-of-range errors; boundaries accepted | High | Boundary | Pass (out-of-range) | Yes (UI) |
| LC-03 | Start trip | Scheduled trip, valid coords | real start coords | 1. Start trip | Status changes to started state; Complete enabled; Start/Edit disabled | High | Positive | Not run | Yes (API preferred; UI smoke) |
| LC-04 | Complete trip | Started trip | – | 1. Complete trip | Status Completed; all actions except View disabled | High | Positive | Not run | Yes (API/UI) |
| LC-05 | Cancel reason validation | Scheduled trip | blank, 500, 501 chars | 1. Cancel trip 2. Enter reason | Blank blocked; counter 0/500; 501 prevented | Med | Boundary | Not run (dialog opened only) | Yes (UI) |
| LC-06 | Cancel trip | Scheduled trip | reason text | 1. Cancel with reason | Status Cancelled; reason saved; actions disabled | High | Positive | Not run | Yes (UI/API) |

### 7.6 Trip Cost / expenses (EX)

| ID | Scenario | Preconditions | Test Data | Steps | Expected Result | Pri | Type | Exec | Auto (layer) |
|---|---|---|---|---|---|---|---|---|---|
| EX-01 | Empty expense validation | Trip details | – | 1. Add Cost 2. Save Cost | "Select a category", "Enter an amount greater than 0" | High | Negative | Pass | Yes (UI) |
| EX-02 | Category list | – | – | 1. Open Category | 12 categories listed in §3.7 | Low | Positive | Pass | Yes (UI) |
| EX-03 | Amount must be > 0 | – | 0, −50, 0.01 | 1. Enter amount | 0/−50 error; 0.01 accepted | High | Boundary | Pass (−50) | Yes (UI) |
| EX-04 | Amount max 2 decimals | – | 123.456 | 1. Enter 2. Save | Rejected or rounded before conversion; display and INR consistent | Med | Boundary | Fail → TM-10 | Yes (UI/API) |
| EX-05 | Foreign currency conversion | – | 123.456 USD, FX 83.5 | 1. Select USD 2. Enter FX 3. Save | FX field required (>0); Actual INR = amount × FX | High | Positive | Pass | Yes (UI/API) |
| EX-06 | Invoice/remark length | – | 64/65 and 255/256 chars | 1. Type | Input limited to 64 / 255 | Low | Boundary | Not run (maxlength observed) | Yes (UI) |
| EX-07 | Remark escaping | – | `<i>x</i> & "q"` | 1. Save 2. View list | Rendered as plain text | High | Security | Pass | Yes (UI) |
| EX-08 | Delete expense | Expense exists | – | 1. Delete icon 2. Confirm | Expense removed; totals recalculated | Med | Positive | Not run | Yes (UI/API) |
| EX-09 | Cost difference value | Estimate and actual exist | 10,997.24 / 10,308.58 | 1. Open Trip Cost | Difference −688.66 INR | Med | Positive | Fail → TM-08 | Yes (UI/API) |
| EX-10 | Category breakdown completeness | Estimate includes Fuel | – | 1. Read table | Fuel row with estimate; totals reconcile | Med | Positive | Fail → TM-09 | Yes (UI/API) |
| EX-11 | Attachment upload | – | pdf/jpg; oversize; .exe | 1. Choose File 2. Save | Allowed types saved; invalid types/sizes rejected with message (limits TBD) | Med | Negative | Not run | Partial (UI with fixtures) |
| EX-12 | Currency list validity | – | – | 1. Open Currency | Only current ISO 4217 codes | Low | Positive | Fail → TM-11 | Yes (UI) |

### 7.7 Trip Configuration (TCF)

| ID | Scenario | Preconditions | Test Data | Steps | Expected Result | Pri | Type | Exec | Auto (layer) |
|---|---|---|---|---|---|---|---|---|---|
| TCF-01 | Read-only note dismiss | Config page | – | 1. Click ✕ on note | Note hidden | Low | Positive | Not run | Yes (UI) |
| TCF-02 | Accordion & summary chips | – | – | 1. Expand each section | One open at a time; chip summarises values | Low | Positive | Pass | Yes (UI) |
| TCF-03 | Required fields | – | blank Off route after | 1. Clear 2. Blur | "This value is required."; "Check values" chip; Save disabled | High | Negative | Pass | Yes (UI) |
| TCF-04 | Back-on-route < Off-route | – | 300/300, 150/200 | 1. Enter pairs | Equal/greater → error; smaller accepted | High | Boundary | Pass | Yes (UI) |
| TCF-05 | Max bounds | – | Confirm for 86400/86401; Early 1440/1441 | 1. Enter values | Above max → "Must be at most …" | Med | Boundary | Pass (999999999, 100000) | Yes (UI) |
| TCF-06 | Min bounds | – | stop radius 0; recovery −5 | 1. Enter values | "Must be at least 1/0." | Med | Boundary | Pass | Yes (UI) |
| TCF-07 | Integer-only fields | – | 1.5 sec | 1. Enter 2. Blur | Error "Whole numbers only" | Med | Negative | Fail → TC-01 | Yes (UI) |
| TCF-08 | Distance upper bounds | – | Left depot 1e5 | 1. Enter 2. Blur | Error with defined max | Med | Boundary | Fail → TC-02 | Yes (UI) |
| TCF-09 | GPS silence minimum | – | 0 | 1. Enter 2. Blur | Rejected (min TBD) | Med | Boundary | Fail → TC-03 | Yes (UI) |
| TCF-10 | Notify vs Remind | – | Notify 30, Remind 45 | 1. Enter values | Rule per product decision | Low | Negative | Question → TC-04 | Yes (UI) |
| TCF-11 | Monitor trips dependency | – | Monitor off | 1. Toggle off | Dependent detection toggles disabled | Low | Positive | Fail → TC-05 | Yes (UI) |
| TCF-12 | Save enablement | – | valid change | 1. Change a toggle | "Unsaved Changes" badge; Save enabled; invalid → disabled | High | Positive | Pass | Yes (UI) |
| TCF-13 | Discard reverts | Unsaved change | – | 1. Discard 2. Accept confirm | Values revert; badge cleared | Med | Positive | Not run (native confirm appeared) | Yes (UI; handle `dialog` event) |
| TCF-14 | Leave with unsaved changes | Unsaved change | – | 1. Navigate away / Back | Confirmation prompt | Med | Negative | Fail → TC-08 | Yes (UI) |
| TCF-15 | Scope options | – | – | 1. Open "These apply to" | Fleet, unit and route options (per subtitle) | Low | Positive | Fail → TC-06 | Yes (UI) |
| TCF-16 | Save persists | Test fleet/sandbox tenant | valid change | 1. Save 2. Reload | Values persisted; "local fleet override" created | High | Positive | Not run | Yes (UI/API, isolated tenant) |
| TCF-17 | Read-only toggle | – | Block undispatchable units | 1. Click toggle | No change (disabled) | Low | Negative | Pass | Yes (UI) |

### 7.8 Cost Types (CCT)

| ID | Scenario | Preconditions | Test Data | Steps | Expected Result | Pri | Type | Exec | Auto (layer) |
|---|---|---|---|---|---|---|---|---|---|
| CCT-01 | Standard types listed & locked | – | – | 1. Open Cost Configuration | 12 standard types (§4.2); lock action disabled | High | Positive | Pass | Yes (UI/API) |
| CCT-02 | Search by name/code | – | `fuel`, `FUEL_PER_KM` | 1. Type | Matching rows | Med | Positive | Pass (combined with filter) | Yes (UI) |
| CCT-03 | Filter & badge | – | Source = Custom | 1. Filter 2. Apply 3. Reset | Only custom types; badge "1"; Reset shows all | Med | Positive | Pass | Yes (UI) |
| CCT-04 | Search + filter AND | Custom filter on | `fuel` | 1. Search | 0 results (Fuel is Standard) | Low | Positive | Pass | Yes (UI) |
| CCT-05 | km/miles toggle | Per-distance rate set | – | 1. Toggle miles 2. Navigate away/back | Rates converted; preference persisted | Low | Positive | Partial → CC-10 | Partial (UI) |
| CCT-06 | Add cost type required | – | blank | 1. Create Cost Type | Name and Short Code required errors | High | Negative | Pass | Yes (UI) |
| CCT-07 | Short code format | – | `qa claude-#1 é` | 1. Type code | Uppercase A–Z0–9_ only, max 50; invalid chars explained | Med | Boundary | Partial → CC-07 | Yes (UI) |
| CCT-08 | Duplicate short code | – | `fuel_per_km` | 1. Type 2. Blur | "Short Code already exists." | High | Negative | Pass | Yes (UI/API) |
| CCT-09 | Duplicate name | – | `Fuel` + new code | 1. Create | Rejected or warned (TBD) | Med | Negative | Not run | Yes (UI/API) |
| CCT-10 | Name length / whitespace | – | 120/121 chars; spaces only | 1. Type 2. Submit | Max 120; whitespace-only rejected | Low | Boundary | Not run (attributes observed) | Yes (UI) |
| CCT-11 | Create custom type | Unique code | QA_Claude Vehicle Wash / QA_CLAUDE_WASH, Custom, Trip, Per Trip, Other | 1. Fill 2. Create | Toast "Cost Type saved successfully."; row Source Custom with Edit action | High | Positive | Pass | Yes (UI + API cleanup) |
| CCT-12 | Edit custom type | Custom type exists | name + " v2" | 1. Edit 2. Save Changes | Name updated in list | Med | Positive | Pass | Yes (UI) |
| CCT-13 | Short code immutability | Custom type exists | – | 1. Edit | Short Code read-only (TBD) | Low | Negative | Question → CC-06 | Yes (UI) |
| CCT-14 | Standard type not editable | – | Fuel | 1. Inspect actions | Lock disabled, tooltip "standard cost type, read only" | Med | Negative | Pass | Yes (UI) |

### 7.9 Rates (RT)

| ID | Scenario | Preconditions | Test Data | Steps | Expected Result | Pri | Type | Exec | Auto (layer) |
|---|---|---|---|---|---|---|---|---|---|
| RT-01 | Set Rate validation | – | rate −5; reason "   " | 1. Set fleet rate 2. Enter values | Negative → "must be greater than 0"; whitespace reason → required | High | Negative | Partial → CC-03 | Yes (UI) |
| RT-02 | Scope selector | – | Unit / Driver / Route | 1. Change Applies To | Matching entity selector appears and is required | Med | Positive | Pass (Unit) | Yes (UI) |
| RT-03 | Estimate preview | – | 12.5/km; 150/trip | 1. Enter rate | "250 km is estimated ₹3,125.00"; "one trip is estimated ₹150.00" | Med | Positive | Pass | Yes (UI) |
| RT-04 | Save unit override | – | Fuel, unit …07507, 12.5 | 1. Save | Toast; Overrides "1 override"; Rate List row "In force" | High | Positive | Pass | Yes (UI/API) |
| RT-05 | Same scope & date again | RT-04 done | 15 | 1. Save again 2. Open Rate List | Warning shown; previous record retained as ended/superseded | High | Negative | Fail → CC-01 | Yes (UI/API) |
| RT-06 | Later-dated rate ends previous | In-force rate | new rate from tomorrow | 1. Save 2. Rate List | Previous "Until" = day before; new "In force" from date | High | Positive | Not run | Yes (API/UI) |
| RT-07 | Stop rate | In-force rate | – | 1. Toggle Stop | Until set; no longer applied to new estimates | Med | Positive | Not run | Yes (UI/API) |
| RT-08 | Back-dated rate | – | yesterday | 1. Save | Allowed/blocked per policy (TBD) | Med | Boundary | Question → CC-04 | Yes (UI) |
| RT-09 | Rate drives estimate (not-started trip) | Trip on unit …07507 not started | Fuel 12.5/km | 1. Open trip cost | Estimate ≈ 12.5 × 879.78 = 10,997.2x | High | Integration | Pass | Yes (API) |
| RT-10 | Started trip keeps estimate | Started trip | change rate | 1. Change rate 2. Refresh trip | Estimate unchanged | High | Integration | Not run | Yes (API) |
| RT-11 | Custom per-trip rate in estimate | Custom type + unit override 150 | – | 1. Open trip cost | Estimate includes ₹150 (TBD) | Med | Integration | Fail/Question → CC-02 | Yes (API) |
| RT-12 | Zero rate | – | 0 | 1. Save | Allowed only if product confirms | Low | Boundary | Question → CC-03 | Yes (UI) |

### 7.10 Cross-cutting (X)

| ID | Scenario | Preconditions | Test Data | Steps | Expected Result | Pri | Type | Exec | Auto (layer) |
|---|---|---|---|---|---|---|---|---|---|
| X-01 | Role permissions | Users with view-only / editor / admin | – | 1. Log in as each 2. Open both modules | Buttons and save rights follow role ("Menu access follows assigned permissions") | High | Security | Not run | Yes (UI + API authz) |
| X-02 | Toast consistency | – | – | 1. Trigger success/error in both modules | Same component; success auto-dismisses | Low | Usability | Fail → CC-09 | Partial (UI) |
| X-03 | Accessibility names | – | – | 1. Run axe on each page | All buttons have accessible names; contrast OK | Med | Usability | Partial (row actions labelled; some header icon buttons unnamed) | Yes (axe-playwright) |
| X-04 | Responsive layout | – | 1280, 1440, 1920 widths | 1. Resize | No overlap, grid usable | Low | Usability | Partial → TM-23 | Partial (Visual) |
| X-05 | Time zone display | – | IST trip times | 1. Compare list, details, form | All times IST and consistent | Med | Regression | Pass | Yes (UI/API) |

---
## 8. Automation assessment (QA Automation Engineer view)

### 8.1 Summary by area

| Area | Cases | Automate (Yes) | Partial | Manual (No) | Preferred layer |
|---|---|---|---|---|---|
| Trips list (TL) | 15 | 13 | 2 | 0 | UI |
| Create Trip (CT) | 21 | 20 | 1 | 0 | UI + API cleanup |
| Edit Trip (ET) | 5 | 5 | 0 | 0 | UI |
| Trip Details (TD) | 5 | 4 | 0 | 1 | UI |
| Lifecycle (LC) | 6 | 6 | 0 | 0 | API first, UI smoke |
| Trip Cost (EX) | 12 | 11 | 1 | 0 | UI + API |
| Trip Configuration (TCF) | 17 | 17 | 0 | 0 | UI (isolated tenant for saves) |
| Cost Types (CCT) | 14 | 13 | 1 | 0 | UI + API |
| Rates (RT) | 12 | 12 | 0 | 0 | API for estimates, UI for dialogs |
| Cross-cutting (X) | 5 | 3 | 2 | 0 | UI / axe / visual |
| **Total** | **112** | **104** | **7** | **1** | |

**Why most cases qualify:** the forms have deterministic client-side rules (required, min/max, relational), stable accessible names on row actions, and clear toasts – ideal for fast UI checks. Estimate/rate calculations are arithmetic and should be asserted at API level for speed and precision.

**Partial / manual and why**
| Case | Reason |
|---|---|
| TL-13, X-04 | Overlap/responsive issues need visual comparison (screenshot diff), not DOM asserts |
| TL-14 | Downloads can be captured with Playwright `expect_download`, but PDF/print content needs a parser or manual review |
| CT-20 | Asterisk/label consistency is partly visual |
| EX-11 | Needs file fixtures and agreed limits (TBD) |
| CCT-05 | Conversion check possible only after a per-distance fleet rate exists and the miles rule is defined |
| X-02 | Toast styling comparison is visual |
| TD-04 | Google Map canvas is not DOM-assertable; low value – keep manual |

**Automate only after product decisions (tests would otherwise encode a guess):** CT-17, TCF-10, CCT-09, CCT-13, RT-08, RT-11, RT-12, and the expected status for TM-07.

### 8.2 Suggested suites and markers (Pytest)

| Marker | Contents | When to run |
|---|---|---|
| `smoke` | TL-01, CT-13, CT-14, ET-01, TD-01, EX-05, CCT-01, CCT-11, RT-04, RT-09 | Every deploy to staging |
| `regression` | All `Yes` cases | Nightly |
| `validation` | CT-01…CT-12, TCF-03…TCF-11, EX-01…EX-06, CCT-06…CCT-10, RT-01 | Nightly / on form changes |
| `api` | LC-03/04/06, RT-05…RT-11, EX-04/05/09/10 | Every PR touching trip/cost services |
| `security` | TL-08, EX-07, X-01 | Nightly |
| `known_defect` | Cases linked to TM-/TC-/CC- ids (mark `xfail(strict=True)` with the Jira key) | Nightly – flips to pass when fixed |

### 8.3 Framework outline (Python + Pytest + Playwright, sync API)

```
tests/
  conftest.py                 # browser/context fixtures, base URL, storage_state login, test-data factory + cleanup
  config/settings.py          # env vars: BASE_URL, API_BASE_URL, STORAGE_STATE, TZ=Asia/Kolkata
  pages/
    trips_list_page.py
    trip_form_page.py         # create + edit
    trip_details_page.py
    trip_config_page.py
    cost_types_page.py
    dialogs/set_rate_dialog.py, rate_list_dialog.py, add_trip_cost_dialog.py, cost_type_dialog.py
  api/trip_client.py, cost_client.py   # request payloads TBD – capture from route_trip_api.php
  data/factories.py           # unique names: QA_AUTO_<timestamp>
  ui/test_trips_list.py, test_trip_create.py, test_trip_config.py, test_cost_types.py, test_rates.py
```

**Locator guidance from what was observed in the DOM**
| Element | Observed hook | Recommended locator |
|---|---|---|
| Trip row actions | `aria-label`: "View trip details", "Edit trip", "Start trip", "Confirm trip as owner", "Complete trip", "Cancel trip" | `row.get_by_role("button", name="Edit trip")` |
| Cost type actions | `aria-label`: "Rate list of <name>", "Set fleet rate for <name>", "Edit cost type <name>" | `page.get_by_role("button", name=f"Set fleet rate for {name}")` |
| Search boxes | placeholders "Search trips...", "Search cost types..." | `get_by_placeholder(...)` |
| Time / date inputs | placeholders "HH:MM", "DD/MM/YYYY" | `get_by_placeholder("HH:MM")` |
| Config back button | `aria-label` "Back to trips" | `get_by_role("button", name="Back to trips")` |
| Dropdowns (Angular Material selects) | options have `role=option` | `get_by_role("option", name="Daily")` |
| Header icon buttons, several mat-selects | **no accessible name** | Ask dev to add `data-testid` / `aria-label` |

**Data and stability rules**
- Create all data with a unique prefix and **cancel trips / stop rates in teardown**; never reuse a unit that has scheduled trips (unit conflict rule will fail the test).
- Freeze "today" assumptions: compute dates relative to `Asia/Kolkata`; trips must be future-dated.
- Handle the native `confirm()` on Discard with `page.once("dialog", lambda d: d.accept())` before clicking.
- Wait on toasts/network (`expect(locator).to_be_visible()`, `page.expect_response("**/route_trip_api.php")`), not sleeps.
- Run Trip Configuration *save* tests only on an isolated tenant – they change fleet-wide behaviour.

### 8.4 Minimal vertical slice (example)

Target file: `tests/ui/test_trip_create_validation.py`. Assumes a logged-in `storage_state` file and `BASE_URL=https://staging.trackofy.com`; labels/messages are the ones observed in this session.

```python
import os
import re
import pytest
from playwright.sync_api import Page, expect

BASE_URL = os.environ.get("BASE_URL", "https://staging.trackofy.com")


@pytest.mark.validation
def test_create_trip_empty_submit_shows_required_errors(page: Page):
    page.goto(f"{BASE_URL}/settings/trip/create-trip")
    page.get_by_role("button", name=re.compile("Create Trip")).click()

    expect(page.get_by_text("Route selection is required.")).to_be_visible()
    expect(page.get_by_text("Please select a unit.")).to_be_visible()
    expect(page.get_by_text("Start Date is required")).to_be_visible()
    expect(page.get_by_text("Select a route, unit, supported journey and valid start schedule.")).to_be_visible()


@pytest.mark.regression
@pytest.mark.xfail(strict=True, reason="TM-05: driver name not searchable")
def test_trip_search_matches_driver_name(page: Page):
    page.goto(f"{BASE_URL}/settings/trip-management")
    page.get_by_placeholder("Search trips...").fill("Rahul Singh")
    expect(page.get_by_text("No trips found")).not_to_be_visible()
```

Run: `pip install pytest pytest-playwright && pytest -m "validation or regression" --browser chromium`. Selectors for the "Create Trip" button may need adjustment if its accessible name includes the icon text (verify with `page.get_by_role("button").all_inner_texts()` once).

---

## 9. Execution summary (this session)

| Metric | Count |
|---|---|
| Test cases written | 112 |
| Executed (Pass + Fail + Partial/Question) | 90 |
| Pass | 54 |
| Fail (linked to a finding) | 23 |
| Partial / Question / Observed only | 13 |
| Not run | 22 |
| Pass rate (Pass ÷ (Pass + Fail), excluding Partial/Question and Not run) | 54 ÷ 77 = **70.1 %** |
| Observations logged | 45 (High 2, Medium 13, Low 25, Info 5) |

**Risk statement:** Trip creation and cost-type/rate setup work for the main path, but **editing trips is not functional**, **driver scheduling conflicts are not prevented**, and **rate changes lose history**. Trip Configuration accepts some values that could disable or distort detection fleet-wide. These should be resolved or explicitly accepted before relying on trip costing and detection in production.

**Recommended next steps**
1. Cancel TR-000031 / TR-000032 and stop the two QA rates (§2.4).
2. Triage TM-01, TM-02, CC-01 first; get answers to §6 questions.
3. Execute the 22 "Not run" cases (lifecycle start/complete/cancel, exports, pagination, permissions) on a tenant where starting trips is safe.
4. Build the smoke + validation suites (§8.2) first; mark known defects as strict `xfail`.

---

## 10. Appendix – UI messages captured (for assertions)

| Context | Message |
|---|---|
| Create – blocking | "Select a route, unit, supported journey and valid start schedule." |
| Create – route | "Route selection is required." |
| Create – unit | "Please select a unit." |
| Create – driver | "Please select a driver for this trip." / toast "No default driver for this unit. Select one for the trip." |
| Create – date/time | "Start Date is required" / "Start Time is required" |
| Create – rotation | "Minimum 2 rotations are required." / "Maximum 20 rotations." / "Rotation gap is required." |
| Create – unit conflict | "This unit already has a conflicting scheduled trip." |
| Create – success | "Trip TR-000031 created successfully." |
| Edit – blocked | "Trip changes cannot be saved yet. The existing-trip update API needs to be enabled." |
| Confirm owner | "Trip confirmed as owner." |
| Start trip | "The latitude must be between -90 and 90" / "The longitude must be between -180 and 180" |
| Expense | "Select a category" / "Enter an amount greater than 0" / "Enter a rate greater than 0" / "Trip expense saved." |
| Trip config | "This value is required." / "Must be at least 0." / "Must be at least 1." / "Must be at most 86400." / "Must be at most 1440." / "Back-on-route distance must be smaller than off-route distance." |
| Cost type | "Cost Type Name is required." / "Short Code is required." / "Short Code already exists." / "Cost Type saved successfully." |
| Rate | "Rate is required." / "Reason is required." / "Rate saved successfully." |

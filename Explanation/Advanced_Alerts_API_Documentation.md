# Trackofy Advanced Alerts -- API Documentation and Validation (Phase 4)

| | |
|---|---|
| **Evidence window** | 2026-11-19 / 2026-11-20 (IST), staging |
| **UI host** | `https://staging.trackofy.com` |
| **API base** | `https://beta2.trackofy.com/trackofy_api_new//alert-module/api/` (double slash is real; host confirmed intended by the product owner) |
| **Accounts** | `ADAS_TEST` (MDVR units, 68 alert types) and `CAN_TEST` (CAN units, 16 alert types) -- names/credentials never recorded here |
| **Method** | Real calls only. Read-only probe on 2026-11-20 plus payloads captured earlier from the UI lifecycle on QA records (all deleted). Nothing in this document is guessed. |

## Evidence legend

| Mark | Meaning |
|---|---|
| 🟢 | Executed in the **read-only probe** on 2026-11-20 (this phase) |
| 📼 | Captured from the UI create/edit/toggle/delete lifecycle on `QA_AUTO_*` records on 2026-11-19/20 (records deleted) |
| ⬜ | **Not captured** -- no payload or response is documented because none was observed |

Samples are trimmed and masked: e-mail addresses and phone numbers are replaced by `<masked>`, device IMEIs by `<imei>`; tokens never appear.

## Safety record for this phase

- The probe sent **no create/update/delete/acknowledge/resolve call with a valid token.** Mutating endpoints received only an **empty body without credentials** (to prove they answer 401) or a `GET` (to prove 405).
- Foreign-account IDs were sent only to **read-only** detail endpoints.
- No injection strings, no load, no DoS. 8 sequential samples per latency measurement.
- Pre-existing rules (`test-*`, `test_main`, CAN rules) were read, never changed.

---

## 1. Conventions

### 1.1 Request
| Item | Value |
|---|---|
| Method | **POST for every endpoint** (GET returns 405) 🟢 |
| Headers | `Content-Type: application/json`, `Authorization: Bearer <token>` |
| Body | JSON object. Read endpoints accept `{}` and use defaults |
| Token | Obtained by UI login; the login call goes to another host (see D18). Token format is not documented here |

### 1.2 Response envelope 🟢
```json
{ "status": true,  "message": "OK", "data": <object|array>, "meta": {"page":1,"page_size":10,"total":8} }
{ "status": false, "message": "Validation failed", "errors": [ {"field":"days","code":"out_of_range","message":"days must be a whole number 1-90"} ] }
{ "status": false, "message": "Alert rule not found" }                         // 404
{ "status": false, "message": "Authorization header missing" }                 // 401 (no header)
{ "status": false, "message": "Unauthorized" }                                 // 401 (bad token)
{ "status": false, "message": "Method Not Allowed" }                           // 405
```
`meta` appears on paged lists. Error codes seen: `required`, `out_of_range`, `invalid_enum`, `invalid_format`.

### 1.3 Status codes observed
`200` (reads, updates, ADAS/CAN save), `201` (Fleet create only), `401`, `404` (rule detail not found), `405`, `422` (validation). **Never observed:** 400, 403, 409, 429, 500.

### 1.4 Time formats 🟢
| Field | Format | Offset? |
|---|---|---|
| Event `occurred_at` | `2026-11-20T15:57:28+05:30` | **Yes (+05:30)** -- *changed since 2026-11-19, when it had none* |
| Event `acked_at` | `2026-11-18T17:23:40` | No (IST wall clock) |
| Fleet rule `created_at`/`updated_at` | `2026-11-18 11:36:49.5446466` (7-digit fraction) | No |
| CAN rule `created_at`, `last_data_at` | `2026-11-20 15:10:48` | No (IST wall clock) |
| ADAS rule `created_at` 📼 | `2026-11-20 05:41:22` | No -- looked like **UTC** (the same moment was ~11:11 IST) |
| Analytics `window.from/to`, `trend[].date` | `2026-11-14` | date only |
| Request `occurred_after` | `2026-11-20T00:00:00` | accepted with or without `Z`, or date only |

### 1.5 Identifiers
Fleet `alert_rule_id` (int; **string** in the create response), ADAS `adas_rule_id`, CAN `can_rule_id` + `alert_group_id` (GUID), event `event_id`, `log_id`, `vehicle_id` (int), `sys_service_id` (string). Fleet rules carry `row_version` (opaque base64 string). ADAS/CAN carry none.

---

## 2. Endpoint inventory (33 endpoints)

Common to all: `POST`, `Authorization: Bearer`, `Content-Type: application/json`. Unauthenticated → **401**, GET → **405** (verified on all 33 🟢).

### Events and analytics
| API | Endpoint | Request | Status seen | Response `data` | Purpose | Evidence |
|---|---|---|---|---|---|---|
| Analytics | `alert_analytics.php` | `days` (1-90, default 7), `top` (1-20, default 5) | 200, 422 | `window, summary, trend[], by_severity[], by_source[], top_types[], top_vehicles[], funnel` | Analytics page | 🟢 |
| Events list | `alert_events_list.php` | `page`, `page_size` (1-100), `occurred_after`; also honoured: `severity`, `source`, `is_ack`, `vehicle_id` | 200, 422 | `event[]` + `meta` | Alerts Feed | 🟢 |
| Acknowledge | `alert_event_ack.php` | `event_id` | 200, 401, 405, 422 | `{event_id,is_ack,acked_at,show_resolve}` | Acknowledge one event | 📼 |
| Mark read | `alert_event_read.php` | `event_id` | 200, 401, 405 | `{marked,already_read,not_found[]}` | Mark event read | 📼 |
| Resolve | `alert_event_resolve.php` | `event_id` | 401, 405, 422 (unknown id) | ⬜ success response not captured | Resolve event | ⬜ |

### Fleet rules
| API | Endpoint | Request | Status | Purpose | Evidence |
|---|---|---|---|---|---|
| Rules list (all families) | `alert_rules_list.php` | `page`, `page_size` (clamped 1-100), `search`, `category` (`fleet\|bms\|can\|adas`), `severity`, `is_active` | 200, 422 | Alert List | 🟢 |
| Rule detail | `alert_rule_detail.php` | `alert_rule_id` | 200, 404, 422 | View/Edit | 🟢 |
| Create | `alert_rule_create.php` | full rule body | **201** | New Alert | 📼 |
| Update | `alert_rule_update.php` | body + `alert_rule_id` + `row_version` | 200 | Save changes | 📼 |
| Status | `alert_rule_status.php` | `alert_rule_id`, `is_active`, `row_version` | 200 | Row toggle | 📼 |
| Delete | `alert_rule_delete.php` | `alert_rule_id`, `row_version` | 200 | Delete | 📼 |

### Lookups
| API | Endpoint | Request | Response | Evidence |
|---|---|---|---|---|
| Alert types | `alert_types.php` | `{}` | 15 Fleet types (+53 ADAS entries on the ADAS account; + CAN entry on the CAN account) | 🟢 |
| Type conditions | `alert_type_conditions.php` | `alert_type_id` | conditions, operators, ranges, `evaluator_supported/status` | 🟢 |
| Severities | `severities.php` | `{}` | low=1, medium=2, high=3, critical=4 | 🟢 |
| Channels | `notification_channels.php` | `{}` | app / email / whatsapp, `requires_recipient` | 🟢 |
| Unit groups | `alert_rules_vehicle_groups.php` | `{}` | `group_id,name,vehicle_count,compatible_categories` | 🟢 |
| Eligible units | `alert_rules_eligible_vehicles.php` | `{}` or `{"is_mdvr":true}` | `vehicle_id,veh_reg,eligible,capabilities{is_can,is_bms,is_mdvr},compatible_categories` | 🟢 |

### ADAS
| API | Endpoint | Request | Status | Evidence |
|---|---|---|---|---|
| Catalogue | `adas_catalogue.php` | `{}` | 200 (53 alarms; categories ADAS 22, DSM 19, Driving 7, BSD 3, Device 2) | 🟢 |
| List | `adas_rules_list.php` | `page,page_size` | 200 (`meta.total_rules` extra) | 🟢 |
| Save (create **or upsert**) | `adas_rule_save.php` | `name,priority,app_enabled,whatsapp_enabled,email_enabled,is_active,delivery_mode,cooldown_minutes,schedule,max_alerts_per_hour,escalation,ack_required,vehicle_ids[],alert_master_ids[]` | **200** | 📼 |
| Update | `adas_rule_update.php` | save body + `adas_rule_ids[]` | 200 | 📼 |
| Detail | `adas_rule_detail.php` | `adas_rule_id` | 200, 404 | 📼 / 🟢 (404) |
| Status | `adas_rule_status.php` | `adas_rule_ids[]`, `is_active` | 200 | 📼 |
| Delete | `adas_rule_delete.php` | `adas_rule_ids[]` | 200 | 📼 |

### CAN
| API | Endpoint | Request | Status | Evidence |
|---|---|---|---|---|
| Protocols | `can_protocols.php` | `{}` | 200 | 🟢 |
| Metrics | `can_protocol_metrics.php` | `protocol_code` | 200 (76 for one protocol) | 🟢 |
| Protocol units | `can_protocol_vehicles.php` | `protocol_code` | 200 (`last_data_at`) | 🟢 |
| List | `can_rules_list.php` | `page,page_size` | 200 | 🟢 |
| Save | `can_rule_save.php` | `name,severity,notification{channels,emails,mobiles},is_active,cooldown_minutes,max_alerts_per_hour,schedule,escalation,ack_required,conditions[{metric_code,min,max}],protocol_code,vehicle_ids[]` | 200 | 📼 |
| Update | `can_rule_update.php` | save body + `can_rule_id` | 200 | 📼 |
| Detail | `can_rule_detail.php` | `can_rule_id` | 200, 404 | 🟢 |
| Status | `can_rule_status.php` | `can_rule_id`, `is_active` | 200 | 📼 |
| Delete | `can_rule_delete.php` | `can_rule_ids[]` | 200 | 📼 |

---

## 3. Real examples

### 3.1 `alert_analytics.php` 🟢
Request `{"days":7,"top":5}` → **200**, 0.4-1.0 s
```json
{"status":true,"message":"OK","data":{
 "window":{"days":7,"from":"2026-11-14","to":"2026-11-20"},
 "summary":{"total":300,"critical_open":16,"unread":287,"today":12,"vehicles_with_alerts":1,"needs_ack":21,
            "most_frequent_type":{"label":"Speeding","count":78}},
 "trend":[{"date":"2026-11-14","count":0}, ...7 items],
 "by_severity":[{"key":"critical","count":16},{"key":"high","count":9}, ...],
 "by_source":[{"key":"can","count":0},{"key":"adas","count":275}, ...],
 "top_types":[{"label":"Speeding","count":78}, ...],
 "top_vehicles":[{"vehicle_id":131713,"veh_reg":"B123459","count":300}],
 "funnel":{"total":300,"acknowledged":8,"unacknowledged":292,"resolved":0}}}
```
Notes: `by_severity` and `by_source` are **arrays of `{key,count}`**, not objects. `window.days` equals `trend` length. An **empty or malformed body is treated as `{}`** (see §4.9).

### 3.2 `alert_events_list.php` 🟢
Request `{"page":1,"page_size":5,"occurred_after":"2026-11-20T00:00:00"}` → **200**
```json
{"status":true,"message":"OK","data":[{
 "event_id":13684,"source":"fleet","log_id":1368,"type":"Speed Alert","severity":"critical",
 "vehicle_id":131713,"veh_reg":"B123459",
 "message":"Dear Customer, your vehicle B123459 exceeded the speed limit of 30 km/hr (speed 32 km/hr) near \"...\" at 20/11/2026 15:57",
 "occurred_at":"2026-11-20T15:57:28+05:30","lat":28.630195,"lng":77.218481,
 "evidence_snapshot_url":null,"evidence_snapshot_urls":[],"evidence_video_url":null,
 "delivery":{"state":"SKIPPED","app":true,"whatsapp":false,"email":"<masked: boolean false>"},
 "is_read":false,"ack_required":true,"is_ack":false,"acked_at":null,
 "is_resolved":false,"can_resolve":false,"show_resolve":false}],
 "meta":{"page":1,"page_size":5,"total":12}}
```
(Here `email` is the boolean `false`; the sample masker replaced it.) CAN events carry **`"delivery": null`**.

### 3.3 Acknowledge / read 📼
```
POST alert_event_ack.php   {"event_id":3035002}
→ 200 {"status":true,"message":"Acknowledged","data":{"event_id":3035002,"is_ack":true,"acked_at":"2026-11-20T11:06:45","show_resolve":false}}

POST alert_event_read.php  {"event_id":3035002}
→ 200 {"status":true,"message":"OK","data":{"marked":0,"already_read":1,"not_found":[]}}
```
Second ack (also with the id as a string) → 200 with the **original** `acked_at` (idempotent). Invalid ids (0, -1, null, 1.5, "abc", 2^63, missing, empty or malformed body) **and non-existent ids** → **422** `{"errors":[{"field":"event_id","code":"required","message":"A valid event_id is required"}]}`. Unknown id on `read` → **200** with `not_found:[id]`. `resolve`: only an unknown id was sent (422); success payload ⬜.

### 3.4 Fleet rule lifecycle 📼 (QA rule id 17, deleted)
```
POST alert_rule_create.php
{"alert_type_id":5,"name":"QA_AUTO_<ts>","scope":"vehicle","match_mode":"ALL",
 "conditions":[{"condition_key":"speed","operator":"=","value":199,"value2":null,"meta":null}],
 "schedule":{"start_time":"00:00","end_time":"23:59","active_days":["Mon","Tue","Wed","Thu","Fri","Sat","Sun"]},
 "throttling":{"delivery_mode":"realtime","cooldown_minutes":15},"is_active":false,
 "notification":{"channels":["app"],"emails":[],"mobiles":[]},"escalation":{"enabled":false,"emails":[],"mobiles":[]},
 "ack_required":false,"vehicle_ids":[<vehicle_id>],"severity":"critical"}
→ 201 {"status":true,"message":"Alert rule created","data":{"alert_rule_id":"17","row_version":"<rv1>","created_at":"2026-11-19 07:00:58.0290698"}}

POST alert_rule_update.php   (same body, cooldown 20, max_alerts_per_hour 3, + "alert_rule_id":17,"row_version":"<rv1>")
→ 200 "Alert rule updated"  data = full rule (incl. new row_version)

POST alert_rule_status.php   {"alert_rule_id":17,"is_active":true,"row_version":"<rv2>"}
→ 200 {"data":{"alert_rule_id":17,"is_active":true,"row_version":"<rv3>"}}      // version rotates on every change

POST alert_rule_delete.php   {"alert_rule_id":17,"row_version":"<rv4>"}
→ 200 {"status":true,"message":"Alert rule deleted","data":{"alert_rule_id":17}}
```
Detail/List item shape 🟢: `source, alert_rule_id, alert_type_id, alert_type_key, alert_type_name, category, name, scope, vehicle_ids[{sys_service_id,veh_reg}], vehicle_group_id, vehicle_group_name, match_mode, conditions[{condition_key,operator,value,value2,meta}], bands[], severity, schedule{start_time,end_time,active_days[]}, throttling{delivery_mode,interval_minutes,cooldown_minutes,max_alerts_per_hour}, panic_risk_confirmed, ack_required, evaluation_blocked, is_active, escalation{enabled,after_minutes,emails,mobiles}, notification{channels,emails,mobiles}, batch_id, created_at, updated_at, row_version`. Condition `value` is a **number in the request and a string in the response** (`199` → `"199"`).

### 3.5 ADAS lifecycle 📼 (QA rule id 833, deleted)
```
POST adas_rule_save.php
{"name":"QA_AUTO_ADAS_<ts>","priority":"Warning","app_enabled":true,"whatsapp_enabled":false,"email_enabled":false,
 "is_active":false,"delivery_mode":"realtime","cooldown_minutes":15,"schedule":null,"max_alerts_per_hour":null,
 "escalation":null,"ack_required":false,"vehicle_ids":[81166],"alert_master_ids":[52]}
→ 200 {"message":"ADAS rules saved","data":[{"rule_id":833,"adas_rule_id":833,"name":"...","alert_master_id":52,"alarm_id":676,
   "alarm_name":"Tyre Pressure","category":"Device","priority":"Warning","severity":"medium","app_enabled":true,...,
   "created_at":"2026-11-20 05:41:22","updated_at":"2026-11-20 05:41:22","adas_rule_ids":[833],"alert_master_ids":[52],
   "alarms":[...],"vehicles":[{"adas_rule_id":833,"vehicle_id":81166,"veh_reg":"<unit>","device_imei":"<imei>"}]}],
   "meta":{"created":1,"updated":0,"total":1,"note":null}}
POST adas_rule_update.php  (same body + "adas_rule_ids":[833], cooldown 20) → 200 "ADAS alert updated", updated_at changes
POST adas_rule_status.php  {"adas_rule_ids":[833],"is_active":true}  → 200 {"data":{"adas_rule_id":833,"adas_rule_ids":[833],"not_found":[],"is_active":true}}
POST adas_rule_delete.php  {"adas_rule_ids":[833]} → 200 {"data":{"deleted":1,"deleted_ids":[833],"not_found":[],"alerts_affected":0}}
```
Save returns **200** (not 201) and is an **upsert**: `meta.created/updated` report which. One call creates one rule **per alarm x unit**.

### 3.6 CAN lifecycle 📼 (QA rule id 100, deleted) and lookups 🟢
```
POST can_rule_save.php
{"name":"QA_AUTO_CAN_<ts>","severity":"medium","notification":{"channels":["app"],"emails":[],"mobiles":[]},"is_active":false,
 "cooldown_minutes":15,"max_alerts_per_hour":null,"schedule":null,"escalation":null,"ack_required":false,
 "conditions":[{"metric_code":"T2B_Ambient_Temperature","min":null,"max":9999}],"protocol_code":"207bcs R2","vehicle_ids":[<vehicle_id>]}
→ 200 "CAN rules saved"; data[] one object per unit: can_rule_id, alert_group_id (GUID), "mode":"RANGE", created_at, "updated_at":null
POST can_rule_update.php (body + "can_rule_id":100) → 200 "CAN rule updated"
POST can_rule_status.php {"can_rule_id":100,"is_active":true} → 200 {"data":{"can_rule_id":100,"is_active":true}}
POST can_rule_delete.php {"can_rule_ids":[100]} → 200 {"data":{"deleted":1,"deleted_ids":[100],"not_found":[]}}

POST can_protocols.php {}  → {"protocol_id":7,"protocol_code":"207bcs R2","protocol_name":"207 Photon R2","protocol_type":"CAN","manufacturer":"Photon","vehicle_count":1}
POST can_protocol_metrics.php {"protocol_code":"207bcs R2"} → {"metric_code":"T2B_Ambient_Temperature","label":"T2B Ambient Temperature","unit":"°C","data_type":"float","is_alert":false,"normal_min":null,"normal_max":null,"display_group":"Temperature"} ... meta.total 76
POST can_protocol_vehicles.php {"protocol_code":"207bcs R2"} → {"vehicle_id":<id>,"veh_reg":"<imei>","imei":"<imei>","metric_count":65,"last_data_at":"2026-11-20 15:57:56"}
```
A High-only limit (`min:null,max:N`) is returned as `"mode":"RANGE"` (D17).

### 3.7 Lookup samples 🟢
```
alert_types        {"id":1,"type_key":"ac","name":"AC Alert","category":"fleet","default_severity":"medium","default_match_mode":"ALL","supports_match_mode_toggle":0,"sustained_duration_offered":1,"supports_threshold_bands":0,"bands_are_range":0,"is_safety_gated":0,"hide_noise_controls":0,"has_computed_readout":0,"has_direction_dependency":0,"is_bulk_catalog_type":0,"is_resolvable":0,"source":"alert_type"}
alert_type_conditions {"condition_id":32,"condition_key":"humidity","label":"Humidity","value_kind":"range","unit":"%","min":".0000","max":"100.0000","operators":[{"key":">","label":">"},...],"is_primary":true,"evaluator_supported":false,"evaluator_status":"NOT_IMPLEMENTED"}
severities         {"id":1,"severity_key":"low","label":"Low","rank":1,"color_hex":null}
notification_channels {"id":1,"channel_key":"app","label":"App","requires_recipient":0}
vehicle_groups     {"group_id":166,"name":"test","vehicle_count":51,"compatible_categories":["fleet"]}
eligible_vehicles  {"vehicle_id":128215,"veh_reg":"B123456","eligible":true,"capabilities":{"is_can":false,"is_bms":false,"is_mdvr":true},"compatible_categories":["fleet","adas"]}
adas_catalogue     {"alert_master_id":1,"alarm_id":421,"alarm_name":"Impacting Pedestrians Start","category":"ADAS","default_priority":"Critical","default_severity":"critical","default_whatsapp":true,"default_email":true,"description":null,"sort_order":10}  meta{total:53,categories{...}}
```
Typing quirks: `alert_type_conditions.min/max` are **strings** (`".0000"`); `alert_types` flags are **integers 0/1** while rules use booleans; `alert_types.id` is **null** for ADAS catalogue entries (`alert_master_id` is used instead).

---

## 4. Validation results

IDs in brackets map to `Trackofy_Advanced_Alerts_Test_Cases.csv`.

### 4.1 Status codes and authentication  [API-001..003, ACK-005, NF-007]
| Check | Result |
|---|---|
| No `Authorization` header, all 33 endpoints (POST `{}`) | **33/33 → 401** |
| Garbage Bearer token, all 33 | **33/33 → 401** |
| `GET` with a valid token, all 33 | **33/33 → 405** |
| Valid token, empty body, list/lookup/analytics endpoints | 200 with defaults |
| Valid token, empty body, detail/`alert_type_conditions`/`can_protocol_*` | **422** (required id) |
| Non-existent rule id (`alert_rule_detail`, `adas_rule_detail`, `can_rule_detail`) | **404** with a specific message |

Authentication is applied **before** validation on every endpoint: **Pass**.

### 4.2 Schema, types and nulls  [API-004, API-015]
| Object | Findings |
|---|---|
| Event (22 fields) | Always present: `event_id,source,log_id,type,severity,vehicle_id,veh_reg,message,occurred_at,lat,lng,evidence_snapshot_urls,is_read,ack_required,is_ack,is_resolved,can_resolve,show_resolve`. **Nullable:** `evidence_snapshot_url`, `evidence_video_url`, `acked_at`, `delivery` (null for CAN) |
| Analytics | All counters integers; arrays of `{key,count}` / `{label,count}`; `window` has dates |
| Fleet rule | Nullable: `vehicle_group_id/name`, `batch_id`, `throttling.interval_minutes`, `throttling.max_alerts_per_hour`, condition `value/value2/meta`. `row_version` string |
| CAN rule | Nullable: `updated_at` (null until edited), `schedule`, `escalation.after_minutes`, condition `min`/`max` |
| Mixed list | `alert_rules_list` rows differ by family; many keys exist only for some rows (`can_rule_id`, `alert_group_id`, `row_version`, ...) |
| Type inconsistencies | `alert_rule_id` string (create) vs int; condition `value` number→string; condition `min/max` string in lookup but number in rule; flags 0/1 vs boolean |

### 4.3 Response time (8 sequential samples, ms)  [API-008, NF-001]
| Endpoint | min | median | p95 |
|---|---|---|---|
| `alert_analytics` (30 days) | 509 | **712** | **1026** |
| `alert_events_list` (100 rows) | 112 | 133 | 186 |
| `alert_rules_list` | 121 | 155 | 286 |
| `alert_types` | 98 | 114 | 139 |
| `adas_catalogue` | 92 | 103 | 117 |
| `alert_rules_eligible_vehicles` | 87 | 98 | 114 |
| `can_protocols` | 101 | 107 | 127 |

All below 1.1 s. Analytics is **5-7x slower** than the others (expected for aggregation). No SLA exists (Q).

### 4.4 Pagination  [API-005, INV-008]
| Check | Events | Rules list |
|---|---|---|
| Integrity | 935 rows over 10 pages, **935 unique ids**, `meta.total` = 935, newest first | `meta.total` correct |
| `page_size` 0 / -1 | **422** `out_of_range` ("must be 1-100") | **silently clamped to 1** |
| `page_size` 1000 / 100000 | **422** | **silently clamped to 100** |
| `page_size` `"abc"` | **422** with code `out_of_range` | -- |
| `page_size` `null` / 1.5 | 200 (default 25 / coerced to 1) | -- |
| `page` 0, -1, `"x"` | 200, **silently coerced to 1** | page 0 → 1 |
| `page` beyond range | 200, empty `data`, `meta.total` = **0** (wrong; real total is not returned) | 200, empty `data`, correct total |

The two list endpoints validate paging **differently** (D17).

### 4.5 Filtering and sorting  [API-006, API-007, FEED-035]
**Events** 🟢 (baseline 935 events / 30 days)
| Param | Effect |
|---|---|
| `occurred_after` future / date-only / with `Z` | 0 / honoured / honoured; non-date → **422** `invalid_format` |
| `severity:"critical"` | honoured (16) -- **undocumented** |
| `source:"adas"` | honoured (910) -- undocumented |
| `is_ack:false` | honoured (924) -- undocumented |
| `vehicle_id` | honoured (an unknown unit returned 0) -- undocumented |
| `search:"Tyre"` | returned 0 -- probably honoured, but not verified with a term that matches |
| `status`, `alert_type_id` | **silently ignored** (total unchanged, no error) |
| `sort`, `order` | no observable effect on the total; ordering not verified |

The UI applies filters and search **in the browser** and stops at 500 rows (D4) although the API can filter server-side. Unknown parameters are ignored without any error (relevant to mass-assignment testing).

**Rules list** 🟢
| Param | Effect |
|---|---|
| `search` | case-insensitive substring; **`%` matches every row** (wildcard not escaped, D21); `'` handled safely |
| `category` | `fleet\|adas` honoured; invalid → **422** `invalid_enum` (message lists `fleet, bms, can or adas`) |
| `severity` | honoured; **invalid value → 200, empty** (no validation, unlike `category`) |
| `is_active` | honoured; `"yes"` coerced to true (no type validation) |
| sorting | no sort parameter is honoured; order is newest rule id first |

### 4.6 Error handling  [ACK-003/004, API-009, API-013]
| Input | Endpoint | Result |
|---|---|---|
| Invalid / unknown id | `alert_event_ack` | 422 `required` for **everything**, including non-existent id (**not 404**) |
| Non-existent id | `alert_rule_detail`, `adas_rule_detail`, `can_rule_detail` | **404** "... not found" -- inconsistent with ack |
| `alert_rule_id: "abc"` / 0 / -1 / 2^63 / null | `alert_rule_detail` | 422 `required` ("is required" although the value was supplied) |
| `days`/`top` out of range or non-numeric | `alert_analytics` | 422 `out_of_range` for **all** (incl. `null`, `"x"`) |
| Non-JSON text, form-encoded, `[]`, `null`, no content-type, truncated JSON | `alert_analytics` | **200 with default data** (body ignored) |
| Malformed JSON | `alert_event_ack` 📼 | 422 |
| Server errors (5xx) | all | none observed |

Parsing is lenient on read endpoints and strict on ack: inconsistent (D17).

### 4.7 UI-vs-API consistency  [ANA-*, FEED-*, LIST-*, INV-*]
| Check | Result |
|---|---|
| Analytics total vs `alert_events_list` total, same window (ADAS acct) | 7d 300=300, 14d 300=300, 30d 935=935 ✅ |
| Trend sum = total (ADAS) | ✅ 300/935 |
| `by_severity` sum and `by_source` sum = total | ✅ (CAN acct 1324 = 1324) |
| Feed row vs API fields (category, unit, type, severity, status, time) | ✅ 2026-11-20 (events 9304, 13684) |
| **Feed/panel time vs API** | ✅ **now consistent** (D1 no longer reproduces) |
| Alert List rows vs `alert_rules_list` (Phase 1, all 8 rules) | ✅ |
| Export CSV vs API (Phase 1, 7 days: 279 rows) | ✅ (delivery columns not exported, D11) |
| CAN account: trend sum vs total | ❌ **1320 vs 1324** (D20) |
| CAN account: Feed "Today" vs Analytics `today` | ❌ **136 vs 132** (D20) |
| ADAS events: delivery flags vs state | ❌ 719 of 910 have `email:true` with `state:"SKIPPED"` (D3) |

### 4.8 CRUD behaviour  [API-010..013]
| Family | Create | Read | Update | Toggle | Delete | Concurrency |
|---|---|---|---|---|---|---|
| Fleet | 201, id string | ✅ equals input | ✅ new `row_version` | ✅ rotates version | ✅ needs `row_version` | **`row_version` required** (stale-write rejection ⬜ not yet tested) |
| ADAS | 200 upsert, N x M | ✅ | ✅ | ✅ array of ids | ✅ array, `alerts_affected` | **none** (last write wins) |
| CAN | 200, one per unit | ✅ | ✅ | ✅ | ✅ array | **none** |

### 4.9 Authorisation and isolation  [SEC-001..004]
| Check | Result |
|---|---|
| ADAS token reads 5 rule ids belonging to the CAN account (`can_rule_detail` x3, `alert_rule_detail` x2) | **404 "not found", no data** ✅ (read isolation holds for these ids; not proof for all) |
| Role/permission checks, **dummy sub-user with only Home + Tracking** (created in Administrator, deleted afterwards) | UI: all four Advanced Alerts routes redirect to `/home` (control account does not) ✅. **API: the dummy's own token gets 200 from analytics, events, rules list, eligible units and ADAS catalogue ❌ (D24)**. Unit scope is enforced (dummy sees 0 rules / 0 units; control account 2 / 10) ✅ |
| Token storage | Bearer token is in `localStorage` key `token` (D25) |
| Mutating cross-account (update/delete/ack) | ⬜ intentionally not run in this phase |
| CORS preflight with foreign `Origin` | 204, **no `Access-Control-Allow-Origin` returned** for the foreign origin ✅; `Allow-Credentials: true`, methods list includes PUT/DELETE (unused) |
| Response headers | `server: nginx/1.29.0.1 SnowDrop`, `x-powered-by: PHP/8.3.36` disclosed (D22); `x-content-type-options: nosniff`; **no** HSTS, cache-control, CSP |

### 4.10 Business behaviour proven through the API (read-only, live events)
| Behaviour | Evidence |
|---|---|
| **The rule engine is live for Fleet rules** | Rule `test-speed` (Speed `>` 30 on one unit) produced 16 "Speed Alert" events, each with a reported speed of 31-53 km/h against limit 30. 5 Ignition and 4 Main Power events also exist |
| **Cooldown suppresses the notification, not the event** | Speed rule, cooldown 15 min: all 9 SKIPPED Speed events came 1.7-12.4 min after the last SENT; every Speed SENT came >= 15.1 min after the previous Speed SENT. SKIPPED events show `email:false`, SENT show `email:true` |
| **Cooldown is per rule/type, not per unit** | A Speed event was SENT 5.1 min after an Ignition SENT on the same unit (event 9304 after 9284), and Ignition 0.3 min after Main Power |
| `delivery.state` values | `SENT` (16), `SKIPPED` (919); no `FAILED`/`PENDING` seen |
| `evaluator_supported:false` is **stale** | Metadata says NOT_IMPLEMENTED for all 62 Fleet/CAN conditions while those events are produced (D14 revised) |
| CAN events carry no delivery object | `delivery:null` on every CAN event inspected |

---

## 5. Findings from this phase

| ID | Finding | Evidence | Proposed severity | Status |
|---|---|---|---|---|
| **D1** | Feed table time vs panel time (+5:30) | Re-tested 2026-11-20: table = panel = message = API for events 9304 and 13684; API now sends `+05:30` | -- | **No longer reproduces** (backend changed); keep regression test |
| **D3 (narrowed)** | Delivery cells show "Yes" for email although nothing was sent | Fleet: flags are accurate. **ADAS: 719/910 events `email:true` with state `SKIPPED`** | Medium | Confirmed for ADAS |
| **D13 (refined)** | Timestamps use different formats/zones | `occurred_at` has `+05:30`; `acked_at`, rule `created_at`, `last_data_at` have none; ADAS `created_at` looked like UTC | Medium | Confirmed |
| **D14 (revised)** | `evaluator_supported:false / NOT_IMPLEMENTED` for all 62 Fleet/CAN conditions | Fleet events are produced live (see 4.10) → flag is **stale/misleading** | Medium | Confirmed as metadata defect; engine question for CAN still open |
| **D20 (new)** | **Future-dated events** | CAN account: 4 events dated 2070/2080 (device clock). They sort first, are counted in Analytics total (1324) but not in trend (1320), and add 4 to Feed "Today" (136 vs 132) | High | Confirmed |
| **D21 (new)** | Rule search treats `%` as a wildcard | `search:"%"` returned all 8 rules | Low | Confirmed |
| **D22 (new)** | Server and PHP version disclosed; no HSTS/cache-control | Response headers | Low | Confirmed |
| **D24 (new)** | Alert APIs accept a token whose user has no Advanced Alerts/Settings access (reads) | dummy sub-user test, §4.9 | High | Confirmed for reads; writes untested |
| **D25 (new)** | Bearer token in `localStorage` | key `token` | Medium | Confirmed |
| **D26 (new)** | `alert_rule_create` accepts speed values 0, 201, -5 (UI range 1-200) | automated create-validation test; records deleted | Medium | Confirmed |
| **D27 (new)** | `alert_rule_create` accepts a 133-character name (UI limit 120) | automated test | Low | Confirmed |
| **D17 (extended)** | Inconsistent validation: page/page_size handling differs between endpoints; unknown filters silently ignored; `severity` invalid → 200 but `category` invalid → 422; misleading codes (`out_of_range` for `"abc"`, `required` for supplied ids); lenient JSON parsing on analytics | §4.4-4.6 | Low | Confirmed |
| **D23 (new)** | Feed filters in the browser and caps at 500 although the API supports `severity`, `source`, `is_ack`, `vehicle_id` | §4.5 | Medium | Root cause hint for D4 |

Still unchanged from earlier phases: D2 (relative time, needs re-check), D4-D12, D15, D16, D18, D19.

---

## 6. Environment changes observed (read before re-running anything)

The staging environment is **shared and changing**. During this engagement:
- Event timestamps gained a `+05:30` offset between 2026-11-19 and 2026-11-20 (backend change).
- Unit **B123459** produces new Speed/Ignition/Main Power events several times per hour (source unknown: real device or the team's simulator).
- The CAN account's rule list changed by someone else: a rule `can test` (id 101, created 2026-11-20 15:10 IST) now exists and the account holds **5 rules, not the 6 recorded earlier**. None of this phase's calls modified anything.
- Counts such as 279 / 914 / 300 / 935 were true at the moment measured. Compare UI and API **within the same minute**.

## 7. Not captured / open

| Item | Why |
|---|---|
| `alert_event_resolve` success payload | no resolvable event and no approval |
| Geofence list endpoint and operator lists | read-only but not yet enumerated |
| Evidence (snapshot/video) URLs and viewer | read-only, not yet exercised |
| `row_version` stale-write response | needs a QA Fleet rule (Phase 5) |
| Full response of Fleet create validation errors | would create records |
| BMS endpoints/data | no BMS unit on either account |
| Rate limiting | no 429 observed; load testing is out of scope |

## 8. Test-automation notes (feed into Phase 6)

- Use Playwright `APIRequestContext` (no `requests` package in the venv); capture the token in memory from the SPA login, never persist it.
- The event stream gives **read-only invariant tests** that need no data creation (CSV `INV-001..010`).
- Compare UI and API in the same minute and use tolerant windows around midnight.
- Panel locator: `get_by_role("complementary", name="Alert details")` (the page also has a "Settings navigation" complementary, so an unnamed locator is ambiguous).
- Rule-modifying tests must create `QA_AUTO_*` rules, App only, disabled, delete by captured id+name, and never touch pre-existing `test-*` rules.


---

## 9. Addendum 2026-11-23 -- latency of `alert_events_list` and a new ADAS rule

**Latency (8 sequential samples each, same minute):**

| Call | Median | Max |
|---|---|---|
| `alert_events_list` page_size 100, **no** `occurred_after` | **1,238 ms** | 2,625 ms |
| same, `occurred_after` 30 days ago | 176 ms | 231 ms |
| same, `occurred_after` 7 days ago | 181 ms | 253 ms |
| same, `occurred_after` 2026-01-01 | 215 ms | 282 ms |
| `alert_analytics` 30 days | 247 ms | 339 ms |
| `alert_rules_list` | 158 ms | 391 ms |
| `alert_types`, `adas_catalogue`, `severities` | 95-101 ms | 119 ms |

The unfiltered events call is about **7x slower** than any dated call and has grown (about 460 ms on 2026-11-21, about 1,240 ms on 2026-11-23, while dated calls stay flat). The Feed always sends a date, so users do not see it; the API default does. **Candidate P1, unconfirmed, not raised.** The Phase 4 table (events median 133 ms) was measured with a dated call.

**New ADAS rule on the ADAS account:** `alert_rules_list` now also returns an `adas` row (id 862, name "adas", 53 alarms, unit B123459, created 2026-11-21 17:54 IST by someone else). Consequences for automation: rows of the list have different id keys per family (`alert_rule_id`, `adas_rule_id`, `can_rule_id`), and the ADAS CRUD tests now skip because an ADAS save is an upsert and the pair alarm 52 x unit B123459 is already covered.

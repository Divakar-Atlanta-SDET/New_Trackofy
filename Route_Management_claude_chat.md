
Explore this new Route Management module and give me a clear explanation of this module based on your understanding

I went through the Route Management module on staging without saving or changing anything. I opened every view, modal and dropdown, and cancelled out of each one.

What the module is for
Route Management (under Settings → Modules) is where you define your fleet’s planned routes once and reuse them. A route has a start point, an end point, ordered stops in between, a distance, travel time and time spent at stops, and the vehicles (units) that run it. It sits next to Trip Management in the menu, so routes look like the templates that trips are planned from.

1. Route list (main screen)
Columns: Sr No, Route Name, Origin, Destination, Distance, Duration, Stops, Status, Actions. Staging has one live route (“[LIVE TEST] Dwarka to Paschim Vihar”: 26.2 km, 1h 17m, 3 stops, Active).
Toolbar: Refresh, Activity types, Add Route, a search box, rows per page (5/10/20/50) with paging, and export to Excel, CSV, PDF, Print and Copy.
Archived routes: these are hidden by default. A “4 archived hidden” chip shows them, and the Filter has a Status option (“All incl. archived” and others).
Row actions: an active/inactive toggle, and buttons to show on map, assign units, view details, edit and archive.
2. Row actions in detail
Show route on map: a Google Maps preview with the origin (A), numbered stops (1, 2, 3), the destination (B) and the road path drawn between them.
Assign units: a “Manage Route Units” dialog. You pick vehicles from a multi-select, and nothing is saved until you click Save. The test route currently has 0 units.
Route Details (a side drawer you can resize), with four sections:
Route information: name, type, status, revision number with a History link (so routes are versioned), created date, and a time budget (Distance, Travel time, Stop time, Planned total). For the test route: 1h 17m driving + 35 min at stops = 1h 52m planned.
Journey details: origin and destination with their latitude/longitude.
Stops: the stops in order, each with an activity type, dwell time and coordinates.
Route segments: distance and travel time for each leg (origin → stop 1 → … → destination). These are saved with the route, not recalculated each time.
Deactivate / Archive: also available from the drawer. Archiving looks like a soft delete, since archived routes can still be shown.
3. Add / Edit Route (“Route Setup”)
The form is on the left and a live map is on the right (you can hide the map).

Route details: Route name (required), Route code (e.g. DEL-001), and Vehicle type (required). The vehicle type options are Car/Van (uses map timing), Light commercial (up to 3.5 t), Heavy goods vehicle/truck, Governed/tanker/hazardous, Bus/staff transport, and Custom.
Route path:
Origin and destination: search for a place, pick it on the map, or type latitude/longitude.
Options for each point: activity type, dwell time, contact, phone, reference, and a “Proof required here” checkbox. Stop documents can only be attached after the route is saved.
Building the path: Add stop, Stop on map, Optimize (reorders the stops) and Preview route (calculates the path). A counter shows “X stops · Y vias”, so it seems to tell apart real stops from via-points that only shape the path.
Routing preferences (all optional):
Road types: toll roads, highways and ferries. Ferries are avoided by default, and changing these needs a fresh preview.
Speed and timing: presets that change only the ETA.
Toll cost: Not priced, or a Manual toll estimate. “From toll API” is shown as not configured yet.
Route summary: live totals for distance, travel time, stop time and planned total.
The footer has Cancel, Reset and Save. Save stays disabled until the required fields are filled in.

4. Activity types (master data for stops)
This list defines what can happen at a stop, with a default dwell time for each:

Built-in (system) types, read-only: Service 15, Loading 20, Unloading 20, Pickup 10, Delivery 10, Halt 5, Refreshment 15, Custom 10, Fuel 15, Rest 45, Border 60, Weighbridge 10, Inspection 20 (minutes).
Your own types: you can add them with a code, a name and a default dwell time.
When you pick an activity for a stop, its dwell time feeds into the route’s stop time and planned total.

How it fits together
Activity types (with dwell times) → stops on a route → road and vehicle settings decide the path and ETA → saved segments plus the time budget → units assigned → presumably used by trips and tracking to compare planned against actual.

Things worth checking (possible issues)
Junk test data: there’s a custom activity type called “F43543vdfgbdfd” with a 0-minute dwell time. It’s probably leftover test data, and it shows that the form allows 0 minutes and has no rules on what the code can contain.
Activity shows “N/A”: the test route’s stops all say “Activity: N/A” but still have dwell times of 15, 10 and 10 minutes. Either activity is optional or it isn’t being saved.
Vehicle on map but 0 units: the map preview showed a vehicle marker (IMEI-style label) next to the route, but the route has 0 units assigned. Worth finding out what that marker is.
Layout after closing the drawer: once I’d closed the Route Details drawer, the list stayed narrow with a horizontal scrollbar instead of going back to full width. This could be a layout bug.
Route type is “N/A”: but the form has no Route type field I could find. Either the field is missing or that label is leftover.
Speed and timing is empty: this section showed no controls before a vehicle type was chosen. It may only fill in after you pick one.
now perform exploratory testing on this Route Management module and recommend what should be added for automation testing and what should be left for manual verification

For exploratory testing of Route Management on staging, can I create, edit, archive and assign units to test records? Anything I create would be clearly labelled (e.g. "[QA-EXPLORE] ...") and archived at the end.
Yes, create & clean up (Recommended)
The route list changed while I was testing: the “[LIVE TEST] Dwarka” route and the archived chip are gone, leaving only “Delhi to Noida,” so the earlier empty results may not have been a search bug. I’m retesting search against the current data.

Dwell validation works (0–1440, inline message), and there’s an “Unsaved changes” indicator. Checking the lat/lng values I typed:

Name max 200 chars, code max 40, but Contact/Phone/Reference have no length limit. Now Reset with unsaved changes:

Unit removed. Now testing route-code uniqueness by editing the QA route’s code to the existing DEL-NOIDA-001:

Duplicate route codes are allowed: two routes now share DEL-NOIDA-001. Reverting mine right away:

Test 1: empty submit. Test 2: duplicate system code SERVICE. Test 3: dwell 99999.

Batch — 11 actions
Code auto-uppercases; dwell > 1440 is rejected inline. Now submitting the duplicate code SERVICE with a valid dwell:

I tested Route Management on staging as user tarun_01. I created and edited a test route, assigned and removed a unit, added a custom activity type, and archived the route. I found 5 high-severity bugs; the worst is that editing a route can save without its vehicle type.

Clean-up:

My test route (“QAEXPLORE CP to India Gate”, code QA-EXP-001) is archived and has no units.
I briefly gave it the code DEL-NOIDA-001, then set it back.
The test activity type QA_EXPLORE_1 is still there. Custom activity types have no delete option in the UI, so it needs removing on the backend.
The shared staging data changed while I tested. The “[LIVE TEST] Dwarka…” route, the 4 archived routes and the junk activity type all disappeared during my session. Others are changing this data, so automated tests need their own data. Also, the staging page sends its requests to beta2.trackofy.com, not a staging server. Check whether that’s intended.

Bugs found
High

Edit doesn’t load the vehicle type. I saved the route as “Heavy goods vehicle”, but the Edit form opens with Vehicle type blank. It still saves, so required-field checks are skipped on edit.
Duplicate route codes are accepted. Two routes held DEL-NOIDA-001 at the same time.
Archiving can’t be undone by this role. This user can archive but can’t deactivate or restore (“You don’t have permission to change route status”). The confirmation is titled “Delete confirmation” and says “cannot be undone”, but a “Restore route as inactive” button exists for others.
The route name silently drops characters. Typing [QA-EXPLORE] saved as QAEXPLORE with no message. Existing routes do contain brackets, so the UI and the server follow different rules.
The activity type name is ignored. I entered “<b>QA</b> Explore”; the list shows “Qa Explore 1”, built from the code.
Medium

Raw text keys show instead of real wording:
Stop activity in route details: rm.activity.loading
Archive success message: route_status_changed
Search doesn’t escape wildcards. % and _ return every route, so search text reaches the database LIKE unescaped. Worth checking how the backend builds that query.
The list and details disagree on travel time: 14m in the list, 15 min in details (10 + 5 per leg).
The status filter closes when you click an option with the mouse, without applying it. The keyboard works.
A missing stop activity is only reported in a toast at Save. The field isn’t marked required or highlighted.
Phone accepts abc!@#12. Contact, Phone and Reference have no length limit.
Unit assignment gaps:
The saved From/To schedule can’t be seen or edited afterwards.
18:00 → 09:00 is accepted silently; needs a product decision on overnight shifts.
Units show only as IMEI numbers, with no vehicle name or plate.
Revision history only says “edited”, with no record of what changed.
Low / UX

Page layout: after closing a drawer, dialog or the filter, the page stays scrolled sideways and clipped, with an empty area on the right.
Map: shows two sets of markers (Google’s A/B/C and the app’s S/1/D).
Place search: suggestions aren’t limited to India (Pakistan results appear).
Coordinates:
They show unrounded, e.g. 77.21772159999999.
“Remove pin” appears even for invalid coordinates (95, 200).
Form behaviour:
Reset clears the form with no confirmation.
Save stays enabled while the footer says “route needs recreating”. The server recalculates on save, so this is only confusing.
Activity types form: the “code already exists” error stays after the code is changed, and “Activity name is required” shows straight after a successful create.
Buttons this user can’t use look enabled (e.g. Deactivate); only a tooltip explains.
Browser console: an uncaught AbortError is logged on every search keystroke.
Worked correctly:

Field checks: dwell time (0–1440), latitude/longitude ranges, required name and vehicle on create, activity code format, duplicate activity codes.
Saving and history: Save is blocked until the route is previewed, the server recalculates on save (the heavy-vehicle preset added 20%), and the revision number goes up on edit.
Units: assigning and removing them is kept after saving.
Search: ignores case, trims spaces, and matches code and origin.
Unsaved changes: an indicator appears.
What to automate
API tests (highest value). Almost everything goes through one endpoint, route_trip_api.php, so these are fast and stable:

Full route lifecycle: create, read, edit (check every field is kept, including vehicle type), revision number, archive, restore.
Field rule matrix:
Required fields and lengths (name 200, code 40).
Latitude/longitude ranges, dwell 0–1440, code pattern, phone format.
Duplicate route codes and activity codes, special characters.
Calculations: planned total = travel + stop time; leg totals = route totals; vehicle presets (+20%, 60 km/h cap). Stub or freeze the Google distances so results don’t change between runs.
Permissions per role: edit, archive, restore, status change, assign units. This would have caught bug 3.
Search and filter: case, spaces, code and origin matching, escaping of % and _, status filters, archived counts, paging.
Unit assignment: assign, remove, schedule saved; archived routes block assignment.
Activity types: create, duplicate rejected, system types read-only, the new type appears in the stop dropdown with its default dwell.
UI tests (small smoke set, e.g. Playwright):

Create a route by typing latitude/longitude (avoids flaky place search), preview, save, check the list row.
Edit loads every saved field (a regression test for bug 1).
Save is disabled before preview; the unsaved-changes indicator appears.
Search, the filter panel, and the archived chip.
Download the Excel/CSV/PDF exports and check columns and row counts.
Scan every screen for raw text keys (text like rm.xxx.yyy or snake_case messages).
Fail the run on uncaught console errors.
What to keep manual
Map checks: the drawn path follows real roads; markers, pick-on-map, dragging, Hybrid view.
Judgement calls: whether place suggestions are relevant, whether Optimize picks a sensible stop order, whether ETA presets are realistic (needs operations to sign off).
Look and layout: PDF and print appearance, the layout-switcher modes, the resizable drawer, the clipping bug, narrow screens.
Accessibility: keyboard use, screen readers, focus order, contrast.
Wording and UX: permission messages, confirmation dialogs.
Concurrency: two users editing the same route, and how that shows in revisions.
Stop document uploads, and the effect on Trip Management and live tracking: test these manually until those flows settle, then automate.
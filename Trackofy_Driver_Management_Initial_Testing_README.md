# Trackofy v6 -- Driver Management Module

## Initial Testing README

**Document purpose:** Initial module understanding, exploratory testing
guide, and test-planning baseline\
**Application:** Trackofy v6 -- Staging\
**Module:** Driver Management\
**Prepared from:** User-provided staging screenshots and accompanying
feature description\
**Status:** Initial assessment -- business rules and several behaviours
require verification

------------------------------------------------------------------------

## 1. Module overview

Driver Management is used to maintain driver profiles and
driving-licence records, associate drivers with vehicles, manage driver
status, configure driver-related rules, and review or manage driving
sessions.

Based on the supplied screenshots and description, the module has three
main functional areas:

1.  **Driver Management** -- create and maintain driver profiles,
    licence information, vehicle assignment, and driver status.
2.  **Driver Sessions** -- view driving sessions, identify who is
    driving a vehicle, and start sessions manually.
3.  **Driver Performance** -- configure driver-performance profiles and
    review driver performance. The supplied performance screenshot shows
    eligibility settings, event rules, scoring weights, and score bands.

A **Configuration** screen is also available from the Driver Management
page. It contains fleet-wide licence, assignment, session, and
driver-attribution settings.

This README is an initial testing reference. It describes what is
visible in the supplied screenshots; it does not assume undocumented
backend rules.

------------------------------------------------------------------------

## 2. Module navigation and main screen

The Driver Management page shows:

-   Driver count.
-   Sessions button.
-   Performance button.
-   Configuration button.
-   Add Driver button.
-   Rows-per-page selector and pagination.
-   Export controls.
-   Filter.
-   Search drivers.
-   Driver table.

The visible driver table columns are:

  Column          Description
  --------------- ---------------------------------------------------
  Driver          Driver name and driving-licence number
  Contact         Driver contact number
  Licence         Licence validity indicator and expiry date
  Assigned Unit   Vehicle/unit currently associated with the driver
  Status          Driver status, for example Active or Inactive
  Actions         Context menu for driver-related operations

The supplied example shows one driver, a licence marked **Valid**, an
expiry date, an assigned unit, and an **Inactive** status. These are
example record values, not default application behaviour.

### Driver row actions

The context menu shown in the screenshot contains:

-   **View Driver**
-   **Manage Vehicle**
-   **Change Status**
-   **Edit Driver**
-   **Remove Driver**

Initial testing should verify that each action opens the correct screen
or dialog, affects only the selected driver, and handles cancellation
and confirmation correctly.

------------------------------------------------------------------------

## 3. Add Driver -- profile and licence form

The Add Driver form is divided into two visible sections.

### 3.1 Driver Profile

  Field               Required?             Notes visible in the form
  ------------------- --------------------- ---------------------------
  Name                Yes                   Driver's name
  Mobile No           Yes                   Driver contact number
  Email               Not marked required   Email address
  Date of Birth       Yes                   Date picker is available
  Emergency Contact   Not marked required   Emergency contact number
  Address             Yes                   Multiline address field

### 3.2 Driving Licence

  Field                  Required?   Notes visible in the form
  ---------------------- ----------- ----------------------------
  DL Number              Yes         Driving-licence identifier
  DL Issue Date          Yes         Date picker is available
  DL Expiry Date         Yes         Date picker is available
  Driving Licence Copy   No          Optional document upload

The upload area accepts the following formats according to the UI:

-   PDF
-   JPG
-   PNG
-   WEBP

The displayed maximum file size is **5 MB**.

The form has **Cancel**, close, and **Add Driver** actions.

### Initial validation areas

Test at least the following:

-   Submit with all required fields empty.
-   Submit with one required field missing at a time.
-   Enter valid and invalid mobile numbers.
-   Enter valid and invalid email addresses.
-   Enter boundary and invalid dates of birth.
-   Enter issue date later than expiry date.
-   Enter an expiry date in the past.
-   Enter duplicate DL numbers.
-   Enter duplicate mobile numbers, if uniqueness is enforced.
-   Enter leading/trailing spaces and special characters.
-   Enter long values in text fields.
-   Upload each supported file type.
-   Upload an unsupported file type.
-   Upload a file larger than 5 MB.
-   Upload a zero-byte or corrupted file.
-   Cancel or close the form after entering data.
-   Submit the form once and double-click the Add Driver button.
-   Verify the created driver in the list and reopen the record.

Required-field and uniqueness rules should be confirmed against actual
application behaviour and product requirements.

------------------------------------------------------------------------

## 4. Driver actions and lifecycle

### 4.1 View Driver

Verify that the selected driver's profile and licence details are
displayed correctly. Compare the displayed values with those entered
during creation.

### 4.2 Manage Vehicle

Verify the vehicle-assignment workflow, including:

-   Available vehicle list.
-   Assigning a vehicle to a driver.
-   Changing an existing assignment.
-   Removing an assignment, if supported.
-   Handling a vehicle already assigned to another driver.
-   Assignment history, if available.
-   Permission and validation behaviour.

The screenshots show the Manage Vehicle action but do not show its form
or detailed business rules. Explore the actual staging workflow before
finalising expected results.

### 4.3 Change Status

Verify the available status options and how a status change affects:

-   Driver list status.
-   Driver availability for assignment.
-   Session creation or attribution.
-   Performance reporting.

The screenshot shows an Inactive driver, but the complete status
lifecycle is not established.

### 4.4 Edit Driver

Verify that existing profile and licence values are populated correctly,
editable fields can be changed, and saved changes persist after
reopening the driver.

### 4.5 Remove Driver

Check the confirmation behaviour and the effect of removal on vehicle
assignments, historical sessions, and performance records. Do not remove
shared or real driver records during initial testing.

------------------------------------------------------------------------

## 5. Driver Configuration

The Configuration screen is described as fleet-wide licence, assignment,
and session rules. It contains three visible sections.

### 5.1 Licence & Assignment

  ------------------------------------------------------------------------
  Setting                              Example shown Displayed range /
                                                     hint
  --------------------- ---------------------------- ---------------------
  Licence Warning Days                            30 0--365 days

  Licence Alert Days                          30,7,1 Example: 30,7,1

  Assignment Backdate                             48 0--720 hours
  Hours                                              

  Expired Licence                            Enabled Checkbox to include
  Alerts                                             expired licences in
                                                     licence alert
                                                     processing
  ------------------------------------------------------------------------

Initial testing:

-   Save valid values and reopen the configuration.
-   Test minimum and maximum values.
-   Test negative and above-maximum values.
-   Test blank values where allowed or disallowed.
-   Test malformed Licence Alert Days values, duplicates, spaces, and
    ordering.
-   Toggle Expired Licence Alerts and verify the saved state.
-   Check whether licence warning/alert behaviour follows the configured
    thresholds.
-   Verify whether assignment backdating is limited by the configured
    hours.

The exact interpretation of multiple Licence Alert Days values and the
resulting notification behaviour needs confirmation.

### 5.2 Driver Sessions

  ------------------------------------------------------------------------
  Setting                              Example shown Displayed range /
                                                     hint
  --------------------- ---------------------------- ---------------------
  Session Auto Start                         Enabled Automatically creates
                                                     driving sessions from
                                                     telemetry; manual
                                                     start and end remain
                                                     available

  Session End Grace                               10 0--240 minutes

  Movement Confirmation                           30 0--3600 seconds
  ------------------------------------------------------------------------

Initial testing:

-   Toggle Session Auto Start and verify persistence.
-   Verify whether telemetry creates sessions when auto-start is
    enabled.
-   Verify that manual start/end remain available as described.
-   Test minimum, maximum, zero, negative, and above-maximum values for
    Session End Grace.
-   Test minimum, maximum, zero, negative, and above-maximum values for
    Movement Confirmation.
-   Verify how the application handles short movement, intermittent
    movement, and stopped vehicles.
-   Confirm how session end grace affects automatic session closure.

The precise session-detection algorithm is not shown in the screenshots
and must be learned through controlled staging tests or confirmed with
the development team.

### 5.3 Driver Attribution

  -----------------------------------------------------------------------
  Setting                             Description shown
  ----------------------------------- -----------------------------------
  Use Assignment Fallback             Allows the system to use the
                                      default vehicle assignment for
                                      lower-confidence driver attribution
                                      when no actual driving session is
                                      available

  -----------------------------------------------------------------------

The UI also warns that assignment-based attribution does not confirm who
actually drove the vehicle and disabling fallback may leave some driving
activity unattributed.

Initial testing:

-   Enable and save Use Assignment Fallback.
-   Disable and save Use Assignment Fallback.
-   Verify the setting persists after reopening Configuration.
-   Compare driver attribution when an active session exists.
-   Compare attribution when no session exists but a default vehicle
    assignment is present.
-   Verify behaviour when neither a session nor a default assignment is
    available.

Do not assume assignment fallback is equivalent to confirmed
actual-driver identification.

------------------------------------------------------------------------

## 6. Driver Sessions

The Driver Sessions screen is intended to show who actually drove each
vehicle, independently of the default vehicle assignment.

The screenshot shows:

-   Session count.
-   **Who Is Driving?** action.
-   **Start Session** action.
-   Rows-per-page selector and pagination.
-   Driver filter.
-   Vehicle filter.
-   Status filter.
-   From and To date filters.
-   Refresh.
-   Session table.

### 6.1 Session table

Visible columns:

  -----------------------------------------------------------------------
  Column                              Description
  ----------------------------------- -----------------------------------
  Sr No                               Row number

  Driver                              Driver associated with the session

  Vehicle                             Vehicle/unit used

  Session Time                        Session date, start time, and end
                                      time

  Duration                            Calculated session duration

  Status                              Session state, for example CLOSED

  Source                              Source transition, for example
                                      Automatic → Automatic or Automatic
                                      → Manual

  Actions                             Session-level actions
  -----------------------------------------------------------------------

The supplied screenshot shows closed sessions with different durations
and source combinations. These are sample records only.

### 6.2 Session filters and list behaviour

Test:

-   Filter by individual driver.
-   Filter by vehicle.
-   Filter by session status.
-   Filter by From date.
-   Filter by To date.
-   Combine multiple filters.
-   Test date boundaries and invalid date ranges.
-   Clear filters and restore the full list.
-   Search or refresh, where supported.
-   Change rows per page.
-   Navigate pagination.
-   Verify session count and displayed records.
-   Verify duration calculation against start and end timestamps.
-   Verify sessions crossing midnight or spanning multiple dates.
-   Verify timezone consistency.

### 6.3 Start Session

The Start Session button should be explored in staging to identify the
required inputs and validation rules.

Initial checks should include:

-   Open the start-session workflow.
-   Identify required driver and vehicle fields.
-   Start a session with valid test data.
-   Attempt submission with required values missing.
-   Attempt to start a second session for the same driver or vehicle.
-   Verify whether active sessions are shown immediately.
-   Verify whether session source is recorded as Manual.
-   Verify the resulting session in the table.
-   Verify how a session is ended or closed.

The screenshots do not show the Start Session form or its complete
business rules. Do not assume the exact duplicate-session policy.

------------------------------------------------------------------------

## 7. Who Is Driving?

The **Who Is Driving?** interface supports looking up the driver of a
vehicle now or at a past time.

It contains two tabs:

### 7.1 Actual Driver (Sessions)

The UI description states that it shows the attributed driver. An active
session takes priority, followed by default assignment and current
legacy assignment data. Historical lookups use session and assignment
history only.

Visible fields:

-   Select Vehicle -- required.
-   Date -- optional.
-   Time -- optional.
-   Look Up button.
-   Close button.

The UI instructs users to leave Date and Time blank to look up the
current driver.

Initial testing:

-   Look up a vehicle with an active session.
-   Look up a vehicle without an active session.
-   Look up a vehicle with a default assignment.
-   Look up a vehicle with no known assignment or session.
-   Look up a past date and time.
-   Test date supplied without time.
-   Test time supplied without date.
-   Test invalid or future date/time values.
-   Submit without selecting a vehicle.
-   Verify the result identifies the correct driver and attribution
    source, if shown.

### 7.2 Default Assignment

The second tab shows the planned/default assigned driver, independent of
driving sessions.

It has the same visible inputs:

-   Select Vehicle -- required.
-   Date -- optional.
-   Time -- optional.
-   Look Up.
-   Close.

Initial testing:

-   Look up a vehicle with a current default assignment.
-   Look up a vehicle with no default assignment.
-   Look up historical assignment data.
-   Compare the result with the Actual Driver (Sessions) tab.
-   Verify that active sessions do not incorrectly change the
    default-assignment result.
-   Test invalid vehicle and date/time combinations.

**Important distinction:** Actual Driver and Default Assignment answer
different questions. A default assignment identifies the
planned/assigned driver; it does not independently prove who drove the
vehicle.

------------------------------------------------------------------------

## 8. Driver Performance

The Performance area is described as the place to check driver
performance and create driver-performance profiles.

The supplied screenshot shows a performance configuration/profile form
with three visible sections:

1.  Eligibility & Schedule
2.  Event Rules
3.  Score Bands

The exact performance dashboard, report columns, profile creation flow,
and calculation details should be explored in staging.

### 8.1 Eligibility & Schedule

Visible fields:

  Field               Description
  ------------------- -------------------------------------------------
  Effective From      Date from which the configuration is effective
  Min Distance (KM)   Minimum distance eligibility threshold
  Min Driving Hours   Minimum driving-hours eligibility threshold
  Change Reason       Description/reason for the configuration change

The UI states that both configured eligibility conditions must be met
before the driver's score is calculated.

Initial testing:

-   Save a valid effective date.
-   Test past, current, and future effective dates.
-   Test minimum distance and minimum driving hours.
-   Test zero, negative, decimal, and large values.
-   Verify eligibility when only the distance condition is met.
-   Verify eligibility when only the driving-hours condition is met.
-   Verify eligibility when both conditions are met.
-   Verify behaviour when neither condition is met.
-   Test blank and long Change Reason values.
-   Verify effective-date handling when a profile is changed.

### 8.2 Event Rules

The screenshot shows four event rules:

-   **Overspeed** -- telemetry rule; count per 100 KM.
-   **Excessive Idle** -- telemetry rule; duration per driving hour.
-   **Harsh Acceleration** -- device event; count per 100 KM.
-   **Harsh Braking** -- device event; count per 100 KM.

Each rule has an Enabled checkbox and configurable scoring fields. The
visible fields differ by rule.

  -----------------------------------------------------------------------
  Rule                                Visible configuration fields
  ----------------------------------- -----------------------------------
  Overspeed                           Trigger (km/h), Confirm (sec),
                                      Recovery (km/h), Recovery (sec),
                                      Margin Window, Forgivable Rate,
                                      Full-Penalty Rate, Weight %

  Excessive Idle                      Min Duration (sec), Recovery (sec),
                                      Margin Window, Forgivable Rate,
                                      Full-Penalty Rate, Weight %

  Harsh Acceleration                  Margin Window, Forgivable Rate,
                                      Full-Penalty Rate, Weight %

  Harsh Braking                       Margin Window, Forgivable Rate,
                                      Full-Penalty Rate, Weight %
  -----------------------------------------------------------------------

The screenshot shows example values and a weight indicator. Treat those
values as current screen examples, not approved business thresholds.

Initial testing:

-   Enable and disable each event rule.
-   Verify disabled rules are excluded from scoring.
-   Test field-level validation and allowed ranges.
-   Test zero, negative, decimal, and unusually large values where
    applicable.
-   Verify the relationship between trigger and confirmation values.
-   Verify recovery values and recovery time handling.
-   Verify Forgivable Rate and Full-Penalty Rate boundaries.
-   Verify Weight % validation.
-   Check whether enabled rule weights must total 100%.
-   Save and reopen the profile to verify persistence.
-   Verify whether changes affect only scores from the effective date
    onward.

The exact scoring formula and the interpretation of each field require
product/developer confirmation.

### 8.3 Score Bands

The screenshot shows four score bands with editable labels and
minimum/maximum values:

    Rating Example label                      Example minimum   Example maximum
  -------- -------------------------------- ----------------- -----------------
         1 Poor                                             0             49.99
         2 Fair                                            50             69.99
         3 Good                                            70             84.99
         4 Bad (as visible in screenshot)                  85               100

These are the values/labels visible in the supplied image. Confirm
whether the fourth label is intended to be **Bad** or another rating
before treating it as a requirement.

Initial testing:

-   Verify all score bands are displayed.
-   Test editing labels.
-   Test minimum and maximum boundaries.
-   Check that bands do not overlap.
-   Check that no score is left uncovered.
-   Test gaps, duplicate ranges, reversed ranges, negative values, and
    values above 100.
-   Verify scores exactly at 49.99, 50, 69.99, 70, 84.99, 85, and 100.
-   Save and reopen the configuration.
-   Verify the final rating assigned to a driver score.

------------------------------------------------------------------------

## 9. Initial end-to-end testing scenarios

Use dedicated QA drivers and QA units. Avoid modifying real driver
records or shared assignments.

### Scenario A -- Create and verify a driver

1.  Open Driver Management.
2.  Click Add Driver.
3.  Enter valid driver profile details.
4.  Enter valid driving-licence details.
5.  Upload a supported licence document.
6.  Submit the form.
7.  Verify the driver appears in the list.
8.  Open View Driver and compare saved details.
9.  Edit one or more fields and save.
10. Reopen the record and verify persistence.

### Scenario B -- Driver licence validity and configuration

1.  Open Configuration.
2.  Review Licence Warning Days and Licence Alert Days.
3.  Save valid test settings.
4.  Create or use QA driver records with different licence expiry dates.
5.  Verify how licence validity is represented.
6.  Verify warning/alert behaviour according to configured thresholds.
7.  Toggle Expired Licence Alerts and compare the resulting behaviour.

### Scenario C -- Vehicle assignment

1.  Select a QA driver.
2.  Open Manage Vehicle.
3.  Assign a QA vehicle.
4.  Verify the assignment in Driver Management.
5.  Check the vehicle's default assignment.
6.  Change or remove the assignment if the workflow supports it.
7.  Verify the resulting state in both relevant screens.

### Scenario D -- Manual driver session

1.  Open Sessions.
2.  Click Start Session.
3.  Select a QA driver and QA vehicle, if those are the fields provided.
4.  Start the session.
5.  Verify the active session appears.
6.  Use Who Is Driving? and select the same vehicle.
7.  Verify the Actual Driver result.
8.  End/close the session using the supported workflow.
9.  Verify final status and duration.

### Scenario E -- Actual Driver versus Default Assignment

1.  Assign a default driver to a QA vehicle.
2.  Start a session with a different QA driver if the system permits it.
3.  Open Who Is Driving?
4.  Check the Actual Driver (Sessions) tab.
5.  Check the Default Assignment tab.
6.  Verify each tab returns the result appropriate to its stated
    purpose.
7.  Repeat for a historical date/time when history is available.

### Scenario F -- Driver performance profile

1.  Open Performance.
2.  Create or edit a QA performance profile.
3.  Configure Effective From, minimum distance, and minimum driving
    hours.
4.  Enable one event rule at a time.
5.  Configure its thresholds and scoring fields.
6.  Review and configure score bands.
7.  Save the profile.
8.  Reopen it and verify persistence.
9.  Validate driver eligibility and score calculation when suitable test
    telemetry/events are available.

------------------------------------------------------------------------

## 10. Initial testing checklist

### Driver Management

-   [ ] Driver list loads correctly.
-   [ ] Driver count matches displayed records.
-   [ ] Search works for driver name and relevant identifiers.
-   [ ] Filters work as expected.
-   [ ] Pagination and rows-per-page work.
-   [ ] Export controls work and exported data is correct.
-   [ ] Add Driver form opens and closes correctly.
-   [ ] Required-field validation works.
-   [ ] Profile and licence records save correctly.
-   [ ] Licence document upload validates type and size.
-   [ ] View Driver displays correct information.
-   [ ] Edit Driver saves changes.
-   [ ] Manage Vehicle assignment works.
-   [ ] Change Status works.
-   [ ] Remove Driver confirmation and resulting behaviour are correct.

### Configuration

-   [ ] Licence Warning Days validation works.
-   [ ] Licence Alert Days validation works.
-   [ ] Assignment Backdate Hours validation works.
-   [ ] Expired Licence Alerts toggle persists.
-   [ ] Session Auto Start toggle persists.
-   [ ] Session End Grace validation works.
-   [ ] Movement Confirmation validation works.
-   [ ] Use Assignment Fallback toggle persists.
-   [ ] Save and cancel actions behave correctly.

### Sessions

-   [ ] Sessions list loads correctly.
-   [ ] Driver, vehicle, status, and date filters work.
-   [ ] Pagination works.
-   [ ] Duration values are correct.
-   [ ] Start Session workflow works.
-   [ ] Active and closed session states are correct.
-   [ ] Manual and automatic sources are represented correctly.
-   [ ] Session detail/action controls work.
-   [ ] Who Is Driving? -- Actual Driver lookup works.
-   [ ] Who Is Driving? -- Default Assignment lookup works.
-   [ ] Current and historical lookups behave correctly.

### Driver Performance

-   [ ] Performance page/profile opens.
-   [ ] Eligibility settings validate.
-   [ ] Effective date is handled correctly.
-   [ ] Event rules can be enabled and disabled.
-   [ ] Event-rule inputs validate.
-   [ ] Weight configuration is validated.
-   [ ] Score bands validate boundaries and ranges.
-   [ ] Profile saves and reopens correctly.
-   [ ] Driver eligibility is calculated correctly.
-   [ ] Performance score and rating are correct when test data is
    available.

------------------------------------------------------------------------

## 11. API and security testing considerations

During initial exploration, use browser developer tools and the Network
tab to identify the APIs used by:

-   Driver list and driver details.
-   Add and edit driver.
-   Licence document upload.
-   Vehicle assignment.
-   Driver status changes.
-   Driver configuration.
-   Session list and filters.
-   Start/end session.
-   Who Is Driving? lookups.
-   Performance profile creation and updates.
-   Performance data and score retrieval.

For each discovered API, capture the actual method, endpoint, sanitised
request payload, response status, response structure, and observed
purpose.

API validation should include:

-   Authentication and authorization.
-   Required fields and data types.
-   Invalid and boundary values.
-   Duplicate driver/licence handling.
-   Invalid driver and vehicle IDs.
-   Date/time validation.
-   File type and size validation.
-   Assignment and session business rules.
-   Performance rule and score-band validation.
-   Response consistency with the UI.

For security testing, use only authorised staging accounts and QA-owned
records. Check server-side validation rather than relying only on
frontend restrictions. Use safe input-validation probes for HTML/XSS,
SQL injection patterns, unexpected JSON properties, and unauthorized
record IDs. Do not run destructive or denial-of-service tests.

------------------------------------------------------------------------

## 12. Test data and safety

Prepare dedicated test data before executing create/update/delete or
session tests.

Recommended data categories:

-   QA driver with valid licence.
-   QA driver with licence nearing expiry.
-   QA driver with expired licence.
-   QA driver with missing optional contact information.
-   QA driver with no vehicle assignment.
-   QA driver assigned to a QA vehicle.
-   QA vehicle with a default driver assignment.
-   QA vehicle with no default assignment.
-   QA driver/vehicle combination for manual session testing.
-   QA performance profile and suitable test telemetry/events.

Safety rules:

1.  Do not edit or remove real customer drivers.
2.  Do not change shared vehicle assignments.
3.  Do not start sessions against real vehicles unless explicitly
    approved.
4.  Use QA-owned licence documents and test contact details.
5.  Record IDs of all records created during testing.
6.  Clean up only records created by the current test run and only where
    deletion is safe.
7.  Do not treat missing event/telemetry data as a passed test.
8.  Keep actual observed results separate from expected behaviour that
    still needs confirmation.

------------------------------------------------------------------------

## 13. Open questions for product/development

Confirm these items before finalising detailed expected results:

1.  What are all supported driver statuses, and what operations are
    allowed for each?
2.  Is DL Number unique globally or within a tenant?
3.  Are Mobile No and Email unique?
4.  Can one driver be assigned to multiple vehicles?
5.  Can multiple drivers be assigned to one vehicle?
6.  What happens to historical sessions and performance records when a
    driver is removed?
7.  What are the exact rules for licence warning and alert days?
8.  How is Assignment Backdate Hours applied?
9.  What telemetry conditions start and end an automatic session?
10. How do Session End Grace and Movement Confirmation interact?
11. What is the exact priority order among active sessions, default
    assignments, and legacy assignment data?
12. How are overlapping or concurrent sessions prevented or resolved?
13. What fields are required to start and end a manual session?
14. What are the exact session action icons and their effects?
15. What is the complete driver performance score formula?
16. Must enabled event-rule weights total 100%?
17. What is the intended label for score band 4? The screenshot appears
    to show "Bad".
18. How are eligibility conditions applied when only one threshold is
    met?
19. Are performance profile changes effective immediately or only from
    the configured effective date?
20. Which reports or screens show the final driver score and rating?

------------------------------------------------------------------------

## 14. Suggested initial testing order

  ------------------------------------------------------------------------
                         Order Area                  Reason
  ---------------------------- --------------------- ---------------------
                             1 Driver list and       Establish module
                               navigation            access and basic list
                                                     behaviour

                             2 Add Driver and        Verify the primary
                               validation            profile-creation
                                                     workflow

                             3 View, Edit, Change    Cover driver
                               Status, Remove        lifecycle operations
                                                     using QA records

                             4 Manage Vehicle        Establish
                                                     driver-to-vehicle
                                                     assignment behaviour

                             5 Driver Configuration  Understand licence,
                                                     session, and
                                                     attribution rules

                             6 Sessions list and     Validate existing
                               filters               session data and list
                                                     controls

                             7 Who Is Driving?       Compare actual
                                                     session attribution
                                                     with default
                                                     assignment

                             8 Start/End Session     Validate manual
                                                     session lifecycle

                             9 Performance profile   Validate eligibility,
                               configuration         event rules, weights,
                                                     and score bands

                            10 End-to-end and API    Cross-check UI, API,
                               validation            assignment, session,
                                                     and performance
                                                     behaviour
  ------------------------------------------------------------------------

------------------------------------------------------------------------

## 15. Initial exit criteria

Initial exploratory testing can be considered complete when:

-   All visible screens and workflows have been explored.
-   Required and optional fields have been identified.
-   Main positive and negative form validations have been checked.
-   Driver CRUD and vehicle-assignment behaviour is understood.
-   Configuration settings have been saved and rechecked.
-   Session filters and Who Is Driving? tabs have been exercised.
-   Performance profile fields and validation behaviour have been
    explored.
-   Major defects and inconsistencies have been documented with
    evidence.
-   Open business-rule questions have been shared with
    product/development.
-   A detailed test-case suite and execution plan can be prepared from
    verified observations.

This is an initial testing baseline, not a release sign-off.
Event-driven session behaviour and performance-score calculations
require suitable QA telemetry/events and confirmed business rules before
they can be fully validated.

------------------------------------------------------------------------

## 16. Evidence and defect logging template

For each test, capture:

-   Test Case ID.
-   Module/submodule.
-   Test data and record IDs.
-   Preconditions.
-   Steps performed.
-   Expected result.
-   Actual result.
-   Pass/Fail/Blocked status.
-   Screenshot or recording.
-   API request/response evidence, where relevant.
-   Browser console/network errors, where relevant.
-   Defect reference, if raised.

Use **Blocked** when a test depends on unavailable telemetry, seeded
events, permissions, or an unresolved requirement. Do not mark an
unexecuted test as Passed.

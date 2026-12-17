# Trackofy v6 -- Advanced Alerts Module

## 1. Purpose and overview

Advanced Alerts is a Trackofy v6 feature for configuring alerts, viewing
generated alert events, and analysing alert activity.

Based on the supplied screenshots and handwritten notes, the module
contains three submodules:

1.  **Analytics** -- presents alert trends, severity distribution, alert
    sources, and frequently occurring alert types.
2.  **Alerts Feed** -- displays generated alerts, with details such as
    category, unit, alert type, message, notification channels, time,
    severity, status, and available actions.
3.  **Alert List** -- allows users to create and manage alert
    configurations for selected units or unit groups.

The screenshots show the interface and available controls. They do not,
by themselves, define every backend rule or the exact trigger logic for
each alert type. Items that require confirmation are listed in Section
9.

------------------------------------------------------------------------

## 2. Module structure

### 2.1 Analytics

Analytics provides a summary of alert activity for a selected date
range. The visible date-range options are:

-   Last 7 days
-   Last 14 days
-   Last 30 days

The screenshot shows the following KPI cards:

  -----------------------------------------------------------------------
  KPI                                 Meaning shown by the interface
  ----------------------------------- -----------------------------------
  Total Alerts                        Total alerts represented in the
                                      selected analytics period

  Critical                            Number and percentage of critical
                                      alerts

  Today                               Alerts generated since midnight

  Units with Alerts                   Number of units that have alerts

  Most Frequent Type                  Alert type with the highest
                                      displayed occurrence
  -----------------------------------------------------------------------

The screenshot also contains these visualisations:

-   **Alerts by Severity:** distribution across Critical, High, Medium,
    and Low.
-   **Alerts by System:** distribution across CAN, ADAS, BMS, and Fleet.
-   **Alert Trend:** alerts per day, broken down by severity; the
    interface indicates that hovering over a bar shows a breakdown.
-   **Top Alert Types:** most frequent alert types during the selected
    period.

Analytics is intended to help users understand alert volume, severity,
source-system distribution, and recurring alert types.

### 2.2 Alerts Feed

Alerts Feed displays alert events that have been generated. The
screenshot describes these as alerts raised by CAN and ADAS
configurations, with newest alerts first.

The visible controls include:

-   Date filters: Today, Last 7 days, and Last 30 days.
-   Refresh.
-   Rows-per-page selection and pagination.
-   Export controls.
-   Search.
-   Filter.

The visible table columns are:

  Column       Information displayed
  ------------ ---------------------------------------
  Sr No        Row number
  Category     Alert category, such as Fleet or ADAS
  Unit         Vehicle/unit identifier
  Alert Type   Type of alert event
  Details      Alert message or event details
  App          App notification indicator
  Email        Email notification indicator
  WhatsApp     WhatsApp notification indicator
  Time         Relative and/or absolute event time
  Severity     Critical, High, Medium, or Low
  Status       Alert status, such as Acknowledged
  Actions      Available actions for the alert

The screenshot shows three action icons:

-   **View:** opens an alert detail panel.
-   **Location:** opens the alert location, where location information
    is available.
-   **Image/snapshot:** appears to open an associated image or snapshot,
    where available.

The detail panel shown in the screenshot contains:

-   Alert type, severity, category, unit, and relative time.
-   Acknowledgement information and timestamp.
-   Alert message.
-   Status history, including Raised and Acknowledged.
-   Delivery indicators for App, Email, and WhatsApp.
-   Alert information such as alert type and system.

The exact meaning of each delivery indicator should be confirmed. A
selected notification channel, a successfully dispatched notification,
and a successfully delivered notification are different states.

### 2.3 Alert List

Alert List is the configuration area. The screenshot describes it as the
place where users create and manage alerts for units and unit groups.

The visible table columns are:

  Column          Information displayed
  --------------- -------------------------------------------------
  Sr No           Row number
  Category        Alert category
  Alert Type      Configured alert type
  Alert Name      User-defined configuration name
  Units           Number of associated units
  WhatsApp        Whether WhatsApp is selected
  Email           Whether Email is selected
  App             Whether App is selected
  Cooldown        Configured cooldown in minutes
  Alerts / Hour   Configured hourly alert limit, where applicable
  Severity        Configured severity
  Status          Active or other displayed configuration status
  Actions         Enable/disable, view, edit, and delete controls

The page also shows:

-   Refresh.
-   New Alert.
-   Rows-per-page selection and pagination.
-   Search by alert type or alert name.
-   Filter.

------------------------------------------------------------------------

## 3. Creating a new alert

The supplied New Alert screenshot presents a multi-section configuration
form. The visible sections are described below in the order shown.

### 3.1 Alert type

This section asks what should trigger the alert.

Visible fields:

-   **Select Alert Type:** dropdown for choosing an alert type.
-   **Alert Name:** name for the alert configuration.
-   **Severity:** severity assigned to the alert.

Alert types visible across the supplied screenshots include:

-   Main Power Alert
-   Vehicle Odometer (Service)
-   Temperature Alert
-   Tow Alert
-   Speed Alert
-   Harsh Driving (GPS) Alert
-   Geofence Alert
-   Ignition Alert

The exact list of supported alert types may be larger or may vary by
category/system.

### 3.2 Select Unit

This section determines which units the alert applies to.

The screenshot shows two selection modes:

-   **Specific units:** select individual units.
-   **Unit group:** select a unit group.

The selected units or group determine the scope of the alert
configuration. The exact behavior when a unit is added to or removed
from a group later should be confirmed with the product/development
team.

### 3.3 Conditions

This section defines when the alert should fire. The visible Geofence
condition includes:

-   Geofence operator, shown as `inside` in the screenshot.
-   Geofence selection.
-   A **+ Geofence** control.

The screenshot also shows controls to add these conditions:

-   Dwell duration
-   Speed
-   Driver

The available conditions may depend on the selected alert type. The
screenshots do not specify whether multiple conditions are evaluated
using AND logic, OR logic, or another rule. Confirm this before defining
expected results for combined conditions.

### 3.4 Schedule

The Schedule section controls the days and times during which the alert
is intended to be raised.

Visible controls:

-   Start time.
-   End time.
-   Weekday selection: Monday through Sunday.
-   Every day shortcut.

The screenshot shows a default-looking time range of 00:00 to 23:59 and
all weekdays selected. These are example values visible in the
screenshot, not confirmed system-wide defaults.

### 3.5 Delivery

The Delivery section shows two modes:

-   **Real-time**
-   **Interval**

It also shows:

-   Cooldown (minutes).
-   Alerts / Hour.

The interface indicates that alerts can be sent straight away or batched
on an interval. The exact interval configuration, cooldown scope, and
meaning of the hourly limit are not established by the screenshot and
should be confirmed.

### 3.6 Notifications

The Notifications section provides channel checkboxes:

-   App
-   Email
-   WhatsApp

These controls indicate which notification channels are selected for the
configuration. Actual dispatch and delivery should be validated
separately.

### 3.7 Acknowledgement

The Acknowledgement section contains a toggle and the description:

> Require someone to acknowledge this alert once it fires.

This indicates that acknowledgement can be enabled or disabled for an
alert configuration. The screenshot does not specify which roles may
acknowledge an alert or whether acknowledgement is required for every
recipient.

### 3.8 Final configuration state

At the bottom of the screenshot, a summary line describes the configured
alert. The example shown is a Geofence Alert, with a condition referring
to a geofence inside condition, zero units, and high severity. An
Enabled control is also visible.

This summary should be checked against the values entered in the form
before saving or enabling the configuration.

**UI observation:** The visible section numbering jumps from 3
(Conditions) to 5 (Schedule). Confirm whether section 4 is omitted from
the screenshot or whether the numbering needs correction.

------------------------------------------------------------------------

## 4. Understanding the alert lifecycle

The following is a conceptual workflow based on the screens. It should
be confirmed against the actual implementation:

1.  A user creates an alert configuration in **Alert List**.
2.  The user selects an alert type, severity, units or unit group,
    conditions, schedule, delivery mode, notification channels, and
    acknowledgement setting.
3.  The configuration is saved and enabled.
4.  The system evaluates incoming vehicle/device data against the
    configured conditions and schedule.
5.  When a configured condition is satisfied, an alert event may be
    generated.
6.  The generated event is displayed in **Alerts Feed**.
7.  The event may be sent through the selected notification channels.
8.  If acknowledgement is required, an authorised user acknowledges the
    alert.
9.  **Analytics** aggregates alert-event data for the selected date
    range.

This workflow is a testing model, not a confirmed technical description
of the backend architecture.

------------------------------------------------------------------------

## 5. Important distinctions

These concepts should not be treated as interchangeable:

  -----------------------------------------------------------------------
  Term                                Meaning
  ----------------------------------- -----------------------------------
  Alert configuration                 A saved rule describing when and
                                      how an alert should be raised

  Generated alert/event               An occurrence created when the
                                      configured trigger condition is met

  Alert severity                      Critical, High, Medium, or Low
                                      classification

  Configuration status                Whether the alert rule is
                                      active/enabled

  Event status                        The state of a generated alert,
                                      such as Raised or Acknowledged

  Notification channel selection      Whether App, Email, or WhatsApp is
                                      selected in the configuration

  Notification delivery status        Whether a notification was actually
                                      dispatched or delivered
  -----------------------------------------------------------------------

For example, the Alert List count represents configured alert rules,
while the Alerts Feed and Analytics represent generated alert events.
Their counts are therefore not expected to be identical.

------------------------------------------------------------------------

## 6. Main areas to validate during testing

### Analytics

-   KPI calculations and percentages.
-   Date-range filtering across all cards and charts.
-   Severity and system distribution.
-   Daily trend accuracy.
-   Top alert type ordering.
-   Empty states and refresh behavior.
-   Consistency between chart data and underlying alert records.

### Alerts Feed

-   Correct unit, category, alert type, message, severity, and
    timestamp.
-   Newest-first ordering.
-   Date filters, search, filters, pagination, and exports.
-   View, location, and image/snapshot actions.
-   Raised and acknowledged history.
-   Correct notification channel and delivery information.

### Alert List and creation

-   Creating, viewing, editing, enabling, disabling, and deleting
    configurations.
-   Specific-unit and unit-group selection.
-   Alert-type-dependent conditions.
-   Geofence, dwell-duration, speed, and driver conditions.
-   Schedule days and time boundaries.
-   Real-time and interval delivery.
-   Cooldown and hourly alert limits.
-   App, Email, and WhatsApp selection.
-   Acknowledgement configuration.
-   Form validation and persistence after reopening an alert.

### End-to-end behavior

-   Trigger the configured event and verify that the correct alert is
    generated.
-   Verify that alerts are not raised for unassigned units or outside
    the configured schedule.
-   Verify cooldown and hourly limits.
-   Verify that selected notification channels are used.
-   Verify acknowledgement and event history.
-   Verify that Analytics reflects generated events according to its
    refresh/update behavior.

------------------------------------------------------------------------

## 7. Example scenario

**Example: Speed Alert**

1.  Open Alert List and select New Alert.
2.  Choose Speed Alert.
3.  Enter an alert name.
4.  Assign a QA test vehicle.
5.  Configure the speed condition using a known threshold.
6.  Set severity.
7.  Configure schedule and delivery settings.
8.  Select the required notification channels.
9.  Save and enable the configuration.
10. Generate a controlled test event above the configured threshold.
11. Verify the generated event in Alerts Feed.
12. Verify the unit, alert type, details, severity, timestamp, and
    notification information.
13. If acknowledgement is enabled, acknowledge the event and verify the
    status history.
14. Check that the event is reflected in Analytics for the relevant date
    range.

Use a QA vehicle or controlled simulator and test notification
recipients. Do not use real customer recipients for test alerts.

------------------------------------------------------------------------

## 8. Terminology used in the interface

  -----------------------------------------------------------------------
  Interface term                      Explanation
  ----------------------------------- -----------------------------------
  Analytics                           Summary and visual analysis of
                                      generated alerts

  Alerts Feed                         Chronological list of generated
                                      alert events

  Alert List                          List of saved alert configurations

  Specific units                      Individual unit selection

  Unit group                          Selection of a group of units

  Geofence                            A configured geographical boundary

  Dwell duration                      A time-based condition shown as an
                                      available option

  Cooldown                            A time value configured to control
                                      repeated alert behavior; exact
                                      scope requires confirmation

  Alerts / Hour                       Hourly alert limit shown in the
                                      configuration

  Real-time                           Delivery mode labelled as
                                      immediate/straight away

  Interval                            Delivery mode labelled as batching
                                      alerts on an interval

  Acknowledgement                     Confirmation that someone has
                                      acknowledged a generated alert
  -----------------------------------------------------------------------

------------------------------------------------------------------------

## 9. Requirements to confirm with the development team

The screenshots and notes do not establish the following rules. Confirm
them before treating related test expectations as definitive:

1.  Does cooldown apply per unit, per alert configuration, per alert
    type, or globally?
2.  Does Alerts / Hour limit generated events or notification
    deliveries?
3.  What interval options are supported by Interval delivery?
4.  How are multiple conditions combined (AND/OR)?
5.  What are the exact operators and boundary rules for speed, dwell
    duration, and geofence conditions?
6.  How does unit-group membership affect an existing alert
    configuration when units are added or removed?
7.  Does disabling an alert stop processing immediately?
8.  Are historical generated events retained after an alert
    configuration is deleted?
9.  What does each App, Email, and WhatsApp indicator in Alerts Feed
    represent: selected, queued, sent, or delivered?
10. Are failed notifications retried, and where can their failure status
    be viewed?
11. Which timezone controls the configured schedule?
12. How are overnight schedules handled when the end time is earlier
    than the start time?
13. Who is authorised to acknowledge an alert?
14. Can an already acknowledged event be acknowledged again?
15. Which alert types and conditions are supported by CAN, ADAS, BMS,
    and Fleet?

------------------------------------------------------------------------

## 10. Summary

Advanced Alerts brings together three related capabilities:

-   **Analytics** helps users understand alert activity and trends.
-   **Alerts Feed** lets users inspect generated alert events and their
    status.
-   **Alert List** lets users configure and manage the rules that
    determine alert behavior.

Testing should cover both the configuration screens and the complete
event lifecycle. The most important release checks are correct trigger
evaluation, correct unit association, schedule and cooldown behavior,
notification handling, acknowledgement, and consistency of
generated-event data across Alerts Feed and Analytics.

This explanation is based on the supplied Trackofy v6 screenshots and
handwritten notes. Where the screenshots do not define a business rule,
the document explicitly identifies it as requiring confirmation rather
than assuming a behavior.

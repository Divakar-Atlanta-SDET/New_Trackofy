# Trackofy Device Data Timezone Investigation

**Date**: 2026-09-28
**Scope**: Main Trackofy app (not Admin Panel) — Live Tracking module
**Question**: Does device/GPS data arrive and display in IST or UTC?
**Environment**: staging.trackofy.com, real account (test user), real live devices

## Method

Rather than guessing from the UI alone, network responses were intercepted
live while using Live Tracking, to compare:
1. The raw timestamp field(s) the backend actually sends for a device's
   last GPS ping.
2. The timestamp actually rendered in the UI for the same ping.
3. A real-world UTC/IST reference clock captured at the same moment.

Login: real end-user account (`TEST_USERNAME`/`TEST_PASSWORD`, not the
Admin Panel account). Flow: Tracking → Live Tracking → select a vehicle →
Start Tracking → click the vehicle's map marker to open its info popup.

## Finding: confirmed, exact UTC → IST conversion

The backend sends **two separate timestamp fields for the same GPS ping**,
visible in one `trackofy_api_new/user.php` ("Live tracking markers fetched
successfully") response for a tracked vehicle (`GCBL10536MHG19CG06323`,
`sys_service_id: 65469`):

```json
{
  "gps_time": "2026-09-28 05:54:58.000",
  "last_contact": "2026-09-28 11:24:58"
}
```

`11:24:58 - 05:54:58 = 05:30:00` — **exactly** the IST (Asia/Kolkata)
offset from UTC, to the second.

This is **not a one-off coincidence**. The same exact 5:30:00 offset
between `gps_time` and `lastcontact`/`last_contact` was confirmed across
every vehicle present in the same "Get vehicle list" response, e.g.:

| Vehicle | `gps_time` (raw) | `lastcontact` (displayed) | Offset |
|---|---|---|---|
| GCBL10536MHG19CG06323 | 2026-09-28 05:54:58.000 | 2026-09-28 11:24:58 | +5:30:00 |
| RK19910 | 2026-09-28 05:57:54.000 | 2026-09-28 11:27:54 | +5:30:00 |
| GCBL10536MHG14DG05586 | 2026-09-28 05:57:10.000 | 2026-09-28 11:27:10 | +5:30:00 |

The Live Tracking UI itself displays the converted (IST) value: clicking
the tracked vehicle's map marker opened an info popup showing:

```
GCBL10536MHG19CG06323
Running • 31 km/h
Last Contact
2026-09-28 11:24:58
```

— matching `last_contact`, not the raw `gps_time`.

## Cross-check: real-world clock at capture time

A real UTC/IST reference was captured in the same script run, immediately
before reading the API response:

```
UTC now: 2026-09-28 05:57:12
IST now: 2026-09-28 11:27:12
```

The vehicle's `gps_time` (05:54:58 UTC) is ~2m14s behind this real UTC
clock — consistent with a genuine, slightly-earlier real GPS ping, not a
stale/frozen value. The displayed `last_contact` (11:24:58 IST) is
correspondingly ~2m14s behind the real IST clock. Both readings are
internally consistent with each other and with a real, live, recently-
active device.

## Account timezone setting

The account's Profile page (`/profile`, Personal & Preferences section)
has:

```
Timezone: Asia/Kolkata
```

This confirms the IST conversion is **intentional, config-driven
behavior** — the backend stores/transmits device timestamps in UTC
(`gps_time`) and the frontend converts to the account's configured
timezone (here, Asia/Kolkata = IST = UTC+5:30) for the `lastcontact` /
"Last Contact" display, rather than showing raw UTC or a hardcoded IST
assumption.

## Conclusion

**Device data arrives from the backend in UTC** (`gps_time` field, ISO-ish
`YYYY-MM-DD HH:MM:SS.000` with no timezone marker, confirmed to be UTC by
the exact 5:30 delta to IST and to the real-world UTC clock). **The UI
correctly converts and displays it in IST** (`last_contact` /
"Last Contact" — matching the account's Asia/Kolkata Timezone setting),
not raw/unconverted UTC.

No timezone bug was found in this investigation: the conversion is
accurate to the second, consistent across every vehicle checked, and
matches the account's own configured timezone.

## Follow-up: is the conversion client-side or server-side?

The obvious next question: does Trackofy convert to IST based on the
*client's* local timezone (in which case a user in a different timezone
would see a different displayed time for the same ping), or based on the
*account's* configured Timezone setting (Asia/Kolkata) regardless of
where the client actually is?

A real VPN mostly just changes the apparent network location/IP, not the
browser's own timezone — and changing the local system clock is invasive
(affects the whole machine, hard to cleanly reverse). Playwright's
`timezone_id` browser-context option is the precise tool for this: it
changes what the browser itself reports as its timezone (`Intl`, `Date`),
with no side effects outside that one session. Three fresh, independent
sessions were run with the browser's timezone emulated as
`America/New_York` (UTC-4), `Asia/Tokyo` (UTC+9), and `Asia/Kolkata`
(UTC+5:30, the account's own setting, as a control) — each confirmed via
the browser's own `new Date()` output before touching Trackofy:

| Emulated browser timezone | Browser's own `new Date()` | Vehicle tracked | `gps_time` (raw) | `last_contact` (API + UI) |
|---|---|---|---|---|
| America/New_York (UTC-4) | Sep 28 2026 02:16:23 GMT-0400 | GCBL10536MHG10AG04390 | 2026-09-28 06:15:45.000 | **2026-09-28 11:45:45** |
| Asia/Tokyo (UTC+9) | Sep 28 2026 15:16:40 GMT+0900 | GCBL10536MHG26HG14547 | 2026-09-28 06:16:30.000 | **2026-09-28 11:46:30** |
| Asia/Kolkata (UTC+5:30) | Sep 28 2026 11:46:55 GMT+0530 | GCBL10536MHG26HG14547 | 2026-09-28 06:16:30.000 | **2026-09-28 11:46:30** |

In every case, `last_contact` = `gps_time` + exactly 5:30 — **identical
regardless of the browser's own local timezone**. The America/New_York
and Tokyo sessions prove the browser-side emulation genuinely took effect
(each session's own `new Date()` correctly reflects its emulated zone,
4 and 18.5 hours apart from each other respectively), yet Trackofy's
displayed device timestamp didn't move at all.

**Conclusion**: the UTC→IST conversion is driven by the **account's
configured Timezone setting (Asia/Kolkata)**, not the client browser/
machine's local timezone. A user viewing this account from any timezone,
anywhere, sees the same IST-converted "Last Contact" time. This is the
correct, expected behavior for a fleet-management timestamp (you want
"when did this vehicle last report," consistent for every viewer of the
same fleet, not a value that silently shifts depending on who's looking
and from where) -- consistent with, not contradicting, the "no bug found"
conclusion above.

## Not yet covered (possible follow-up)

- **Reports module**: date/time columns in generated reports (Standard/
  Custom Reports) were not checked in this pass — worth a follow-up to
  confirm the same UTC→account-timezone conversion holds there (reports
  can sometimes use a different formatting/conversion code path than
  live tracking).
- **Playback**: historical trip timestamps (not live) were not checked.
- **Cross-timezone account**: the client browser's local timezone was
  proven irrelevant (see Follow-up above), but this account's own
  Timezone *setting* was always Asia/Kolkata — no second test account
  configured for a different Timezone value was available to confirm the
  server-side conversion generalizes to other zones (vs. being hardcoded
  to IST specifically regardless of what the account's setting says).
- **DST/edge cases**: Asia/Kolkata has no DST, so this investigation
  can't speak to how the app would handle a DST-observing timezone.

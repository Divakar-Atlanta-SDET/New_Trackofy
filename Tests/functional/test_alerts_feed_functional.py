"""Advanced Alerts > Alerts Feed - UI tests with hybrid UI-vs-API validation (read-only).

Oracle: the complete API data the page itself fetched for the selected range (`select_range` returns it), so every
comparison is deterministic on live data. The panel's Acknowledge button is only checked for visibility - these tests
never acknowledge, resolve or change anything. CSV ids: FEED-001..041.

Pinned (xfail strict, written to the intended behaviour; not verified by the product owner yet):
  D3  ADAS rows show 'Email Yes' for alerts whose delivery state is SKIPPED
  D9  subtitle names only CAN and ADAS
  D11 export omits the App/Email/WhatsApp columns
  Candidates found while automating (NOT yet raised or confirmed): C1 trip events have a blank Category,
  C2 the System filter has no 'Trip' option.
"""
import csv
import re
from collections import Counter, defaultdict

import pytest

from Pages.advanced_alerts_feed_page import COLUMNS, DISPLAY_CAP, AlertsFeedPage
from Utils.alerts_api import UnsafeMutation
from Utils.alerts_feed_expectations import absolute_time, details_match, expected_row, search_haystack, status_label
from Utils.alerts_invariants import parse_dt

pytestmark = [pytest.mark.alerts, pytest.mark.alerts_ui]

WEEK = "Last 7 days"
KNOWN = {"fleet", "adas", "can", "bms"}


def _by_key(events) -> dict[tuple, list[dict]]:
    index = defaultdict(list)
    for e in events:
        index[(e["veh_reg"], e["type"], absolute_time(e))].append(e)
    return index


def _event_for(row: dict, index) -> dict:
    candidates = index.get((row["Unit"], row["Alert Type"], row["Time"]))
    assert candidates, f"row {row['Sr No']} ({row['Alert Type']} {row['Time']}) has no matching API event"
    return candidates[0]


# ------------------------------------------------------------------ FEED-001: page, defaults, controls
@pytest.mark.alerts_smoke
def test_page_opens_with_defaults_and_all_controls(feed_page: AlertsFeedPage):
    assert feed_page.is_on_path(AlertsFeedPage.PATH)
    assert feed_page.date_range.labels() == ["Today", "Last 7 days", "Last 30 days"]
    assert feed_page.date_range.selected() == "Today"
    assert feed_page.pagination.rows_per_page_options() == [10, 25, 50, 100] and feed_page.pagination.rows_per_page_value() == 25
    for control in (feed_page.reload_button, feed_page.search_box, feed_page.filter.open_button, feed_page.export_excel,
                    feed_page.export_csv, feed_page.export_pdf, feed_page.print_button):
        assert control.is_visible()
    if not feed_page.is_empty():
        assert feed_page.table.headers() == COLUMNS


# ------------------------------------------------------------------ FEED-003..005 / FEED-024: ranges, counters, cap
@pytest.mark.parametrize("label", ["Today", WEEK, "Last 30 days"])
def test_range_selection_loads_complete_data_and_counters(feed_page: AlertsFeedPage, label):
    load = feed_page.select_range(label)
    cap = min(load.total, DISPLAY_CAP)
    assert feed_page.date_range.selected() == label
    # the page fetches page after page until it has the newest 500 (or everything if fewer) and then stops
    assert abs(len(load.events) - cap) <= 3, f"fetched {len(load.events)} of {load.total} events in {load.calls} calls (expected about {cap})"
    if load.total == 0:
        assert feed_page.is_empty() and feed_page.header_counts() == (0, 0)
        return
    shown, loaded = feed_page.header_counts()
    assert (shown, loaded) == (cap, cap)
    assert feed_page.pagination.range() == (1, min(25, cap), cap)
    banner = feed_page.cap_banner_numbers()
    assert banner == ((DISPLAY_CAP, load.total) if load.total > DISPLAY_CAP else None)


@pytest.mark.alerts_smoke
def test_reload_reissues_the_requests_without_changing_the_counts(feed_page: AlertsFeedPage):
    first = feed_page.select_range(WEEK)
    again = feed_page.reload()
    assert again.calls >= 1 and abs(again.total - first.total) <= 5
    assert feed_page.header_counts() == (min(again.total, DISPLAY_CAP),) * 2


# ------------------------------------------------------------------ FEED-002/006..014: rows against the API
@pytest.mark.alerts_smoke
def test_first_page_rows_match_the_api(feed_page: AlertsFeedPage):
    load = feed_page.select_range(WEEK)
    rows = feed_page.rows()
    assert len(rows) == min(25, load.total)
    index = _by_key(load.events)
    for row in rows:
        event = _event_for(row, index)
        expected = expected_row(event)
        for column in ("Unit", "Alert Type", "App", "Email", "WhatsApp", "Time", "Severity", "Status"):
            assert row[column] == expected[column], f"row {row['Sr No']} column {column}: UI '{row[column]}' vs API '{expected[column]}'"
        if event["source"] in KNOWN:
            assert row["Category"] == expected["Category"], f"row {row['Sr No']} category"
        assert details_match(row["Details"], event["message"]), f"row {row['Sr No']} details"
    times = [parse_dt(e["occurred_at"]) for e in load.events[:len(rows)]]
    assert times == sorted(times, reverse=True), "events are not newest-first"
    shown = [dt for dt in (re.sub(r",\s*", " ", r["Time"]) for r in rows)]
    assert shown == sorted(shown, key=lambda s: (s[6:10], s[3:5], s[0:2], s[11:]), reverse=True), "rows are not newest-first on screen"


# ------------------------------------------------------------------ FEED-015..018: client-side search
@pytest.mark.parametrize("kind", ["alert_type", "unit", "no_match"])
def test_search_narrows_the_rows_in_the_browser(feed_page: AlertsFeedPage, kind):
    load = feed_page.select_range(WEEK)
    term = {"alert_type": load.events[0]["type"], "unit": load.events[0]["veh_reg"], "no_match": "zzzz-no-such-alert"}[kind]
    requests = []
    feed_page.page.on("request", lambda r: requests.append(r.url) if "alert_events_list" in r.url else None)
    feed_page.search_for(term)
    assert not requests, "search must be client-side (no request)"
    expected = sum(1 for e in load.events if term.lower() in search_haystack(e))
    shown, loaded = feed_page.header_counts()
    assert (shown, loaded) == (min(expected, DISPLAY_CAP), min(load.total, DISPLAY_CAP)), f"search '{term}'"
    for row in feed_page.rows():
        assert term.lower() in " ".join(row.values()).lower() or kind == "alert_type", row
    feed_page.clear_search()
    assert feed_page.header_counts()[0] == feed_page.header_counts()[1]


# ------------------------------------------------------------------ FEED-019 / FEED-035: filter dialog
def test_filter_dialog_offers_the_documented_options(feed_page: AlertsFeedPage):
    load = feed_page.select_range(WEEK)
    feed_page.filter.open()
    assert feed_page.filter.options("Severity") == ["All", "Critical", "High", "Medium", "Low"]
    assert feed_page.filter.options("Status") == ["All", "Acknowledged", "Unacknowledged", "Resolved"]
    types = feed_page.filter.options("Alert Type")
    assert types[0] == "All types" and set(types[1:]) == {e["type"] for e in load.events}, "Alert Type options must be the types present in the data"
    assert feed_page.filter.options("System")[:1] == ["All"]
    feed_page.filter.close()


FILTERS = [
    ("System", "Fleet", lambda e: e["source"] == "fleet"),
    ("System", "ADAS", lambda e: e["source"] == "adas"),
    ("Severity", "High", lambda e: e["severity"] == "high"),
    ("Severity", "Critical", lambda e: e["severity"] == "critical"),
    ("Status", "Acknowledged", lambda e: e["is_ack"]),
    ("Status", "Unacknowledged", lambda e: not e["is_ack"] and not e["is_resolved"]),
]


@pytest.mark.parametrize("field, option, predicate", FILTERS, ids=[f"{f}={o}" for f, o, _ in FILTERS])
def test_filter_matches_the_api(feed_page: AlertsFeedPage, field, option, predicate):
    load = feed_page.select_range(WEEK)
    expected = [e for e in load.events if predicate(e)]
    if not expected:
        pytest.skip(f"no {field}={option} events in the last 7 days")
    feed_page.filter.apply_filters(**{field: option})
    shown, loaded = feed_page.header_counts()
    assert (shown, loaded) == (min(len(expected), DISPLAY_CAP), min(load.total, DISPLAY_CAP))
    rows = feed_page.rows()
    column = {"System": "Category", "Severity": "Severity", "Status": "Status"}[field]
    allowed = {"Unacknowledged": {"Unacknowledged", "Open"}}.get(option, {option})
    assert all(r[column] in allowed for r in rows), Counter(r[column] for r in rows)


def test_reset_restores_all_rows(feed_page: AlertsFeedPage):
    load = feed_page.select_range(WEEK)
    feed_page.filter.apply_filters(System="Fleet", Severity="High")
    assert feed_page.header_counts()[0] < feed_page.header_counts()[1]
    feed_page.filter.open()
    feed_page.filter.reset_and_apply()
    assert feed_page.header_counts() == (min(load.total, DISPLAY_CAP),) * 2


# ------------------------------------------------------------------ FEED-020 / FEED-021: paging
def test_rows_per_page_and_page_navigation_cover_every_row_once(feed_page: AlertsFeedPage):
    load = feed_page.select_range(WEEK)
    cap = min(load.total, DISPLAY_CAP)
    for size in (10, 25, 50, 100):
        feed_page.pagination.set_rows_per_page(size)
        feed_page.page.wait_for_timeout(300)
        assert len(feed_page.rows()) == min(size, cap)
        assert feed_page.pagination.range() == (1, min(size, cap), cap)
    feed_page.pagination.set_rows_per_page(25)
    feed_page.page.wait_for_timeout(300)
    assert not feed_page.pagination.first.is_enabled() and not feed_page.pagination.previous.is_enabled()
    rows = feed_page.collect_all_pages()
    assert [int(r["Sr No"]) for r in rows] == list(range(1, cap + 1)), "Sr No must run 1..N once across all pages"
    assert not feed_page.pagination.next.is_enabled() and feed_page.pagination.first.is_enabled()
    assert feed_page.pagination.range()[1:] == (cap, cap)


# ------------------------------------------------------------------ FEED-026/027/032: detail panel
# IMPORTANT: opening the panel marks an UNREAD event as read on shared data (observed 2026-11-21, not undoable in the UI).
# The page object therefore refuses to open an unread event; these tests use only events that are already read and skip
# when there is none (seeded QA events, once the dev team provides them, can be opened with allow_mark_read=True).
def _open_target(feed_page: AlertsFeedPage, source: str | None):
    """Walk the pages (100 rows each) to the first already-read event of `source`; return (row index on that page, event)."""
    index = feed_page.find_read_row(source)
    if index is None:
        pytest.skip(f"no already-read {source or 'any'} event in the whole range: opening an unread event would mark it read on shared data")
    return index, feed_page.event_at(index)


@pytest.mark.alerts_smoke
@pytest.mark.parametrize("source", ["fleet", "adas"])
def test_details_panel_matches_the_api_event(feed_page: AlertsFeedPage, source):
    feed_page.select_range(WEEK)
    i, event = _open_target(feed_page, source)
    before = len(feed_page.rows())
    panel = feed_page.open_details(i)
    info, unit = panel.information(), panel.unit()
    assert panel.title() == event["type"] == info["type"]
    assert info["severity"] == event["severity"].capitalize() and info["occurred"] == absolute_time(event)
    assert info["alert_id"] == str(event["event_id"]) and info["log_id"] == str(event["log_id"])
    assert info["ack_required"] == ("Yes" if event["ack_required"] else "No") and info["read"] == "Yes"
    assert unit["unit"] == event["veh_reg"] and unit["unit_id"] == str(event["vehicle_id"])
    assert (float(unit["lat"]), float(unit["lng"])) == (pytest.approx(event["lat"], abs=1e-6), pytest.approx(event["lng"], abs=1e-6))
    assert panel.message() == " ".join(event["message"].split())
    delivery = event["delivery"] or {}
    assert panel.delivery() == {"App": "Yes" if delivery.get("app") else "No", "Email": "Yes" if delivery.get("email") else "No",
                                "WhatsApp": "Yes" if delivery.get("whatsapp") else "No"}
    timeline = panel.timeline()
    assert timeline["Raised"] == absolute_time(event)
    # the placeholder wording changed on staging ('Awaiting acknowledgement' -> 'Not acknowledged yet'), so check for a time instead
    assert bool(re.search(r"\d{2}/\d{2}/\d{4}", timeline["Acknowledged"])) == bool(event["is_ack"])
    assert panel.has_acknowledge_button() == (not event["is_ack"])         # D16: offered even when acknowledgement is not required
    panel.close()
    assert not panel.is_open() and len(feed_page.rows()) == before


def test_panel_refuses_to_open_an_unread_event(feed_page: AlertsFeedPage):
    """Safety net for the page object itself: an unread event must never be opened by an automated test."""
    feed_page.select_range(WEEK)
    feed_page.pagination.set_rows_per_page(100)
    feed_page.page.wait_for_timeout(300)
    unread = feed_page.unread_row_indexes()
    if not unread:
        pytest.skip("every event in view is already read")
    with pytest.raises(UnsafeMutation):
        feed_page.open_details(unread[0])
    with pytest.raises(UnsafeMutation):
        feed_page.open_location(unread[0])
    assert not feed_page.panel.is_open()


# ------------------------------------------------------------------ FEED-028: location opens the same panel with the map
def test_location_action_shows_the_map_at_the_event_coordinates(feed_page: AlertsFeedPage):
    feed_page.select_range(WEEK)
    i, event = _open_target(feed_page, None)
    panel = feed_page.open_location(i)
    assert panel.wait_map(), "the map region did not become visible"
    assert panel.unit()["unit"] == event["veh_reg"]
    assert (float(panel.unit()["lat"]), float(panel.unit()["lng"])) == (pytest.approx(event["lat"], abs=1e-6), pytest.approx(event["lng"], abs=1e-6))
    centre = panel.map_link_coordinates()
    if centre is None:
        pytest.skip("Google Maps link not rendered (map tiles blocked)")
    assert centre == (pytest.approx(event["lat"], abs=1e-4), pytest.approx(event["lng"], abs=1e-4))
    assert panel.full_map_button.is_visible()
    panel.close()


# ------------------------------------------------------------------ FEED-030/031: evidence button state (viewer deferred)
def test_evidence_button_is_enabled_only_when_the_event_has_evidence(feed_page: AlertsFeedPage):
    load = feed_page.select_range("Last 30 days")
    feed_page.pagination.set_rows_per_page(100)
    feed_page.page.wait_for_timeout(300)
    rows, index = feed_page.rows(), _by_key(load.events)
    for i, row in enumerate(rows):
        e = _event_for(row, index)
        has_evidence = bool(e["evidence_snapshot_url"] or e["evidence_snapshot_urls"] or e["evidence_video_url"])
        assert feed_page.row_button(i, "View alert evidence").is_enabled() == has_evidence, f"row {row['Sr No']} {row['Alert Type']}"


# ------------------------------------------------------------------ FEED-011 (D1 regression): one time everywhere
def test_time_is_the_same_in_table_panel_message_and_api(feed_page: AlertsFeedPage):
    feed_page.select_range(WEEK)
    _open_target(feed_page, None)                              # shows 100 rows (skips when no already-read event exists)
    rows = feed_page.rows()
    checked = 0
    for i in feed_page.read_row_indexes()[:6]:
        event = feed_page.event_at(i)
        panel = feed_page.open_details(i)
        assert rows[i]["Time"] == absolute_time(event) == panel.information()["occurred"] == panel.timeline()["Raised"]
        message_time = re.search(r"at (\d\d/\d\d/\d{4}) (\d\d:\d\d)", panel.message())
        if message_time:
            assert absolute_time(event).startswith(f"{message_time[1]}, {message_time[2]}")
        panel.close()
        checked += 1
    assert checked


# ------------------------------------------------------------------ FEED-022 / FEED-023 / FEED-038: export
def _saved(download, tmp_path):
    path = tmp_path / download.suggested_filename
    download.save_as(str(path))
    return path


def test_csv_export_matches_the_api(feed_page: AlertsFeedPage, tmp_path):
    load = feed_page.select_range(WEEK)
    if load.total > DISPLAY_CAP:
        pytest.skip("export above the 500-row cap is an open question (FEED-037)")
    download = feed_page.export("csv")
    assert re.fullmatch(r"Advanced_Alerts_Feed_\(\d{4}-\d{2}-\d{2}\)\.csv", download.suggested_filename)
    rows = list(csv.reader(open(_saved(download, tmp_path), encoding="utf-8-sig", newline="")))
    assert rows[0] == ["Time", "System", "Alert", "Severity", "Unit", "Details", "Status", "Latitude", "Longitude"]
    data = rows[1:]
    assert abs(len(data) - len(load.events)) <= 3
    api = Counter((absolute_time(e), e["type"], e["veh_reg"], e["severity"].capitalize(), status_label(e)) for e in load.events)
    exported = Counter((r[0], r[2], r[4], r[3], r[6]) for r in data)
    missing = api - exported
    assert sum(missing.values()) <= 3, list(missing.items())[:3]
    first_times = [r[0] for r in data]
    assert first_times == sorted(first_times, key=lambda s: (s[6:10], s[3:5], s[0:2], s[12:]), reverse=True)
    for row, event in zip(data, load.events):
        if (row[0], row[2], row[4]) == (absolute_time(event), event["type"], event["veh_reg"]):
            assert float(row[7]) == pytest.approx(event["lat"], abs=1e-6) and float(row[8]) == pytest.approx(event["lng"], abs=1e-6)
            expected_system = {"fleet": "Fleet", "adas": "ADAS", "can": "CAN", "bms": "BMS"}.get(event["source"], "N/A")
            assert row[1] == expected_system


@pytest.mark.parametrize("kind, pattern", [("excel", r"\.xlsx$"), ("pdf", r"\.pdf$")])
def test_excel_and_pdf_exports_download_a_file(feed_page: AlertsFeedPage, tmp_path, kind, pattern):
    load = feed_page.select_range(WEEK)                     # 'Today' can be empty (Monday morning): an empty feed has nothing to export
    assert load.total > 0, "no alerts in the last 7 days to export"
    download = feed_page.export(kind)
    assert re.search(r"^Advanced_Alerts_Feed", download.suggested_filename) and re.search(pattern, download.suggested_filename)
    assert _saved(download, tmp_path).stat().st_size > 0


@pytest.mark.known_defect
@pytest.mark.xfail(strict=True, reason="D11: the export omits the App / Email / WhatsApp columns that the table shows")
def test_export_has_every_table_column(feed_page: AlertsFeedPage, tmp_path):
    feed_page.select_range(WEEK)
    header = next(csv.reader(open(_saved(feed_page.export("csv"), tmp_path), encoding="utf-8-sig", newline="")))
    assert {"App", "Email", "WhatsApp"} <= set(header)


# ------------------------------------------------------------------ pinned defects through the UI
@pytest.mark.known_defect
@pytest.mark.xfail(strict=True, reason="D3: ADAS rows show 'Email: Yes' for alerts whose delivery state is SKIPPED (nothing was sent)")
def test_adas_rows_do_not_claim_delivery_for_skipped_notifications(feed_page: AlertsFeedPage):
    load = feed_page.select_range(WEEK)
    feed_page.filter.apply_filters(System="ADAS")
    feed_page.pagination.set_rows_per_page(100)
    feed_page.page.wait_for_timeout(300)
    index = _by_key(load.events)
    claimed = [r["Sr No"] for r in feed_page.rows()
               if (_event_for(r, index)["delivery"] or {}).get("state") == "SKIPPED" and "Yes" in (r["Email"], r["WhatsApp"])]
    assert not claimed, f"rows claiming delivery although SKIPPED: {claimed[:5]}"


@pytest.mark.known_defect
@pytest.mark.xfail(strict=True, reason="D9: the subtitle says the feed lists CAN and ADAS alerts although Fleet alerts dominate")
def test_subtitle_names_every_system_shown(feed_page: AlertsFeedPage):
    assert "Fleet" in feed_page.subtitle.first.inner_text()


@pytest.mark.known_defect
@pytest.mark.xfail(strict=True, reason="Candidate C1 (unconfirmed): events from the new 'trip' source (Route Deviation, Stop Skipped) show a blank Category")
def test_every_row_shows_a_category(feed_page: AlertsFeedPage):
    load = feed_page.select_range(WEEK)
    if not any(e["source"] not in KNOWN for e in load.events):
        pytest.skip("no events from an unknown source in the last 7 days")
    feed_page.pagination.set_rows_per_page(100)
    feed_page.page.wait_for_timeout(300)
    assert all(r["Category"] for r in feed_page.rows())


@pytest.mark.known_defect
@pytest.mark.xfail(strict=True, reason="Candidate C2 (unconfirmed): the System filter has no option for the new 'trip' source, so those alerts cannot be filtered")
def test_system_filter_offers_every_source_present_in_the_data(feed_page: AlertsFeedPage):
    load = feed_page.select_range(WEEK)
    sources = {e["source"] for e in load.events}
    if sources <= KNOWN:
        pytest.skip("every event source in the data is a known one (the 'trip' source seen on 2026-11-21 is no longer reported)")
    feed_page.filter.open()
    options = {o.lower() for o in feed_page.filter.options("System")}
    feed_page.filter.close()
    assert sources <= options, f"sources without a filter option: {sources - options}"


# ------------------------------------------------------------------ FEED-025: real empty state (main test account has no alerts)
def test_real_empty_state_on_an_account_without_alerts(authenticated_page):
    page = AlertsFeedPage(authenticated_page)
    page.open()
    if not page.is_empty():
        pytest.skip("the main test account has alerts today; no empty state to observe")
    assert page.header_counts() == (0, 0)
    assert page.empty_message.is_visible()
    assert page.table.row_count() == 0

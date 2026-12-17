"""Advanced Alerts > Analytics - UI tests with hybrid UI-vs-API validation.

Primary oracle: the JSON body of the very `alert_analytics` response the page received after a click (so the
check is deterministic on live data). Independent oracle: a separate API call with the ADAS_TEST token, compared
with retries. Read-only. CSV ids: ANA-001..ANA-023.

Pinned known defect (written to the intended behaviour, xfail strict): D5 trend tooltip without severity breakdown.
"""
import datetime as dt
import json
import re

import pytest

from Pages.advanced_alerts_analytics_page import KPI_LABELS, SEVERITIES, SYSTEMS, AnalyticsPage
from Utils.alerts_helpers import eventually

pytestmark = [pytest.mark.alerts, pytest.mark.alerts_ui]

RANGES = [7, 14, 30]


def _pct(count: int, total: int) -> float:
    return round(count / total * 100, 2) if total else 0.0


def _label(iso_day: str) -> str:
    d = dt.date.fromisoformat(iso_day)
    return f"{d.day:02d} {d:%b}"             # the tooltip zero-pads the day: "01 Nov"


# ------------------------------------------------------------------ ANA-001: page and defaults
def test_page_opens_with_default_range_and_all_sections(analytics_page: AnalyticsPage):
    page = analytics_page.page
    assert analytics_page.is_on_path(AnalyticsPage.PATH)
    assert analytics_page.date_range.labels() == ["Last 7 days", "Last 14 days", "Last 30 days"]
    assert analytics_page.date_range.selected() == "Last 7 days"
    assert set(analytics_page.kpis()) == set(KPI_LABELS)
    for heading in ("Alerts by Severity", "Alerts by System", "Alert Trend", "Top Alert Types", "Acknowledgement", "Units with Most Alerts"):
        assert page.get_by_role("heading", name=heading).is_visible(), f"section '{heading}' missing"


# ------------------------------------------------------------------ ANA-002..009: KPI cards against the response
@pytest.mark.parametrize("days", RANGES)
def test_kpi_cards_match_the_response(analytics_page: AnalyticsPage, days):
    body = analytics_page.select_range(days)["data"]
    s = body["summary"]
    assert analytics_page.date_range.selected() == f"Last {days} days"
    k = analytics_page.kpis()
    assert k["Total Alerts"].value == s["total"] == analytics_page.header_total()
    assert k["Critical"].value == s["critical_open"]
    assert float(k["Critical"].detail.rstrip("%")) == pytest.approx(_pct(s["critical_open"], s["total"]), abs=0.01)
    assert k["Today"].value == s["today"] and "since midnight" in k["Today"].detail
    assert k["Units with Alerts"].value == s["vehicles_with_alerts"]
    mf = s["most_frequent_type"]
    if mf:
        assert k["Most Frequent Type"].value == mf["count"] and k["Most Frequent Type"].detail == mf["label"]


# ------------------------------------------------------------------ ANA-011/012/013: distributions
@pytest.mark.parametrize("days", [7, 30])
def test_severity_distribution_matches_the_response(analytics_page: AnalyticsPage, days):
    d = analytics_page.select_range(days)["data"]
    expected = {x["key"].capitalize(): x["count"] for x in d["by_severity"]}
    legend = analytics_page.severity_legend()
    assert set(legend) == set(SEVERITIES)
    for name in SEVERITIES:
        count, pct = legend[name]
        assert count == expected[name]
        assert pct == pytest.approx(_pct(count, d["summary"]["total"]), abs=0.01)
    assert sum(count for count, _ in legend.values()) == d["summary"]["total"]
    assert analytics_page.severity_chart.get_attribute("aria-label") == f"Alerts by severity, {d['summary']['total']} total"


@pytest.mark.parametrize("days", [7, 30])
def test_system_distribution_matches_the_response(analytics_page: AnalyticsPage, days):
    d = analytics_page.select_range(days)["data"]
    expected = {x["key"]: x["count"] for x in d["by_source"]}
    legend = analytics_page.system_legend()
    assert set(legend) == set(SYSTEMS)
    for name in SYSTEMS:
        assert legend[name][0] == expected[name.lower()], f"{name} count differs"
    if all(key in {s.lower() for s in SYSTEMS} for key, count in expected.items() if count):
        assert sum(count for count, _ in legend.values()) == d["summary"]["total"]
    assert analytics_page.system_chart.get_attribute("aria-label") == f"Alerts by system, {d['summary']['total']} total"


@pytest.mark.known_defect
@pytest.mark.xfail(strict=True, reason="Candidate C3 (unconfirmed): the legend lists only CAN/ADAS/BMS/Fleet although the API returned a 5th source ('trip', seen 2026-11-21)")
def test_system_legend_lists_every_source_in_the_response(analytics_page: AnalyticsPage):
    d = analytics_page.select_range(7)["data"]
    sources = {x["key"] for x in d["by_source"] if x["count"]}
    if sources <= {s.lower() for s in SYSTEMS}:
        pytest.skip("every source in the response is one of CAN/ADAS/BMS/Fleet (the 'trip' source is no longer reported)")
    assert sum(count for count, _ in analytics_page.system_legend().values()) == d["summary"]["total"]


# ------------------------------------------------------------------ ANA-021 / ANA-022
def test_acknowledgement_card_matches_the_funnel(analytics_page: AnalyticsPage):
    d = analytics_page.select_range(7)["data"]
    ack = analytics_page.acknowledgement()
    assert ack["Acknowledged"] == d["funnel"]["acknowledged"]
    assert ack["Unacknowledged"] == d["funnel"]["unacknowledged"]
    assert ack["All alerts"] == d["funnel"]["total"] == d["summary"]["total"]
    assert ack["Resolved"] == d["funnel"]["resolved"] and ack["Need acknowledgement"] == d["summary"]["needs_ack"]
    assert ack["Acknowledged"] + ack["Unacknowledged"] == ack["All alerts"]


def test_units_table_matches_top_vehicles(analytics_page: AnalyticsPage):
    d = analytics_page.select_range(7)["data"]
    assert analytics_page.units_table.headers() == ["S.No.", "Unit", "Alerts", "Share"]
    rows = analytics_page.units()
    assert len(rows) == len(d["top_vehicles"])
    for position, (row, vehicle) in enumerate(zip(rows, d["top_vehicles"]), start=1):
        assert row["S.No."] == str(position) and row["Unit"] == vehicle["veh_reg"] and int(row["Alerts"]) == vehicle["count"]
        assert float(row["Share"].rstrip("%")) == pytest.approx(vehicle["count"] / d["summary"]["total"] * 100, abs=0.51)


# ------------------------------------------------------------------ ANA-014: one bar per day, tooltip total = API count
@pytest.mark.parametrize("days", [7, 30])
def test_trend_bars_show_the_daily_counts(analytics_page: AnalyticsPage, days):
    d = analytics_page.select_range(days)["data"]
    trend = d["trend"]
    assert len(trend) == days and sum(p["count"] for p in trend) == d["summary"]["total"]
    analytics_page.page.wait_for_timeout(800)               # let the bars finish animating
    tips = analytics_page.trend_tooltips()
    missing = [p["date"] for p in trend if _label(p["date"]) not in tips]
    assert not missing, f"no tooltip found for {missing}"
    for point in trend:
        assert tips[_label(point["date"])]["total"] == point["count"], f"{point['date']}: tooltip differs from the API count {point['count']}"


@pytest.mark.known_defect
@pytest.mark.xfail(strict=True, reason="D5: the trend tooltip shows only 'Alerts' and 'Total'; its subtitle promises a severity breakdown")
def test_trend_tooltip_shows_a_severity_breakdown(analytics_page: AnalyticsPage):
    d = analytics_page.select_range(7)["data"]
    busiest = max(d["trend"], key=lambda p: p["count"])
    analytics_page.page.wait_for_timeout(800)
    tip = analytics_page.trend_tooltips().get(_label(busiest["date"]))
    assert tip is not None, "tooltip for the busiest day not found"
    assert any(re.match(r"^(Critical|High|Medium|Low)\b", line) for line in tip["lines"][1:]), tip["lines"]


# ------------------------------------------------------------------ ANA-016 (presence); values need hover support, deferred
def test_top_types_chart_is_present_and_bounded(analytics_page: AnalyticsPage):
    d = analytics_page.select_range(7)["data"]
    assert analytics_page.top_types_chart.is_visible()
    assert 1 <= len(d["top_types"]) <= 5 and d["top_types"] == sorted(d["top_types"], key=lambda t: -t["count"])


# ------------------------------------------------------------------ ANA-019: reload
def test_reload_reissues_the_call_without_doubling_counts(analytics_page: AnalyticsPage):
    before = analytics_page.kpi("Total Alerts").value
    body = analytics_page.reload()
    after = analytics_page.kpi("Total Alerts").value
    assert after == body["data"]["summary"]["total"]
    assert before <= after < max(before * 1.5, before + 25), "counts jumped after Reload (doubling?)"


# ------------------------------------------------------------------ ANA-010: rapid switching keeps the LAST selection
def test_rapid_range_switching_ends_on_the_last_selection(analytics_page: AnalyticsPage):
    page = analytics_page.page
    calls = []

    def on_response(response):
        if "alert_analytics.php" in response.url and response.request.method == "POST":
            try:
                calls.append((json.loads(response.request.post_data or "{}").get("days"), response.json()["data"]["summary"]["total"]))
            except Exception:
                pass

    page.on("response", on_response)
    for days in (30, 14, 30, 7):
        analytics_page.date_range.select(f"Last {days} days")
    page.wait_for_timeout(3500)
    page.remove_listener("response", on_response)
    assert analytics_page.date_range.selected() == "Last 7 days"
    last_7 = [total for days, total in calls if days == 7]
    assert last_7, "no response for the final selection"
    assert analytics_page.kpi("Total Alerts").value == last_7[-1], "stale response overwrote the final selection"


# ------------------------------------------------------------------ hybrid: UI vs an independent API call
def test_total_alerts_matches_an_independent_api_call(analytics_page: AnalyticsPage, adas_api):
    def snapshot():
        analytics_page.select_range(7)
        ui = analytics_page.kpi("Total Alerts").value
        api = adas_api.post("alert_analytics", {"days": 7, "top": 5}).data["summary"]["total"]
        return (ui, api), ui == api
    ui, api = eventually(snapshot, attempts=4, delay=3)
    assert ui == api, "the screen and the API disagree for the same window (live data may have changed; retried 4 times)"


# ------------------------------------------------------------------ ANA-017 / ANA-023: states
def test_real_zero_alert_state_shows_the_empty_message(authenticated_page):
    """REAL zero state: the main test account has no alerts (API: total 0, most_frequent_type null). No mock needed."""
    page = AnalyticsPage(authenticated_page)
    with authenticated_page.expect_response(lambda r: "alert_analytics.php" in r.url and r.request.method == "POST") as info:
        page.nav.open("Analytics")
    summary = info.value.json()["data"]["summary"]
    page.wait_loaded()
    assert summary["total"] == 0 and summary["most_frequent_type"] is None
    assert page.is_empty() and page.empty_hint.is_visible()
    assert page.header_total() == 0
    assert page._kpi_label("Total Alerts").count() == 0 or not page._kpi_label("Total Alerts").is_visible()
    body = authenticated_page.locator("body").inner_text()
    assert "NaN" not in body and "undefined" not in body and "Infinity" not in body
    assert page.reload_button.is_enabled() and page.date_range.selected() == "Last 7 days"


@pytest.mark.allow_server_error
def test_api_failure_does_not_break_the_page_and_reload_recovers(adas_alerts_page):
    """MOCKED 500 on alert_analytics. Asserts only what must hold in any sensible design: no NaN/undefined,
    the page stays usable, and Reload recovers once the API works again (the error wording is not asserted)."""
    page = AnalyticsPage(adas_alerts_page)
    handler = lambda route: route.fulfill(status=500, content_type="application/json", body=json.dumps({"status": False, "message": "mocked failure"}))
    adas_alerts_page.route(re.compile(r"alert_analytics\.php"), handler)
    page.nav.open("Analytics")
    page.wait_for_visible(page.heading)
    page.page.wait_for_timeout(1500)
    body = page.page.locator("body").inner_text()
    assert "NaN" not in body and "undefined" not in body
    assert page.reload_button.is_visible() and page.reload_button.is_enabled()
    adas_alerts_page.unroute(re.compile(r"alert_analytics\.php"), handler)
    recovered = page.reload()
    page.page.wait_for_timeout(800)
    assert page.kpi("Total Alerts").value == recovered["data"]["summary"]["total"]

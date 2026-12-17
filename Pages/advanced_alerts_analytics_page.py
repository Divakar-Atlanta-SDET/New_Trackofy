import re
from dataclasses import dataclass

from playwright.sync_api import Page

from Pages.advanced_alerts_nav_page import PATHS, AdvancedAlertsNav
from Pages.base_page import BasePage
from components.data_table import DataTable
from components.date_range_buttons import DateRangeButtons

ANALYTICS_CALL = re.compile(r"alert_analytics\.php")
KPI_LABELS = ("Total Alerts", "Critical", "Today", "Units with Alerts", "Most Frequent Type")
SEVERITIES = ("Critical", "High", "Medium", "Low")
SYSTEMS = ("CAN", "ADAS", "BMS", "Fleet")
_LEGEND = re.compile(r"^\s*(?P<name>[A-Za-z ]+?)\s+(?P<count>[\d,]+)\s*·\s*(?P<pct>[\d.]+)%\s*$")


@dataclass
class Kpi:
    label: str
    value: int
    detail: str          # second line of the card: 'alerts', '5.25%', 'since midnight', 'units', or the type name


class AnalyticsPage(BasePage):
    """Settings > Advanced Alerts > Analytics.

    Locators were captured from the live accessibility tree (2026-11-21): heading `Analytics`, button group
    `Date range`, button `Reload analytics`, KPI cards (label paragraph + value paragraph, no role), legend
    list items for severity/system/acknowledgement, a single `table` for 'Units with Most Alerts', and charts
    exposed as `img` with an accessible name. Dependency note: the KPI cards and the header count have no role or
    test id (developers cannot add one for now) - they are read through their label text.
    """

    PATH = PATHS["Analytics"]

    def __init__(self, page: Page):
        super().__init__(page)
        self.nav = AdvancedAlertsNav(page)
        self.heading = page.get_by_role("heading", name="Analytics", level=1)
        self.date_range = DateRangeButtons(page)
        self.reload_button = page.get_by_role("button", name="Reload analytics")
        self.header_count = page.get_by_role("main").last.get_by_role("strong").first   # '305' in 'N alerts' (scoped: toasts also use <strong>)
        self.units_table = DataTable(page)                               # the only table on this page
        self.trend_chart = page.get_by_role("img", name="Alerts per day", exact=True)
        self.top_types_chart = page.get_by_role("img", name="Top alert types")
        self.severity_chart = page.get_by_role("img", name=re.compile(r"^Alerts by severity"))
        self.system_chart = page.get_by_role("img", name=re.compile(r"^Alerts by system"))
        self.acknowledgement_chart = page.get_by_role("img", name=re.compile(r"^Acknowledged"))
        self._tooltip_total = page.get_by_text(re.compile(r"^Total:\s*\d+$"))
        # Confirmed live on an account with zero alerts: cards and charts are replaced by this message
        self.empty_message = page.get_by_text("No alerts in this period", exact=True)
        self.empty_hint = page.get_by_text("Try a longer date range.", exact=True)

    # ------------------------------------------------------------------ navigation
    def open(self):
        self.nav.open("Analytics")
        self.wait_loaded()

    def wait_loaded(self):
        self.wait_for_visible(self.heading)
        self.wait_for_visible(self.date_range.group)
        self.wait_for_visible(self._kpi_label("Total Alerts").or_(self.empty_message))

    def is_empty(self) -> bool:
        return self.empty_message.count() > 0 and self.empty_message.is_visible()

    # ------------------------------------------------------------------ actions that return the API response
    def select_range(self, days: int) -> dict:
        """Make 'Last N days' the active range and return the JSON body of the alert_analytics response.

        Confirmed live: clicking the range that is ALREADY selected sends no request, so in that case the
        Reload button is used to obtain a fresh response for the same range."""
        if self.date_range.selected() == f"Last {days} days":
            return self.reload()
        with self.page.expect_response(lambda r: ANALYTICS_CALL.search(r.url) and r.request.method == "POST") as info:
            self.date_range.select(f"Last {days} days")
        return info.value.json()

    def reload(self) -> dict:
        with self.page.expect_response(lambda r: ANALYTICS_CALL.search(r.url) and r.request.method == "POST") as info:
            self.reload_button.click()
        return info.value.json()

    # ------------------------------------------------------------------ KPI cards
    def _kpi_label(self, label: str):
        # KPI cards are plain paragraphs: the label text is the only anchor ('.first' = the card, not a chart legend)
        return self.page.get_by_text(label, exact=True).first

    def kpi(self, label: str) -> Kpi:
        card = self._kpi_label(label).locator("xpath=..")               # exception to role-first: no role exists
        lines = [line.strip() for line in card.inner_text().splitlines() if line.strip()]
        return Kpi(label=label, value=int(lines[1].replace(",", "")), detail=lines[2] if len(lines) > 2 else "")

    def kpis(self) -> dict[str, Kpi]:
        return {label: self.kpi(label) for label in KPI_LABELS}

    def header_total(self) -> int:
        return int(self.header_count.inner_text().replace(",", ""))

    # ------------------------------------------------------------------ legends
    def _legend(self, names: tuple[str, ...]) -> dict[str, tuple[int, float]]:
        pattern = re.compile(rf"^\s*({'|'.join(names)})\s+[\d,]+\s*·")
        out = {}
        for text in self.page.get_by_role("listitem").filter(has_text=pattern).all_inner_texts():
            match = _LEGEND.match(" ".join(text.split()))
            if match:
                out[match["name"]] = (int(match["count"].replace(",", "")), float(match["pct"]))
        return out

    def severity_legend(self) -> dict[str, tuple[int, float]]:
        return self._legend(SEVERITIES)

    def system_legend(self) -> dict[str, tuple[int, float]]:
        return self._legend(SYSTEMS)

    # ------------------------------------------------------------------ acknowledgement card
    def acknowledgement(self) -> dict[str, int]:
        result = {}
        pattern = re.compile(r"^\s*(Acknowledged|Unacknowledged|All alerts)\s+([\d,]+)\s*$")
        for text in self.page.get_by_role("listitem").filter(has_text=re.compile(r"^\s*(Acknowledged|Unacknowledged|All alerts)\s*\d")).all_inner_texts():
            match = pattern.match(" ".join(text.split()))
            if match:
                result[match[1]] = int(match[2].replace(",", ""))
        footer = self.page.get_by_text(re.compile(r"\d+\s*Resolved\s*\d+\s*Need acknowledgement")).first.inner_text()
        resolved, need = re.search(r"(\d+)\s*Resolved\s*(\d+)\s*Need acknowledgement", " ".join(footer.split())).groups()
        result["Resolved"], result["Need acknowledgement"] = int(resolved), int(need)
        return result

    # ------------------------------------------------------------------ units table
    def units(self) -> list[dict[str, str]]:
        return self.units_table.as_dicts()

    # ------------------------------------------------------------------ trend chart tooltips
    def trend_tooltip(self, index: int, bars: int, expected_label: str, attempts: int = 4) -> dict | None:
        """Hover bar `index` of `bars` (bars are evenly spaced: centre = (index + 0.5) / bars of the width) and read
        the tooltip as {'date', 'alerts', 'total'}. Retries with a small nudge until the tooltip names `expected_label`."""
        self.trend_chart.scroll_into_view_if_needed()
        box = self.trend_chart.bounding_box()
        for nudge in (0, -0.15, 0.15, -0.3, 0.3)[:attempts]:
            x = box["x"] + box["width"] * (index + 0.5 + nudge) / bars
            self.page.mouse.move(x, box["y"] + box["height"] * 0.7)
            try:
                self._tooltip_total.first.wait_for(state="visible", timeout=1500)
            except Exception:
                continue
            lines = [line.strip() for line in self._tooltip_total.first.locator("xpath=..").inner_text().splitlines() if line.strip()]
            if lines and lines[0] == expected_label:
                numbers = {k.rstrip(":").lower(): int(v) for k, v in (l.split(":") for l in lines[1:] if ":" in l)}
                return {"date": lines[0], **numbers, "lines": lines}
        return None

    def trend_tooltips(self, step_px: int = 6) -> dict[str, dict]:
        """Sweep the pointer across the trend chart and collect every tooltip as {label: {'alerts', 'total', 'lines'}}.
        Position-independent (works for 7, 14 or 30 bars): each tooltip names its own date, so a late-updating tooltip
        can never be attributed to the wrong bar."""
        self.trend_chart.scroll_into_view_if_needed()
        box = self.trend_chart.bounding_box()
        y = box["y"] + box["height"] * 0.7
        found: dict[str, dict] = {}
        x = box["x"] + 2
        while x < box["x"] + box["width"] - 2:
            self.page.mouse.move(x, y)
            x += step_px
            try:
                self._tooltip_total.first.wait_for(state="visible", timeout=250)
                lines = [line.strip() for line in self._tooltip_total.first.locator("xpath=..").inner_text().splitlines() if line.strip()]
            except Exception:
                continue
            if lines and lines[0] not in found:
                numbers = {k.rstrip(":").lower(): int(v) for k, v in (l.split(":") for l in lines[1:] if ":" in l)}
                found[lines[0]] = {**numbers, "lines": lines}
        return found

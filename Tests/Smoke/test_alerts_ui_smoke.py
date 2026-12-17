"""Advanced Alerts - UI smoke tests (read-only). Analytics now; Alerts Feed and Alert List join as their page
objects are added. Run the whole fast set with: pytest -m alerts_smoke --env staging
"""
import pytest

from Pages.advanced_alerts_analytics_page import KPI_LABELS, AnalyticsPage

pytestmark = [pytest.mark.alerts, pytest.mark.alerts_ui, pytest.mark.alerts_smoke]


def test_analytics_opens_from_the_settings_menu(analytics_page: AnalyticsPage):
    assert analytics_page.is_on_path(AnalyticsPage.PATH)
    assert analytics_page.nav.visible_submodules() == ["Analytics", "Alerts Feed", "Alert List"]
    assert analytics_page.date_range.selected() == "Last 7 days"
    assert list(analytics_page.kpis()) == list(KPI_LABELS)


def test_analytics_total_matches_the_response_for_every_range(analytics_page: AnalyticsPage):
    for days in (7, 14, 30):
        body = analytics_page.select_range(days)
        assert analytics_page.kpi("Total Alerts").value == body["data"]["summary"]["total"], f"Last {days} days"

import re

from playwright.sync_api import Page

from Pages.advanced_alerts_rule_form_page import RuleFormPage

_NOT_ALARMS = {"Select All Alarms", "ADAS", "Driving", "DSM", "BSD", "Device", "App", "Email", "WhatsApp"}   # group and channel checkboxes
_COUNTER = re.compile(r"(\d+)\s+alarm\(s\)\s+×\s+(\d+)\s+unit\(s\)\s+=\s+(\d+)\s+alert\(s\)")


class AdasFormPage(RuleFormPage):
    """ADAS Alert Configuration form (the 'ADAS Alert Configuration' entry of the alert type list).

    Confirmed live (2026-11-23): sections 1 Alert type, 2 Select Unit (MDVR units with an IMEI only), 3 ADAS Alarm Catalogue
    (searchbox 'Search alarms', checkbox 'Select All Alarms', 5 group checkboxes and one checkbox per alarm, live counter
    'N alarm(s) × M unit(s) = K alert(s)'), 4 Priority (combobox, stored as Critical / Warning / Low), 5 Delivery,
    6 Active Hours, 7 Notifications (App / WhatsApp / Email), 8 Acknowledgement. There is NO severity select.
    DANGER (why the QA unit is not B123459): saving creates one rule per alarm x unit and RE-SAVING an existing pair UPDATES
    it, so the form must only ever be saved for a pair no real rule covers (the qa_adas_target fixture checks that).
    """

    def __init__(self, page: Page):
        super().__init__(page)
        self.priority = page.get_by_role("combobox", name="Priority")
        self.alarm_search = page.get_by_role("searchbox", name="Search alarms")
        self.select_all = page.get_by_role("checkbox", name="Select All Alarms")
        self.counter = page.get_by_role("paragraph").filter(has_text=re.compile(r"alarm\(s\)"))

    def alarm(self, name: str):
        return self.page.get_by_role("checkbox", name=name, exact=True)

    def select_alarm(self, name: str):
        self.alarm(name).check()

    def alarm_names(self) -> list[str]:
        """Names of the alarm checkboxes currently listed (group and channel checkboxes excluded)."""
        names = re.findall(r'- checkbox "([^"]+)"', self._content.aria_snapshot())
        return [n for n in names if n not in _NOT_ALARMS]

    def search_alarms(self, text: str):
        self.alarm_search.fill(text)
        self.page.wait_for_timeout(400)

    def counts(self) -> tuple[int, int, int]:
        """(alarms, units, alerts) from the live counter."""
        m = _COUNTER.search(" ".join(self.counter.first.inner_text().split()))
        return tuple(int(g) for g in m.groups())

    def priority_text(self) -> str:
        return self.priority.inner_text().strip()

import re

from playwright.sync_api import Page, expect

from Pages.advanced_alerts_rule_form_page import RuleFormPage

CONDITION_FIELDS = {"High": ("High limit",), "Low": ("Low limit",), "Range": ("Min", "Max")}   # confirmed live 2026-11-23


class CanFormPage(RuleFormPage):
    """CAN Parameter Alert form ('CAN Parameter Alert' entry of the alert type list).

    Confirmed live (2026-11-23): sections Alert type, Select Unit (a 'CAN protocol' select, then 'Select Units' which only
    works once a protocol is chosen), Conditions (Severity, Metric, Condition High / Low / Range, limit spinbuttons, 'Add
    condition' / 'Remove condition'; 'A value exactly on a limit does not alert.'), Schedule, Delivery, Notifications,
    Acknowledgement, Enabled. 'Select Units' only appears once a protocol is chosen. The protocol list shows 'name (unit count)', metrics show 'label (unit)'.
    """

    def __init__(self, page: Page):
        super().__init__(page)
        self.protocol = page.get_by_role("combobox", name="CAN protocol")
        self.metric = page.get_by_role("combobox", name="Metric")
        self.condition = page.get_by_role("combobox", name="Condition")
        self.add_condition = page.get_by_role("button", name="Add condition")
        self.remove_condition = page.get_by_role("button", name="Remove condition")
        self.limit_note = page.get_by_text("A value exactly on a limit does not alert.")

    def _options(self, combobox) -> list[str]:
        combobox.click()
        options = [t.strip() for t in self.page.get_by_role("listbox").get_by_role("option").all_inner_texts()]
        self.page.keyboard.press("Escape")
        return options

    def protocol_options(self) -> list[str]:
        return self._options(self.protocol)

    def metric_options(self) -> list[str]:
        return self._options(self.metric)

    def condition_options(self) -> list[str]:
        return self._options(self.condition)

    def select_protocol(self, label: str):
        self._choose(self.protocol, label)
        self.page.wait_for_timeout(800)            # units and metrics load asynchronously

    def select_metric(self, label: str):
        self._choose(self.metric, label)

    def select_condition(self, mode: str):
        self._choose(self.condition, mode)
        for label in CONDITION_FIELDS[mode]:
            expect(self.limit(label)).to_be_visible()            # the limit fields are re-rendered after the choice

    def limit(self, label: str):
        """Limit spinbutton; once a metric is chosen its label carries the metric unit, e.g. 'High limit (°C)'."""
        return self.page.get_by_role("spinbutton", name=re.compile(rf"^{re.escape(label)}( \(.*\))?$"))

    def limit_unit_suffix(self, label: str) -> str | None:
        """The '(°C)' part of the limit label, or None when there is none."""
        name = re.search(r'spinbutton "([^"]*)"', self.limit(label).aria_snapshot())
        found = re.search(r"\((.*)\)$", name.group(1)) if name else None
        return found.group(1) if found else None

    def limit_labels(self) -> list[str]:
        """Labels of the limit spinbuttons currently shown for the selected condition mode."""
        return [label for mode in CONDITION_FIELDS.values() for label in mode if self.limit(label).count()]

    def set_limits(self, mode: str, *values: int | float):
        self.select_condition(mode)
        for label, value in zip(CONDITION_FIELDS[mode], values):
            self.limit(label).fill(str(value))

    def protocol_text(self) -> str:
        return self.protocol.inner_text().strip()

    def metric_text(self) -> str:
        return self.metric.inner_text().strip()

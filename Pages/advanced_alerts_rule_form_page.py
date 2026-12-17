import re

from playwright.sync_api import Locator, Page

from Pages.base_page import BasePage

SECTION_TITLES = ("Alert type", "Select Unit", "Conditions", "Severity bands", "Schedule", "Delivery", "Notifications",
                  "Acknowledgement", "Escalation", "ADAS Alarm Catalogue", "Priority", "Active Hours")
_SECTION = re.compile(r"(?<!\S)(\d) (" + "|".join(re.escape(t) for t in SECTION_TITLES) + r")(?!\w)")
DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


class RuleFormPage(BasePage):
    """The Create Alert / Edit Alert form (`/settings/advanced-alerts/rules/new` and `.../{id}/edit`), common part.

    Locators captured from the live accessibility tree (2026-11-21/23). Confirmed facts:
    - Progressive form: only section 1 shows until an alert type is chosen; 'Create Alert' is disabled until then.
    - Sections are `text: "<n> <title>"` and numbers are NOT re-flowed (Fleet types without severity bands show 1,2,3,5...).
    - Validation: clicking Create with missing data sends nothing; it shows the banner 'Please fix the highlighted
      sections before saving.' and one `role=alert` per problem ('Select at least one unit.', 'Speed: enter a value.').
    - Client-side limits (attributes): Alert Name maxlength 120; Cooldown min 0 / max 1440; Alert / Hour min 1.
    - Edit mode uses the same form with 'Cancel' and 'Save changes'.
    SAFETY: nothing here bypasses the browser-level guard (Utils/alerts_ui_guard.py): only QA_AUTO_ records, disabled and
    App-only, can ever leave the browser.
    """

    def __init__(self, page: Page):
        super().__init__(page)
        self.heading = page.get_by_role("heading", level=1)
        self.back_button = page.get_by_role("button", name="Back to previous page")
        self.cancel_button = page.get_by_role("button", name="Cancel", exact=True)
        self.create_button = page.get_by_role("button", name="Create Alert", exact=True)
        self.save_button = page.get_by_role("button", name="Save changes", exact=True)
        self.alert_type = page.get_by_role("combobox", name="Select Alert Type")
        self.name = page.get_by_role("textbox", name="Alert Name")
        self.severity = page.get_by_role("combobox", name="Severity")
        self.units = page.get_by_role("combobox", name="Select Units")
        self.scope = page.get_by_role("group", name="Alert scope")
        self.start_time = page.get_by_role("combobox", name="Start time")
        self.end_time = page.get_by_role("combobox", name="End time")
        self.every_day = page.get_by_role("button", name="Every day", exact=True)
        self.delivery_mode = page.get_by_role("group", name="Delivery mode")
        self.cooldown = page.get_by_role("spinbutton", name="Cooldown (minutes)")
        self.alerts_per_hour = page.get_by_role("spinbutton", name="Alert / Hour")
        self.require_ack = page.get_by_role("switch", name="Require acknowledgement")
        self.enabled = page.get_by_role("switch", name="Enabled")
        self.banner = page.get_by_text("Please fix the highlighted sections before saving.")
        self.problems = page.get_by_role("alert")
        self._content = page.get_by_role("main").nth(1)

    # ------------------------------------------------------------------ opening
    def wait_loaded(self):
        self.wait_for_visible(self.alert_type)

    # ------------------------------------------------------------------ helpers
    def _choose(self, combobox: Locator, option: str):
        combobox.click()
        self.page.get_by_role("listbox").get_by_role("option", name=option, exact=True).click()

    def section_titles(self) -> list[tuple[int, str]]:
        text = " ".join(self._content.inner_text().split())
        return [(int(n), title) for n, title in _SECTION.findall(text)]

    def type_options(self) -> list[str]:
        self.alert_type.click()
        options = [t.strip() for t in self.page.get_by_role("listbox").get_by_role("option").all_inner_texts()]
        self.page.keyboard.press("Escape")
        return options

    # ------------------------------------------------------------------ section 1
    def select_type(self, label: str):
        self._choose(self.alert_type, label)
        self.page.wait_for_timeout(600)

    def selected_type(self) -> str:
        return self.alert_type.inner_text().strip()

    def set_name(self, value: str):
        self.name.fill(value)

    def severity_text(self) -> str:
        return self.severity.inner_text().strip()

    def set_severity(self, label: str):
        self._choose(self.severity, label)

    # ------------------------------------------------------------------ section 2
    def select_units(self, *registrations: str):
        self.units.click()
        for registration in registrations:
            self.page.get_by_role("option", name=registration, exact=True).click()
        self.page.keyboard.press("Escape")

    def selected_units_text(self) -> str:
        return self.units.inner_text().strip()

    # ------------------------------------------------------------------ schedule / delivery
    def day_pressed(self, day: str) -> bool:
        return self.page.get_by_role("button", name=day, exact=True).get_attribute("aria-pressed") == "true"

    def days_pressed(self) -> list[str]:
        return [d for d in DAYS if self.day_pressed(d)]

    def toggle_day(self, day: str):
        self.page.get_by_role("button", name=day, exact=True).click()

    def schedule_text(self) -> tuple[str, str]:
        return self.start_time.input_value(), self.end_time.input_value()

    def delivery_mode_selected(self) -> str | None:
        pressed = self.delivery_mode.get_by_role("button", pressed=True)
        return pressed.inner_text().strip() if pressed.count() == 1 else None

    def set_cooldown(self, value: int | str):
        self.cooldown.fill(str(value))

    def set_alerts_per_hour(self, value: int | str):
        self.alerts_per_hour.fill(str(value))

    # ------------------------------------------------------------------ notifications / acknowledgement
    def channel(self, label: str) -> Locator:
        return self.page.get_by_role("checkbox", name=label, exact=True)

    def channels_checked(self) -> list[str]:
        return [c for c in ("App", "Email", "WhatsApp") if self.channel(c).count() and self.channel(c).is_checked()]

    def set_app_only(self):
        for label in ("Email", "WhatsApp"):
            if self.channel(label).count() and self.channel(label).is_checked():
                self.channel(label).uncheck()
        if not self.channel("App").is_checked():
            self.channel("App").check()

    def set_enabled(self, on: bool):
        if self.enabled.is_checked() != on:
            self.enabled.click()

    def set_require_ack(self, on: bool):
        if self.require_ack.is_checked() != on:
            self.require_ack.click()

    # ------------------------------------------------------------------ outcome
    def problem_messages(self) -> list[str]:
        return [" ".join(t.split()).replace("error_outline ", "") for t in self.problems.all_inner_texts()]

    def submit(self, endpoint: str = "alert_rule_create", edit: bool = False) -> tuple[int, dict]:
        """Click Create Alert (or Save changes) and return (HTTP status, JSON body) of the request it sends."""
        button = self.save_button if edit else self.create_button
        with self.page.expect_response(lambda r: f"{endpoint}.php" in r.url and r.request.method == "POST") as info:
            button.click()
        response = info.value
        return response.status, response.json()

    def requests_to(self, endpoint: str) -> "RequestCounter":
        return RequestCounter(self.page, endpoint)


class RequestCounter:
    """Counts requests to one endpoint while it is attached (use to prove that nothing was sent)."""

    def __init__(self, page: Page, endpoint: str):
        self.count = 0
        self._page, self._endpoint = page, endpoint
        page.on("request", self._on_request)

    def _on_request(self, request):
        if self._endpoint in request.url and request.method == "POST":
            self.count += 1

    def stop(self):
        self._page.remove_listener("request", self._on_request)


class FleetFormPage(RuleFormPage):
    """Fleet alert form, Speed Alert specifics: 'Operator' select and 'Value (km/h)' (min 1 / max 200)."""

    def __init__(self, page: Page):
        super().__init__(page)
        self.operator = page.get_by_role("combobox", name="Operator")
        self.speed_value = page.get_by_role("spinbutton", name="Value (km/h)")
        # the live summary is a paragraph whose text is split across inline elements, so match by role + content
        self.summary = page.get_by_role("paragraph").filter(has_text=re.compile(r"Speed Alert: when Speed"))

    def set_speed(self, operator: str, value: int | str):
        self._choose(self.operator, operator)
        self.speed_value.fill(str(value))

    def operator_text(self) -> str:
        return self.operator.inner_text().strip()

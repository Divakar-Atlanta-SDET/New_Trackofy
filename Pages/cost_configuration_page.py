import re
from playwright.sync_api import Page
from Pages.settings_page import SettingsListPage


class CostTypesPage(SettingsListPage):
    """Settings > Cost Configuration > Cost Types list
    (`/settings/cost-configuration/cost-types`). Row actions (report §4.2):
    "Rate list of <name>", "Set fleet rate for <name>", and either a
    disabled lock ("<name> is a standard cost type, read only") or
    "Edit cost type <name>" for custom types. Custom cost types have no
    delete/deactivate action in the UI (confirmed in the QA report) -- any
    custom type this suite creates is permanent, same accumulation
    trade-off already accepted for archived QA routes.
    """

    def __init__(self, page: Page):
        super().__init__(page, add_button_name="Add Cost Type")
        self.filter_btn = page.get_by_role("button", name=re.compile(r"^Filter", re.I))
        self.km_miles_toggle = page.get_by_role("button", name=re.compile("km|miles", re.I))

    def _row(self, cost_type_name: str):
        self.search_and_wait(cost_type_name)
        return self.row_containing(cost_type_name)

    def rate_list_button(self, cost_type_name: str):
        return self._row(cost_type_name).get_by_role("button", name=re.compile(f"Rate list of {re.escape(cost_type_name)}", re.I))

    def set_fleet_rate_button(self, cost_type_name: str):
        return self._row(cost_type_name).get_by_role("button", name=re.compile(f"Set fleet rate for {re.escape(cost_type_name)}", re.I))

    def edit_button(self, cost_type_name: str):
        return self._row(cost_type_name).get_by_role("button", name=re.compile(f"Edit cost type {re.escape(cost_type_name)}", re.I))

    def lock_button(self, cost_type_name: str):
        """Disabled lock icon on a standard (non-editable) cost type --
        tooltip/accessible name "<name> is a standard cost type, read only"
        (report §4.2)."""
        return self._row(cost_type_name).get_by_role(
            "button", name=re.compile(f"{re.escape(cost_type_name)} is a standard cost type", re.I)
        )

    def open_create_cost_type(self) -> "CostTypeDialog":
        self.add_btn.click()
        dialog = CostTypeDialog(self.page)
        self.wait_for_visible(dialog.name_input)
        return dialog

    def open_edit_cost_type(self, cost_type_name: str) -> "CostTypeDialog":
        self.edit_button(cost_type_name).click()
        dialog = CostTypeDialog(self.page)
        self.wait_for_visible(dialog.name_input)
        return dialog

    def open_set_fleet_rate(self, cost_type_name: str) -> "SetRateDialog":
        self.set_fleet_rate_button(cost_type_name).click()
        dialog = SetRateDialog(self.page)
        self.wait_for_visible(dialog.save_btn)
        return dialog

    def open_rate_list(self, cost_type_name: str) -> "RateListDialog":
        self.rate_list_button(cost_type_name).click()
        dialog = RateListDialog(self.page)
        self.wait_for_visible(dialog.heading)
        return dialog

    def open_filter_panel(self):
        self.filter_btn.click()
        self.page.wait_for_timeout(500)


class CostTypeDialog:
    """Add / Edit Cost Type dialog (report §4.3). Short Code auto-uppercases
    and silently strips characters outside `^[A-Z0-9_]+$`; duplicate check
    is case-insensitive."""

    def __init__(self, page: Page):
        self.page = page
        dialog = page.get_by_role("dialog")
        self.name_input = dialog.get_by_label(re.compile("Cost Type Name", re.I))
        self.short_code_input = dialog.get_by_label(re.compile("Short Code", re.I))
        self.category_select = dialog.get_by_label(re.compile(r"^Category", re.I))
        self.applies_to_select = dialog.get_by_label(re.compile(r"^Applies To", re.I))
        self.reports_under_select = dialog.get_by_label(re.compile("Reports Under", re.I))
        self.rate_basis_select = dialog.get_by_label(re.compile("Rate Basis", re.I))
        # Confirmed live 2026-12-07: this button's icon isn't aria-hidden the
        # way Cancel's is -- its accessible NAME is just "Create Cost Type"
        # (or "Save Changes" on Edit), not "Save ..." as the visible icon
        # ligature text suggests. Same inconsistency already documented for
        # Trip Management's own "Configuration" button -- filtered by
        # visible text content instead (any button whose icon isn't "close").
        self.save_btn = dialog.locator("button").filter(has_not_text=re.compile("close", re.I))
        self.cancel_btn = dialog.get_by_role("button", name=re.compile("Cancel", re.I))

    def _choose(self, select_locator, option_label: str):
        select_locator.click()
        self.page.wait_for_timeout(300)
        self.page.get_by_role("option", name=re.compile(re.escape(option_label), re.I)).first.click()
        self.page.wait_for_timeout(300)

    def fill(self, name: str, short_code: str, category: str, applies_to: str, reports_under: str, rate_basis: str):
        self.name_input.fill(name)
        self.short_code_input.fill(short_code)
        self._choose(self.category_select, category)
        self._choose(self.applies_to_select, applies_to)
        self._choose(self.reports_under_select, reports_under)
        self._choose(self.rate_basis_select, rate_basis)

    def save(self):
        self.save_btn.click()
        self.page.wait_for_timeout(1200)


class SetRateDialog:
    """Set Rate dialog (report §4.4): Applies To* (Whole fleet / Unit /
    Driver / Route -- deliberately no Trip option, even for Trip-level cost
    types, confirmed live -- see CC-02), scope entity*, Rate*, Effective
    From*, Reason*, and a live preview line."""

    def __init__(self, page: Page):
        self.page = page
        dialog = page.get_by_role("dialog")
        self.dialog = dialog
        self.applies_to_select = dialog.get_by_label(re.compile(r"^Applies To", re.I))
        self.rate_input = dialog.get_by_label(re.compile(r"^Rate", re.I))
        self.effective_from_input = dialog.get_by_label(re.compile("Effective From", re.I))
        # Confirmed live 2026-12-07: this is a plain <textarea> with no
        # label association get_by_label can resolve (0 matches) -- the
        # dialog has exactly one textarea, so target it directly.
        self.reason_input = dialog.locator("textarea")
        self.preview_text = dialog.get_by_text(re.compile("is estimated", re.I))
        # Confirmed live 2026-12-07: unlike CostTypeDialog's Save button,
        # this one's accessible name genuinely is "Save Rate" -- the
        # text-content-filter workaround isn't needed here, and would
        # wrongly also match this dialog's own "Open calendar" button.
        self.save_btn = dialog.get_by_role("button", name=re.compile(r"^Save", re.I))
        self.cancel_btn = dialog.get_by_role("button", name=re.compile("Cancel", re.I))

    def _choose(self, select_locator, option_label: str):
        select_locator.click()
        self.page.wait_for_timeout(300)
        self.page.get_by_role("option", name=re.compile(re.escape(option_label), re.I)).first.click()
        self.page.wait_for_timeout(300)

    def select_scope(self, applies_to: str, entity_label: str | None = None):
        """`applies_to` is "Whole fleet" (default, no further field), "Unit",
        "Driver" or "Route". When it's a scoped option, a matching field
        appears (e.g. get_by_label("Unit")) -- looked up by that same name
        rather than a fixed index, since the field only exists after this
        choice is made."""
        self._choose(self.applies_to_select, applies_to)
        if entity_label is not None:
            scope_field = self.dialog.get_by_label(re.compile(re.escape(applies_to), re.I))
            self._choose(scope_field, entity_label)

    def _pick_date_from_calendar(self, date: str):
        """Same readonly-input/calendar-popup pattern already confirmed on
        Trip Management's "Trip Start Date" field (Pages/trip_management_page.py)
        -- "Effective From" opens via its own "Open calendar" button rather
        than accepting fill(). date: DD/MM/YYYY."""
        day, _month, _year = date.split("/")
        self.dialog.get_by_role("button", name=re.compile("Open calendar", re.I)).first.click()
        self.page.wait_for_timeout(500)
        cell = self.page.locator(".mat-calendar-body-cell:not(.mat-calendar-body-disabled)").get_by_text(
            str(int(day)), exact=True
        )
        cell.first.click()
        self.page.wait_for_timeout(300)

    def fill(self, rate: str, effective_from: str, reason: str):
        self.rate_input.fill(str(rate))
        self._pick_date_from_calendar(effective_from)
        self.reason_input.fill(reason)

    def save(self):
        self.save_btn.click()
        self.page.wait_for_timeout(1200)


class RateListDialog:
    """Rate List dialog (report §4.5): Sr No, Applies To, Rate, From, Until
    ("In force" or a date), Reason, Stop toggle (enabled only on the
    in-force row)."""

    def __init__(self, page: Page):
        self.page = page
        self.heading = page.get_by_role("heading", name=re.compile("Rate list", re.I))
        self.rows = page.get_by_role("dialog").locator("table tbody tr")
        # Confirmed live 2026-12-08: an unanchored "Close" regex also matches
        # the dialog's own icon-only "Close dialog" (X) button -- 2 elements,
        # strict-mode violation. The text action button's accessible name is
        # exactly "Close".
        self.close_btn = page.get_by_role("dialog").get_by_role("button", name="Close", exact=True)

    def row_count(self) -> int:
        return self.rows.count()

    def in_force_row(self):
        return self.rows.filter(has_text=re.compile("In force", re.I))

    def row_texts(self) -> list[str]:
        return self.rows.all_inner_texts()

    def stop_rate(self, row_index: int = 0):
        """No-ops when the toggle is disabled -- confirmed live 2026-12-07:
        a future-dated rate (effective_from in the future) can't be stopped
        before it starts, so its toggle is natively disabled rather than
        just visually locked. Nothing to clean up in that case."""
        row = self.rows.nth(row_index)
        toggle = row.locator("[role=switch]")
        if toggle.count():
            if toggle.first.is_disabled():
                return
            toggle.first.click()
        else:
            row.get_by_role("button", name=re.compile("Stop", re.I)).first.click()
        self.page.wait_for_timeout(800)

    def close(self):
        self.close_btn.click()
        self.page.wait_for_timeout(500)

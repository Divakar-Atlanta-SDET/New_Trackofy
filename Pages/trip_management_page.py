import re
from playwright.sync_api import Locator, Page
from Pages.base_page import BasePage
from Pages.settings_page import SettingsListPage


class TripManagementPage(SettingsListPage):
    """Settings > Trip Management list (`/settings/trip-management`). Row
    actions carry real aria-labels (confirmed live 2026-12-07, same
    redesign style as Route Management): "View trip details", "Edit trip",
    "Start trip", "Confirm trip as owner", "Complete trip", "Cancel trip".

    Per the exploratory QA report (Trackofy_Trip_and_Cost_Configuration_QA_Report.md),
    trips cannot be deleted -- only cancelled -- and Trip Name is
    auto-generated (TR-000NNN), never user-settable.
    """

    def __init__(self, page: Page):
        super().__init__(page, add_button_name="Add Trip")

    # ------------------------------------------------------------ navigation
    def open_create_trip(self) -> "TripFormPage":
        # Same fixed-position Feedback widget (Bug_Report.md #76) that can
        # block a row's Cancel button can also sit over Add Trip -- hide it
        # first, same fix as cancel_trip()/back_to_list().
        self.wait_for_loading_to_finish()
        self.add_btn.click()
        form = TripFormPage(self.page)
        form.expect_path("/settings/trip/create-trip")
        self.wait_for_visible(form.create_btn)
        return form

    def open_configuration(self) -> "TripConfigPage":
        # Confirmed live 2026-12-07: the list header's own "Configuration"
        # button's accessible name is unreliable to match by role (its icon
        # ligature isn't marked aria-hidden the way the side-nav's icons
        # are, so get_by_role name matching against it was flaky/timed out
        # even when the button was present and visible). A plain text-content
        # filter on <button> is more reliable -- excluding "Alert
        # Configuration" and "Cost Configuration" (the side-nav's own leaves,
        # which also contain the word "Configuration").
        config_btn = (
            self.page.locator("button")
            .filter(has_text=re.compile("Configuration"))
            .filter(has_not_text=re.compile("Alert", re.I))
            .filter(has_not_text=re.compile("Cost", re.I))
        )
        self.wait_for_visible(config_btn.first, timeout=20000)
        config_btn.first.click()
        page = TripConfigPage(self.page)
        page.expect_path("/settings/trip/settings")
        return page

    def open_details(self, trip_name: str) -> "TripDetailsPage":
        self._row(trip_name).get_by_role("button", name="View trip details").click()
        details = TripDetailsPage(self.page)
        details.wait_for_visible(details.heading)
        return details

    def open_edit(self, trip_name: str) -> "TripFormPage":
        self._row(trip_name).get_by_role("button", name="Edit trip").click()
        form = TripFormPage(self.page)
        form.expect_path("/settings/trip/create-trip")
        self.wait_for_visible(form.banner)
        return form

    # ------------------------------------------------------------ row lookup
    def _row(self, trip_name: str):
        self.search_and_wait(trip_name)
        return self.row_containing(trip_name)

    def row_actions(self, trip_name: str) -> dict[str, Locator]:
        row = self._row(trip_name)
        return {
            "view": row.get_by_role("button", name="View trip details"),
            "edit": row.get_by_role("button", name="Edit trip"),
            "start": row.get_by_role("button", name="Start trip"),
            "confirm_owner": row.get_by_role("button", name="Confirm trip as owner"),
            "complete": row.get_by_role("button", name="Complete trip"),
            "cancel": row.get_by_role("button", name="Cancel trip"),
        }

    # ------------------------------------------------------------ lifecycle
    def open_confirm_owner_dialog(self, trip_name: str) -> "ConfirmOwnerDialog":
        self._row(trip_name).get_by_role("button", name="Confirm trip as owner").click()
        dialog = ConfirmOwnerDialog(self.page)
        self.wait_for_visible(dialog.confirm_btn)
        return dialog

    def open_start_trip_dialog(self, trip_name: str) -> "StartTripDialog":
        self._row(trip_name).get_by_role("button", name="Start trip").click()
        dialog = StartTripDialog(self.page)
        self.wait_for_visible(dialog.latitude_input)
        return dialog

    def open_cancel_trip_dialog(self, trip_name: str) -> "CancelTripDialog":
        self._row(trip_name).get_by_role("button", name="Cancel trip").click()
        dialog = CancelTripDialog(self.page)
        self.wait_for_visible(dialog.reason_input)
        return dialog

    def cancel_all_active_for_unit(self, unit_label: str, reason: str = "QA automation cleanup"):
        """Self-healing cleanup: cancels every still-active trip on this unit
        before a new one is created. Confirmed live 2026-12-07 -- this unit's
        route takes ~15h one-way, so ANY two "tomorrow" trips on it conflict
        regardless of what time-of-day each is scheduled for ("This unit
        already has a conflicting scheduled trip."), so a single leftover
        trip from an earlier run's failed teardown blocks every later
        create. Re-searches after each cancel since the row list reflows.
        Bumps rows-per-page to 50 (the max, confirmed live) first -- the
        default of 10 only ever exposed page 1 of this unit's results,
        letting an active trip on page 2+ silently survive cleanup
        (confirmed live 2026-12-07: TR-000043 sat unseen on a later page)."""
        self.pagination.change_rows_per_page(50)
        for _ in range(10):
            self.search_and_wait(unit_label)
            # The fixed-position Feedback widget (Bug_Report.md #76) can sit
            # on top of a row action near 40vh and block the click -- same
            # fix as TripDetailsPage.back_to_list().
            self.wait_for_loading_to_finish()
            rows = self.table.locator("tbody tr")
            cancelled_one = False
            for i in range(rows.count()):
                row = rows.nth(i)
                # Confirmed live 2026-12-07: a terminal row's Cancel button
                # is blocked via CSS (pointer-events-none), not the native
                # disabled attribute -- is_disabled() doesn't see it and a
                # click on it just hangs. Checking the row's own Status
                # text is more robust than the button's state.
                row_text = row.inner_text()
                if "Cancelled" in row_text or "Completed" in row_text:
                    continue
                cancel_btn = row.get_by_role("button", name="Cancel trip")
                if cancel_btn.count():
                    cancel_btn.click()
                    dialog = CancelTripDialog(self.page)
                    self.wait_for_visible(dialog.reason_input)
                    dialog.submit(reason)
                    cancelled_one = True
                    break
            if not cancelled_one:
                break
        self.clear_search_and_wait()

    def cancel_trip(self, trip_name: str, reason: str = "QA automation cleanup"):
        """Cancels a trip (the only teardown mechanism -- trips cannot be
        deleted). Tolerates the row already being gone (already cancelled by
        an earlier run) as a no-op, same discipline as RouteManagementPage.archive_route."""
        row = self._row(trip_name)
        try:
            row.wait_for(state="visible", timeout=5000)
        except Exception:
            self.clear_search_and_wait()
            return
        self.wait_for_loading_to_finish()
        actions = row.get_by_role("button", name="Cancel trip")
        if actions.is_disabled():
            self.clear_search_and_wait()
            return
        dialog = self.open_cancel_trip_dialog(trip_name)
        dialog.submit(reason)
        self.clear_search_and_wait()


class ConfirmOwnerDialog:
    def __init__(self, page: Page):
        self.page = page
        self.confirm_btn = page.get_by_role("dialog").get_by_role("button", name=re.compile("Confirm", re.I))
        self.cancel_btn = page.get_by_role("dialog").get_by_role("button", name=re.compile("Cancel", re.I))

    def confirm(self):
        self.confirm_btn.click()
        self.page.wait_for_timeout(800)

    def cancel(self):
        self.cancel_btn.click()
        self.page.wait_for_timeout(500)


class StartTripDialog:
    """"Enter the unit's actual starting coordinates" dialog -- Latitude
    [-90, 90], Longitude [-180, 180], confirmed live (report §3.8)."""

    def __init__(self, page: Page):
        self.page = page
        dialog = page.get_by_role("dialog")
        self.latitude_input = dialog.get_by_label(re.compile("Latitude", re.I))
        self.longitude_input = dialog.get_by_label(re.compile("Longitude", re.I))
        self.submit_btn = dialog.get_by_role("button", name=re.compile(r"^Start Trip$", re.I))
        self.cancel_btn = dialog.get_by_role("button", name=re.compile("Cancel", re.I))

    def fill(self, latitude: str, longitude: str):
        self.latitude_input.fill(str(latitude))
        self.longitude_input.fill(str(longitude))

    def cancel(self):
        self.cancel_btn.click()
        self.page.wait_for_timeout(500)


class CancelTripDialog:
    """"Tell us why this trip is being cancelled" -- Cancellation reason
    required, 0/500 counter (report §3.8)."""

    def __init__(self, page: Page):
        self.page = page
        dialog = page.get_by_role("dialog")
        self.reason_input = dialog.get_by_label(re.compile("Cancellation reason", re.I))
        self.submit_btn = dialog.get_by_role("button", name=re.compile(r"^(Cancel Trip|Submit|Confirm)$", re.I))
        self.dismiss_btn = dialog.get_by_role("button", name=re.compile(r"^(Close|Back|No)$", re.I))

    def submit(self, reason: str):
        self.reason_input.fill(reason)
        self.submit_btn.click()
        self.page.wait_for_timeout(1000)


class TripFormPage(BasePage):
    """Create Trip / Edit Trip (`/settings/trip/create-trip` for both --
    Edit carries no trip id in the URL, confirmed live, report TM-24).

    Confirmed live 2026-12-07: Select Route / Select Unit / Frequency /
    "Start Time (IST)" (Custom) are Angular Material comboboxes reachable
    via get_by_label; "Trip Start Date (IST)" is a plain textbox. Journey
    Type and Driver were not directly confirmed (Driver only appears after
    Unit selection, per the report) -- their accessors follow the same
    get_by_label combobox pattern used everywhere else in this form and
    should be spot-checked the first time a Journey-Type/Driver test runs.
    """

    def __init__(self, page: Page):
        super().__init__(page)
        self.banner = page.get_by_text(re.compile("Only the scheduled start date and time can be changed", re.I))

        # Confirmed live 2026-12-07: these are Angular Material mat-selects --
        # a bare get_by_label matches BOTH the combobox and its own open
        # listbox panel (both share the same aria-labelledby), the same
        # strict-mode collision already documented in
        # ManageRouteUnitsDialog (route_page.py). Scoped to role=combobox
        # specifically, same fix used there.
        self.route_select = page.get_by_role("combobox", name=re.compile("Select Route", re.I))
        self.journey_type_select = page.get_by_role("combobox", name=re.compile("Journey Type", re.I))
        self.return_leg_select = page.get_by_role("combobox", name=re.compile("Return Leg", re.I))
        # Confirmed live 2026-12-07: these render as role=spinbutton, not
        # textbox -- get_by_label alone didn't resolve them.
        self.rotation_input = page.get_by_role("spinbutton", name=re.compile(r"^Rotation$", re.I))
        self.gap_input = page.get_by_role("spinbutton", name=re.compile(r"Gap", re.I))
        self.unit_select = page.get_by_role("combobox", name=re.compile("Select Unit", re.I))
        self.driver_select = page.get_by_role("combobox", name=re.compile(r"^Driver$", re.I))
        self.frequency_select = page.get_by_role("combobox", name=re.compile(r"^Frequency$", re.I))

        self.custom_start_date_input = page.get_by_label(re.compile(r"Trip Start Date", re.I))
        self.custom_start_time_input = page.get_by_role("combobox", name=re.compile(r"^Start Time", re.I))
        self.daily_first_run_date_input = page.get_by_label(re.compile(r"First Run Date", re.I))
        self.daily_starts_at_input = page.get_by_role("combobox", name=re.compile(r"Starts At", re.I))

        self.create_btn = page.get_by_role("button", name=re.compile(r"^Create Trip$", re.I))
        self.update_btn = page.get_by_role("button", name=re.compile(r"^Update Trip$", re.I))
        self.cancel_btn = page.get_by_role("button", name=re.compile(r"^Cancel$", re.I))
        self.reset_btn = page.get_by_role("button", name=re.compile(r"^Reset$", re.I))
        # Confirmed live 2026-12-07: this is a <button>, not a <link>, and
        # its ACCESSIBLE NAME is "Show the selected route on the map" --
        # the visible text "Show Route" is NOT part of the accessible name
        # Playwright matches against, so a name regex of "Show Route" alone
        # (matching the visible text) never resolves.
        self.show_route_link = page.get_by_role("button", name=re.compile("Show the selected route on the map", re.I))

    # ------------------------------------------------------------ mat-select helper
    def _choose_option(self, select_locator: Locator, option_label: str):
        select_locator.click()
        self.page.wait_for_timeout(300)
        self.page.get_by_role("option", name=re.compile(re.escape(option_label), re.I)).first.click()
        self.page.wait_for_timeout(300)

    def _choose_toggle_or_mat_option(self, select_locator: Locator, option_label: str):
        """Journey Type and Return Leg were NOT confirmed live as
        mat-selects (report wording -- "One Way (default), Round Trip,
        Rotation Trip" -- reads more like a segmented toggle-button group
        than a dropdown, and they didn't resolve as role=combobox during
        exploration). Tries the mat-select open-then-pick-option flow first;
        if that locator isn't even present, falls back to clicking a
        directly-visible button/radio with the option's own label -- the
        shape of a toggle-button-group instead. Whichever this app actually
        uses, spot-check the first time a Journey-Type/Return-Leg test runs."""
        if select_locator.count():
            self._choose_option(select_locator, option_label)
            return
        direct = self.page.get_by_role("button", name=re.compile(re.escape(option_label), re.I))
        if direct.count() == 0:
            direct = self.page.get_by_role("radio", name=re.compile(re.escape(option_label), re.I))
        direct.first.click()
        self.page.wait_for_timeout(300)

    def select_route(self, route_name: str):
        self.route_select.click()
        self.route_select.press_sequentially(route_name, delay=50)
        self.page.wait_for_timeout(800)
        self.page.get_by_role("option", name=re.compile(re.escape(route_name), re.I)).first.click()
        self.page.wait_for_timeout(500)

    def select_journey_type(self, label: str):
        self._choose_toggle_or_mat_option(self.journey_type_select, label)

    def select_return_leg(self, label: str):
        self._choose_toggle_or_mat_option(self.return_leg_select, label)

    def select_unit(self, unit_label: str):
        self.unit_select.click()
        self.unit_select.press_sequentially(unit_label, delay=50)
        self.page.wait_for_timeout(800)
        self.page.get_by_role("option", name=re.compile(re.escape(unit_label), re.I)).first.click()
        self.page.wait_for_timeout(500)

    def select_driver(self, label: str):
        self._choose_option(self.driver_select, label)

    def select_frequency(self, label: str):
        self._choose_option(self.frequency_select, label)

    def _pick_date_from_calendar(self, date: str):
        """Trip Start Date / First Run Date inputs are readonly -- confirmed
        live, fill() times out with "element is not editable". The field can
        only be set through its Material datepicker popup: open it via the
        "Open calendar" button (same one test_ct_11_past_dates_disabled
        already opens) and click the day cell matching date's day-of-month,
        scoped to the non-disabled .mat-calendar-body-cell cells.
        ponytail: assumes the target day falls in the month the calendar
        opens on (true for tomorrow_ddmmyyyy() except across a month
        boundary) -- add next-month navigation if a farther-out date is
        ever needed."""
        day, _month, _year = date.split("/")
        self.page.get_by_role("button", name=re.compile("Open calendar", re.I)).first.click()
        self.page.wait_for_timeout(500)
        # Confirmed live 2026-12-07: the day cell's own text is padded
        # (" 8 ", not "8") -- a regex get_by_text doesn't trim that the way
        # exact=True string matching does, so a bare "^8$" regex matches
        # nothing even though the cell is genuinely there.
        cell = self.page.locator(".mat-calendar-body-cell:not(.mat-calendar-body-disabled)").get_by_text(
            str(int(day)), exact=True
        )
        cell.first.click()
        self.page.wait_for_timeout(300)

    def set_custom_schedule(self, date: str, time: str):
        """date: DD/MM/YYYY, time: HH:MM (24h) -- report confirms 15-min
        slot dropdown + typed HH:MM both work."""
        self._pick_date_from_calendar(date)
        self.custom_start_time_input.click()
        self.custom_start_time_input.press_sequentially(time, delay=50)
        self.page.keyboard.press("Tab")
        self.page.wait_for_timeout(300)

    def set_daily_schedule(self, date: str, time: str):
        self._pick_date_from_calendar(date)
        self.daily_starts_at_input.click()
        self.daily_starts_at_input.press_sequentially(time, delay=50)
        self.page.keyboard.press("Tab")
        self.page.wait_for_timeout(300)

    # ------------------------------------------------------------ submit
    def create_trip(self):
        self.create_btn.click()
        self.page.wait_for_timeout(1500)

    def update_trip(self):
        self.update_btn.click()
        self.page.wait_for_timeout(1500)

    def cancel_form(self):
        self.cancel_btn.click()
        self.page.wait_for_timeout(1000)

    def reset_form(self):
        self.reset_btn.click()
        self.page.wait_for_timeout(500)

    def create_one_way_custom_trip(self, route_name: str, unit_label: str, date: str, time: str, driver_label: str) -> str:
        """Happy-path create: One Way (default) + Custom (default). Returns
        the created trip's auto-generated name (TR-000NNN) parsed from the
        success toast, per report §3.4 ("Success toast: 'Success - Trip
        TR-0000NN created successfully.'").

        Confirmed live 2026-12-07: QA_UNIT_LABEL does NOT auto-fill a driver
        -- Driver is a required field once Unit is selected, so
        `driver_label` must be passed explicitly."""
        self.select_route(route_name)
        self.select_unit(unit_label)
        self.page.wait_for_timeout(500)
        self.select_driver(driver_label)
        self.set_custom_schedule(date, time)
        self.create_trip()
        toast_text = self.contains_any_text(["created successfully"])
        match = None
        if toast_text:
            body = self.visible_text()
            match = re.search(r"TR-\d{6}", body)
        if not match:
            raise AssertionError(f"Trip creation did not show a success toast with a TR-000NNN id. Page text: {self.visible_text()[:500]!r}")
        return match.group(0)


class TripDetailsPage(BasePage):
    """Trip Details -- a real page (`/settings/trip-management?trip_id=<id>
    &trip_source=v2`), not a drawer (report §3.6)."""

    def __init__(self, page: Page):
        super().__init__(page)
        self.heading = page.get_by_role("heading", name=re.compile("Trip Details", re.I))
        # Confirmed live 2026-12-07: this button's icon isn't aria-hidden --
        # its accessible name is "arrow_back Back", not just "Back", so an
        # anchored ^Back$ regex matches nothing. Same icon-ligature
        # inconsistency already documented elsewhere in this module.
        self.back_btn = page.get_by_role("button", name=re.compile(r"Back", re.I))
        self.refresh_btn = page.get_by_role("button", name=re.compile(r"Refresh", re.I)).first
        self.add_cost_btn = page.get_by_role("button", name=re.compile(r"Add Cost", re.I))
        self.estimated_tile = page.get_by_text(re.compile(r"Estimated", re.I)).first
        self.actual_tile = page.get_by_text(re.compile(r"Actual cost", re.I)).first
        self.cost_difference_tile = page.get_by_text(re.compile(r"Cost difference", re.I)).first
        self.category_table = page.locator("table").last

    def all_text(self) -> str:
        return self.visible_text()

    def back_to_list(self) -> "TripManagementPage":
        # The fixed-position Feedback widget (Bug_Report.md #76, hidden by
        # wait_for_loading_to_finish's MutationObserver) can otherwise sit on
        # top of this Back button and block the click -- confirmed live.
        self.wait_for_loading_to_finish()
        self.back_btn.click()
        from Pages.trip_management_page import TripManagementPage
        list_page = TripManagementPage(self.page)
        list_page.wait_for_visible(list_page.heading)
        return list_page

    def open_add_cost(self) -> "AddTripCostDialog":
        self.add_cost_btn.click()
        dialog = AddTripCostDialog(self.page)
        self.wait_for_visible(dialog.save_btn)
        return dialog


class AddTripCostDialog:
    """Add Trip Cost dialog (report §3.7): Category*, Amount* (min 0.01),
    Currency* (default INR), FX rate to INR* (non-INR only), Expense Date*,
    Invoice no. (optional, max 64), Remark (optional, max 255, HTML-escaped
    on display)."""

    def __init__(self, page: Page):
        self.page = page
        dialog = page.get_by_role("dialog")
        self.category_select = dialog.get_by_label(re.compile("Category", re.I))
        self.amount_input = dialog.get_by_label(re.compile(r"^Amount", re.I))
        self.currency_select = dialog.get_by_label(re.compile(r"^Currency", re.I))
        self.fx_rate_input = dialog.get_by_label(re.compile("FX rate", re.I))
        self.expense_date_input = dialog.get_by_label(re.compile("Expense Date", re.I))
        self.invoice_input = dialog.get_by_label(re.compile("Invoice", re.I))
        self.remark_input = dialog.get_by_label(re.compile("Remark", re.I))
        self.save_btn = dialog.get_by_role("button", name=re.compile(r"^Save", re.I))
        self.cancel_btn = dialog.get_by_role("button", name=re.compile("Cancel", re.I))

    def select_category(self, label: str):
        self.category_select.click()
        self.page.wait_for_timeout(300)
        self.page.get_by_role("option", name=re.compile(re.escape(label), re.I)).first.click()
        self.page.wait_for_timeout(300)

    def select_currency(self, code: str):
        self.currency_select.click()
        self.page.wait_for_timeout(300)
        self.page.get_by_role("option", name=re.compile(re.escape(code), re.I)).first.click()
        self.page.wait_for_timeout(300)

    def _pick_date_from_calendar(self, date: str):
        """Expense Date is readonly -- same datepicker-popup pattern as
        TripFormPage._pick_date_from_calendar (confirmed live 2026-12-07:
        .fill() times out with "element is not editable" here too)."""
        day, _month, _year = date.split("/")
        self.page.get_by_role("button", name=re.compile("Open calendar", re.I)).first.click()
        self.page.wait_for_timeout(500)
        cell = self.page.locator(".mat-calendar-body-cell:not(.mat-calendar-body-disabled)").get_by_text(
            str(int(day)), exact=True
        )
        cell.first.click()
        self.page.wait_for_timeout(300)

    def fill(self, category: str, amount: str, currency: str = "INR", fx_rate: str | None = None,
             expense_date: str | None = None, invoice_no: str | None = None, remark: str | None = None):
        self.select_category(category)
        self.amount_input.fill(str(amount))
        if currency != "INR":
            self.select_currency(currency)
        if fx_rate is not None:
            self.fx_rate_input.fill(str(fx_rate))
        if expense_date is not None:
            self._pick_date_from_calendar(expense_date)
        if invoice_no is not None:
            self.invoice_input.fill(invoice_no)
        if remark is not None:
            self.remark_input.fill(remark)

    def save(self):
        self.save_btn.click()
        self.page.wait_for_timeout(1200)


class TripConfigPage(BasePage):
    """Trip Configuration (`/settings/trip/settings`) -- accordion sections,
    Save disabled until a valid change, "Unsaved Changes" badge (report §3.9).
    Saving changes fleet-wide behaviour -- tests must never call save() on
    a shared account; only the read-only validation flows (enter a value,
    read the error/Save-disabled state, then discard) are safe here.
    """

    def __init__(self, page: Page):
        super().__init__(page)
        self.back_btn = page.get_by_role("button", name=re.compile("Back to trips", re.I))
        self.discard_btn = page.get_by_role("button", name=re.compile(r"^Discard$", re.I))
        self.save_settings_btn = page.get_by_role("button", name=re.compile("Save Settings", re.I))
        self.unsaved_badge = page.get_by_text(re.compile("Unsaved Changes", re.I))
        self.dismiss_note_btn = page.get_by_text(re.compile("read-only for this scope", re.I)).locator(
            "xpath=following::button[1]"
        )
        self.apply_to_select = page.get_by_label(re.compile("These apply to", re.I))

    def field(self, label: str) -> Locator:
        return self.page.get_by_label(re.compile(re.escape(label), re.I))

    def expand_section(self, section_summary_text: str):
        # Confirmed live 2026-12-07: a plain text match can also hit the
        # section's own descriptive paragraph (e.g. "Configure trip
        # detection, arrival and timing rules" contains "Timing") before the
        # real accordion header, which always renders as a <span> (e.g.
        # "Timing & GPS") -- prefer that over the first text match.
        candidates = self.page.get_by_text(re.compile(re.escape(section_summary_text), re.I))
        spans = candidates.locator("xpath=self::span")
        target = spans.first if spans.count() else candidates.first
        target.click()
        self.page.wait_for_timeout(500)

    def set_field_and_blur(self, label: str, value: str):
        field = self.field(label)
        field.fill(str(value))
        self.page.keyboard.press("Tab")
        self.page.wait_for_timeout(300)

    def discard(self):
        """Discard opens a native browser confirm() dialog (report TC-07)."""
        self.page.once("dialog", lambda d: d.accept())
        self.discard_btn.click()
        self.page.wait_for_timeout(800)

    def back_to_trips(self) -> "TripManagementPage":
        self.wait_for_loading_to_finish()
        self.back_btn.click()
        list_page = TripManagementPage(self.page)
        list_page.wait_for_visible(list_page.heading)
        return list_page

import re
from playwright.sync_api import Locator, Page
from Pages.settings_page import SettingsListPage


class RouteManagementPage(SettingsListPage):
    """Route Management list + the dedicated Route Setup page (a full page
    with a map, not a dialog -- confirmed live at /settings/route/create-route).
    Origin/destination use a real Places-style autocomplete that returns
    live suggestions, confirmed workable via UI automation (unlike
    Geofence's freeform shape-drawing).

    Redesigned since the module was first automated (confirmed live
    2026-12-04): Vehicle type and Route code are now real fields, row
    actions carry real aria-labels (no more column-position guessing),
    "Delete" became "Archive", and stops now carry an activity type, dwell
    time and contact details. The old "Custom Route" manual-drawing tab is
    confirmed GONE in the redesign (0 tabs on the Route Setup page) -- not
    carried forward here.
    """

    def __init__(self, page: Page):
        super().__init__(page, add_button_name="Add Route")
        self.name_input = page.get_by_label("Route name")
        self.code_input = page.get_by_label("Route code")
        self.vehicle_type_select = page.get_by_label("Vehicle type")
        self.origin_input = page.get_by_placeholder("Search starting location")
        self.destination_input = page.get_by_placeholder("Search destination")
        self.add_stop_btn = page.get_by_role("button", name=re.compile(r"^Add stop", re.I))
        self.stop_on_map_btn = page.get_by_role("button", name=re.compile(r"Stop on map", re.I))
        self.optimize_btn = page.get_by_role("button", name=re.compile(r"^Optimize", re.I))
        self.preview_route_btn = page.get_by_role("button", name=re.compile(r"Preview route", re.I))
        self.save_btn = page.get_by_role("button", name=re.compile(r"^Save$", re.I))
        self.cancel_btn = page.get_by_role("button", name=re.compile(r"Cancel", re.I))
        self.reset_btn = page.get_by_role("button", name=re.compile(r"Reset", re.I))

        self.filter_btn = page.get_by_role("button", name=re.compile(r"^Filter"))
        self.archived_chip = page.get_by_role("button", name=re.compile(r"archived hidden", re.I))
        self.status_filter_select = page.get_by_role("combobox", name=re.compile(r"Current routes|Status", re.I))

    # ------------------------------------------------------------ vehicle type
    VEHICLE_TYPES = [
        "Car/Van", "Light commercial", "Heavy goods vehicle", "Governed",
        "Bus/staff transport", "Custom",
    ]

    def select_vehicle_type(self, label: str):
        # Match only the leading word (e.g. "Car" out of "Car/Van"), not the
        # full label: (a) a "/" inside a compiled regex breaks Playwright's
        # role-selector encoding (confirmed live -- InvalidSelectorError), and
        # (b) the option's real rendered text may space the slash differently
        # ("Car / Van") than this constant does, which a full-string substring
        # match would miss (confirmed live -- a plain-string match on the full
        # label timed out; matching just "Car" is what the capture script
        # that confirmed this flow actually used).
        leading_word = re.split(r"[\s/]", label, maxsplit=1)[0]
        self.vehicle_type_select.click()
        self.page.wait_for_timeout(300)
        self.page.get_by_role("option", name=re.compile(re.escape(leading_word), re.I)).first.click()
        self.page.wait_for_timeout(300)

    # ------------------------------------------------------------------ nav
    def open_create_route(self):
        self.add_btn.click()
        self.wait_for_visible(self.name_input)
        # The map/places widget can still be initializing after the page's
        # own DOM is ready -- typing into the search boxes before it's live
        # produced no suggestions at all (confirmed live).
        self.page.wait_for_timeout(2000)

    def pick_location(self, input_locator: Locator, query: str) -> str:
        """Type into an origin/destination/stop search box and pick the
        first live suggestion. Returns the resulting resolved value."""
        # The autocomplete's suggestion search is debounced off real
        # keystrokes -- .fill() sets the value without firing them, which
        # left the suggestion panel never opening (confirmed live, same
        # class of issue as the alert forms' masked timepicker inputs).
        # This is Google Places Autocomplete (confirmed live via the input's
        # own "pac-target-input" class), not a Material mat-select -- its
        # suggestions are real .pac-item rows, not <mat-option>. Clicking a
        # .pac-item is flaky (confirmed live: the suggestion panel's own
        # container intercepts the click while still positioning itself) --
        # keyboard selection (ArrowDown + Enter) is the standard, reliable
        # way to pick a Places Autocomplete suggestion. The live Places API
        # call itself is occasionally slow -- retry the keystrokes once
        # rather than fail outright on a single timeout.
        suggestion = self.page.locator(".pac-item:visible").first
        attempts = 3
        for attempt in range(attempts):
            input_locator.click()
            input_locator.press("Control+A")
            input_locator.press("Delete")
            input_locator.press_sequentially(query, delay=80)
            try:
                self.wait_for_visible(suggestion, timeout=8000)
                break
            except Exception:
                if attempt == attempts - 1:
                    raise
                self.page.wait_for_timeout(1500)
        input_locator.press("ArrowDown")
        self.page.wait_for_timeout(200)
        input_locator.press("Enter")
        self.page.wait_for_timeout(500)
        return input_locator.input_value()

    def add_stop(self, query: str) -> str:
        """Clicks Add stop and picks a location for the newly added field.
        Confirmed live: the new field's placeholder is "Search location",
        inserted BETWEEN origin ("Search starting location") and destination
        ("Search destination") in DOM order -- a generic "Search"-matching
        `.last` would incorrectly resolve to the destination field whenever
        destination is still present (it usually is), so this scopes to the
        stop's own distinct placeholder text instead."""
        self.add_stop_btn.click()
        self.page.wait_for_timeout(500)
        stop_input = self.page.get_by_placeholder("Search location").last
        self.wait_for_visible(stop_input)
        return self.pick_location(stop_input, query)

    def select_stop_activity(self, activity_name: str):
        """Sets the Activity for the most recently added stop (confirmed
        live: each stop has its own "Activity" mat-select, labeled exactly
        "Activity")."""
        activity_select = self.page.get_by_label("Activity", exact=True).last
        activity_select.click()
        self.page.wait_for_timeout(300)
        self.page.get_by_role("option", name=re.compile(re.escape(activity_name), re.I)).first.click()
        self.page.wait_for_timeout(300)

    def preview_route(self):
        self.preview_route_btn.click()
        self.page.wait_for_timeout(3000)

    def _recover_to_route_list(self):
        """A raw goto() back would hit NEW-1 (retest_bug_report.md) and
        bounce to /home again -- recover via the settings nav instead."""
        reopen = getattr(self, "reopen", None)
        if reopen is not None:
            reopen()
        else:
            from components.navbar import Navbar
            Navbar(self.page).go_to("Settings")
            self.page.get_by_role("button", name="Route Management", exact=True).click()
            self.expect_path("/settings/route")

    def create_route(self, name: str, origin_query: str, destination_query: str, vehicle_type: str = "Car/Van", code: str | None = None):
        """Vehicle type is required on Create (confirmed live: Save stays
        disabled without it) -- every caller must now supply one."""
        self.open_create_route()
        self.name_input.fill(name)
        if code:
            self.code_input.fill(code)
        self.select_vehicle_type(vehicle_type)
        self.pick_location(self.origin_input, origin_query)
        self.pick_location(self.destination_input, destination_query)
        self.preview_route()
        self.save_btn.click()
        # Bug_Report.md #12 (save redirecting to /home instead of the list)
        # is confirmed FIXED in the redesign -- save now lands directly back
        # on /settings/route. is_on_path check kept as a cheap safety net
        # rather than hard-failing if that ever regresses.
        self.expect_path("/settings/route")
        if not self.is_on_path("/settings/route"):
            self._recover_to_route_list()
        self.wait_for_loading_to_finish()
        self.page.wait_for_timeout(1000)

    def cancel_create_route(self):
        self.cancel_btn.click()
        self.page.wait_for_timeout(1500)
        if not self.is_on_path("/settings/route"):
            # Same redirect-to-/home quirk seen on save (Bug_Report.md #12)
            # -- confirmed live it can also happen on Cancel.
            self._recover_to_route_list()
        self.wait_for_loading_to_finish()

    # ------------------------------------------------------------ row actions
    # Confirmed live: every row action icon now carries a real aria-label
    # (no more column-position guessing, unlike this module's pre-redesign
    # shape) -- except the status toggle, which has none.
    def _row(self, route_name: str):
        """Searches for the route first rather than assuming it's on
        whatever page is currently loaded -- confirmed live this flakes once
        enough other routes exist that a given route is no longer on page 1.
        Searches on the first line only: a route_name read straight off a
        list cell can carry the route code stacked on a second line (e.g.
        "Name\\nCODE-1"), and the search box doesn't handle an embedded
        newline as a normal query (confirmed live). Also strips the search
        term down to plain word characters: a name containing brackets or
        hyphens (deliberately used by the bracket-stripping bug test) made
        the search return zero rows (confirmed live) -- a plain substring is
        still enough to find the right row via row_containing's own
        full-text filter below."""
        first_line = route_name.splitlines()[0]
        safe_term = re.sub(r"[^\w ]", "", first_line).strip() or first_line
        self.search_and_wait(safe_term)
        return self.row_containing(route_name)

    def show_route_button(self, route_name: str):
        return self._row(route_name).get_by_role("button", name="Show route on map")

    def assign_unit_button(self, route_name: str):
        return self._row(route_name).get_by_role("button", name="Assign unit to route")

    def details_button(self, route_name: str):
        return self._row(route_name).get_by_role("button", name="View route details")

    def edit_button(self, route_name: str):
        return self._row(route_name).get_by_role("button", name="Edit route")

    def archive_button(self, route_name: str):
        return self._row(route_name).get_by_role("button", name="Archive route")

    def status_toggle(self, route_name: str) -> Locator:
        return self._row(route_name).locator("[role=switch]")

    def archive_route(self, route_name: str):
        """Confirmed live: this shared staging account's route data can
        disappear on its own within seconds (other activity on the account,
        already noted in the exploration transcript and independently
        reconfirmed this session) -- if the row is simply gone by the time
        this runs, there's nothing left to archive, so that's treated as a
        no-op rather than a hard failure that would mask the test's own
        result with an unrelated cleanup error."""
        row = self._row(route_name)
        try:
            row.wait_for(state="visible", timeout=5000)
        except Exception:
            self.clear_search_and_wait()
            return
        row.get_by_role("button", name="Archive route").click()
        self.wait_for_visible(self.confirm_delete_btn)
        self.page.wait_for_timeout(400)
        self.confirm_delete_btn.click()
        self.wait_for_dialog_closed()
        self.row_containing(route_name).wait_for(state="hidden", timeout=self.DEFAULT_TIMEOUT_MS)
        self.clear_search_and_wait()

    # ------------------------------------------------------------ filter
    def open_filter_panel(self):
        self.filter_btn.click()
        self.page.wait_for_timeout(600)

    def apply_status_filter(self, label: str):
        self.status_filter_select.click()
        self.page.wait_for_timeout(300)
        self.page.get_by_role("option", name=re.compile(re.escape(label), re.I)).first.click()
        self.page.wait_for_timeout(500)

    # ------------------------------------------------------------ dialogs/drawer
    def open_assign_units(self, route_name: str) -> "ManageRouteUnitsDialog":
        self.assign_unit_button(route_name).click()
        dialog = ManageRouteUnitsDialog(self.page)
        self.wait_for_visible(dialog.heading)
        return dialog

    def open_route_details(self, route_name: str) -> "RouteDetailsDrawer":
        self.details_button(route_name).click()
        drawer = RouteDetailsDrawer(self.page)
        self.wait_for_visible(drawer.root)
        self.page.wait_for_timeout(500)
        return drawer

    def open_activity_types(self) -> "ActivityTypesDialog":
        self.page.get_by_role("button", name=re.compile("Activity types", re.I)).click()
        dialog = ActivityTypesDialog(self.page)
        self.wait_for_visible(dialog.heading)
        dialog.wait_for_types_loaded()
        return dialog


class ManageRouteUnitsDialog:
    """The "Manage Route Units" dialog opened from a route row -- a
    multi-select combobox of vehicles, nothing saved until "Save Changes"."""

    def __init__(self, page: Page):
        self.page = page
        self.heading = page.get_by_role("heading", name=re.compile("Manage Route Units", re.I))
        # The page also has its own page-size and language <select>s that
        # also carry role=combobox (confirmed live: a bare get_by_role
        # ("combobox") hit a strict-mode violation across 3 elements) --
        # this dialog's real vehicle picker has its own accessible name.
        self.vehicle_select = page.get_by_role("combobox", name="Select Units")
        self.save_btn = page.get_by_role("button", name=re.compile("Save Changes", re.I))
        self.cancel_btn = page.get_by_role("button", name=re.compile("Cancel", re.I))
        # Confirmed live: selecting a NEW unit reveals an "Assignment
        # schedule" section with From/To Time inputs -- Save Changes stays
        # disabled until both are filled for every newly-added unit.
        # Real Material timepicker comboboxes (confirmed live: formcontrolname
        # startTime/endTime, role=combobox with an associated listbox) -- a
        # bare get_by_label matches both the input and its listbox, so this
        # scopes to the combobox role specifically.
        self.from_time_input = page.get_by_role("combobox", name="From Time")
        self.to_time_input = page.get_by_role("combobox", name="To Time")

    def select_vehicle(self, label: str):
        self.vehicle_select.click()
        self.page.wait_for_timeout(300)
        self.page.get_by_role("option", name=re.compile(re.escape(label), re.I)).first.click()
        self.page.wait_for_timeout(300)
        self._close_select_panel()
        self._fill_default_schedule()

    def select_first_available_vehicle(self) -> str:
        """Picks whatever vehicle option is first in the list rather than a
        hardcoded identifier -- the combobox shows a reg/code-style label
        (e.g. "B123456"), not necessarily a friendly vehicle name, so
        there's no single stable value to hardcode here."""
        self.vehicle_select.click()
        self.page.wait_for_timeout(300)
        option = self.page.get_by_role("option").first
        option.wait_for(state="visible", timeout=15000)
        label = option.inner_text().strip()
        option.click()
        self.page.wait_for_timeout(300)
        self._close_select_panel()
        self._fill_default_schedule()
        return label

    def _close_select_panel(self):
        """Dismisses the open select panel by clicking its own CDK overlay
        backdrop rather than Escape -- the backdrop covers the whole dialog
        while the panel is open, so clicking any other element (e.g. the
        heading) is blocked by it until it's dismissed this way."""
        backdrop = self.page.locator(".cdk-overlay-backdrop")
        if backdrop.count():
            backdrop.first.click(force=True)
        self.page.wait_for_timeout(300)

    def _fill_default_schedule(self):
        """Fills a plain 09:00-18:00 schedule for the just-selected unit(s)
        -- required before Save Changes enables (confirmed live, see the
        from/to time inputs above). Masked time inputs in this app need real
        keystrokes, not .fill() (same class of issue as the Alerts forms'
        timepickers -- see base_page.py's type_into)."""
        if self.from_time_input.count() and self.to_time_input.count():
            self.from_time_input.click()
            self.from_time_input.press_sequentially("09:00 AM", delay=50)
            self.from_time_input.press("Enter")
            self.page.wait_for_timeout(300)
            self.to_time_input.click()
            self.to_time_input.press_sequentially("06:00 PM", delay=50)
            self.to_time_input.press("Enter")
            self.page.wait_for_timeout(300)

    def save(self):
        self.save_btn.click()
        self.page.wait_for_timeout(1500)

    def cancel(self):
        self.cancel_btn.click()
        self.page.wait_for_timeout(500)


class RouteDetailsDrawer:
    """The Route Details side drawer -- confirmed live this is a
    `mat-drawer.mat-drawer-opened`, not `role="dialog"` (no ARIA role
    present on it), so it needs a CSS-class scope, not a semantic one."""

    def __init__(self, page: Page):
        self.page = page
        self.root = page.locator("mat-drawer.mat-drawer-opened")
        self.heading = self.root.get_by_role("heading", name=re.compile("Route Details", re.I))
        self.history_link = self.root.get_by_role("link", name=re.compile("History", re.I))
        self.deactivate_btn = self.root.get_by_role("button", name=re.compile("Deactivate", re.I))
        self.archive_btn = self.root.get_by_role("button", name=re.compile("Archive", re.I))
        self.close_btn = self.root.get_by_role("button", name=re.compile("Close", re.I))

    def all_text(self) -> str:
        return self.root.inner_text()

    def close(self):
        if self.close_btn.count():
            self.close_btn.first.click()
        else:
            self.page.keyboard.press("Escape")
        self.root.wait_for(state="hidden", timeout=15000)


class ActivityTypesDialog:
    """Activity Types master-data dialog (opened from the list toolbar) --
    confirmed live this is a dialog, not a separate page, and the list is
    plain stacked text rows, not a real <table>/mat-table."""

    def __init__(self, page: Page):
        self.page = page
        self.heading = page.get_by_role("heading", name=re.compile("Activity Types", re.I))
        self.code_input = page.get_by_label(re.compile("^Code", re.I))
        # Confirmed live: the real label is "Activity name", not "Name" --
        # "^Name" never matched, hanging get_by_label for its full timeout.
        self.name_input = page.get_by_label(re.compile("Activity name", re.I))
        self.dwell_input = page.get_by_label(re.compile("Dwell", re.I))
        # Confirmed live: the button's real accessible name is "Add activity
        # type" (icon ligature "add" + that label), not a bare "Add" --
        # "^Add$" never matched, hanging get_by_role for its full timeout.
        self.add_btn = page.get_by_role("button", name=re.compile(r"Add activity type", re.I))
        self.close_btn = page.get_by_role("button", name=re.compile("Close", re.I))

    def all_text(self) -> str:
        return self.page.get_by_role("dialog").inner_text()

    def wait_for_types_loaded(self, timeout: int = 15000):
        """The "Existing activity types" list loads async behind a "Loading
        activities..." placeholder (confirmed live: reading the dialog's text
        right after it opens caught that placeholder, not the real rows)."""
        self.page.wait_for_function(
            "() => !document.querySelector('[role=dialog]')?.innerText.includes('Loading activities')",
            timeout=timeout,
        )
        self.page.wait_for_timeout(300)

    def add_type(self, code: str, name: str, dwell_minutes: int):
        self.code_input.fill(code)
        self.name_input.fill(name)
        self.dwell_input.fill(str(dwell_minutes))
        self.add_btn.click()
        self.page.wait_for_timeout(1000)

    def close(self):
        self.close_btn.click()
        self.page.wait_for_timeout(500)

import re

from playwright.sync_api import Page

_INFO = re.compile(
    r"Alert type (?P<type>.+?) System (?P<system>\S+) Severity (?P<severity>\S+) Occurred (?P<occurred>\d\d/\d\d/\d{4}, \d\d:\d\d:\d\d) "
    r"Alert ID (?P<alert_id>\d+) Log ID (?P<log_id>\d+) Acknowledgement required (?P<ack_required>Yes|No) Read (?P<read>Yes|No)")
_UNIT = re.compile(r"Unit (?P<unit>\S+) Unit ID (?P<unit_id>\d+)(?: Coordinates (?P<lat>-?[\d.]+), (?P<lng>-?[\d.]+))?")


class AlertDetailsPanel:
    """Right-hand 'Alert details' side panel of the Alerts Feed (`complementary`, not a dialog).

    The name is mandatory: the page also has a 'Settings navigation' complementary. Deliberately READ-ONLY:
    the Acknowledge button is exposed only as a locator for visibility checks - there is no acknowledge() method,
    so no test can acknowledge a real event by accident (acknowledge belongs to the guarded, deferred tests).
    """

    def __init__(self, page: Page):
        self.root = page.get_by_role("complementary", name="Alert details")
        self.close_button = self.root.get_by_role("button", name="Close alert details")
        self.acknowledge_button = self.root.get_by_role("button", name="Acknowledge", exact=True)
        self.full_map_button = self.root.get_by_role("button", name="Full map")
        self.map = self.root.get_by_role("region", name="Map")
        self.google_maps_link = self.root.get_by_role("link", name=re.compile(r"Open this area in Google Maps"))

    def is_open(self) -> bool:
        return self.root.count() > 0 and self.root.is_visible()

    def wait_open(self):
        self.root.wait_for(state="visible")

    def close(self):
        self.close_button.click()
        self.root.wait_for(state="hidden")

    def _text(self) -> str:
        return " ".join(self.root.inner_text().split())

    def title(self) -> str:
        return self.root.get_by_role("heading", level=2).inner_text().strip()

    def message(self) -> str:
        return " ".join(self.root.get_by_role("paragraph").first.inner_text().split())

    def timeline(self) -> dict[str, str]:
        """{'Raised': '21/11/2026, 10:37:10', 'Acknowledged': 'Not acknowledged yet' (was 'Awaiting acknowledgement' until 2026-11-23) | '<time>'}.
        List items start with an icon ligature ('check'), so the label is searched for, not anchored."""
        items = self.root.get_by_role("listitem").filter(has_text=re.compile(r"(Raised|Acknowledged)")).all_inner_texts()
        result = {}
        for item in items:
            match = re.search(r"(Raised|Acknowledged)\s*(.*)", " ".join(item.split()))
            if match:
                result[match[1]] = match[2]
        return result

    def delivery(self) -> dict[str, str]:
        """{'App': 'Yes', 'Email': 'Yes', 'WhatsApp': 'No'}"""
        items = self.root.get_by_role("list", name="Delivery status").get_by_role("listitem").all_inner_texts()
        return {k.strip(): v.strip() for k, v in (" ".join(i.split()).split("·") for i in items)}

    def information(self) -> dict[str, str]:
        match = _INFO.search(self._text())
        return match.groupdict() if match else {}

    def unit(self) -> dict[str, str | None]:
        match = _UNIT.search(self._text())
        return match.groupdict() if match else {}

    def map_link_coordinates(self) -> tuple[float, float] | None:
        """Coordinates the embedded map was centred on, from the 'Open this area in Google Maps' link (ll=lat,lng)."""
        try:
            self.google_maps_link.first.wait_for(state="attached", timeout=10000)      # the map renders asynchronously
        except Exception:
            return None
        match = re.search(r"ll=(-?[\d.]+),(-?[\d.]+)", self.google_maps_link.first.get_attribute("href") or "")
        return (float(match[1]), float(match[2])) if match else None

    def wait_map(self, timeout_ms: int = 10000) -> bool:
        """The map region renders asynchronously after the panel opens; True once it is visible."""
        try:
            self.map.wait_for(state="visible", timeout=timeout_ms)
            return True
        except Exception:
            return False

    def has_acknowledge_button(self) -> bool:
        return self.acknowledge_button.count() > 0 and self.acknowledge_button.is_visible()

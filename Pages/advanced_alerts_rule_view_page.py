import re

from playwright.sync_api import Page

from Pages.base_page import BasePage

_HEAD = re.compile(
    r"Alert type (?P<type>.+?) Alert name (?P<name>.+?) Category (?P<category>\S+) Status (?P<status>\S+) "
    r"Created (?P<created>.+?) Last updated (?P<updated>.+?) Select Unit (?P<unit_count>\d+) units? (?P<units>.+?) Conditions")
_TAIL = re.compile(
    r"Severity (?P<severity>\S+) Schedule Active hours (?P<hours>\d\d:\d\d . \d\d:\d\d) Active days (?P<days>.+?) "
    r"Delivery Mode (?P<mode>.+?) Cooldown (?P<cooldown>\d+) min Max alerts per hour (?P<limit>\S+) "
    r"Notifications Channels (?P<channels>.+?) Emails (?P<emails>.+?) Mobiles (?P<mobiles>.+?) Escalation")


class RuleViewPage(BasePage):
    """Read-only 'Alert Details' page of one rule (/settings/advanced-alerts/rules/{id}).

    Confirmed live: heading 'Alert Details', a paragraph with the rule name, buttons 'Edit' and 'Back to previous
    page', and a summary of overview, units, conditions (list items), schedule, delivery, notifications, escalation.
    """

    def __init__(self, page: Page):
        super().__init__(page)
        self.heading = page.get_by_role("heading", name="Alert Details", level=1)
        self.edit_button = page.get_by_role("button", name="Edit", exact=True)
        self.back_button = page.get_by_role("button", name="Back to previous page")
        self._content = page.get_by_role("main").nth(1)

    def wait_loaded(self):
        self.wait_for_visible(self.heading)
        self.wait_for_visible(self._content.get_by_text("Overview", exact=True))

    def rule_id(self) -> int:
        return int(re.search(r"/rules/(\d+)", self.page.url).group(1))

    def _text(self) -> str:
        return " ".join(self._content.inner_text().split())

    def summary(self) -> dict:
        text = self._text()
        head, tail = _HEAD.search(text), _TAIL.search(text)
        assert head and tail, f"view page text not understood: {text[:300]}"
        data = {**head.groupdict(), **tail.groupdict()}
        data["conditions"] = [" ".join(t.split()) for t in self._content.get_by_role("listitem").all_inner_texts()]
        data["escalation_enabled"] = "Escalation is not enabled" not in text
        return data

    def go_back(self):
        self.back_button.click()

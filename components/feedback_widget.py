import re

from playwright.sync_api import Locator, Page


class FeedbackWidget:
    """The floating "FEEDBACK" launcher present on Dashboard, Unit, Settings,
    Administrator and /profile/* pages.

    Confirmed live 2026-12-18: it is now a CDK drag handle -- the user can
    drag it anywhere on the page. Structure: a fixed full-viewport
    `.feedback-drag-boundary` wrapper (pointer-events-none) holding one
    `cdkDrag` element whose inner button is the `cdkDragHandle`. Dragging
    moves the `cdkDrag` element with a CSS translate3d(), clamps it to the
    viewport, keeps the position across in-app (SPA) navigation, and resets
    it on a full reload.

    Shared component: any page object that needs to click, move or hide the
    widget composes this instead of re-deriving the locators.
    """

    def __init__(self, page: Page):
        self.page = page
        self.handle: Locator = page.get_by_role("button", name=re.compile("FEEDBACK"))
        # No role/label exists for the wrapper -- the class is the only stable hook.
        self.boundary: Locator = page.locator(".feedback-drag-boundary")

    def is_visible(self) -> bool:
        return self.handle.count() > 0 and self.handle.first.is_visible()

    def box(self) -> dict:
        """Viewport bounding box of the launcher button."""
        return self.handle.first.bounding_box()

    def click(self):
        self.handle.first.click()

    def drag_by(self, dx: int, dy: int):
        """Drag the launcher by (dx, dy) pixels with real mouse events.

        CDK drag needs a press, several intermediate moves and a release --
        Locator.drag_to()/a single jump does not cross its drag threshold.
        """
        box = self.box()
        start_x = box["x"] + box["width"] / 2
        start_y = box["y"] + box["height"] / 2
        self.page.mouse.move(start_x, start_y)
        self.page.mouse.down()
        self.page.mouse.move(start_x + dx / 2, start_y + dy / 2, steps=8)
        self.page.mouse.move(start_x + dx, start_y + dy, steps=8)
        self.page.mouse.up()
        self.page.wait_for_timeout(500)

    def drag_to(self, x: int, y: int):
        """Drag so the launcher's centre lands on viewport point (x, y)."""
        box = self.box()
        self.drag_by(x - (box["x"] + box["width"] / 2), y - (box["y"] + box["height"] / 2))

    def is_within_viewport(self) -> bool:
        box = self.box()
        viewport = self.page.viewport_size
        return (
            box["x"] >= 0
            and box["y"] >= 0
            and box["x"] + box["width"] <= viewport["width"]
            and box["y"] + box["height"] <= viewport["height"]
        )

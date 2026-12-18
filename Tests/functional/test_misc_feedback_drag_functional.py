"""Draggable FEEDBACK launcher (2026-12-18).

Runs on /profile/* where the launcher is a real feature -- on module pages the
framework's hide_feedback_widget() deliberately hides it (see Pages/base_page.py).
"""
import pytest

from Pages.feedback_page import FeedbackPage

TOLERANCE_PX = 3


@pytest.fixture
def feedback(authenticated_page, config):
    authenticated_page.goto(f"{config['base_url']}/profile/change-password")
    authenticated_page.wait_for_timeout(1500)
    page = FeedbackPage(authenticated_page)
    assert page.widget.is_visible(), "FEEDBACK launcher not visible"
    return page


def _drag_and_close_prompt(feedback, dx, dy):
    """Drag, then dismiss the prompt if the release opened it (see the
    xfail'd test below) so later steps are not blocked by its backdrop."""
    feedback.widget.drag_by(dx, dy)
    if feedback.is_prompt_open():
        feedback.dismiss_prompt()


@pytest.mark.functional
@pytest.mark.misc
def test_misc_feedback_widget_can_be_dragged(feedback):
    before = feedback.widget.box()
    _drag_and_close_prompt(feedback, -400, -120)
    after = feedback.widget.box()
    assert abs((after["x"] - before["x"]) - (-400)) <= TOLERANCE_PX
    assert abs((after["y"] - before["y"]) - (-120)) <= TOLERANCE_PX


@pytest.mark.functional
@pytest.mark.misc
def test_misc_feedback_widget_stays_inside_viewport_when_dragged_far_outside(feedback):
    _drag_and_close_prompt(feedback, -5000, -5000)
    assert feedback.widget.is_within_viewport()
    _drag_and_close_prompt(feedback, 5000, 5000)
    assert feedback.widget.is_within_viewport()


@pytest.mark.functional
@pytest.mark.misc
def test_misc_feedback_widget_still_opens_prompt_after_being_moved(feedback):
    _drag_and_close_prompt(feedback, -300, -100)
    feedback.open_prompt()
    assert feedback.is_prompt_open()
    prompt_box = feedback.prompt().bounding_box()
    viewport = feedback.page.viewport_size
    assert prompt_box["x"] >= 0 and prompt_box["x"] + prompt_box["width"] <= viewport["width"]
    assert prompt_box["y"] >= 0 and prompt_box["y"] + prompt_box["height"] <= viewport["height"]


@pytest.mark.functional
@pytest.mark.misc
def test_misc_feedback_form_still_works_from_moved_widget(feedback):
    _drag_and_close_prompt(feedback, -300, -100)
    feedback.open_form()
    assert feedback.form().is_visible()
    feedback.close_form_via_x()


@pytest.mark.functional
@pytest.mark.misc
def test_misc_feedback_widget_position_resets_on_reload(feedback):
    default = feedback.widget.box()
    _drag_and_close_prompt(feedback, -300, -100)
    feedback.page.reload()
    feedback.page.wait_for_timeout(1500)
    assert abs(feedback.widget.box()["x"] - default["x"]) <= TOLERANCE_PX
    assert abs(feedback.widget.box()["y"] - default["y"]) <= TOLERANCE_PX


@pytest.mark.functional
@pytest.mark.misc
@pytest.mark.xfail(
    strict=True,
    reason="Candidate (unconfirmed, seen 2026-12-18): releasing the mouse after a drag also fires the "
    "launcher's click and opens the 'Using New Trackofy?' prompt",
)
def test_misc_dragging_feedback_widget_does_not_open_prompt(feedback):
    feedback.widget.drag_by(-300, -100)
    assert not feedback.is_prompt_open()

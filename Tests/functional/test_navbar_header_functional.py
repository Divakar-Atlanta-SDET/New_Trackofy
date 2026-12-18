"""Shared header utility icons: Chatbot, Downloads, Notifications."""
import re

import pytest
from playwright.sync_api import expect

from components.navbar import Navbar


@pytest.fixture
def navbar(home_page):
    return Navbar(home_page.page)


@pytest.mark.functional
def test_header_utility_icons_are_visible(navbar):
    for button in (navbar.chatbot_button, navbar.downloads_button, navbar.notifications_button):
        expect(button).to_be_visible()


@pytest.mark.functional
def test_header_chatbot_opens_chatbot_page(navbar):
    navbar.open_chatbot()
    expect(navbar.page).to_have_url(re.compile(r"/chatbot/?$"))
    expect(navbar.page.get_by_role("heading", name="Chatbot", exact=True)).to_be_visible()
    expect(navbar.page.get_by_placeholder("Type your message...")).to_be_visible()


@pytest.mark.functional
def test_header_downloads_opens_downloads_page(navbar):
    navbar.open_downloads()
    expect(navbar.page).to_have_url(re.compile(r"/profile/downloads/?$"))


@pytest.mark.functional
def test_header_notifications_click_keeps_user_on_page(navbar):
    navbar.open_notifications()
    expect(navbar.page).to_have_url(re.compile(r"/home/?$"))


@pytest.mark.security
@pytest.mark.functional
def test_header_chatbot_requires_authentication(page, config):
    """A logged-out visitor opening /chatbot must not see the chat UI."""
    page.goto(f"{config['base_url']}/chatbot")
    page.wait_for_load_state("networkidle")
    expect(page.get_by_placeholder("Type your message...")).to_have_count(0)

"""Obtain a bearer token for the alert APIs through a real UI login. The token stays in memory only."""
import re

from Pages.login_page import LoginPage


def acquire_bearer(playwright, base_url: str, username: str, password: str, headless: bool = True, engine: str = "chromium") -> str:
    """Log in with the project's LoginPage and return the session token.

    Primary source: the SPA's own `Authorization` header on its first alert-module request
    (works wherever the token is stored). Fallback: localStorage key `token` (D25).
    """
    browser = getattr(playwright, engine).launch(headless=headless)
    try:
        context = browser.new_context(base_url=base_url)
        page = context.new_page()
        seen = {}
        page.on("request", lambda r: seen.setdefault("auth", r.headers.get("authorization"))
                if "alert-module/api/" in r.url and r.headers.get("authorization") else None)
        login = LoginPage(page, {"base_url": base_url})
        login.open()
        login.login(username, password)
        page.wait_for_url(re.compile(r"/home/?$"), timeout=30000)
        page.wait_for_timeout(1500)
        token = page.evaluate("() => window.localStorage.getItem('token')")
        if not token:
            page.goto(f"{base_url}/settings/advanced-alerts/analytics")
            page.wait_for_load_state("networkidle")
            token = seen.get("auth")
        context.close()
    finally:
        browser.close()
    if not token:
        raise RuntimeError("could not obtain a bearer token for this account (token not logged)")
    return token

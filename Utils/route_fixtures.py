"""pytest plugin with the Route Management fixtures (loaded from the root conftest via `pytest_plugins`).

Account: ADAS_TEST (same QA account as the rest of this engagement). Safety: tests that mutate
routes do so through the UI (Pages/route_page.py), name them with the QA_PREFIX, and archive them
at the end -- `RouteApi` here is read-only so far (see Utils/route_api.py's module docstring).
"""
import os

import pytest

from Utils.alerts_auth import acquire_bearer
from Utils.route_api import DEFAULT_BASE, RouteApi


@pytest.fixture(scope="session")
def route_api(playwright, config, adas_credentials):
    if not adas_credentials.get("username"):
        pytest.skip("ADAS_TEST_* credentials are not configured")
    engine, headless = config.get("browser", "chromium"), config.get("headless", True)
    state = {}

    def provider() -> str:
        if "token" not in state:
            state["token"] = acquire_bearer(
                playwright, config["base_url"], adas_credentials["username"], adas_credentials["password"], headless, engine,
            )
        return state["token"]

    provider()  # fail fast on bad credentials
    api = RouteApi("adas", playwright.request.new_context(), provider, base=os.getenv("ROUTE_API_BASE", DEFAULT_BASE))
    api.sweep_orphans()
    yield api
    leftovers = api.cleanup_owned()
    assert not leftovers, f"QA routes left behind in the ADAS account: {leftovers}"

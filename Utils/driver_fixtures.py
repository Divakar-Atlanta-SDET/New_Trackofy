"""pytest plugin with the Driver Management fixtures (loaded from the root conftest via `pytest_plugins`).

Account: ADAS_TEST (same QA account as the Advanced Alerts suite). Settings (optional environment variables):
    DRIVER_API_BASE   override the API base URL
Safety: every driver the suite creates is named QAAUTO ...; `DriverApi` refuses to change anything else, and the session fixture
sweeps QAAUTO drivers left by an aborted run. Pre-existing drivers, vehicle assignments and sessions are never touched.
"""
import os
import random
import string

import pytest

from Pages.driver_management_page import DriverManagementPage
from Utils.alerts_auth import acquire_bearer
from Utils.driver_api import DEFAULT_BASE, QA_PREFIX, DriverApi

# The one QA vehicle this whole engagement has used for assignment/session tests (ADAS_TEST
# account). Approved by the user 2026-11-26; never used for anything but QAAUTO-owned drivers.
QA_VEHICLE_REG = "B123459"
QA_VEHICLE_SERVICE_ID = 131713


def pytest_configure(config):
    for marker, text in (
        ("driver_mgmt", "Driver Management module tests"),
        ("crud", "Create / read / update / delete regression set"),
    ):
        config.addinivalue_line("markers", f"{marker}: {text}")


def _api(playwright, config, label: str, username: str, password: str) -> DriverApi:
    engine, headless = config.get("browser", "chromium"), config.get("headless", True)
    state = {}

    def provider() -> str:
        if "token" not in state:
            state["token"] = acquire_bearer(playwright, config["base_url"], username, password, headless, engine)
        return state["token"]

    provider()  # fail fast on bad credentials
    return DriverApi(label, playwright.request.new_context(), provider, base=os.getenv("DRIVER_API_BASE", DEFAULT_BASE))


@pytest.fixture(scope="session")
def driver_api(playwright, config, adas_credentials):
    if not adas_credentials.get("username"):
        pytest.skip("ADAS_TEST_* credentials are not configured")
    api = _api(playwright, config, "adas", adas_credentials["username"], adas_credentials["password"])
    api.sweep_orphans()
    yield api
    leftovers = api.cleanup_owned()
    assert not leftovers, f"QA drivers left behind in the ADAS account: {leftovers}"


@pytest.fixture(scope="session")
def main_driver_api(playwright, config):
    """The main test account: used only to prove that one account cannot reach another account's drivers."""
    username, password = os.getenv("TEST_USERNAME"), os.getenv("TEST_PASSWORD")
    if not username:
        pytest.skip("TEST_USERNAME is not configured")
    return _api(playwright, config, "main", username, password)


class DriverFactory:
    """Unique QA driver data. Names accept letters and spaces only (max 20), so the unique part is letters."""

    @staticmethod
    def _letters(n: int) -> str:
        return "".join(random.choices(string.ascii_uppercase, k=n))

    def name(self, tag: str = "Crud") -> str:
        return f"{QA_PREFIX} {tag} {self._letters(5)}"[:20]

    def fields(self, **overrides) -> dict:
        data = {"name": self.name(), "mobile": "9" + "".join(random.choices(string.digits, k=9)), "dob": "1990-01-15", "address": "QA regression address",
                "dl_no": "QACRUD" + "".join(random.choices(string.digits, k=8)), "dl_issued": "2020-01-01", "dl_expiry": "2030-01-01"}
        data.update(overrides)
        return data


@pytest.fixture(scope="session")
def driver_factory() -> DriverFactory:
    return DriverFactory()


@pytest.fixture
def qa_driver(driver_api, driver_factory):
    """Factory: creates a QA driver through the API. Everything created is deleted afterwards."""
    def create(**overrides) -> dict:
        data = driver_factory.fields(**overrides)
        resp = driver_api.create(**data)
        assert resp.status == 201, resp.body
        return {**data, "id": resp.data["id"]}

    yield create
    leftovers = driver_api.cleanup_owned()
    assert not leftovers, f"QA drivers left behind: {leftovers}"


@pytest.fixture
def qa_ui_driver_names(driver_api):
    """Names of QA drivers created through the UI: adopted (after verifying the QAAUTO prefix) and deleted afterwards."""
    names: list[str] = []
    yield names
    for name in names:
        row = driver_api.find_by_name(name)
        if row:
            driver_api.adopt(row["id"])
    leftovers = driver_api.cleanup_owned()
    assert not leftovers, f"QA drivers left behind: {leftovers}"


@pytest.fixture
def driver_mgmt_page(vt_authenticated_page) -> DriverManagementPage:
    """Settings > Driver Management opened on the ADAS_TEST account."""
    return DriverManagementPage(vt_authenticated_page).open()


@pytest.fixture
def qa_vehicle() -> dict:
    """The one QA vehicle (reg + service id) this engagement uses for assignment/session tests."""
    return {"reg": QA_VEHICLE_REG, "service_id": QA_VEHICLE_SERVICE_ID}


@pytest.fixture
def driver_sessions_page(vt_authenticated_page):
    """Settings > Driver Management > Sessions, opened on the ADAS_TEST account.

    Imported lazily so this fixture module still loads cleanly even before Pages/driver_sessions_page.py exists.
    """
    from Pages.driver_sessions_page import DriverSessionsPage
    return DriverSessionsPage(vt_authenticated_page).open()


@pytest.fixture
def driver_performance_versions_page(vt_authenticated_page):
    """Settings > Driver Management > Performance, opened on the ADAS_TEST account.

    Named *_versions_page (not driver_performance_page) to avoid colliding with the existing
    conftest.py fixture of that name, which belongs to the old, unrelated legacy Performance
    screen (Pages/driver_performance_page.py, Poor/Average/Good/Excellent categories).
    Imported lazily so this fixture module still loads cleanly even before the page object exists.
    """
    from Pages.driver_performance_versions_page import DriverPerformanceVersionsPage
    return DriverPerformanceVersionsPage(vt_authenticated_page).open()

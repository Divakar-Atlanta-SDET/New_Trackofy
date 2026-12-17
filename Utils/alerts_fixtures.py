"""pytest plugin with the Advanced Alerts fixtures (loaded from the root conftest via `pytest_plugins`).

Accounts:  ADAS_TEST (Fleet + ADAS rules, unit B123459)  |  CAN_TEST (optional, needs ALERTS_QA_CAN_* settings)
Settings (all optional environment variables):
    ALERTS_API_BASE          override the API base URL
    ALERTS_QA_FLEET_UNIT     registration of the QA unit on the ADAS account       (default B123459)
    ALERTS_QA_ADAS_ALARM     ADAS catalogue alarm used for QA rules                (default Tyre Pressure)
    ALERTS_QA_CAN_UNIT       registration of the QA unit on the CAN account        (default DL1PD-8096-Nangloi Depot)
    ALERTS_QA_CAN_PROTOCOL   protocol_code the QA CAN unit has data for            (default Only AC)
    ALERTS_QA_CAN_METRIC     metric_code used for the QA CAN rule                  (default Ambient_Temperature, High limit 9999)
    ALERTS_RUN_RESTRICTED_USER=1   allow the restricted-user tests to create (and delete) one dummy sub-user
"""
import os
import secrets
import sys
import time
from dataclasses import dataclass

import pytest

from Utils.alerts_api import DEFAULT_BASE, AlertsApi, QaRegistry
from Utils.alerts_auth import acquire_bearer
from Utils.alerts_factories import QaNamer, adas_rule_payload, can_rule_payload, fleet_rule_payload

RESTRICTED_USER_UNIT = "HP12G9691"  # unit the project's existing authorization tests assign to sub-users


def pytest_configure(config):
    for marker, text in (
        ("alerts", "Advanced Alerts module tests"),
        ("alerts_smoke", "Advanced Alerts smoke set (fast, every build)"),
        ("alerts_api", "Advanced Alerts API tests"),
        ("alerts_ui", "Advanced Alerts UI / hybrid UI-vs-API tests"),
        ("alerts_deferred", "Advanced Alerts cases deferred until dev-seeded QA events exist (reported as skipped)"),
        ("alerts_security", "Advanced Alerts security tests"),
        ("alerts_invariant", "Read-only invariants over the live alert event stream"),
        ("known_defect", "Test written to the intended behaviour; xfail(strict) until the defect is fixed"),
    ):
        config.addinivalue_line("markers", f"{marker}: {text}")


@dataclass
class QaRule:
    rule_id: int
    body: dict
    response: object


def _make_api(playwright, config, label: str, creds: dict, registry: QaRegistry) -> AlertsApi:
    engine, headless = config.get("browser", "chromium"), config.get("headless", True)
    state = {}

    def provider(force: bool = False) -> str:
        if force or "token" not in state:
            state["token"] = acquire_bearer(playwright, config["base_url"], creds["username"], creds["password"], headless, engine)
        return state["token"]

    provider()  # fail fast on bad credentials
    return AlertsApi(label, playwright.request.new_context(), provider, registry, base=os.getenv("ALERTS_API_BASE", DEFAULT_BASE))


@pytest.fixture(scope="session")
def alerts_run_id() -> int:
    return int(time.time())


@pytest.fixture(scope="session")
def alerts_registry() -> QaRegistry:
    return QaRegistry()


@pytest.fixture
def qa_namer(alerts_run_id) -> QaNamer:
    return QaNamer(alerts_run_id)


@pytest.fixture(scope="session")
def adas_api(playwright, config, adas_credentials, alerts_registry):
    if not adas_credentials.get("username"):
        pytest.skip("ADAS_TEST_* credentials are not configured")
    api = _make_api(playwright, config, "adas", adas_credentials, alerts_registry)
    yield api
    problems = api.cleanup_owned()
    assert not problems, f"QA records left behind in the ADAS account: {problems}"


@pytest.fixture(scope="session")
def can_api(playwright, config, alerts_registry):
    creds = {"username": os.getenv("CAN_TEST_USERNAME"), "password": os.getenv("CAN_TEST_PASSWORD")}
    if not creds["username"]:
        pytest.skip("CAN_TEST_* credentials are not configured")
    api = _make_api(playwright, config, "can", creds, alerts_registry)
    yield api
    problems = api.cleanup_owned()
    assert not problems, f"QA records left behind in the CAN account: {problems}"


@pytest.fixture(scope="session")
def qa_fleet_unit(adas_api) -> dict:
    """The dedicated QA unit (B123459 on the ADAS account): must be eligible for Fleet and ADAS rules."""
    reg = os.getenv("ALERTS_QA_FLEET_UNIT", "B123459")
    rows = adas_api.post("alert_rules_eligible_vehicles", {}).data or []
    unit = next((v for v in rows if v["veh_reg"] == reg and v["eligible"]), None)
    if unit is None:
        pytest.skip(f"QA unit {reg} is not eligible/visible on the ADAS account")
    return {"vehicle_id": unit["vehicle_id"], "veh_reg": unit["veh_reg"], "is_mdvr": unit["capabilities"]["is_mdvr"]}


@pytest.fixture(scope="session")
def fleet_speed_type_id(adas_api) -> int:
    types = adas_api.post("alert_types", {}).data
    return next(t["id"] for t in types if t["type_key"] == "speed")


@pytest.fixture(scope="session")
def adas_qa_alarm(adas_api) -> dict:
    name = os.getenv("ALERTS_QA_ADAS_ALARM", "Tyre Pressure")
    row = next((a for a in adas_api.post("adas_catalogue", {}).data if a["alarm_name"] == name), None)
    if row is None:
        pytest.skip(f"ADAS alarm '{name}' not found in the catalogue")
    return row


@pytest.fixture
def qa_fleet_rule(adas_api, qa_fleet_unit, fleet_speed_type_id, qa_namer):
    """Factory: creates one disabled, App-only QA Fleet rule on the QA unit; everything is deleted afterwards."""
    def create(**overrides) -> QaRule:
        name = overrides.pop("name", qa_namer.name("FLT"))
        body = fleet_rule_payload(name=name, alert_type_id=fleet_speed_type_id, vehicle_id=qa_fleet_unit["vehicle_id"], **overrides)
        resp = adas_api.post("alert_rule_create", body)
        assert resp.status == 201, resp.body
        return QaRule(int(resp.data["alert_rule_id"]), body, resp)

    yield create
    problems = adas_api.cleanup_owned()
    assert not problems, f"QA Fleet rules left behind: {problems}"


@pytest.fixture(scope="session")
def qa_adas_unit(adas_api) -> dict:
    """The ADAS QA unit. B123459 cannot be used: a 53-alarm ADAS rule created by someone else (id 862, 2026-11-21) already covers
    every alarm on it and an ADAS save is an UPSERT. DL1PD9300-ADAS (an MDVR unit, no ADAS rules) is used instead; override with
    ALERTS_QA_ADAS_UNIT. The per-test pre-check below still skips if the chosen pair is ever covered."""
    reg = os.getenv("ALERTS_QA_ADAS_UNIT", "DL1PD9300-ADAS")
    rows = adas_api.post("alert_rules_eligible_vehicles", {"is_mdvr": True}).data or []
    unit = next((v for v in rows if v["veh_reg"] == reg and v["eligible"]), None)
    if unit is None:
        pytest.skip(f"ADAS QA unit {reg} is not an eligible MDVR unit on the ADAS account")
    return {"vehicle_id": unit["vehicle_id"], "veh_reg": unit["veh_reg"]}


@pytest.fixture
def qa_adas_target(adas_api, qa_adas_unit, adas_qa_alarm):
    """Ids for one alarm x one unit. Skips when a rule for this pair already exists (an ADAS save is an UPSERT)."""
    existing = adas_api.post("adas_rules_list", {"page": 1, "page_size": 100}).data or []
    for rule in existing:
        masters = rule.get("alert_master_ids") or [rule.get("alert_master_id")]
        units = [v["vehicle_id"] for v in rule.get("vehicles", [])]
        if adas_qa_alarm["alert_master_id"] in masters and qa_adas_unit["vehicle_id"] in units:
            pytest.skip("an ADAS rule already exists for this alarm x unit; saving would overwrite it")
    yield {"vehicle_id": qa_adas_unit["vehicle_id"], "alert_master_id": adas_qa_alarm["alert_master_id"]}
    problems = adas_api.cleanup_owned()
    assert not problems, f"QA ADAS rules left behind: {problems}"


@pytest.fixture
def adas_payload(qa_adas_target, qa_namer):
    def build(**overrides):
        return adas_rule_payload(name=overrides.pop("name", qa_namer.name("ADAS")), **qa_adas_target, **overrides)
    return build


@pytest.fixture
def qa_can_target(can_api):
    """Dedicated CAN QA unit (designated by the product owner 2026-11-21): DL1PD-8096-Nangloi Depot on the CAN account,
    protocol 'Only AC', no pre-existing rules, last data 2026-09-04 so nothing live can fire. Overridable by env."""
    reg = os.getenv("ALERTS_QA_CAN_UNIT", "DL1PD-8096-Nangloi Depot")
    protocol = os.getenv("ALERTS_QA_CAN_PROTOCOL", "Only AC")
    metric = os.getenv("ALERTS_QA_CAN_METRIC", "Ambient_Temperature")
    units = can_api.post("can_protocol_vehicles", {"protocol_code": protocol}).data or []
    unit = next((u for u in units if u["veh_reg"] == reg), None)
    if unit is None:
        pytest.skip(f"CAN unit {reg} has no data for protocol {protocol}")
    yield {"vehicle_id": unit["vehicle_id"], "protocol_code": protocol, "metric_code": metric}
    problems = can_api.cleanup_owned()
    assert not problems, f"QA CAN rules left behind: {problems}"


@pytest.fixture
def can_payload(qa_can_target, qa_namer):
    def build(**overrides):
        return can_rule_payload(name=overrides.pop("name", qa_namer.name("CAN")), **qa_can_target, **overrides)
    return build


@pytest.fixture
def restricted_api(playwright, config, administrator_page, alerts_registry):
    """OPT-IN. Creates ONE dummy sub-user (menu group Home-only, no Settings) via Administrator, yields an API
    client for it, and always deletes the user. Reads only - the client's registry is empty, so the guard blocks
    every mutation. Enable with ALERTS_RUN_RESTRICTED_USER=1."""
    if os.getenv("ALERTS_RUN_RESTRICTED_USER") != "1":
        pytest.skip("set ALERTS_RUN_RESTRICTED_USER=1 to create/delete one dummy restricted user")
    admin = administrator_page
    username = f"qaautoalerts{int(time.time()) % 10_000_000}"
    password = "Aa1@" + secrets.token_urlsafe(10)
    try:
        admin.create_user(username, password, [RESTRICTED_USER_UNIT], arm_disarm="No", menu_group="example21")
        admin.page.wait_for_timeout(1500)
        if admin.wizard_dialog().is_visible():
            admin.wizard_dialog().wait_for(state="hidden", timeout=admin.DEFAULT_TIMEOUT_MS)
        creds = {"username": username, "password": password}
        yield _make_api(playwright, config, "restricted", creds, QaRegistry())
    finally:
        admin.clear_search()
        admin.search(username)
        if admin.user_row(username).count() > 0:
            admin.delete_button(username).click()
            admin.page.wait_for_timeout(600)
            admin.confirm_delete()
            admin.page.wait_for_timeout(1000)
        admin.clear_search()
        admin.search(username)
        still_there = admin.user_row(username).count() > 0
        admin.clear_search()
        assert not still_there, f"dummy user {username} could not be deleted - remove it manually"


# ---------------------------------------------------------------------------------------------- run hygiene
@pytest.fixture(scope="session", autouse=True)
def _keep_machine_awake():
    """Windows only. A laptop that enters connected standby mid-run makes ONE test look 49 minutes long
    (observed 2026-11-21: 51 min instead of 2.5 min, Kernel-Power sleep 13:01:31 -> 13:50:43). Disable with
    ALERTS_KEEP_AWAKE=0."""
    if sys.platform != "win32" or os.getenv("ALERTS_KEEP_AWAKE", "1") == "0":
        yield
        return
    import ctypes
    es_continuous, es_system_required = 0x80000000, 0x00000001
    ctypes.windll.kernel32.SetThreadExecutionState(es_continuous | es_system_required)
    yield
    ctypes.windll.kernel32.SetThreadExecutionState(es_continuous)


_FEATURES = (("analytics", "Analytics"), ("feed", "Alerts Feed"), ("list", "Alert List"), ("form", "Create forms"),
             ("crud", "Rule lifecycle"), ("security", "Security"), ("invariants", "Live event stream"),
             ("contract", "API contract"), ("validation", "Validation"), ("deferred", "Deferred"), ("smoke", "Smoke"))


@pytest.fixture(autouse=True)
def _alerts_allure_labels(request):
    """Epic/feature labels for every Advanced Alerts test so the Allure report groups them."""
    name = os.path.basename(str(request.node.fspath)).lower()
    if not name.startswith("test_alerts_"):
        return
    try:
        import allure
        allure.dynamic.epic("Advanced Alerts")
        allure.dynamic.feature(next((label for key, label in _FEATURES if key in name), "General"))
    except Exception:
        pass


# ---------------------------------------------------------------------------------------------- UI fixtures
@pytest.fixture
def adas_alerts_page(vt_authenticated_page, alerts_registry):
    """Logged-in ADAS_TEST browser page (reuses the existing vt_authenticated_page: fresh UI login, Allure failure
    evidence, and a failing assertion on any 5xx XHR). Every mutating call the browser makes is checked by the
    browser-level guard (QA_AUTO_ records only; see Utils/alerts_ui_guard.py); a violation fails the test."""
    from Utils.alerts_ui_guard import install_ui_mutation_guard
    violations = install_ui_mutation_guard(vt_authenticated_page, alerts_registry, "adas")
    yield vt_authenticated_page
    assert not violations, f"the UI tried to make an unsafe change (aborted before it left the browser): {violations}"


@pytest.fixture
def analytics_page(adas_alerts_page):
    from Pages.advanced_alerts_analytics_page import AnalyticsPage
    page = AnalyticsPage(adas_alerts_page)
    page.open()
    return page


@pytest.fixture
def feed_page(adas_alerts_page):
    """Alerts Feed opened on the ADAS_TEST account (default view: Today)."""
    from Pages.advanced_alerts_feed_page import AlertsFeedPage
    page = AlertsFeedPage(adas_alerts_page)
    page.open()
    return page


@pytest.fixture
def alert_list_page(adas_alerts_page):
    """Alert List opened on the ADAS_TEST account. Rules created through the API after this point need page.reload()."""
    from Pages.advanced_alerts_list_page import AlertListPage
    page = AlertListPage(adas_alerts_page)
    page.open()
    return page


def adopt_run_rules(api, run_id: int) -> int:
    """Register every Fleet rule of THIS run found by name (QA_AUTO_FLT_<run id>...), so rules created through the UI form -
    including ones a failing test never saw - are deleted by cleanup_owned(). Returns how many were adopted."""
    rows = api.post("alert_rules_list", {"page": 1, "page_size": 100, "search": f"QA_AUTO_FLT_{run_id}"}).data or []
    adopted = 0
    for row in rows:
        if row.get("source") == "fleet" and str(row["name"]).startswith(f"QA_AUTO_FLT_{run_id}_"):
            api.registry.add("fleet", row["alert_rule_id"], row["name"], api.account)
            adopted += 1
    return adopted


@pytest.fixture
def fleet_form(adas_alerts_page, adas_api, alerts_run_id):
    """New Alert form (Fleet) opened from the Alert List on ADAS_TEST. Afterwards every QA rule created through the form
    is found by name and deleted, and the run fails if anything is left behind."""
    import re
    from Pages.advanced_alerts_list_page import AlertListPage
    from Pages.advanced_alerts_rule_form_page import FleetFormPage
    listing = AlertListPage(adas_alerts_page)
    listing.open()
    listing.new_alert_button.click()
    adas_alerts_page.wait_for_url(re.compile(r"/rules/new/?$"))
    form = FleetFormPage(adas_alerts_page)
    form.wait_loaded()
    yield form
    adopt_run_rules(adas_api, alerts_run_id)
    problems = adas_api.cleanup_owned()
    assert not problems, f"QA rules left behind by a form test: {problems}"


def adopt_run_adas_rules(api, run_id: int) -> int:
    """Register every ADAS rule of THIS run (name QA_AUTO_ADAS_<run id>_...), including ones created through the UI form."""
    rows = api.post("adas_rules_list", {"page": 1, "page_size": 100}).data or []
    adopted = 0
    for row in rows:
        if str(row["name"]).startswith(f"QA_AUTO_ADAS_{run_id}_"):
            api.registry.add("adas", row.get("adas_rule_id") or row.get("rule_id"), row["name"], api.account)
            adopted += 1
    return adopted


@pytest.fixture
def adas_form(adas_alerts_page, adas_api, alerts_run_id):
    """New Alert form with 'ADAS Alert Configuration' chosen, on ADAS_TEST. Rules created through it are deleted afterwards."""
    import re
    from Pages.advanced_alerts_adas_form_page import AdasFormPage
    from Pages.advanced_alerts_list_page import AlertListPage
    listing = AlertListPage(adas_alerts_page)
    listing.open()
    listing.new_alert_button.click()
    adas_alerts_page.wait_for_url(re.compile(r"/rules/new/?$"))
    form = AdasFormPage(adas_alerts_page)
    form.wait_loaded()
    form.select_type("ADAS Alert Configuration")
    yield form
    adopt_run_adas_rules(adas_api, alerts_run_id)
    problems = adas_api.cleanup_owned()
    assert not problems, f"QA ADAS rules left behind by a form test: {problems}"


# ---------------------------------------------------------------------------------------------- CAN form (CAN_TEST account)
@pytest.fixture
def can_adv_alerts_page(can_authenticated_page, alerts_registry):
    """Logged-in CAN_TEST browser page (reuses the existing can_authenticated_page) with the browser-level mutation guard.
    Named can_adv_alerts_page because `can_alerts_page` already belongs to the CAN module's own /can/alerts page."""
    from Utils.alerts_ui_guard import install_ui_mutation_guard
    violations = install_ui_mutation_guard(can_authenticated_page, alerts_registry, "can")
    yield can_authenticated_page
    assert not violations, f"the UI tried to make an unsafe change (aborted before it left the browser): {violations}"


def adopt_run_can_rules(api, run_id: int) -> int:
    """Register every CAN rule of THIS run (name QA_AUTO_CAN_<run id>_...), including ones created through the UI form."""
    rows = api.post("can_rules_list", {"page": 1, "page_size": 100}).data or []
    adopted = 0
    for row in rows:
        if str(row["name"]).startswith(f"QA_AUTO_CAN_{run_id}_"):
            api.registry.add("can", row["can_rule_id"], row["name"], api.account)
            adopted += 1
    return adopted


@pytest.fixture
def can_form(can_adv_alerts_page, can_api, alerts_run_id):
    """New Alert form with 'CAN Parameter Alert' chosen, on CAN_TEST. Rules created through it are deleted afterwards."""
    import re
    from Pages.advanced_alerts_can_form_page import CanFormPage
    from Pages.advanced_alerts_list_page import AlertListPage
    listing = AlertListPage(can_adv_alerts_page)
    listing.open()
    listing.new_alert_button.click()
    can_adv_alerts_page.wait_for_url(re.compile(r"/rules/new/?$"))
    form = CanFormPage(can_adv_alerts_page)
    form.wait_loaded()
    form.select_type("CAN Parameter Alert")
    yield form
    adopt_run_can_rules(can_api, alerts_run_id)
    problems = can_api.cleanup_owned()
    assert not problems, f"QA CAN rules left behind by a form test: {problems}"

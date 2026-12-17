"""Orphan sweep for Advanced Alerts QA records (safety net, not a replacement for each test's own cleanup).

Finds rules whose name starts with QA_AUTO_ in the ADAS and CAN test accounts (Fleet, ADAS and CAN families).
DRY RUN by default - nothing is deleted unless --apply is given. Only names with the QA_AUTO_ prefix are ever
adopted; pre-existing rules (test-*, test_main, customer rules) can never match.

    python -m Utils.alerts_cleanup            # report only
    python -m Utils.alerts_cleanup --apply    # delete what was reported
"""
import argparse
import os

from dotenv import load_dotenv
from playwright.sync_api import sync_playwright

from Utils.alerts_api import DEFAULT_BASE, QA_PREFIX, AlertsApi, QaRegistry
from Utils.alerts_auth import acquire_bearer

BASE_URL = os.getenv("TRACKOFY_BASE_URL", "https://staging.trackofy.com")


def _rows(api, endpoint):
    page, out = 1, []
    while True:
        r = api.post(endpoint, {"page": page, "page_size": 100})
        batch = r.data or []
        out.extend(batch)
        if len(batch) < 100:
            return out
        page += 1


def sweep(playwright, label: str, username: str, password: str, apply: bool) -> int:
    token = acquire_bearer(playwright, BASE_URL, username, password)
    registry = QaRegistry()
    api = AlertsApi(label, playwright.request.new_context(), lambda force=False: token, registry, base=os.getenv("ALERTS_API_BASE", DEFAULT_BASE))
    found = []
    for row in _rows(api, "alert_rules_list"):
        if row.get("source") == "fleet" and str(row["name"]).startswith(QA_PREFIX):
            found.append(("fleet", row["alert_rule_id"], row["name"]))
    for row in _rows(api, "adas_rules_list"):
        if str(row["name"]).startswith(QA_PREFIX):
            found.append(("adas", row.get("adas_rule_id") or row.get("rule_id"), row["name"]))
    for row in _rows(api, "can_rules_list"):
        if str(row["name"]).startswith(QA_PREFIX):
            found.append(("can", row["can_rule_id"], row["name"]))
    print(f"[{label}] {len(found)} QA_AUTO_ record(s) found")
    for family, rid, name in found:
        print(f"    {family:5} {rid:>6}  {name}")
        if apply:
            registry.add(family, rid, name, label)   # name prefix verified above; cleanup re-verifies before deleting
    if apply and found:
        problems = api.cleanup_owned()
        print(f"[{label}] deleted {len(found) - len(problems)}; problems: {problems or 'none'}")
        return len(problems)
    return 0


def main():
    load_dotenv()
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--apply", action="store_true", help="delete the reported records (default: dry run)")
    args = parser.parse_args()
    accounts = [("adas", os.getenv("ADAS_TEST_USERNAME"), os.getenv("ADAS_TEST_PASSWORD")),
                ("can", os.getenv("CAN_TEST_USERNAME"), os.getenv("CAN_TEST_PASSWORD"))]
    failures = 0
    with sync_playwright() as p:
        for label, user, pwd in accounts:
            if user and pwd:
                failures += sweep(p, label, user, pwd, args.apply)
            else:
                print(f"[{label}] credentials not configured, skipped")
    print("DRY RUN - nothing deleted (use --apply)" if not args.apply else "done")
    raise SystemExit(1 if failures else 0)


if __name__ == "__main__":
    main()

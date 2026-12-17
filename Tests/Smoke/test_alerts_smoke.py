"""Advanced Alerts - smoke entry point.

The API smoke tests are tagged `alerts_smoke` inside their own modules (security, contract, CRUD, invariants), so a
single selector runs the whole fast set:

    pytest -m alerts_smoke --env staging

UI smoke tests (navigation, Analytics/Feed hybrid checks) join this set when the page objects are added.
This module only guards the selection itself: if a refactor drops the markers, the smoke set silently shrinks.
"""
import pathlib
import re

import pytest

pytestmark = [pytest.mark.alerts]

TESTS = pathlib.Path(__file__).resolve().parents[1]
EXPECTED = {
    "security/test_alerts_security.py": 3,
    "functional/test_alerts_api_contract_functional.py": 4,
    "functional/test_alerts_rules_crud_functional.py": 4,
    "edgecase/test_alerts_invariants_edgecase.py": 1,
    "Smoke/test_alerts_ui_smoke.py": 1,                         # module-level pytestmark
    "functional/test_alerts_feed_functional.py": 4,
    "functional/test_alerts_list_functional.py": 5,
}


@pytest.mark.parametrize("relative, minimum", EXPECTED.items())
def test_smoke_markers_are_still_in_place(relative, minimum):
    source = (TESTS / relative).read_text(encoding="utf-8")
    assert len(re.findall(r"pytest\.mark\.alerts_smoke", source)) >= minimum

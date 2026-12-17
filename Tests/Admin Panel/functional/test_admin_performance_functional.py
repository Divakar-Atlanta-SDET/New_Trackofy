"""Admin Panel performance checks (ADM-204..206). The CSV asks for these
against an "agreed threshold" without ever naming a number, and no
performance SLA for the Admin Panel exists anywhere in this repo or its
design docs (same gap already documented for the Administrator and Login
modules -- see test_admin_polish_functional.py's test_adm_performance_targets
skip). Rather than inventing an arbitrary number (which the established
precedent explicitly warns produces a meaningless, brittle test) or
skipping outright, this file follows the Reports module's own precedent
(test_vehicle_summary_narrow_date_range_generates_within_5_seconds):
measure the real, live behavior first, then regression-pin a threshold
with generous headroom over what was actually observed -- so these catch
a genuine gross regression (something hanging or taking 5-10x longer than
normal) without being a brittle proxy for a real SLA nobody has defined.

Live measurements taken 2026-09-21 (3 samples each, real datasets, no
seeding needed -- this account already has large, naturally-occurring
tables from this whole engagement's history):
- Manage User search (26,809 rows): 1.87s, 1.87s, 1.88s
- Manage User pagination (Next Page): 1.85s, 1.85s, 1.39s
- Menu List export (Excel, 65 rows -- the only Admin Panel export
  confirmed NOT to be a no-op, see Bug #103's scope note): 1.10s, 1.99s,
  2.01s
Thresholds below use roughly 2.5-3x the slowest observed sample."""
import time

import pytest


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_perf_001_manage_user_search_large_dataset_within_threshold(admin_user_page):
    """ADM-204: Searching Manage User's 26,000+-row dataset completes
    well within a generous sanity threshold. Regression pin for observed
    live behavior (~1.9s), not a formal SLA -- see module docstring."""
    admin_user_page.table.wait_for_skeleton_rows_to_clear()
    total = admin_user_page.table.total_count()
    assert total > 10000, f"Expected a genuinely large dataset to test against, found {total} rows"

    start = time.perf_counter()
    admin_user_page.table.search("Atlanta")
    elapsed = time.perf_counter() - start
    admin_user_page.table.clear()

    assert elapsed < 5.0, f"Expected search on a {total}-row dataset to complete within 5s, took {elapsed:.2f}s"


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_perf_002_manage_user_pagination_within_threshold(admin_user_page):
    """ADM-205: Paginating Manage User's large dataset completes well
    within a generous sanity threshold. Regression pin for observed live
    behavior (~1.4-1.85s)."""
    admin_user_page.table.wait_for_skeleton_rows_to_clear()
    total = admin_user_page.table.total_count()
    assert total > 10000, f"Expected a genuinely large dataset to test against, found {total} rows"

    start = time.perf_counter()
    admin_user_page.table.go_to_next_page()
    elapsed = time.perf_counter() - start

    assert elapsed < 5.0, f"Expected pagination on a {total}-row dataset to complete within 5s, took {elapsed:.2f}s"


@pytest.mark.functional
@pytest.mark.admin_panel
def test_admin_perf_003_menu_list_export_within_threshold(admin_configuration_page, config):
    """ADM-206: Exporting Menu List (the one Admin Panel export confirmed
    to actually work, not a Bug #103-style no-op) completes within a
    generous sanity threshold and produces a real file. Regression pin
    for observed live behavior (~1.1-2.0s)."""
    admin_configuration_page.open_menu_list(config["base_url"])
    page = admin_configuration_page.page

    start = time.perf_counter()
    with page.expect_download(timeout=8000) as download_info:
        admin_configuration_page.menu_table.export_excel_button.click()
    download = download_info.value
    elapsed = time.perf_counter() - start

    assert download.suggested_filename, "Expected a real downloaded file"
    assert elapsed < 8.0, f"Expected Menu List export to complete within 8s, took {elapsed:.2f}s"

#!/usr/bin/env python3
"""Unit tests for the Windows Playwright collection entry points."""

from __future__ import annotations

import csv
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent

def load_module(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPT_DIR / filename)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module

workflow = load_module("collect_playwright_workflow", "collect_playwright.py")
collector = load_module("playwright_browser_collector", "playwright_collect.py")

class WorkflowTests(unittest.TestCase):
    def test_windows_profile_uses_local_app_data(self) -> None:
        actual = workflow.default_profile_dir(
            platform_name="win32",
            env={"LOCALAPPDATA": "D:/LocalData"},
            home=Path("test-home"),
        )
        self.assertEqual(
            actual,
            Path("D:/LocalData/PersonalAIWorkbench/douyin-playwright-profile"),
        )

    def test_explicit_profile_override_wins(self) -> None:
        actual = workflow.default_profile_dir(
            platform_name="win32",
            env={"PERSONAL_WORKBENCH_DOUYIN_PROFILE": "E:/browser-profile"},
            home=Path("test-home"),
        )
        self.assertEqual(actual, Path("E:/browser-profile"))

    def test_validate_work_ids_deduplicates(self) -> None:
        self.assertEqual(workflow.validate_work_ids("123, 456,123"), ["123", "456"])
        with self.assertRaises(workflow.WorkflowError):
            workflow.validate_work_ids("123,not-an-id")

    def test_previous_work_ids_reads_only_numeric_ids(self) -> None:
        with tempfile.TemporaryDirectory() as value:
            target = Path(value) / "works.csv"
            with target.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=["平台作品ID", "标题"])
                writer.writeheader()
                writer.writerow({"平台作品ID": "1001", "标题": "demo"})
                writer.writerow({"平台作品ID": "invalid", "标题": "demo"})
                writer.writerow({"平台作品ID": "1001", "标题": "demo"})
            self.assertEqual(workflow.previous_work_ids(target), ["1001"])

    def test_missing_detail_selection_is_bounded(self) -> None:
        self.assertEqual(
            workflow.select_work_ids(["1001", "1002", "1003"], {"1001"}, "missing", 1),
            ["1002"],
        )
        self.assertEqual(
            workflow.select_work_ids(["1001", "1002"], set(), "none", 12),
            [],
        )
        with self.assertRaises(workflow.WorkflowError):
            workflow.select_work_ids(["1001"], set(), "all", -1)

    def test_collected_work_ids_reads_platform_ids_from_detail_values(self) -> None:
        with tempfile.TemporaryDirectory() as value:
            target = Path(value) / "current.json"
            target.write_text(json.dumps({
                "douyin": {"analytics": {"workDetails": {
                    "internal-key": {"platformWorkId": "7666659852936137990"},
                    "other": {"platformWorkId": None},
                }}}
            }), encoding="utf-8")
            self.assertEqual(
                workflow.collected_work_ids(target),
                {"7666659852936137990"},
            )

    def test_detail_summary_does_not_invent_remaining_count_for_partial_id_universe(self) -> None:
        summary = workflow.detail_selection_summary(
            mode="missing",
            explicit_work_ids=[],
            known_work_ids=["1001"],
            covered_before={"1001"},
            covered_after={"1001", "1002", "1003"},
            total_works=240,
            discovery_limit=2,
        )
        self.assertTrue(summary["automaticDiscovery"])
        self.assertIsNone(summary["requested"])
        self.assertEqual(summary["discoveredAndPublished"], 2)
        self.assertFalse(summary["candidateUniverseComplete"])
        self.assertIsNone(summary["remainingEstimate"])
        self.assertEqual(summary["coverageRatio"], 0.0125)

    def test_detail_summary_estimates_remaining_only_for_complete_id_universe(self) -> None:
        summary = workflow.detail_selection_summary(
            mode="explicit",
            explicit_work_ids=["1002"],
            known_work_ids=["1001", "1002", "1003"],
            covered_before={"1001"},
            covered_after={"1001", "1002"},
            total_works=3,
            discovery_limit=12,
        )
        self.assertFalse(summary["automaticDiscovery"])
        self.assertEqual(summary["requested"], 1)
        self.assertTrue(summary["candidateUniverseComplete"])
        self.assertEqual(summary["remainingEstimate"], 1)

    def test_atomic_replace_directory_replaces_and_removes_backup(self) -> None:
        with tempfile.TemporaryDirectory() as value:
            root = Path(value)
            stage = root / "stage"
            target = root / "target"
            backup = root / "backup"
            stage.mkdir()
            target.mkdir()
            (stage / "current.json").write_text("new", encoding="utf-8")
            (target / "current.json").write_text("old", encoding="utf-8")

            workflow.atomic_replace_directory(stage, target, backup)

            self.assertEqual((target / "current.json").read_text(encoding="utf-8"), "new")
            self.assertFalse(stage.exists())
            self.assertFalse(backup.exists())

    def test_kept_backup_can_restore_previous_data(self) -> None:
        with tempfile.TemporaryDirectory() as value:
            root = Path(value)
            stage = root / "stage"
            target = root / "target"
            backup = root / "backup"
            stage.mkdir()
            target.mkdir()
            (stage / "current.json").write_text("invalid-new", encoding="utf-8")
            (target / "current.json").write_text("valid-old", encoding="utf-8")

            workflow.atomic_replace_directory(stage, target, backup, keep_backup=True)
            workflow.rollback_directory_swap(target, backup)

            self.assertEqual(
                (target / "current.json").read_text(encoding="utf-8"), "valid-old"
            )
            self.assertFalse(backup.exists())

class CollectorUtilityTests(unittest.TestCase):
    def test_safe_filename_removes_windows_reserved_characters(self) -> None:
        self.assertEqual(collector.safe_filename('a:b/c*?"d.xlsx'), "a_b_c___d.xlsx")

    def test_unique_path_adds_suffix(self) -> None:
        with tempfile.TemporaryDirectory() as value:
            root = Path(value)
            (root / "export.xlsx").touch()
            self.assertEqual(collector.unique_path(root, "export.xlsx").name, "export-2.xlsx")

    def test_parse_work_ids_rejects_non_numeric_values(self) -> None:
        self.assertEqual(collector.parse_work_ids("11,22,11"), ["11", "22"])
        with self.assertRaises(Exception):
            collector.parse_work_ids("11,bad")

    def test_repository_path_detection(self) -> None:
        self.assertTrue(collector.is_within(collector.SCRIPT_DIR, collector.REPO_ROOT))
        with tempfile.TemporaryDirectory() as value:
            self.assertFalse(collector.is_within(Path(value), collector.REPO_ROOT))

    def test_empty_work_id_discovery_is_valid_for_account_only_collection(self) -> None:
        state = collector.RunState(Path("exports"), Path("snapshots"))
        self.assertEqual(state.work_ids, [])

    def test_current_creator_center_card_selector_is_supported(self) -> None:
        source = (SCRIPT_DIR / "playwright_collect.py").read_text(encoding="utf-8")
        self.assertIn('[class*="info-title-text-"]', source)
        self.assertIn("wait_for_url", source)
        self.assertIn("if not args.max_work_ids or remaining > 0", source)
        self.assertIn('if "取消置顶" in card_text', source)
        self.assertIn("scan_budget = min(360", source)
        self.assertIn("restore_list_scroll(previous_scroll_top)", source)
        self.assertIn("'[class*=\"list-scroll-\"]'", source)
        self.assertIn("timeout_seconds=3", source)
        self.assertIn('"evidenceKind": "visible_page_snapshot"', source)
        self.assertIn("not args.skip_work_discovery", source)

    def test_none_mode_builds_an_explicit_account_only_browser_command(self) -> None:
        command = workflow.browser_command(
            "collect-weekly",
            Path("profile"),
            "chromium",
            300,
            Path("exports"),
            Path("snapshots"),
            skip_work_discovery=True,
        )
        self.assertIn("--skip-work-discovery", command)

if __name__ == "__main__":
    unittest.main()

#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook

SCRIPT_DIR = Path(__file__).resolve().parent

def load(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPT_DIR / filename)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module

collector = load("xhs_module_collector", "collect_creator_modules.py")
publisher = load("xhs_module_publisher", "publish_creator_modules.py")

class XiaohongshuModuleTests(unittest.TestCase):
    def test_safe_lines_deduplicates_and_redacts_contact_data(self) -> None:
        lines = collector.safe_lines(
            "粉丝新增 3\n粉丝新增 3\n联系电话 13812345678\n邮箱 demo@example.com\n无关导航"
        )
        self.assertEqual(lines.count("粉丝新增 3"), 1)
        self.assertFalse(any("13812345678" in line for line in lines))
        self.assertFalse(any("demo@example.com" in line for line in lines))
        self.assertNotIn("无关导航", lines)

    def test_workbook_parser_preserves_sheets_and_rows(self) -> None:
        with tempfile.TemporaryDirectory() as value:
            target = Path(value) / "account.xlsx"
            workbook = Workbook()
            sheet = workbook.active
            sheet.title = "账号概览"
            sheet.append(["日期", "曝光"])
            sheet.append(["2026-08-12", 9])
            workbook.save(target)
            parsed = publisher.parse_workbook(target)
            self.assertEqual(parsed["rowCount"], 1)
            self.assertEqual(parsed["sheets"][0]["rows"][0]["曝光"], 9)

    def test_workbook_parser_skips_repeated_export_notice_row(self) -> None:
        with tempfile.TemporaryDirectory() as value:
            target = Path(value) / "content.xlsx"
            workbook = Workbook()
            sheet = workbook.active
            sheet.append(["最多导出排序后前1000条笔记"] * 4)
            sheet.append(["标题", "发布时间", "观看", "弹幕"])
            sheet.append(["测试作品", "2026-08-13", 12, 1])
            workbook.save(target)
            workbook.close()

            parsed = publisher.parse_workbook(target)

            self.assertEqual(parsed["rowCount"], 1)
            self.assertEqual(parsed["sheets"][0]["columns"], ["标题", "发布时间", "观看", "弹幕"])
            self.assertEqual(parsed["sheets"][0]["rows"][0]["标题"], "测试作品")

    def test_duplicate_columns_are_preserved_with_suffixes(self) -> None:
        self.assertEqual(
            publisher.unique_columns(["指标", "指标", None]),
            ["指标", "指标_2", "column_3"],
        )

    def test_missing_export_control_does_not_replace_existing_official_module(self) -> None:
        with tempfile.TemporaryDirectory() as value:
            root = Path(value)
            source = root / "input"
            vault = root / "vault"
            source.mkdir()
            target = vault / "30_self_media" / "xiaohongshu" / "current.json"
            target.parent.mkdir(parents=True)
            target.write_text(json.dumps({
                "xiaohongshu": {
                    "sourceFile": "account.xlsx",
                    "modules": {
                        "account": {
                            "status": "official_export",
                            "capturedAt": "2026-08-12T00:00:00Z",
                            "sourceFile": "account.xlsx",
                            "rowCount": 1,
                            "sheets": [{"name": "账号", "columns": ["指标"], "rowCount": 1, "rows": [{"指标": "曝光"}]}],
                        }
                    },
                }
            }), encoding="utf-8")
            workbook = Workbook()
            sheet = workbook.active
            sheet.append(["标题", "观看", "点赞"])
            sheet.append(["新作品", 12, 1])
            workbook.save(source / "content.xlsx")
            workbook.close()
            (source / "manifest.json").write_text(json.dumps({
                "capturedAt": "2026-08-13T00:00:00Z",
                "modules": {
                    "account": {"status": "export_control_missing"},
                    "content": {"status": "official_export", "file": "content.xlsx"},
                },
            }), encoding="utf-8")

            completed = subprocess.run([
                sys.executable,
                str(SCRIPT_DIR / "publish_creator_modules.py"),
                "--input-dir", str(source),
                "--vault-root", str(vault),
            ], check=False, capture_output=True, text=True)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            payload = json.loads(target.read_text(encoding="utf-8"))
            self.assertEqual(payload["xiaohongshu"]["modules"]["account"]["status"], "official_export")
            self.assertEqual(payload["coverage"]["modules"]["account"]["lastAttemptStatus"], "export_control_missing")
            self.assertEqual(payload["xiaohongshu"]["modules"]["content"]["rowCount"], 1)

    def test_empty_workbook_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as value:
            target = Path(value) / "empty.xlsx"
            Workbook().save(target)
            with self.assertRaises(ValueError):
                publisher.parse_workbook(target)

    def test_atomic_json_replaces_complete_payload(self) -> None:
        with tempfile.TemporaryDirectory() as value:
            target = Path(value) / "current.json"
            target.write_text('{"old":true}', encoding="utf-8")
            publisher.atomic_json(target, {"schemaVersion": 2, "ok": True})
            self.assertEqual(json.loads(target.read_text(encoding="utf-8"))["schemaVersion"], 2)

if __name__ == "__main__":
    unittest.main()

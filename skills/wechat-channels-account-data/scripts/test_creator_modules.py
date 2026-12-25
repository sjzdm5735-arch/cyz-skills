#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent

def load(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPT_DIR / filename)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module

collector = load("channels_module_collector", "collect_creator_modules.py")
publisher = load("channels_module_publisher", "publish_creator_modules.py")

class ChannelsModuleTests(unittest.TestCase):
    def test_snapshot_lines_remove_identity_and_footer_noise(self) -> None:
        lines = collector.snapshot_lines(
            "成都测试账号\n手机号 13812345678\n直播场次\n成交订单\n关于腾讯微信视频号运营规范问题咨询"
        )
        self.assertIn("直播场次", lines)
        self.assertIn("成交订单", lines)
        self.assertNotIn("手机号 13812345678", lines)
        self.assertFalse(any("关于腾讯" in line for line in lines))

    def test_each_verified_csv_contract_parses(self) -> None:
        fixtures = {
            "followers": ["时间", "净增关注", "新增关注", "取消关注", "关注者总数"],
            "video": ["时间", "播放", "推荐", "喜欢", "评论", "分享", "关注"],
            "imageText": ["时间", "曝光量", "推荐", "喜欢", "评论", "分享", "新增关注"],
        }
        with tempfile.TemporaryDirectory() as value:
            root = Path(value)
            for module, columns in fixtures.items():
                target = root / f"{module}.csv"
                target.write_text(
                    "说明\n" + ",".join(columns) + "\n" + ",".join(["2026/08/12", *(["1"] * (len(columns) - 1))]) + "\n",
                    encoding="utf-8-sig",
                )
                parsed_columns, rows = publisher.parse_csv(target, publisher.REQUIRED_COLUMNS[module])
                self.assertEqual(parsed_columns, columns)
                self.assertEqual(rows[0][columns[1]], 1)

    def test_duplicate_dates_and_wrong_columns_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as value:
            root = Path(value)
            duplicate = root / "video.csv"
            duplicate.write_text(
                "时间,播放,推荐,喜欢,评论,分享,关注\n2026/08/12,1,0,0,0,0,0\n2026/08/12,2,0,0,0,0,0\n",
                encoding="utf-8-sig",
            )
            with self.assertRaisesRegex(ValueError, "重复日期"):
                publisher.parse_csv(duplicate, publisher.REQUIRED_COLUMNS["video"])
            wrong = root / "wrong.csv"
            wrong.write_text("时间,播放\n2026/08/12,1\n", encoding="utf-8-sig")
            with self.assertRaisesRegex(ValueError, "缺少必需字段"):
                publisher.parse_csv(wrong, publisher.REQUIRED_COLUMNS["video"])

    def test_atomic_json_replaces_complete_payload(self) -> None:
        with tempfile.TemporaryDirectory() as value:
            target = Path(value) / "current.json"
            target.write_text('{"old":true}', encoding="utf-8")
            publisher.atomic_json(target, {"schemaVersion": 2, "ok": True})
            self.assertEqual(json.loads(target.read_text(encoding="utf-8"))["schemaVersion"], 2)

if __name__ == "__main__":
    unittest.main()

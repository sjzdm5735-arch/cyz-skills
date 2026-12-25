#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Minimal public-release smoke test for ecom-search-competitor-insight.

It runs the report generator on a desensitized fixture, then checks that the
formal report bundle exists and avoids unsupported public claims.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FORMAL_DIR = "搜索结果页竞品洞察Skill-正式输出"
FIXTURE = ROOT / "examples" / "fixtures" / "search_products_sample.csv"
RUNNER = ROOT / "scripts" / "run_search_competitor_insight.py"

EXPECTED_FILES = [
    "搜索结果页竞品洞察报告.html",
    "搜索结果页竞品洞察报告.md",
    "商品样本清单.csv",
    "市场结构扫描.csv",
    "词根与卖点矩阵.csv",
    "价格带与店铺格局.csv",
    "活动标签矩阵.csv",
    "头部爆款TOP10.csv",
    "market_insight.json",
]

BANNED_PHRASES = [
    "预计点击率",
    "真实转化率",
    "确定增长",
    "平台热力图",
    "公众号截图",
    "CodexAI",
]

def main() -> int:
    if not FIXTURE.exists():
        print(f"Missing fixture: {FIXTURE}", file=sys.stderr)
        return 1

    temp_root = Path(tempfile.mkdtemp(prefix="ecom-search-competitor-smoke-"))
    try:
        output_root = temp_root / "out"
        command = [
            sys.executable,
            str(RUNNER),
            "--input-files",
            str(FIXTURE),
            "--keyword",
            "自动帐篷露营",
            "--category",
            "tent_outdoor",
            "--output-dir",
            str(output_root),
        ]
        subprocess.run(command, cwd=ROOT, check=True)

        formal = output_root / FORMAL_DIR
        missing = [name for name in EXPECTED_FILES if not (formal / name).exists()]
        if missing:
            print("Missing output files:", ", ".join(missing), file=sys.stderr)
            return 1

        html_text = (formal / "搜索结果页竞品洞察报告.html").read_text(encoding="utf-8")
        md_text = (formal / "搜索结果页竞品洞察报告.md").read_text(encoding="utf-8")
        leaked = [phrase for phrase in BANNED_PHRASES if phrase in html_text or phrase in md_text]
        if leaked:
            print("Banned phrase residue:", ", ".join(leaked), file=sys.stderr)
            return 1

        data = json.loads((formal / "market_insight.json").read_text(encoding="utf-8"))
        stats = data.get("stats", {})
        if stats.get("raw_rows") != 12 or stats.get("unique_products") != 11:
            print(f"Unexpected stats: {stats}", file=sys.stderr)
            return 1

        required_sections = ["市场结构扫描", "头腰尾销量分层", "标题高频词与卖点打法", "第一轮经营动作"]
        missing_sections = [section for section in required_sections if section not in html_text]
        if missing_sections:
            print("Missing report sections:", ", ".join(missing_sections), file=sys.stderr)
            return 1

        print("SMOKE_TEST_OK")
        return 0
    finally:
        shutil.rmtree(temp_root, ignore_errors=True)

if __name__ == "__main__":
    raise SystemExit(main())

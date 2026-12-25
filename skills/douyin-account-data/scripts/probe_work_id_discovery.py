#!/usr/bin/env python3
from __future__ import annotations

import argparse
import asyncio
import importlib.util
import json
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("douyin_visible_collector", SCRIPT_DIR / "playwright_collect.py")
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)

async def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile-dir", type=Path, required=True)
    parser.add_argument("--exclude-work-ids", type=MODULE.parse_work_ids, default=[])
    parser.add_argument("--max-work-ids", type=int, default=3)
    args = parser.parse_args()
    from playwright.async_api import async_playwright
    async with async_playwright() as playwright:
        context = await MODULE.launch_context(playwright, args.profile_dir.resolve(), "chromium")
        try:
            page = context.pages[0] if context.pages else await context.new_page()
            await MODULE.goto_ready(page, MODULE.WORK_LIST_URL, 120)
            values = await MODULE.discover_work_ids(page, args.exclude_work_ids, args.max_work_ids)
            print(json.dumps({"status": "complete", "discovered": len(values), "returnedToList": "/content/manage" in page.url}, ensure_ascii=False))
            return 0
        finally:
            await context.close()

if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))

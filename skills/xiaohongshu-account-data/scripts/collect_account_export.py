#!/usr/bin/env python3
from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

HOME_URL = "https://creator.xiaohongshu.com/statistics/account/v2"
LOGIN_MARKERS = re.compile(r"账号概览|内容分析|粉丝数据|数据看板")

def iso_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

def is_within(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False

async def visible_text(page, label: str):
    matches = page.get_by_text(label, exact=False)
    for index in range(await matches.count()):
        item = matches.nth(index)
        if await item.is_visible():
            return item
    return None

async def clickable_ancestor(item):
    candidates = item.locator(
        "xpath=ancestor-or-self::*[self::button or self::a or @role='button' or @tabindex][1]"
    )
    if await candidates.count():
        return candidates.first
    return item

async def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--login-timeout", type=int, default=300)
    args = parser.parse_args()

    system_temp = Path(tempfile.gettempdir()).resolve()
    output_dir = args.output_dir.expanduser().resolve()
    if not is_within(output_dir, system_temp):
        raise RuntimeError("官方导出必须先保存到系统临时目录")
    output_dir.mkdir(parents=True, exist_ok=True)

    from playwright.async_api import async_playwright

    async with async_playwright() as playwright:
        context = await playwright.chromium.launch_persistent_context(
            user_data_dir=str(args.profile_dir.expanduser().resolve()),
            headless=False,
            accept_downloads=True,
            viewport={"width": 1440, "height": 1000},
        )
        try:
            page = context.pages[0] if context.pages else await context.new_page()
            await page.goto(HOME_URL, wait_until="domcontentloaded", timeout=120_000)
            await page.wait_for_timeout(2_000)
            deadline = asyncio.get_running_loop().time() + args.login_timeout
            while True:
                text = await page.locator("body").inner_text(timeout=30_000)
                if (
                    "/login" not in page.url
                    and page.url.startswith(HOME_URL)
                    and LOGIN_MARKERS.search(text)
                    and "导出数据" in text
                ):
                    break
                if asyncio.get_running_loop().time() >= deadline:
                    print("status=blocked_auth")
                    return 21
                await asyncio.sleep(1)
            period = await visible_text(page, "近30日")
            if period:
                await (await clickable_ancestor(period)).click()
                await page.wait_for_timeout(800)
            export = await visible_text(page, "导出数据")
            if not export:
                print("status=export_control_missing")
                return 3
            async with page.expect_download(timeout=120_000) as download_info:
                await (await clickable_ancestor(export)).click()
            download = await download_info.value
            name = Path(download.suggested_filename or "xiaohongshu-account.xlsx").name
            target = output_dir / name
            await download.save_as(str(target))
            print(json.dumps({
                "status": "complete",
                "capturedAt": iso_now(),
                "file": str(target),
                "bytes": target.stat().st_size,
                "source": "official-visible-export",
            }, ensure_ascii=False, indent=2))
            return 0
        finally:
            await context.close()

if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))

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

HOME_URL = "https://channels.weixin.qq.com/platform/statistic/post"
LOGIN_MARKERS = re.compile(r"全部视频|单篇视频|数据趋势|下载表格")

def iso_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

def is_within(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False

async def dismiss_visible(page, label: str) -> None:
    matches = page.get_by_text(label, exact=True)
    for index in reversed(range(await matches.count())):
        item = matches.nth(index)
        if await item.is_visible():
            try:
                await item.click(timeout=2_000)
                await page.wait_for_timeout(300)
            except Exception:
                pass
            return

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
            deadline = asyncio.get_running_loop().time() + args.login_timeout
            while True:
                text = "\n".join(await page.locator("body").all_text_contents())
                if "/login" not in page.url and LOGIN_MARKERS.search(text):
                    break
                if asyncio.get_running_loop().time() >= deadline:
                    print("status=blocked_auth")
                    return 21
                await asyncio.sleep(1)
            await dismiss_visible(page, "我知道了")
            await dismiss_visible(page, "取消")
            period = page.get_by_text("近30天", exact=True)
            for index in range(await period.count()):
                item = period.nth(index)
                if await item.is_visible():
                    await item.click()
                    await page.wait_for_timeout(800)
                    break
            export = page.get_by_text("下载表格", exact=True)
            target_control = None
            for index in range(await export.count()):
                item = export.nth(index)
                if await item.is_visible():
                    target_control = item
                    break
            if target_control is None:
                print("status=export_control_missing")
                return 3
            async with page.expect_download(timeout=120_000) as download_info:
                await target_control.click()
            download = await download_info.value
            name = Path(download.suggested_filename or "channels-video.xlsx").name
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

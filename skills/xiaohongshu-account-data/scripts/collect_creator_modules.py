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

MODULES = {
    "account": {"url": "https://creator.xiaohongshu.com/statistics/account/v2", "marker": re.compile(r"账号概览|数据看板"), "export": "导出数据"},
    "content": {"url": "https://creator.xiaohongshu.com/statistics/data-analysis", "marker": re.compile(r"笔记数据|内容分析"), "export": "导出数据"},
    "followers": {"url": "https://creator.xiaohongshu.com/statistics/fans-data", "marker": re.compile(r"粉丝数据|粉丝画像|粉丝来源|活跃粉丝")},
    "notes": {"url": "https://creator.xiaohongshu.com/new/note-manager", "marker": re.compile(r"笔记管理|已发布|搜索")},
}
SAFE_SNAPSHOT_TERMS = re.compile(r"粉丝|新增|流失|画像|来源|活跃|笔记|发布|曝光|观看|互动|点赞|收藏|评论|分享|\d")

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
    candidates = item.locator("xpath=ancestor-or-self::*[self::button or self::a or @role='button' or @tabindex][1]")
    return candidates.first if await candidates.count() else item

def safe_lines(text: str) -> list[str]:
    lines = []
    for raw in text.splitlines():
        value = re.sub(r"\s+", " ", raw).strip()
        if not value or len(value) > 160 or not SAFE_SNAPSHOT_TERMS.search(value):
            continue
        value = re.sub(r"1[3-9]\d{9}", "[手机号已脱敏]", value)
        value = re.sub(r"[\w.+-]+@[\w.-]+", "[邮箱已脱敏]", value)
        lines.append(value)
    return list(dict.fromkeys(lines))[:240]

async def wait_authorized(page, definition, timeout: int) -> str:
    deadline = asyncio.get_running_loop().time() + timeout
    while True:
        body = await page.locator("body").inner_text(timeout=30_000)
        if "/login" not in page.url and definition["marker"].search(body):
            return body
        if asyncio.get_running_loop().time() >= deadline:
            raise TimeoutError("blocked_auth")
        await asyncio.sleep(1)

async def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--modules", default="all")
    parser.add_argument("--login-timeout", type=int, default=300)
    args = parser.parse_args()
    output_dir = args.output_dir.expanduser().resolve()
    if not is_within(output_dir, Path(tempfile.gettempdir())):
        raise RuntimeError("官方数据必须先保存到系统临时目录")
    output_dir.mkdir(parents=True, exist_ok=True)
    requested = list(MODULES) if args.modules == "all" else [item.strip() for item in args.modules.split(",") if item.strip()]
    unknown = [item for item in requested if item not in MODULES]
    if unknown:
        raise ValueError(f"未知模块: {','.join(unknown)}")
    manifest = {"schemaVersion": 1, "platform": "xiaohongshu", "capturedAt": iso_now(), "modules": {}}

    from playwright.async_api import async_playwright
    async with async_playwright() as playwright:
        context = await playwright.chromium.launch_persistent_context(user_data_dir=str(args.profile_dir.expanduser().resolve()), headless=False, accept_downloads=True, viewport={"width": 1440, "height": 1000})
        try:
            page = context.pages[0] if context.pages else await context.new_page()
            for module in requested:
                definition = MODULES[module]
                await page.goto(definition["url"], wait_until="domcontentloaded", timeout=120_000)
                await page.wait_for_timeout(1800)
                try:
                    body = await wait_authorized(page, definition, args.login_timeout)
                except TimeoutError:
                    print("status=blocked_auth")
                    return 21
                if module in ("account", "content"):
                    period = await visible_text(page, "近30日") or await visible_text(page, "近30天")
                    if period:
                        await (await clickable_ancestor(period)).click()
                        await page.wait_for_timeout(700)
                    export = await visible_text(page, definition["export"])
                    if not export:
                        manifest["modules"][module] = {"status": "export_control_missing"}
                        continue
                    async with page.expect_download(timeout=120_000) as download_info:
                        await (await clickable_ancestor(export)).click()
                    download = await download_info.value
                    suffix = Path(download.suggested_filename or f"{module}.xlsx").suffix or ".xlsx"
                    target = output_dir / f"{module}{suffix}"
                    await download.save_as(str(target))
                    manifest["modules"][module] = {"status": "official_export", "file": target.name, "bytes": target.stat().st_size}
                else:
                    snapshot = {"schemaVersion": 1, "module": module, "capturedAt": iso_now(), "sourceUrl": page.url, "lines": safe_lines(body)}
                    target = output_dir / f"{module}.json"
                    target.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                    manifest["modules"][module] = {"status": "visible_snapshot", "file": target.name, "rows": len(snapshot["lines"])}
        finally:
            await context.close()
    manifest_path = output_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": "complete", "manifest": str(manifest_path), "modules": manifest["modules"]}, ensure_ascii=False))
    return 0

if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))

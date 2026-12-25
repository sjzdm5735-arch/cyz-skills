#!/usr/bin/env python3
"""Collect verified WeChat Channels creator modules through visible controls."""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import re
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

MODULES = {
    "followers": {
        "label": "关注者数据",
        "url": "https://channels.weixin.qq.com/platform/statistic/follower",
        "marker": re.compile(r"关注者增长|关注者画像"),
        "kind": "official_export",
    },
    "video": {
        "label": "视频数据",
        "url": "https://channels.weixin.qq.com/platform/statistic/post",
        "marker": re.compile(r"全部视频|单篇视频"),
        "kind": "official_export",
    },
    "imageText": {
        "label": "图文数据",
        "url": "https://channels.weixin.qq.com/platform/statistic/finderNewLifeStatisticPost",
        "marker": re.compile(r"全部图文|单篇图文"),
        "kind": "official_export",
    },
    "live": {
        "label": "直播数据",
        "url": "https://channels.weixin.qq.com/platform/statistic/live",
        "marker": re.compile(r"全部数据|单场数据"),
        "kind": "visible_snapshot",
    },
    "commerce": {
        "label": "带货数据",
        "url": "https://channels.weixin.qq.com/platform/statistic/cargo/transcation",
        "marker": re.compile(r"成交|商品|带货"),
        "kind": "unavailable_on_account",
    },
}
LOGIN_BLOCKERS = re.compile(r"扫码登录|微信登录|管理员确认|验证码")
SENSITIVE = re.compile(r"(?:1\d{10})|(?:[\w.+-]+@[\w.-]+\.[A-Za-z]{2,})")

def iso_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

def is_within(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False

def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

async def dismiss(page, label: str) -> None:
    matches = page.get_by_text(label, exact=True)
    for index in reversed(range(await matches.count())):
        item = matches.nth(index)
        if await item.is_visible():
            try:
                await item.click(timeout=2_000)
                await page.wait_for_timeout(250)
            except Exception:
                pass
            return

async def visible_text(page) -> str:
    values = []
    for index in range(await page.locator("body").count()):
        body = page.locator("body").nth(index)
        if await body.is_visible():
            values.append(await body.inner_text())
    return "\n".join(values)

async def visible_body_texts(page) -> list[str]:
    values = []
    for index in range(await page.locator("body").count()):
        body = page.locator("body").nth(index)
        if await body.is_visible():
            values.append(await body.inner_text())
    return values

async def data_surface_text(page, marker: re.Pattern) -> str:
    candidates = [value for value in await visible_body_texts(page) if marker.search(value)]
    if not candidates:
        return ""
    return min(candidates, key=len)

async def wait_ready(page, definition: dict, timeout: int) -> str:
    deadline = asyncio.get_running_loop().time() + timeout
    while True:
        text = await visible_text(page)
        if "/login" not in page.url and definition["marker"].search(text) and not LOGIN_BLOCKERS.search(text):
            return text
        if asyncio.get_running_loop().time() >= deadline:
            raise TimeoutError("blocked_auth")
        await asyncio.sleep(1)

def snapshot_lines(text: str) -> list[str]:
    excluded = {
        "首页", "内容管理", "互动管理", "数据中心", "设置", "通知中心",
        "关于腾讯", "微信视频号运营规范", "问题咨询", "视频号 · 助手",
        "© 1998-2026 Tencent Inc. All Rights Reserved.",
    }
    lines = []
    for value in text.splitlines():
        line = re.sub(r"\s+", " ", value).strip()
        if (
            not line
            or len(line) > 120
            or line in excluded
            or SENSITIVE.search(line)
            or "关于腾讯" in line
            or "运营规范" in line
            or "问题咨询" in line
            or "Tencent Inc." in line
        ):
            continue
        if line not in lines:
            lines.append(line)
    return lines[:120]

async def select_period(page) -> None:
    period = page.get_by_text("近30天", exact=True)
    for index in range(await period.count()):
        item = period.nth(index)
        if await item.is_visible():
            await item.click()
            await page.wait_for_timeout(800)
            return

async def download_export(page, output_dir: Path, module: str) -> dict:
    controls = page.get_by_text("下载表格", exact=True)
    target_control = None
    for index in range(await controls.count()):
        item = controls.nth(index)
        if await item.is_visible():
            target_control = item
            break
    if target_control is None:
        raise RuntimeError("export_control_missing")
    async with page.expect_download(timeout=120_000) as download_info:
        await target_control.click()
    download = await download_info.value
    suffix = Path(download.suggested_filename or "report.csv").suffix.lower() or ".csv"
    target = output_dir / f"{module}{suffix}"
    await download.save_as(str(target))
    if not target.is_file() or target.stat().st_size == 0:
        raise RuntimeError("empty_export")
    return {
        "status": "official_export",
        "file": target.name,
        "bytes": target.stat().st_size,
        "sha256": sha256(target),
        "source": "official-visible-export",
    }

async def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--modules", default="all")
    parser.add_argument("--login-timeout", type=int, default=300)
    args = parser.parse_args()
    requested = list(MODULES) if args.modules == "all" else [value.strip() for value in args.modules.split(",") if value.strip()]
    if any(value not in MODULES for value in requested):
        parser.error("unknown module")
    output_dir = args.output_dir.expanduser().resolve()
    if not is_within(output_dir, Path(tempfile.gettempdir())):
        raise RuntimeError("采集输出必须位于系统临时目录")
    output_dir.mkdir(parents=True, exist_ok=True)

    from playwright.async_api import async_playwright
    captured_at = iso_now()
    results = {}
    async with async_playwright() as playwright:
        context = await playwright.chromium.launch_persistent_context(
            user_data_dir=str(args.profile_dir.expanduser().resolve()),
            headless=False,
            accept_downloads=True,
            viewport={"width": 1440, "height": 1000},
        )
        try:
            page = context.pages[0] if context.pages else await context.new_page()
            for module in requested:
                definition = MODULES[module]
                await page.goto(definition["url"], wait_until="domcontentloaded", timeout=120_000)
                try:
                    text = await wait_ready(page, definition, args.login_timeout)
                except TimeoutError:
                    print("status=blocked_auth")
                    return 21
                await dismiss(page, "我知道了")
                await dismiss(page, "取消")
                text = await visible_text(page)
                if definition["kind"] == "official_export":
                    await select_period(page)
                    try:
                        results[module] = await download_export(page, output_dir, module)
                    except RuntimeError as error:
                        results[module] = {"status": "failed", "reason": str(error)}
                elif definition["kind"] == "visible_snapshot":
                    lines = snapshot_lines(await data_surface_text(page, definition["marker"]))
                    snapshot = output_dir / f"{module}.json"
                    snapshot.write_text(json.dumps({
                        "schemaVersion": 1,
                        "capturedAt": captured_at,
                        "module": module,
                        "source": "official-visible-page",
                        "lines": lines,
                    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                    results[module] = {"status": "visible_snapshot", "file": snapshot.name, "rowCount": len(lines)}
                else:
                    results[module] = {
                        "status": "unavailable_on_account",
                        "reason": "当前账号页面未显示可采集的数据指标或官方导出控件",
                    }
        finally:
            await context.close()

    required_failed = [module for module in ("followers", "video", "imageText") if module in requested and results.get(module, {}).get("status") != "official_export"]
    manifest = {
        "schemaVersion": 2,
        "platform": "channels",
        "capturedAt": captured_at,
        "modules": results,
        "quality": {"status": "passed" if not required_failed else "failed", "failedRequiredModules": required_failed},
    }
    target = output_dir / "manifest.json"
    target.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if required_failed:
        print(json.dumps({"status": "collection_failed", "manifest": str(target), "failed": required_failed}, ensure_ascii=False))
        return 3
    print(json.dumps({"status": "complete", "manifest": str(target), "modules": results}, ensure_ascii=False))
    return 0

if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))

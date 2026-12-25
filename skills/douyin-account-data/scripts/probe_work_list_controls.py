#!/usr/bin/env python3
from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
import tempfile
from pathlib import Path

from playwright.async_api import async_playwright

WORK_LIST_URL = "https://creator.douyin.com/creator-micro/content/manage?enter_from=publish"

async def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile-dir", type=Path, required=True)
    args = parser.parse_args()
    async with async_playwright() as playwright:
        context = await playwright.chromium.launch_persistent_context(
            user_data_dir=str(args.profile_dir.expanduser().resolve()),
            headless=False,
            viewport={"width": 1440, "height": 1000},
        )
        try:
            page = context.pages[0] if context.pages else await context.new_page()
            await page.goto(WORK_LIST_URL, wait_until="domcontentloaded", timeout=120_000)
            await page.wait_for_timeout(3000)
            controls = []
            locator = page.locator("a,button,[role='button'],[tabindex]")
            for index in range(min(await locator.count(), 500)):
                item = locator.nth(index)
                if not await item.is_visible():
                    continue
                text = re.sub(r"\s+", " ", (await item.inner_text()) or "").strip()
                href = await item.get_attribute("href")
                class_name = await item.get_attribute("class")
                if not text and not href:
                    continue
                controls.append({
                    "tag": await item.evaluate("element => element.tagName.toLowerCase()"),
                    "text": text[:80],
                    "hrefPattern": re.sub(r"\d{8,}", "{id}", href or "")[:160],
                    "class": re.sub(r"\s+", " ", class_name or "")[:160],
                })
            structures = []
            candidates = page.locator("div[class],li[class]")
            for index in range(min(await candidates.count(), 1500)):
                item = candidates.nth(index)
                if not await item.is_visible():
                    continue
                class_name = await item.get_attribute("class") or ""
                if not re.search(r"card|item|info|work|content|video", class_name, re.I):
                    continue
                text = re.sub(r"\s+", " ", (await item.inner_text()) or "").strip()
                if not text or len(text) > 240:
                    continue
                structures.append({"text": text[:100], "class": re.sub(r"\s+", " ", class_name)[:180]})
            screenshot = Path(tempfile.gettempdir()) / "douyin-work-list-probe.png"
            await page.screenshot(path=str(screenshot), full_page=False)
            click_routes = []
            for selector, name in (("[class*='metric-item-hoverable-']", "metric"), ("[class*='video-card-cover-']", "cover"), ("[class*='info-title-text-']", "title")):
                await page.goto(WORK_LIST_URL, wait_until="domcontentloaded", timeout=120_000)
                await page.wait_for_timeout(3500)
                item = page.locator(selector).first
                if not await item.is_visible():
                    click_routes.append({"control": name, "result": "not_visible"})
                    continue
                await item.click()
                await page.wait_for_timeout(1800)
                record = {"control": name, "route": re.sub(r"\d{8,}", "{id}", page.url)}
                if "/work-detail/" in page.url:
                    lines = [re.sub(r"\s+", " ", value).strip() for value in (await page.locator("body").inner_text()).splitlines()]
                    record["dateLines"] = [value for value in lines if re.search(r"20\d{2}[-年/.]\d{1,2}", value)][:10]
                    record["headings"] = [re.sub(r"\s+", " ", value).strip() for value in await page.locator("h1,h2,h3").all_inner_texts()][:10]
                click_routes.append(record)
            print(json.dumps({"status": "complete", "url": re.sub(r"[?&][^=]+=[^&]+", "", page.url), "controls": controls, "structures": structures[:160], "clickRoutes": click_routes, "screenshot": str(screenshot)}, ensure_ascii=False, indent=2))
            return 0
        finally:
            await context.close()

if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))

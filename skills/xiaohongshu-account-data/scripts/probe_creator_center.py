#!/usr/bin/env python3
from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
from pathlib import Path

HOME_URL = "https://creator.xiaohongshu.com/"
LOGIN_MARKERS = re.compile(r"首页|数据|笔记管理|创作服务|发布笔记|账号")
LOGIN_BLOCKERS = re.compile(r"登录即同意|扫码登录|验证码")

async def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile-dir", type=Path, required=True)
    parser.add_argument("--login-timeout", type=int, default=600)
    parser.add_argument(
        "--section",
        choices=("account", "content", "followers", "notes"),
    )
    args = parser.parse_args()
    from playwright.async_api import async_playwright

    args.profile_dir = args.profile_dir.expanduser().resolve()
    args.profile_dir.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as playwright:
        context = await playwright.chromium.launch_persistent_context(
            user_data_dir=str(args.profile_dir),
            headless=False,
            accept_downloads=False,
            viewport={"width": 1440, "height": 1000},
        )
        page = context.pages[0] if context.pages else await context.new_page()
        await page.goto(HOME_URL, wait_until="domcontentloaded", timeout=120_000)
        deadline = asyncio.get_running_loop().time() + args.login_timeout
        while True:
            text = await page.locator("body").inner_text(timeout=30_000)
            if (
                "/login" not in page.url
                and LOGIN_MARKERS.search(text)
                and not LOGIN_BLOCKERS.search(text)
            ):
                break
            if asyncio.get_running_loop().time() >= deadline:
                await context.close()
                print("status=blocked_auth")
                return 21
            await asyncio.sleep(1)
        section_label = {
            "account": "账号概览",
            "content": "内容分析",
            "followers": "粉丝数据",
            "notes": "笔记管理",
        }.get(args.section)
        if section_label:
            if args.section in {"account", "content", "followers"}:
                data_board = page.get_by_text("数据看板", exact=True)
                for index in range(await data_board.count()):
                    item = data_board.nth(index)
                    if await item.is_visible():
                        await item.click()
                        await page.wait_for_timeout(500)
                        break
            matches = page.get_by_text(section_label, exact=True)
            visible = []
            for index in range(await matches.count()):
                item = matches.nth(index)
                if await item.is_visible():
                    visible.append(item)
            if not visible:
                await context.close()
                print(json.dumps({"status": "section_not_found", "section": section_label}, ensure_ascii=False))
                return 3
            await visible[-1].click()
            await page.wait_for_timeout(1800)
        payload = await page.locator("body").evaluate("""body => ({
          title: document.title,
          url: location.origin + location.pathname,
          headings: [...body.querySelectorAll('h1,h2,h3')].map(x => x.innerText.trim()).filter(Boolean).slice(0, 30),
          tabs: [...body.querySelectorAll('[role=tab]')].map(x => x.innerText.trim()).filter(Boolean).slice(0, 40),
          buttons: [...body.querySelectorAll('button')].map(x => x.innerText.trim()).filter(Boolean).slice(0, 60),
          links: [...body.querySelectorAll('a')].map(x => ({
            text: (x.innerText || '').trim(),
            path: x.href.startsWith(location.origin) ? new URL(x.href).pathname : null
          })).filter(x => x.text && x.path).slice(0, 80),
          navigation: [...body.querySelectorAll('a,button,[role=menuitem],[class*=menu],[class*=nav]')]
            .map(x => (x.innerText || '').trim()).filter(x => x && x.length <= 40)
            .filter((x, i, all) => all.indexOf(x) === i).slice(0, 100),
          dataLabels: body.innerText.split(/\\n+/).map(x => x.trim())
            .filter(x => /数据|笔记|粉丝|互动|观看|曝光|导出|下载|管理/.test(x) && x.length <= 40)
            .filter((x, i, all) => all.indexOf(x) === i).slice(0, 100),
          controls: [...body.querySelectorAll('button,input,select,[role=button],[role=combobox]')]
            .map(x => ({
              tag: x.tagName.toLowerCase(),
              text: (x.innerText || '').trim().slice(0, 60),
              aria: x.getAttribute('aria-label'),
              placeholder: x.getAttribute('placeholder')
            })).filter(x => x.text || x.aria || x.placeholder).slice(0, 100)
        })""")
        print(json.dumps({"status": "probe_complete", "section": section_label, **payload}, ensure_ascii=False, indent=2))
        await context.close()
    return 0

if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))

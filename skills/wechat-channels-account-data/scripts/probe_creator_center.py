#!/usr/bin/env python3
from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
from pathlib import Path

HOME_URL = "https://channels.weixin.qq.com/"
LOGIN_MARKERS = re.compile(r"首页|数据中心|内容管理|视频号助手|动态管理|直播")
LOGIN_BLOCKERS = re.compile(r"扫码登录|微信登录|管理员确认|验证码")

async def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile-dir", type=Path, required=True)
    parser.add_argument("--login-timeout", type=int, default=600)
    parser.add_argument(
        "--section",
        choices=("followers", "video", "image", "live", "commerce"),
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
            text = await page.locator("body").first.inner_text(timeout=30_000)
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
            "followers": "关注者数据",
            "video": "视频数据",
            "image": "图文数据",
            "live": "直播数据",
            "commerce": "带货数据",
        }.get(args.section)
        if section_label:
            for label in ("我知道了", "取消"):
                dismiss = page.get_by_text(label, exact=True)
                if await dismiss.count():
                    try:
                        await dismiss.last.click(timeout=2_000)
                        await page.wait_for_timeout(300)
                    except Exception:
                        pass
            data_center = page.get_by_text("数据中心", exact=True)
            for index in range(await data_center.count()):
                item = data_center.nth(index)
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
            await page.wait_for_timeout(2500)
        bodies = page.locator("body")
        payloads = []
        for body_index in range(await bodies.count()):
            body = bodies.nth(body_index)
            if not await body.is_visible():
                continue
            payloads.append(await body.evaluate("""body => ({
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
            .filter(x => /数据|视频|粉丝|互动|观看|曝光|导出|下载|管理/.test(x) && x.length <= 40)
            .filter((x, i, all) => all.indexOf(x) === i).slice(0, 100),
          controls: [...body.querySelectorAll('button,input,select,[role=button],[role=combobox]')]
            .map(x => ({
              tag: x.tagName.toLowerCase(),
              text: (x.innerText || '').trim().slice(0, 60),
              aria: x.getAttribute('aria-label'),
              placeholder: x.getAttribute('placeholder')
            })).filter(x => x.text || x.aria || x.placeholder).slice(0, 100)
        })"""))
        print(json.dumps({"status": "probe_complete", "section": section_label, "surfaces": payloads}, ensure_ascii=False, indent=2))
        await context.close()
    return 0

if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))

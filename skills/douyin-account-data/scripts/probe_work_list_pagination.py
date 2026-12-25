#!/usr/bin/env python3
from __future__ import annotations

import argparse
import asyncio
import json
import re
from pathlib import Path

from playwright.async_api import async_playwright

import playwright_collect as collector

async def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile-dir", type=Path, required=True)
    args = parser.parse_args()
    async with async_playwright() as playwright:
        context = await collector.launch_context(
            playwright, args.profile_dir.expanduser().resolve(), "chromium"
        )
        try:
            page = context.pages[0] if context.pages else await context.new_page()
            await collector.goto_ready(page, collector.WORK_LIST_URL, 120)
            await page.locator('[class*="info-title-text-"]').first.wait_for(
                state="visible", timeout=20_000
            )
            await page.wait_for_timeout(1_000)
            payload = await page.evaluate(
                r"""
                () => {
                  const visible = (node) => node.getClientRects().length > 0;
                  const normalize = (value) => (value || '').replace(/\s+/g, ' ').trim();
                  const controls = [...document.querySelectorAll('button,a,[role="button"],li')]
                    .filter(visible)
                    .map((node) => ({
                      text: normalize(node.innerText).slice(0, 80),
                      aria: node.getAttribute('aria-label') || '',
                      title: node.getAttribute('title') || '',
                      cls: String(node.className || '').slice(0, 140),
                      disabled: Boolean(node.disabled) || node.getAttribute('aria-disabled') === 'true',
                    }))
                    .filter((item) => /下|上|页|条|next|prev|right|left/i.test(`${item.text} ${item.aria} ${item.title} ${item.cls}`));
                  const scrollables = [...document.querySelectorAll('div,main,section')]
                    .filter(visible)
                    .filter((node) => node.scrollHeight > node.clientHeight + 20)
                    .map((node) => ({
                      cls: String(node.className || '').slice(0, 160),
                      clientHeight: node.clientHeight,
                      scrollHeight: node.scrollHeight,
                      scrollTop: node.scrollTop,
                      text: normalize(node.innerText).slice(0, 80),
                    }))
                    .sort((a, b) => b.scrollHeight - a.scrollHeight)
                    .slice(0, 20);
                  return {
                    titleCount: [...document.querySelectorAll('[class*="info-title-text-"]')].filter(visible).length,
                    cardCount: [...document.querySelectorAll('[class*="video-card-new-"]')].filter(visible).length,
                    controls,
                    scrollables,
                  };
                }
                """
            )
            print(json.dumps(payload, ensure_ascii=False, indent=2))
            return 0
        finally:
            await context.close()

if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))

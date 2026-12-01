# -*- coding: utf-8 -*-
import asyncio
import sys
from pathlib import Path
from playwright.async_api import async_playwright

ROOT = Path(r"E:\videos\videomaker_v2")
sys.path.insert(0, str(ROOT / "vendor"))
from gemini_fetch import cdp_alive, launch_chrome

CDP = "http://127.0.0.1:18810"
PROFILE = ROOT / ".chrome-gemini-profile"

async def main():
    if not cdp_alive(CDP):
        launch_chrome(CDP, PROFILE)
    async with async_playwright() as pw:
        browser = await pw.chromium.connect_over_cdp(CDP, timeout=20000)
        page = next((p for p in browser.contexts[0].pages if "gemini.google.com" in p.url), None)
        if page is None:
            print("no gemini page open")
            await browser.close()
            return
        await page.bring_to_front()
        await page.wait_for_timeout(2000)
        body = await page.locator("body").inner_text()
        print("---PAGE TEXT (last 2000)---")
        print(body[-2000:])
        await browser.close()

asyncio.run(main())

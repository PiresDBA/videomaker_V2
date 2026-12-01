# -*- coding: utf-8 -*-
import asyncio
from playwright.async_api import async_playwright
URL="https://flow.google.com/project/36a8fbe8-ce94-4cbf-9c13-49084ef1f398"
async def main():
    async with async_playwright() as pw:
        b=await pw.chromium.connect_over_cdp("http://127.0.0.1:18801",timeout=20000)
        p=next((x for x in b.contexts[0].pages if "flow.google.com" in x.url),None) or await b.contexts[0].new_page()
        await p.goto(URL,wait_until="domcontentloaded",timeout=45000); await p.wait_for_timeout(4000)
        print("URL:",p.url)
        print((await p.locator("body").inner_text())[-1500:].replace("\n"," | "))
        await b.close()
asyncio.run(main())

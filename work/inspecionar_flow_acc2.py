# -*- coding: utf-8 -*-
import asyncio, json
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as pw:
        b=await pw.chromium.connect_over_cdp("http://127.0.0.1:18801",timeout=20000)
        p=next((x for x in b.contexts[0].pages if "flow.google.com" in x.url),None)
        if not p: print("sem pagina Flow"); return
        print("URL:",p.url)
        body=await p.locator("body").inner_text()
        print(body[-3000:].replace("\n"," | "))
        await p.screenshot(path=r"E:\videos\videomaker_v2\work\flow_acc2_status.png")
        await b.close()
asyncio.run(main())

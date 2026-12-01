# -*- coding: utf-8 -*-
import asyncio, json
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as pw:
        b=await pw.chromium.connect_over_cdp("http://127.0.0.1:18810",timeout=20000)
        p=next(x for x in b.contexts[0].pages if "gemini.google.com" in x.url)
        menu=p.get_by_role("button",name="Envio e ferramentas")
        await menu.first.click(); await p.wait_for_timeout(1200)
        items=await p.evaluate("""() => [...document.querySelectorAll('[role="menuitem"],li,button,[role="button"]')].map(e=>({tag:e.tagName,role:e.getAttribute('role'),text:(e.innerText||'').trim().replace(/\\s+/g,' '),aria:e.getAttribute('aria-label')||''})).filter(x=>x.text||x.aria)""")
        print(json.dumps(items[-80:],ensure_ascii=False,indent=2))
        await p.screenshot(path=r"E:\videos\videomaker_v2\work\gemini_menu.png")
        await b.close()
asyncio.run(main())

# -*- coding: utf-8 -*-
"""Lista TODOS os botoes perto do composer (area do textbox) com suas posicoes."""
import asyncio, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.connect_over_cdp("http://127.0.0.1:18800")
        page = next(p for p in b.contexts[0].pages if "gemini.google.com" in p.url)
        ed = page.locator("div.ql-editor[contenteditable='true']")
        box = await ed.bounding_box()
        print("composer box:", box)
        # Todos os botoes com bounding box dentro da regiao do composer
        for e in await page.locator("button").all():
            try:
                bb = await e.bounding_box()
                if not bb: continue
                if box and abs(bb["y"] - box["y"]) < 220:
                    aria = await e.get_attribute("aria-label") or ""
                    txt = (await e.inner_text()).strip().replace("\n"," ")
                    html = (await e.inner_html())[:160].replace("\n"," ")
                    print(f"y={bb['y']:.0f} x={bb['x']:.0f} | aria={aria[:70]!r} txt={txt[:40]!r}")
            except Exception:
                pass
        await b.close()

asyncio.run(main())

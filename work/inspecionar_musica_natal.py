# -*- coding: utf-8 -*-
import asyncio, json
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as pw:
        b=await pw.chromium.connect_over_cdp("http://127.0.0.1:18810",timeout=20000)
        ctx=b.contexts[0]
        pages=[p for p in ctx.pages if "gemini.google.com" in p.url]
        print("paginas Gemini:",len(pages))
        if not pages: return
        p=pages[-1]
        print("URL:",p.url)
        body=await p.locator("body").inner_text()
        print("---BODY FINAL---")
        print(body[-5000:].replace("\n"," | "))
        media=await p.evaluate("""() => [...document.querySelectorAll('audio,video')].map(e=>({tag:e.tagName,src:e.src||e.currentSrc||'',dur:e.duration||0,paused:e.paused}))""")
        print("---MEDIA---",json.dumps(media,ensure_ascii=False))
        btns=await p.evaluate("""() => [...document.querySelectorAll('button,[role="button"]')].map(e=>({text:(e.innerText||'').trim(),aria:e.getAttribute('aria-label')||''})).filter(x=>/baixar|download|gerar|repetir|refazer|erro|música|musica|áudio|audio/i.test(x.text+' '+x.aria))""")
        print("---BOTOES---",json.dumps(btns[-30:],ensure_ascii=False))
        await p.screenshot(path=r"E:\videos\videomaker_v2\work\gemini_natal_status.png",full_page=False)
        await b.close()
asyncio.run(main())

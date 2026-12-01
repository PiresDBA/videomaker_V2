# -*- coding: utf-8 -*-
"""Abre o modo Criar música do Gemini e envia o prompt original de Natal."""
import asyncio, sys
from pathlib import Path
from playwright.async_api import async_playwright
ROOT=Path(r"E:\videos\videomaker_v2")
PROMPT=(ROOT/"work/prompt_musica_natal.txt").read_text(encoding="utf-8")
REF=ROOT/"projects/frida-luna-natal/assets/images/hero_natal.jpg"
CDP="http://127.0.0.1:18810"
async def main():
    async with async_playwright() as pw:
        b=await pw.chromium.connect_over_cdp(CDP,timeout=20000)
        p=next((x for x in b.contexts[0].pages if "gemini.google.com" in x.url),None) or await b.contexts[0].new_page()
        await p.bring_to_front()
        await p.goto("https://gemini.google.com/app",wait_until="domcontentloaded",timeout=45000)
        await p.wait_for_timeout(2500)
        menu=p.get_by_role("button",name="Envio e ferramentas")
        print("menu count:",await menu.count(),flush=True)
        if await menu.count(): await menu.first.click(); await p.wait_for_timeout(1000)
        item=p.get_by_text("Criar música",exact=True)
        print("criar musica count:",await item.count(),flush=True)
        if not await item.count():
            more=p.get_by_role("menuitem",name="Mais ferramentas")
            if not await more.count(): more=p.locator('gem-menu-item:has-text("Mais ferramentas")')
            print("mais ferramentas count:",await more.count(),flush=True)
            if await more.count():
                await more.last.hover(); await p.wait_for_timeout(1500)
                item=p.get_by_text("Criar música",exact=False)
                if not await item.count(): item=p.locator('gem-menu-item:has-text("Criar música")')
                print("criar musica apos submenu:",await item.count(),flush=True)
        if not await item.count():
            body=await p.locator("body").inner_text()
            print("BODY:",body[-3500:].replace("\n"," | "),flush=True)
            await b.close(); return
        await item.last.click(); await p.wait_for_timeout(1800)
        print("modo Criar música aberto",flush=True)
        try:
            inp=p.locator("input[type='file']")
            if await inp.count():
                await inp.first.set_input_files(str(REF)); await p.wait_for_timeout(1800)
                print("referência anexada",flush=True)
        except Exception as e: print("anexo:",str(e)[:120],flush=True)
        ed=p.locator("div.ql-editor[contenteditable='true']")
        if not await ed.count(): ed=p.locator('[contenteditable="true"]').last
        await ed.first.fill(PROMPT); await p.wait_for_timeout(500)
        await ed.first.press("Enter"); await p.wait_for_timeout(30000)
        body=await p.locator("body").inner_text()
        print("---STATUS---",body[-2500:].replace("\n"," | "),flush=True)
        await b.close()
asyncio.run(main())

# -*- coding: utf-8 -*-
"""Inspeciona o composer do Gemini e o menu '+' (Criar musica)."""
import asyncio, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.connect_over_cdp("http://127.0.0.1:18800")
        page = next(p for p in b.contexts[0].pages if "gemini.google.com" in p.url)
        # Nova conversa para comeco limpo
        try:
            btn = page.get_by_role("button", name="Nova conversa")
            if await btn.count():
                await btn.first.click(); await page.wait_for_timeout(1500)
                print("clicou Nova conversa")
        except Exception as e:
            print("nova conversa:", str(e)[:100])
        # Editaveis / textbox
        for sel in ["div.ql-editor[contenteditable='true']", "[role='textbox']", "textarea"]:
            els = await page.locator(sel).all()
            print(f"{sel}: {len(els)}")
        # Botao '+' do composer: procura por aria-label com 'plus', 'adicionar', 'menu'
        for e in await page.locator("button").all():
            try:
                aria = (await e.get_attribute("aria-label") or "").lower()
                txt = (await e.inner_text()).strip().lower()
                if any(k in aria for k in ["plus", "adicionar", "anexar", "inserir", "menu"]) or txt in ["+"]:
                    print(f"COMPOSER-BTN aria={aria!r} text={txt!r} html={(await e.inner_html())[:200]!r}")
            except Exception:
                pass
        await b.close()

asyncio.run(main())

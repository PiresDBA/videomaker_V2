# -*- coding: utf-8 -*-
"""Conecta no Chrome CDP do Gemini e inspeciona o menu '+' / opcoes de criacao."""
import asyncio, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as pw:
        browser = await pw.chromium.connect_over_cdp("http://127.0.0.1:18800")
        ctx = browser.contexts[0]
        pages = [p for p in ctx.pages if "gemini.google.com" in p.url]
        print("abas Gemini:", len(pages))
        if not pages:
            print("Nenhuma aba do Gemini aberta"); return
        page = pages[0]
        print("URL:", page.url)
        print("Titulo:", await page.title())
        # Logado?
        body = await page.locator("body").inner_text()
        print("Precisa login?", any(k in body.lower() for k in ["fazer login", "sign in"]))
        print("Trecho body:", body[:600].replace("\n", " | "))
        # Procura botoes de criacao
        for sel in ["button", "[role='button']"]:
            els = await page.locator(sel).all()
            print(f"\n{sel}: {len(els)} elementos")
            for e in els[:40]:
                try:
                    t = (await e.inner_text()).strip().replace("\n"," ")
                    aria = await e.get_attribute("aria-label")
                    if t or aria:
                        print(f"  - text={t[:60]!r} aria={aria!r}")
                except Exception:
                    pass

asyncio.run(main())

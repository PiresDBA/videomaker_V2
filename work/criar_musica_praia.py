# -*- coding: utf-8 -*-
"""Abre o modo Criar música do Gemini e envia o prompt original da praia."""
import asyncio
import sys
from pathlib import Path
from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "vendor"))
from gemini_fetch import cdp_alive, launch_chrome

PROMPT = (ROOT / "work/prompt_musica_praia.txt").read_text(encoding="utf-8")
REF = ROOT / "projects/frida-luna-praia-musical/analise_clips/01.jpg"
CDP = "http://127.0.0.1:18810"
PROFILE = ROOT / ".chrome-gemini-profile"


async def main():
    if not cdp_alive(CDP):
        launch_chrome(CDP, PROFILE)
    async with async_playwright() as pw:
        browser = await pw.chromium.connect_over_cdp(CDP, timeout=20000)
        page = next((p for p in browser.contexts[0].pages if "gemini.google.com" in p.url), None) or await browser.contexts[0].new_page()
        await page.bring_to_front()
        await page.goto("https://gemini.google.com/app", wait_until="domcontentloaded", timeout=45000)
        await page.wait_for_timeout(2500)
        try:
            new_chat = page.get_by_role("button", name="Nova conversa")
            if await new_chat.count():
                await new_chat.first.click()
                await page.wait_for_timeout(1200)
        except Exception:
            pass
        menu = page.get_by_role("button", name="Envio e ferramentas")
        if await menu.count():
            await menu.first.click()
            await page.wait_for_timeout(1000)
        item = page.get_by_text("Criar música", exact=True)
        if not await item.count():
            more = page.get_by_role("menuitem", name="Mais ferramentas")
            if not await more.count():
                more = page.locator('gem-menu-item:has-text("Mais ferramentas")')
            if await more.count():
                await more.last.hover()
                await page.wait_for_timeout(1500)
                item = page.get_by_text("Criar música", exact=False)
                if not await item.count():
                    item = page.locator('gem-menu-item:has-text("Criar música")')
        if not await item.count():
            body = await page.locator("body").inner_text()
            print("BODY:", body[-3500:].replace("\n", " | "), flush=True)
            await browser.close()
            raise SystemExit("Modo Criar música não encontrado")
        await item.last.click()
        await page.wait_for_timeout(1800)
        print("modo Criar música aberto", flush=True)
        try:
            file_input = page.locator("input[type='file']")
            if await file_input.count():
                await file_input.first.set_input_files(str(REF))
                await page.wait_for_timeout(1800)
                print("referência anexada", flush=True)
        except Exception as exc:
            print("anexo:", str(exc)[:160], flush=True)
        editor = page.locator("div.ql-editor[contenteditable='true']")
        if not await editor.count():
            editor = page.locator('[contenteditable="true"]').last
        await editor.first.fill(PROMPT)
        await page.wait_for_timeout(500)
        await editor.first.press("Enter")
        await page.wait_for_timeout(30000)
        body = await page.locator("body").inner_text()
        print("---STATUS---", body[-2500:].replace("\n", " | "), flush=True)
        await browser.close()


asyncio.run(main())

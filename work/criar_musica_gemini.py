# -*- coding: utf-8 -*-
"""Abre o menu 'Envio e ferramentas' no Gemini e clica em 'Criar musica', depois envia o prompt."""
import asyncio, sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parent.parent
PROMPT = (ROOT / "work/prompt_musica_espaco.txt").read_text(encoding="utf-8")
REF = ROOT / "projects/frida-luna-astronautas-v2/assets/images/gemini/scenes/referencia_musica.jpg"

async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.connect_over_cdp("http://127.0.0.1:18800")
        page = next(p for p in b.contexts[0].pages if "gemini.google.com" in p.url)
        await page.bring_to_front()
        # 1) garante composer limpo: nova conversa
        try:
            nb = page.get_by_role("button", name="Nova conversa")
            if await nb.count():
                await nb.first.click(); await page.wait_for_timeout(1200)
                print("nova conversa OK", flush=True)
        except Exception as e:
            print("nova conversa:", str(e)[:100], flush=True)

        # 2) abre o menu 'Envio e ferramentas'
        menu = page.get_by_role("button", name="Envio e ferramentas")
        print("menu btn count:", await menu.count(), flush=True)
        if await menu.count():
            await menu.first.click(); await page.wait_for_timeout(900)
            print("menu aberto", flush=True)

        # 3) clica em 'Criar musica' (item do menu)
        item = page.get_by_text("Criar música", exact=True)
        print("criar musica count:", await item.count(), flush=True)
        if await item.count():
            await item.last.click(); await page.wait_for_timeout(1200)
            print("CLICOU EM CRIAR MUSICA", flush=True)
        else:
            # debug: lista itens do menu
            for e in await page.locator("[role='menuitem'], li").all():
                t = (await e.inner_text()).strip().replace("\n", " ")
                if t: print("  item:", t[:60], flush=True)
            await b.close(); return

        # 4) anexa imagem de referencia se ainda der (pelo botao de anexar)
        try:
            inp = page.locator("input[type='file']")
            if await inp.count():
                await inp.first.set_input_files(str(REF))
                await page.wait_for_timeout(1500)
                print("referencia anexada", flush=True)
        except Exception as e:
            print("anexo ref:", str(e)[:100], flush=True)

        # 5) preenche o prompt e envia
        ed = page.locator("div.ql-editor[contenteditable='true']")
        if await ed.count():
            await ed.first.fill(PROMPT)
            print("prompt preenchido:", len(PROMPT), "chars", flush=True)
            # Enter para enviar
            await ed.first.press("Enter")
            print("ENVIADO — aguardando geracao...", flush=True)
        await page.wait_for_timeout(30000)
        body = await page.locator("body").inner_text()
        print("--- trecho final ---", flush=True)
        print(body[-1500:].replace("\n", " | "), flush=True)
        await b.close()

asyncio.run(main())

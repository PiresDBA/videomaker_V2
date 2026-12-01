# -*- coding: utf-8 -*-
"""Monitora o modo Criar música e baixa o primeiro áudio/vídeo pronto sem reenviar."""
import asyncio
import sys
import time
from pathlib import Path
from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "vendor"))
from gemini_fetch import fetch_url, save_bytes, MIME_EXT

OUT = ROOT / "projects/frida-luna-praia-musical/public/assets/music"
OUT.mkdir(parents=True, exist_ok=True)
CDP = "http://127.0.0.1:18810"


async def main():
    async with async_playwright() as pw:
        browser = await pw.chromium.connect_over_cdp(CDP, timeout=20000)
        page = next((p for p in browser.contexts[0].pages if "gemini.google.com" in p.url), None) or await browser.contexts[0].new_page()
        started = time.time()
        seen = set()
        while time.time() - started < 1800:
            try:
                medias = await page.evaluate("""() => [...document.querySelectorAll('audio,video')].map(e=>({src:e.src||e.currentSrc||'',dur:e.duration||0,tag:e.tagName}))""")
                for media in medias:
                    src = media.get("src", "")
                    if not src or src in seen:
                        continue
                    seen.add(src)
                    print(f"mídia: dur={media.get('dur')} tag={media.get('tag')} src={src[:100]}", flush=True)
                    if float(media.get("dur") or 0) > 5:
                        data, content_type = await fetch_url(page, src)
                        if data and len(data) > 10000:
                            ext = MIME_EXT.get(content_type.split(";")[0].strip().lower(), ".mp3")
                            output = save_bytes(OUT, "musica_praia_frida_luna", ext, data)
                            print(f"MÚSICA BAIXADA: {output} ({len(data)} bytes)", flush=True)
                            await browser.close()
                            return
                body = await page.locator("body").inner_text()
                if any(token in body.lower() for token in ("erro na criação da música", "não consigo gerar", "limite")):
                    print("STATUS DE ERRO:", body[-1200:].replace("\n", " | "), flush=True)
            except Exception as exc:
                print("erro loop:", str(exc)[:160], flush=True)
            await page.wait_for_timeout(5000)
        print("TIMEOUT sem baixar", flush=True)
        await browser.close()


asyncio.run(main())

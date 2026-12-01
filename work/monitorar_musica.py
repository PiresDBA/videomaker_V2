# -*- coding: utf-8 -*-
"""Monitora a pagina do Gemini ate a musica ficar pronta e baixa o audio.
NAO recarrega a pagina — so observa e baixa quando o elemento de audio aparece."""
import asyncio, sys, time, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from playwright.async_api import async_playwright
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "vendor"))
from gemini_fetch import fetch_url, save_bytes, MIME_EXT

OUT = Path("projects/frida-luna-astronautas-v2/public/assets/music")
OUT.mkdir(parents=True, exist_ok=True)

async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.connect_over_cdp("http://127.0.0.1:18800")
        page = next(p for p in b.contexts[0].pages if "gemini.google.com" in p.url)
        t0 = time.time()
        seen = set()
        while time.time() - t0 < 1500:  # 25 min
            try:
                # elementos de audio na pagina
                medias = await page.evaluate("""() => [...document.querySelectorAll('audio,video')].map(e => ({
                    src: e.src || e.currentSrc || '', dur: e.duration || 0, tag: e.tagName,
                    paused: e.paused}))""")
                for m in medias:
                    src = m.get("src", "")
                    if not src or src in seen: continue
                    seen.add(src)
                    print(f"midia vista: dur={m.get('dur')} tag={m.get('tag')} src={src[:100]}", flush=True)
                    if m.get("dur", 0) > 5:
                        data, ct = await fetch_url(page, src)
                        if data and len(data) > 10000:
                            ext = MIME_EXT.get(ct.split(";")[0].strip().lower(), ".mp3")
                            p = save_bytes(OUT, "musica_clube_estrelas", ext, data)
                            print(f"MUSICA BAIXADA: {p} ({len(data)} bytes)", flush=True)
                            await b.close(); return
                # botao de download novo?
                txt = await page.locator("body").inner_text()
                if "A gerar a sua faixa" not in txt and "Gerando" not in txt:
                    print("sem status de geracao — checando botoes de download", flush=True)
            except Exception as e:
                print("erro loop:", str(e)[:120], flush=True)
            await page.wait_for_timeout(5000)
        print("TIMEOUT sem baixar musica", flush=True)
        await b.close()

asyncio.run(main())

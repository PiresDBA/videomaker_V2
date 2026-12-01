# -*- coding: utf-8 -*-
"""Monitora o modo Criar música e baixa o primeiro áudio/vídeo pronto sem reenviar."""
import asyncio, sys, time
from pathlib import Path
from playwright.async_api import async_playwright
ROOT=Path(r"E:\videos\videomaker_v2")
sys.path.insert(0,str(ROOT/"vendor"))
from gemini_fetch import fetch_url, save_bytes, MIME_EXT
OUT=ROOT/"projects/frida-luna-natal/public/assets/music"
OUT.mkdir(parents=True,exist_ok=True)
CDP="http://127.0.0.1:18810"
async def main():
    async with async_playwright() as pw:
        b=await pw.chromium.connect_over_cdp(CDP,timeout=20000)
        p=next((x for x in b.contexts[0].pages if "gemini.google.com" in x.url),None) or await b.contexts[0].new_page()
        t0=time.time(); seen=set()
        while time.time()-t0<1800:
            try:
                medias=await p.evaluate("""() => [...document.querySelectorAll('audio,video')].map(e=>({src:e.src||e.currentSrc||'',dur:e.duration||0,tag:e.tagName}))""")
                for m in medias:
                    src=m.get("src","")
                    if not src or src in seen: continue
                    seen.add(src)
                    print(f"mídia: dur={m.get('dur')} tag={m.get('tag')} src={src[:100]}",flush=True)
                    if float(m.get("dur") or 0)>5:
                        data,ct=await fetch_url(p,src)
                        if data and len(data)>10000:
                            ext=MIME_EXT.get(ct.split(";")[0].strip().lower(),".mp3")
                            f=save_bytes(OUT,"musica_treno_do_coracao",ext,data)
                            print(f"MÚSICA BAIXADA: {f} ({len(data)} bytes)",flush=True)
                            await b.close(); return
                body=await p.locator("body").inner_text()
                if any(k in body.lower() for k in ["erro na criação da música","não consigo gerar","limite"]):
                    print("STATUS DE ERRO:",body[-1200:].replace("\n"," | "),flush=True)
            except Exception as e: print("erro loop:",str(e)[:120],flush=True)
            await p.wait_for_timeout(5000)
        print("TIMEOUT sem baixar",flush=True)
        await b.close()
asyncio.run(main())

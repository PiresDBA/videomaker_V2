# -*- coding: utf-8 -*-
"""Gera keyframes via core.flow_continuity direto no projeto acc_2 ja aberto."""
import argparse, asyncio, json, sys
from pathlib import Path
ROOT=Path(r"E:\videos\videomaker_v2"); sys.path.insert(0,str(ROOT))
from playwright.async_api import async_playwright
from core.flow_continuity import generate_flow_image
from core.flow_accounts import upload_media_to_flow
from core.media_studio import build_image_prompt
proj=ROOT/"projects/frida-luna-natal"; art=proj/"artifacts"; img=proj/"assets/images"
script=json.loads((art/"script_v2.json").read_text(encoding="utf-8"))
URL="https://flow.google.com/project/36a8fbe8-ce94-4cbf-9c13-49084ef1f398"
ap=argparse.ArgumentParser(); ap.add_argument("--only",default=""); args=ap.parse_args()
wanted={x.strip() for x in args.only.split(",") if x.strip()}
santa=proj/"assets/characters/papai_noel_solo_portrait.jpg"
async def main():
    async with async_playwright() as pw:
        b=await pw.chromium.connect_over_cdp("http://127.0.0.1:18801",timeout=30000)
        p=next((x for x in b.contexts[0].pages if "flow.google.com" in x.url),None) or await b.contexts[0].new_page()
        await p.goto(URL,wait_until="domcontentloaded",timeout=45000); await p.wait_for_timeout(3000)
        for i,sc in enumerate(script["scenes"],1):
            sid=sc["scene_id"]
            if wanted and sid not in wanted: continue
            dst=img/f"{sid}_p1.jpg"
            if dst.exists() and dst.stat().st_size>100_000:
                print(f"[IMG] {sid}: reutilizado",flush=True); continue
            pinfo=build_image_prompt(sc,variant="main",secondary_characters=script.get("secondary_characters"),story_props=script.get("story_props"))
            refs=[]
            if "Papai_Noel" in sc["characters"] and santa.exists():
                ok=await upload_media_to_flow(p,santa)
                if ok: refs.append(santa.name)
            print(f"[IMG] {i}/20 {sid}: gerando no Flow...",flush=True)
            res=await generate_flow_image(p,pinfo["combined"],dst,characters=tuple(sc["characters"]),
                ref_images=tuple(refs),wait_s=300,skip_if_busy=False)
            print(f"[IMG] {sid}: OK {dst.stat().st_size} bytes | {res.get('elapsed_s')}s",flush=True)
        await b.close()
asyncio.run(main())

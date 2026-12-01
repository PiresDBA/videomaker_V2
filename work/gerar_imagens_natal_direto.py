# -*- coding: utf-8 -*-
"""Gera keyframes do Natal via caminho direto flow_fetch.py, somente acc_2 (18801)."""
import argparse, json, subprocess, sys, time
from pathlib import Path
ROOT=Path(r"E:\videos\videomaker_v2"); sys.path.insert(0,str(ROOT))
from core.media_studio import build_image_prompt
proj=ROOT/"projects/frida-luna-natal"; art=proj/"artifacts"; img=proj/"assets/images"
script=json.loads((art/"script_v2.json").read_text(encoding="utf-8"))
ap=argparse.ArgumentParser(); ap.add_argument("--only",default=""); args=ap.parse_args()
wanted={x.strip() for x in args.only.split(",") if x.strip()}
santa=proj/"assets/characters/papai_noel_solo_portrait.jpg"
t0=time.time()
for i,sc in enumerate(script["scenes"],1):
    sid=sc["scene_id"]
    if wanted and sid not in wanted: continue
    dst=img/f"{sid}_p1.jpg"
    if dst.exists() and dst.stat().st_size>100_000:
        print(f"[IMG] {i}/20 {sid}: reutilizado",flush=True); continue
    pinfo=build_image_prompt(sc,variant="main",secondary_characters=script.get("secondary_characters"),story_props=script.get("story_props"))
    chars=",".join("@"+c for c in sc["characters"])
    cmd=[sys.executable,str(ROOT/"vendor/flow_fetch.py"),"--kind","image",
         "--project-dir",str(proj),"--out-dir",str(img),"--name",sid+"_p1",
         "--prompt",pinfo["combined"],"--characters",chars,"--aspect","16:9",
         "--cdp-url","http://127.0.0.1:18801","--no-launch","--wait","300",
         "--retries","2","--pause","2","--skip-confirm"]
    if "Papai_Noel" in sc["characters"] and santa.exists(): cmd += ["--ref-image",str(santa)]
    print(f"[IMG] {i}/20 {sid}: enviando ao Flow acc_2...",flush=True)
    r=subprocess.run(cmd,capture_output=True,text=True,encoding="utf-8",errors="replace")
    print(r.stdout[-2500:],flush=True)
    if r.returncode or not dst.exists() or dst.stat().st_size<10000:
        print(f"[IMG] {sid}: FALHOU rc={r.returncode} err={r.stderr[-800:]}",flush=True)
        raise SystemExit(1)
    print(f"[IMG] {sid}: OK {dst.stat().st_size} bytes ({time.time()-t0:.0f}s)",flush=True)
print("CONCLUIDO",flush=True)

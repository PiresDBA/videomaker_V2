# -*- coding: utf-8 -*-
"""Gera os 20 keyframes 16:9 do musical de Natal via Flow (Nano Banana 2.1, 0 créditos)."""
import json, sys, time
from pathlib import Path
ROOT=Path(r"E:\videos\videomaker_v2")
sys.path.insert(0,str(ROOT))
from core.pacing_planner import build_pacing_plan
from core.media_studio import build_image_prompt, generate_single_image
proj=ROOT/"projects/frida-luna-natal"
art=proj/"artifacts"; img=proj/"assets/images"
img.mkdir(parents=True,exist_ok=True)
script=json.loads((art/"script_v2.json").read_text(encoding="utf-8"))
timings=[{"scene_id":s["scene_id"],"speaker":s["speaker"],"duration":8.0,
          "wav_path":"","voice":"secundario"} for s in script["scenes"]]
clips,prompts=build_pacing_plan(script,timings)
(art/"pacing_plan_v2.json").write_text(json.dumps(clips,ensure_ascii=False,indent=2),encoding="utf-8")
(art/"image_prompts_v2.json").write_text(json.dumps(prompts,ensure_ascii=False,indent=2),encoding="utf-8")
print("pacing:",len(clips),"clips",flush=True)
ensured=set()
t0=time.time()
for i,sc in enumerate(script["scenes"],1):
    sid=sc["scene_id"]; dst=img/f"{sid}_p1.jpg"
    if dst.exists() and dst.stat().st_size>100_000:
        print(f"[IMG] {i}/20 {sid}: reutilizado",flush=True); continue
    pinfo=build_image_prompt(sc,variant="main",secondary_characters=script.get("secondary_characters"),story_props=script.get("story_props"))
    print(f"[IMG] {i}/20 {sid}: gerando...",flush=True)
    santa_ref=proj/"assets/characters/papai_noel_solo_portrait.jpg"
    generate_single_image(pinfo["combined"],dst,characters=tuple(sc["characters"]),
                          ref_image=santa_ref if "Papai_Noel" in sc["characters"] and santa_ref.exists() else None,
                          script_data=script,ensured_accounts=ensured,proj_dir=proj,wait_s=300,pause_s=2)
    print(f"[IMG] {sid}: OK {dst.stat().st_size} bytes ({time.time()-t0:.0f}s)",flush=True)
print("CONCLUIDO:",len(list(img.glob("sc_*_p1.jpg"))),"keyframes",flush=True)

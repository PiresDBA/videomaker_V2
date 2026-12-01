# -*- coding: utf-8 -*-
import json,sys
from pathlib import Path
ROOT=Path(r"E:\videos\videomaker_v2"); sys.path.insert(0,str(ROOT))
from core.media_studio import build_image_prompt,generate_single_image
proj=ROOT/"projects/frida-luna-natal"; art=proj/"artifacts"
script=json.loads((art/"script_v2.json").read_text(encoding="utf-8"))
sc=script["scenes"][0]; dst=proj/"assets/images/sc_01_p1.jpg"
pinfo=build_image_prompt(sc,variant="main",secondary_characters=script.get("secondary_characters"),story_props=script.get("story_props"))
ref=proj/"assets/characters/papai_noel_solo_portrait.jpg"
print("smoke test sc_01...",flush=True)
generate_single_image(pinfo["combined"],dst,characters=tuple(sc["characters"]),ref_image=ref,
                      script_data=script,ensured_accounts=set(),proj_dir=proj,wait_s=300,pause_s=2)
print("OK:",dst,dst.stat().st_size,flush=True)

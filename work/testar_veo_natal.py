# -*- coding: utf-8 -*-
import json,sys
from pathlib import Path
ROOT=Path(r"E:\videos\videomaker_v2"); sys.path.insert(0,str(ROOT))
from core.media_studio import generate_single_veo_video
proj=ROOT/"projects/frida-luna-natal"; art=proj/"artifacts"
script=json.loads((art/"script_v2.json").read_text(encoding="utf-8"))
sc=next(s for s in script["scenes"] if s["scene_id"]=="sc_02")
print("smoke test Veo sc_02...",flush=True)
res=generate_single_veo_video(sc,images_dir=proj/"assets/images",videos_dir=proj/"assets/videos",
                              script_data=script,proj_dir=proj,force=False,preferred_account_id="acc_1")
print("OK:",res,flush=True)

# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT=Path(r"E:\videos\videomaker_v2")
sys.path.insert(0,str(ROOT))
from core.media_studio import generate_single_image
proj=ROOT/"projects/frida-luna-natal"
out=proj/"assets/characters/papai_noel_solo_portrait.jpg"
prompt=(
 "Single character portrait of ONE classic Santa Claus alone, centered on a plain soft cream studio background, "
 "full body clearly visible, friendly middle-aged man, round face, rosy cheeks, bright blue eyes, soft white beard and mustache, "
 "red velvet Santa hat with white pompom, red velvet coat with white fur trim, black belt with golden buckle, white gloves and brown boots. "
 "High-quality stylized 3D animated family movie look, appealing and heartwarming, crisp silhouette, soft studio lighting. "
 "STRICT: absolutely no dogs, no puppies, no other people, no reindeer, no gifts, no sleigh, no second character, no collage, no text, no logo."
)
print("gerando Papai Noel solo...",flush=True)
generate_single_image(prompt,out,characters=(),script_data=None,proj_dir=proj,wait_s=300,pause_s=2)
print("OK:",out,out.stat().st_size,flush=True)

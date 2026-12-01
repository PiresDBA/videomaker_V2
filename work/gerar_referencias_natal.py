# -*- coding: utf-8 -*-
import json, sys
from pathlib import Path
ROOT=Path(r"E:\videos\videomaker_v2")
sys.path.insert(0,str(ROOT))
from core.media_studio import generate_single_image
proj=ROOT/"projects/frida-luna-natal"
script=json.loads((proj/"artifacts/script_v2.json").read_text(encoding="utf-8"))
out=proj/"assets/images/hero_natal.jpg"
prompt=(
    "Wide cinematic 16:9 hero image for a joyful Christmas music video, 3D animated family movie style, "
    "night sky full of stars and gently falling snow over a cozy snowy rooftop. In the foreground, "
    "@Frida the exact official caramel English bulldog puppy with white pearl necklace and gold paw pendant, "
    "@Luna the exact official chocolate dachshund puppy with two thin gold necklaces, both wearing red Christmas scarves "
    "and sitting together in a magnificent red @Treno_Natal loaded with @Presente_Estrelado gifts. "
    "@Papai_Noel, a classic friendly 3D Santa with white beard, red velvet suit and hat, smiles beside them holding golden reins. "
    "Reindeer glow softly, golden bells sparkle, composition clear and colorful, warm magical lighting, expressive cute faces, "
    "no text, no subtitles, no logos, no watermark, no collage."
)
print("gerando hero e personagens...",flush=True)
generate_single_image(prompt,out,characters=("Frida","Luna","Papai_Noel","Treno_Natal"),
                      script_data=script,ensured_accounts=set(),proj_dir=proj,wait_s=300,pause_s=3)
print("OK:",out,out.stat().st_size,flush=True)
print("personagens:",[p.name for p in (proj/"assets/characters").glob("*.jpg")],flush=True)

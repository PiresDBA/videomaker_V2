# -*- coding: utf-8 -*-
import json
from pathlib import Path
p=Path(r"E:\videos\videomaker_v2\projects\frida-luna-natal\artifacts\script_v2.json")
d=json.loads(p.read_text(encoding="utf-8"))
for sc in d["scenes"]:
    sid=sc["scene_id"]
    if sid in ("sc_01","sc_20"):
        continue
    sc["visual_action"] = sc["visual_action"].rstrip() + " Flow NÃO deve gerar nenhuma fala, nenhum diálogo, nenhuma narração e nenhum som de voz neste clipe; somente música instrumental, ambiência e efeitos sonoros naturais."
    sc["speaker"] = "narrador"
    sc["text"] = "Momento musical sem fala: " + sc["visual_action"].split(" Flow NÃO")[0]
p.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding="utf-8")
rpath=p.parent/"roteiro_musical.json"
r=json.loads(rpath.read_text(encoding="utf-8"))
r["regras"] = [
    "20 clipes únicos Veo de 8s; trio do refrão sc_12→sc_13→sc_14 repetido 3 vezes sem cortar nenhum clipe.",
    "Crossfade de 0,5s entre todos os blocos.",
    "Música cheia, sem ducking e sem narração. Somente sc_01 e sc_20 têm fala em português do Brasil; todos os clipes do meio são explicitamente SEM fala, sem diálogo e sem narração.",
    "Cenas sem texto escrito, sem legendas e sem marcas d'água. O CTA da despedida é falado em pt-BR no sc_20.",
    "Papai Noel é personagem secundário recorrente com retrato-âncora.",
    "Voice Studio não será usado até liberação; as falas de sc_01/sc_20 são geradas pelo próprio Flow."
]
rpath.write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding="utf-8")
print("atualizado:",len(d["scenes"]),"cenas; meio sem fala:",len(d["scenes"])-2)

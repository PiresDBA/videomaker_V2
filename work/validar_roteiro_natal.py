# -*- coding: utf-8 -*-
import json,sys
from pathlib import Path
ROOT=Path(r"E:\videos\videomaker_v2")
sys.path.insert(0,str(ROOT))
from core.script_engine import validate_script_schema
p=ROOT/"projects/frida-luna-natal/artifacts/script_v2.json"
d=json.loads(p.read_text(encoding="utf-8"))
errs=validate_script_schema(d,min_words=1,max_words=10000)
r=json.loads((p.parent/"roteiro_musical.json").read_text(encoding="utf-8"))
print("cenas:",len(d["scenes"]),"| erros:",errs)
print("blocos:",len(r["mapa_montagem"]),"| unicos:",len(set(r["mapa_montagem"])))
print("falas permitidas:",[s["scene_id"] for s in d["scenes"] if "Flow DEVE gerar" in s["visual_action"]])
print("sem fala explicita:",sum("Flow NÃO deve gerar nenhuma fala" in s["visual_action"] for s in d["scenes"]))

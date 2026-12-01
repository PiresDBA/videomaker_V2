# -*- coding: utf-8 -*-
"""Simplifica falas curtas do videoclipe para Whisper QA (apelidos inventados confundem o reconhecedor)."""
import json
from pathlib import Path
p = Path("projects/frida-luna-astronautas-v2/artifacts/script_v2.json")
d = json.loads(p.read_text(encoding="utf-8"))
TROCAS = {"Fridóca": "Frida", "fridóca": "Frida", "Luninha": "Luna", "luninha": "Luna"}
for s in d["scenes"]:
    for a, b in TROCAS.items():
        s["text"] = s["text"].replace(a, b)
p.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
for s in d["scenes"]:
    if s.get("speaker") in ("frida", "luna"):
        print(f"{s['scene_id']} {s['speaker']}: {s['text']}")

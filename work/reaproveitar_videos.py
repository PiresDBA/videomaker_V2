# -*- coding: utf-8 -*-
"""Recoloca os 16 V2 do _archive e completa sc_01..sc_04 com os V1 de astronauta (sem Stickman)."""
import json, shutil
from pathlib import Path
root = Path("projects/frida-luna-astronautas-v2")
vid = root / "assets/videos"
arc = vid / "_archive"
v1 = Path(r"E:\videos\frida-luna-astronautas\assets\images\gemini\scenes")

# 1) recoloca os 16 gerados
for p in sorted(arc.glob("sc_*.mp4")):
    shutil.move(str(p), str(vid / p.name))
    print("recolocado", p.name)

# 2) completa sc_01..sc_04 com V1 aprovados (os de astronautas flutuando)
v1s = ["apresenta_o_do_canal_scene.mp4", "a_decolagem_das_astronautas_scene.mp4",
       "Dogs_floating_in_spaceship_89b6f3d5.mp4", "Dogs_floating_in_spaceship_c18da727.mp4"]
for i, name in enumerate(v1s, 1):
    shutil.copy2(v1 / name, vid / f"sc_{i:02d}.mp4")
    print(f"sc_{i:02d}.mp4 <- {name}")

# 3) corrige speakers do script (falas sao da Frida/Luna, nao secundario)
sp = root / "artifacts/script_v2.json"
data = json.loads(sp.read_text(encoding="utf-8"))
roteiro = json.loads(Path("work/ROTEIRO_V2_ESPACO_MUSICAL.json").read_text(encoding="utf-8"))
for sc, cena in zip(data["scenes"], roteiro["cenas"]):
    if cena.get("speaker") in ("frida", "luna"):
        sc["speaker"] = cena["speaker"]
        sc["avatar_mode"] = cena["speaker"]
        sc["avatar_pip"] = True
    else:
        sc["speaker"] = "narrador"
        sc["avatar_mode"] = "none"
        sc["avatar_pip"] = False
sp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

mp4s = sorted(vid.glob("sc_*.mp4"))
print("TOTAL videos em assets/videos:", len(mp4s), "| faixas:", sorted({s['speaker'] for s in data['scenes']}))

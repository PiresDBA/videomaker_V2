# -*- coding: utf-8 -*-
"""Substitui as 20 referencias erradas pelas imagens APROVADAS do scenes.json do V1.
Usa apenas as imagens que o proprio projeto original associou as cenas (filhotes 3D Pixar)."""
import json, shutil, re
from pathlib import Path

root = Path("projects/frida-luna-astronautas-v2")
imgdir = root / "assets/images"
imgdir.mkdir(parents=True, exist_ok=True)
src = Path(r"E:\videos\frida-luna-astronautas\assets\images\gemini\scenes")
scenes_map = json.loads(Path(r"E:\videos\frida-luna-astronautas\artifacts\scenes.json").read_text(encoding="utf-8"))

# imagens aprovadas, em ordem do roteiro V1 (s_intro, s0..s9)
aprovadas = []
for key in ["s_intro", "s0", "s1", "s2", "s3", "s4", "s5", "s6", "s7", "s8", "s9"]:
    for n in scenes_map.get(key, {}).get("images", []):
        if (src / n).exists():
            aprovadas.append(n)
# remove duplicatas mantendo ordem
seen = set(); aprovadas = [n for n in aprovadas if not (n in seen or seen.add(n))]
print("imagens aprovadas encontradas:", len(aprovadas))
for n in aprovadas: print("  ", n)

# remove TODAS as referencias antigas (erradas)
for p in imgdir.glob("*.jpg"):
    p.unlink()
print("referencias antigas removidas")

# associa 20 cenas V2 ciclicamente as imagens aprovadas, uma por cena
for i in range(1, 21):
    sid = f"sc_{i:02d}"
    name = aprovadas[(i - 1) % len(aprovadas)]
    shutil.copy2(src / name, imgdir / f"{sid}_p1.jpg")
    print(f"{sid} <- {name}")

# registra o manifesto do que foi usado (rastreabilidade)
(root / "artifacts/referencias_usadas.json").write_text(
    json.dumps({f"sc_{i:02d}": aprovadas[(i-1) % len(aprovadas)] for i in range(1,21)},
               ensure_ascii=False, indent=2), encoding="utf-8")
print("OK: 20 referencias corrigidas")

# -*- coding: utf-8 -*-
"""Mantem o apelido carinhoso Fridoca/Luninha, mas reescreve a SEMANTICA com pausa antes do apelido
para o TTS nao colar 'so' + 'Fridoca' ('sofre doca')."""
import json
from pathlib import Path
p = Path("projects/frida-luna-astronautas-v2/artifacts/script_v2.json")
d = json.loads(p.read_text(encoding="utf-8"))
# falas afetadas: volta Fridoca/Luninha com pontuacao que separa a interjeicao do nome
FALAS = {
 "sc_02": "Olha! Fridóca, vem cá! O foguete está chamando a gente!",
 "sc_04": "Segura o capacete, Luninha! Olha como o espaço brilha!",
 "sc_13": "Olha aqui, Fridóca... tem um pontinho azul na janela. É a nossa casa!",
 "sc_17": "Vem com a gente pro clube, amiga! Tem biscoito pra todo mundo!",
 "sc_19": "Até a próxima, estrelinha! Volta pra brincar!",
}
for s in d["scenes"]:
    if s["scene_id"] in FALAS:
        s["text"] = FALAS[s["scene_id"]]
p.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
for s in d["scenes"]:
    if s.get("speaker") in ("frida","luna"):
        print(f"{s['scene_id']}: {s['text']}")

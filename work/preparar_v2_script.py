# -*- coding: utf-8 -*-
"""Converte o roteiro musical V2 (20 cenas) para script_v2.json do motor.
Sem narrador: speaker 'secundario' nas falas (voz livre), music_cue para o Veo seguir o tema."""
import json
from pathlib import Path
root = Path("projects/frida-luna-astronautas-v2")
r = json.loads(Path("work/ROTEIRO_V2_ESPACO_MUSICAL.json").read_text(encoding="utf-8"))
scenes = []
for c in r["cenas"]:
    spk = "secundario" if c.get("speaker") else "narrador"
    scenes.append({
        "scene_id": f"sc_{c['n']:02d}",
        "act": 1 if c["n"] <= 7 else (2 if c["n"] <= 14 else 3),
        "speaker": spk,
        "emotion_direction": "alegre, divertido, sorridente, musical, infantil",
        "text": c.get("fala") or f"Momento musical: {c['musica']}",
        "location": "Nave espacial amarela / espaço sideral",
        "visual_action": c["visual"] + " | MUSICA: " + c["musica"],
        "sfx": "cartoon fanfare" if c["n"] in (1,6,12,17) else "cartoon boing",
        "avatar_mode": "duo" if c.get("speaker") in ("frida","luna") else "none",
        "avatar_pip": bool(c.get("speaker")),
        "characters": ["Frida", "Luna"],
        "t_inicio": c["t"],
    })
out = {
    "title": r["titulo"],
    "thumb_hook": "O CLUBE DAS ESTRELAS!",
    "description": "Videoclipe musical: Luninha e Fridóca no Clube das Estrelas! Música gerada no Gemini.",
    "tags": ["frida e luna", "historia infantil", "espaco", "musica", "clube das estrelas"],
    "target_minutes": 3.1,
    "secondary_characters": r.get("personagens_secundarios", []),
    "story_props": [{"name": "Biscoito_Estrelado", "description": "biscoito dourado em estrela com brilho proprio"},
                    {"name": "Nave_Amarelinha", "description": "nave espacial amarela com botoes coloridos"}],
    "scenes": scenes,
}
(root / "artifacts").mkdir(parents=True, exist_ok=True)
(root / "artifacts/script_v2.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
print("script V2:", len(scenes), "cenas |", sum(len(s['text'].split()) for s in scenes), "palavras")

# -*- coding: utf-8 -*-
"""Relacao final STRICT de todos os videos (16 gerados + 5 V1), com motivos completos."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core.scene_auditor import audit_scene_visual_with_vision
root = Path(".")
rows = []
for tag, d in [("GERADO_V2", root/"projects/frida-luna-astronautas-v2/assets/videos/_archive"),
               ("V1_ORIGINAL", Path(r"E:\videos\frida-luna-astronautas\assets\images\gemini\scenes"))]:
    for v in sorted(d.glob("*.mp4")):
        frame = root / "work" / f"relacao_{tag}_{v.stem}.jpg"
        sc = {"scene_id": v.stem, "text": "Duas cachorrinhas astronautas flutuando no espaco",
              "visual_action": "Frida buldogue filhote caramelo e Luna dachshund filhote chocolate, trajes de astronauta brancos, 3D Pixar infantil, sem alienigenas ou texto",
              "speaker": "narrador", "characters": ["Frida", "Luna"]}
        try:
            r = audit_scene_visual_with_vision([frame], sc, strict_vision=True, audit_profile="strict")
            ok = bool(r.get("ok", False))
            reason = str(r.get("reason") or r.get("fix_prompt_hint") or "").strip()
        except Exception as e:
            ok, reason = False, str(e)[:160]
        rows.append({"origem": tag, "arquivo": str(v), "nome": v.name, "bytes": v.stat().st_size,
                     "frame": str(frame), "aprovado": ok, "motivo": reason})
out = root / "work" / "relacao_videos.json"
out.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
for r in rows:
    print(f"{r['origem']:12s} {r['nome']:44s} {'OK' if r['aprovado'] else 'NAO'} | {r['motivo'][:110]}")
print("TOTAL", len(rows), "aprovados", sum(1 for r in rows if r['aprovado']))

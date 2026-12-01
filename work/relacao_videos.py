# -*- coding: utf-8 -*-
"""Relacao de TODOS os videos: 16 gerados (arquivados) + 5 do V1. Extrai 1 frame e audita."""
import json, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config import FFMPEG_EXE
from core.scene_auditor import audit_scene_visual_with_vision

root = Path(".")
dirs = {
    "GERADO_V2": root / "projects/frida-luna-astronautas-v2/assets/videos/_archive",
    "V1_ORIGINAL": Path(r"E:\videos\frida-luna-astronautas\assets\images\gemini\scenes"),
}
rows = []
for tag, d in dirs.items():
    for v in sorted(d.glob("*.mp4")):
        frame = root / "work" / f"relacao_{tag}_{v.stem}.jpg"
        subprocess.run([FFMPEG_EXE, "-y", "-v", "error", "-ss", "3", "-i", str(v),
                        "-frames:v", "1", str(frame)], capture_output=True)
        sc = {"scene_id": v.stem, "text": "Duas cachorrinhas astronautas flutuando no espaco",
              "visual_action": "Frida buldogue filhote caramelo e Luna dachshund filhote chocolate, trajes de astronauta brancos, 3D Pixar infantil",
              "speaker": "narrador", "characters": ["Frida", "Luna"]}
        try:
            r = audit_scene_visual_with_vision([frame], sc, strict_vision=False)
            ok = bool(r.get("ok", False))
            reason = str(r.get("reason") or r.get("fix_prompt_hint") or "")[:140]
        except Exception as e:
            ok, reason = False, str(e)[:140]
        rows.append({"origem": tag, "arquivo": str(v), "nome": v.name,
                     "bytes": v.stat().st_size, "frame": str(frame), "aprovado": ok, "motivo": reason})
        print(f"{tag:12s} {v.name:44s} {'OK' if ok else 'NAO'} | {reason[:60]}", flush=True)

(root / "artifacts/relacao_videos.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
print("\nTOTAL:", len(rows), "| aprovados:", sum(1 for r in rows if r["aprovado"]))

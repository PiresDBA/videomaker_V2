# -*- coding: utf-8 -*-
"""Gera os 3 Shorts do musical de Natal sem avatares (Regra 11)."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.motion_shorts import export_3_shorts_pack

PROJ = ROOT / "projects/frida-luna-natal"
script = json.loads((PROJ / "artifacts/script_v2.json").read_text(encoding="utf-8"))
timeline = json.loads((PROJ / "artifacts/timeline_final.json").read_text(encoding="utf-8"))
scenes = {scene["scene_id"]: scene for scene in script["scenes"]}
clips = []
for block in timeline["blocks"]:
    sid = block["scene_id"]
    scene = scenes[sid]
    start = float(block["start"])
    duration = float(block["duration"])
    clips.append({
        "clip_id": f"{sid}_p1",
        "scene_id": sid,
        "scene_audio_start": start,
        "scene_audio_dur": duration,
        "start": start,
        "end": start + duration,
        "speaker": scene.get("speaker") or "secundario",
        "text": scene.get("text") if sid in ("sc_01", "sc_20") else "",
        "sfx": scene.get("sfx"),
    })

master = PROJ / "output/frida-luna-natal_16x9.mp4"
shorts = export_3_shorts_pack(
    master,
    clips,
    PROJ / "output",
    "frida-luna-natal",
    hook_badge="O TRENÓ DO CORAÇÃO!",
    target_seconds=35.0,
    with_avatars=False,
)
for short in shorts:
    print(short.name, short.stat().st_size, "bytes", flush=True)

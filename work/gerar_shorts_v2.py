# -*- coding: utf-8 -*-
"""Gera os 3 Shorts do videoclipe V2 a partir do master 16:9 (160s)."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core.motion_shorts import export_3_shorts_pack
proj = Path("projects/frida-luna-astronautas-v2")
master = proj / "output/frida-luna-astronautas-v2_16x9.mp4"
clips = json.loads((proj / "artifacts/pacing_plan_v2.json").read_text(encoding="utf-8"))
shorts = export_3_shorts_pack(master, clips, proj / "output", "frida-luna-astronautas-v2",
                              hook_badge="O CLUBE DAS ESTRELAS!", with_avatars=False)
for s in shorts:
    print(s.name, s.stat().st_size, "bytes")

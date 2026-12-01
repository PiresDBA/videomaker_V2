# -*- coding: utf-8 -*-
"""Gera os 3 Shorts do V2 com cwd=output (para o filtro ASS resolver o nome do arquivo)."""
import json, sys, subprocess
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core.motion_shorts import export_3_shorts_pack
proj = Path("E:/videos/videomaker_v2/projects/frida-luna-astronautas-v2").resolve()
master = proj / "output/frida-luna-astronautas-v2_16x9.mp4"
clips = json.loads((proj / "artifacts/pacing_plan_v2.json").read_text(encoding="utf-8"))
outdir = proj / "output"
shorts = export_3_shorts_pack(master, clips, outdir, "frida-luna-astronautas-v2",
                              hook_badge="O CLUBE DAS ESTRELAS!", with_avatars=False)
for s in shorts:
    print(s.name, s.stat().st_size if s.exists() else 0, "bytes", flush=True)

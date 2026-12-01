# -*- coding: utf-8 -*-
"""Identifica os 3 clipes do refrao: palmas, biscoito estrelado, giro da Luna."""
import subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config import FFMPEG_EXE
VID = Path("E:/videos/videomaker_v2/projects/frida-luna-astronautas-v2/assets/videos")
OUT = Path("E:/videos/videomaker_v2/work/clipes_refrao"); OUT.mkdir(exist_ok=True)
for v in sorted(VID.glob("sc_*.mp4")):
    f = OUT / f"{v.stem}.jpg"
    subprocess.run([FFMPEG_EXE, "-y", "-v", "error", "-ss", "4", "-i", str(v), "-frames:v", "1", str(f)],
                   capture_output=True)
    print(v.stem, f.stat().st_size if f.exists() else 0)

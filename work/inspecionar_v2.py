# -*- coding: utf-8 -*-
"""Extrai frames de 12 momentos do videoclipe V2 para inspecao visual."""
import subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config import FFMPEG_EXE
v = Path("E:/videos/videomaker_v2/projects/frida-luna-astronautas-v2/output/frida-luna-astronautas-v2_16x9.mp4")
o = Path("E:/videos/videomaker_v2/work/inspecao_v2"); o.mkdir(exist_ok=True)
times = [1, 10, 25, 40, 55, 70, 80, 95, 110, 125, 150, 175]
for t in times:
    p = o / f"t_{t:03d}.jpg"
    subprocess.run([FFMPEG_EXE, "-y", "-v", "error", "-ss", str(t), "-i", str(v), "-frames:v", "1", str(p)], check=True)
    print("frame", t, "s ->", p.name, p.stat().st_size)
# colagem 4x3
files = [str(o / f"t_{t:03d}.jpg") for t in times]
vf = "".join(f"[{i}:v]scale=480:270[v{i}];" for i in range(len(files)))
vf += "".join(f"[v{i}]" for i in range(len(files))) + f"xstack=inputs={len(files)}:layout=" + "|".join(
    f"{480*(i%4)}_{270*(i//4)}" for i in range(len(files))) + "[grid]"
cmd = [FFMPEG_EXE, "-y", "-v", "error"] + sum([["-i", f] for f in files], []) + [
    "-filter_complex", vf, "-map", "[grid]", "-frames:v", "1", str(o / "COLAGEM.jpg")]
subprocess.run(cmd, check=True)
print("COLAGEM:", o / "COLAGEM.jpg")

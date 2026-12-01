# -*- coding: utf-8 -*-
"""Videoclipe V2 SEM COMPRESSAO: todo clipe dura 8s cheios.
Refrao = 3 clipes (sc_12 -> sc_06 -> sc_07) em 8s cada = 24s, nos 3 refraos.
Final = clipe de DESPEDIDA (sc_19) no ultimo bloco. Musica cheia, CTA.
"""
import json, subprocess
from pathlib import Path
root = Path("E:/videos/videomaker_v2").resolve()
ffmpeg = root / "bin/ffmpeg.exe"
proj = root / "projects/frida-luna-astronautas-v2"
vid = proj / "assets/videos"; out = proj / "output"; work = proj / "work"
seg = work / "blocos_8s"; seg.mkdir(parents=True, exist_ok=True)
MUSIC = proj / "public/assets/music/musica_clube_estrelas.wav"
DUR = 182.5
REFR = ["sc_12", "sc_06", "sc_07"]  # 3 clipes x 8s = 24s por refrao

# 23 blocos de 8s = 184s (musica 182.5 -> ultimo bloco cortado em 1.5s so no final)
# refrao 1: ~42-66 | refrao 2: ~101-125 | refrao final: ~152-176 | despedida no fim
TIMELINE = [
    "sc_01","sc_02","sc_03","sc_04","sc_05",              # 0-40 verso 1
    "sc_12","sc_06","sc_07",                               # 40-64 REFRÃO 1
    "sc_08","sc_09","sc_10","sc_11",                       # 64-96 verso 2
    "sc_12","sc_06","sc_07",                               # 96-120 REFRÃO 2
    "sc_13","sc_14","sc_15",                               # 120-144 ponte
    "sc_12","sc_06","sc_07",                               # 144-168 REFRÃO FINAL
    "sc_16","sc_17","sc_18","sc_19",                       # 168-200 -> corta em 182.5
]
print("blocos:", len(TIMELINE), "| 8s cada =", len(TIMELINE)*8, "s | refrao:", REFR, flush=True)

# 1) blocos de 8s cheios (1920x1080@30) - SEM compressao
files = []
for i, sid in enumerate(TIMELINE):
    dst = seg / f"b_{i:02d}_{sid}.mp4"
    if not dst.exists() or dst.stat().st_size < 100000:
        subprocess.run([ffmpeg, "-y", "-v", "error", "-i", str(vid/f"{sid}.mp4"),
                        "-t", "8", "-vf", "scale=1920:1080:flags=lanczos,fps=30,setsar=1",
                        "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                        "-pix_fmt", "yuv420p", str(dst)], check=True)
    files.append(dst)
    if i % 5 == 0: print(f"  bloco {i+1}/{len(TIMELINE)} {sid}", flush=True)

# 2) concat
lst = work / "videos_8s.txt"
lst.write_text("".join(f"file '{f.as_posix()}'\n" for f in files), encoding="utf-8")
base = work / "base_8s.mp4"
subprocess.run([ffmpeg, "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
                "-c", "copy", str(base)], check=True)
print("base:", base, base.stat().st_size, flush=True)

# 3) musica cheia (sem ducking)
subprocess.run([ffmpeg, "-y", "-v", "error", "-i", str(MUSIC), "-t", str(DUR),
                "-af", f"apad=whole_dur={DUR},atrim=0:{DUR},loudnorm=I=-14:TP=-1.5:LRA=11",
                "-c:a", "pcm_s16le", str(work/"audio_clipe.wav")], check=True)

# 4) CTA + final
plan = json.loads((work/"cta/cta_plan.json").read_text(encoding="utf-8"))
events = plan["events"]
cmd = [ffmpeg, "-y", "-v", "error", "-i", str(base)]
for e in events:
    name = "cta_mid_00.mov" if e["position"]=="middle" else "cta_final.mov"
    cmd += ["-itsoffset", str(e["timeline_start"]), "-i", str(work/"cta"/name)]
cmd += ["-i", str(work/"audio_clipe.wav")]
filt = ["[0:v]tpad=stop_mode=clone:stop_duration=1.0[vbase]"]
prev = "vbase"
for i,e in enumerate(events,1):
    filt.append(f"[{prev}][{i}:v]overlay=x={e['x']}:y={e['y']}:enable='between(t,{e['timeline_start']},{e['timeline_start']+e['duration']})':eof_action=pass[v{i}]")
    prev = f"v{i}"
aidx = 1 + len(events)
cmd += ["-filter_complex", ";".join(filt), "-map", f"[{prev}]", "-map", f"{aidx}:a",
        "-c:v","libx264","-preset","medium","-crf","18","-pix_fmt","yuv420p",
        "-c:a","aac","-b:a","192k","-t",str(DUR),"-movflags","+faststart",
        str(out/"frida-luna-astronautas-v2_16x9.mp4")]
r = subprocess.run(cmd, capture_output=True, text=True)
print("final exit:", r.returncode, "|", (r.stderr or "")[-400:], flush=True)
f = out/"frida-luna-astronautas-v2_16x9.mp4"
print("OK:", f, f.stat().st_size, "bytes", flush=True)

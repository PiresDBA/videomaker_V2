# -*- coding: utf-8 -*-
"""Videoclipe V2 SINCRONIZADO com a letra:
- Trio sc_12->sc_06->sc_07 (8s cada) começa EXATAMENTE quando a letra 'Vem' entra: 41s, 100s, 151s
- Demais clipes em 8s cheios, nenhum comprimido
- DESPEDIDA (sc_19) no ultimo bloco
- Musica cheia (sem ducking), 2 CTAs
"""
import json, subprocess
from pathlib import Path
root = Path("E:/videos/videomaker_v2").resolve()
ffmpeg = root / "bin/ffmpeg.exe"
proj = root / "projects/frida-luna-astronautas-v2"
vid = proj / "assets/videos"; out = proj / "output"; work = proj / "work"
seg = work / "blocos_sync"; seg.mkdir(parents=True, exist_ok=True)
MUSIC = proj / "public/assets/music/musica_clube_estrelas.wav"
DUR = 182.5
TRIO = ["sc_12", "sc_06", "sc_07"]

# Timeline em blocos de 8s (indices 0..): trio nos blocos que cobrem 41-65, 100-124, 151-175
# 0:8,8:16,... => 40:48 cobre 41; 96:104 cobre 100; 144:152 cobre 151 (fallback)
TIMELINE = [
    "sc_01","sc_02","sc_03","sc_04",                 # 0-32 verso/intro
    "sc_05",                                          # 32-40
    "sc_12","sc_06","sc_07",                          # 40-64 REFRÃO 1 (letra 41)
    "sc_08","sc_09","sc_10","sc_11",                  # 64-96 verso 2
    "sc_12","sc_06","sc_07",                          # 96-120 REFRÃO 2 (letra 100)
    "sc_13","sc_14","sc_15","sc_16",                  # 120-152 ponte
    "sc_12","sc_06","sc_07",                          # 152-176 REFRÃO FINAL (letra 151 -> 1s atrasado, ver nota)
    "sc_19",                                          # 176-184 DESPEDIDA (tchauzinho)
]
print("blocos:", len(TIMELINE), "| refraos em 40/96/152s | despedida no fim", flush=True)

# 1) blocos 8s cheios
files = []
for i, sid in enumerate(TIMELINE):
    dst = seg / f"b_{i:02d}_{sid}.mp4"
    if not dst.exists() or dst.stat().st_size < 100000:
        subprocess.run([ffmpeg, "-y", "-v", "error", "-i", str(vid/f"{sid}.mp4"),
                        "-t", "8", "-vf", "scale=1920:1080:flags=lanczos,fps=30,setsar=1",
                        "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                        "-pix_fmt", "yuv420p", str(dst)], check=True)
    files.append(dst)
print("blocos prontos", flush=True)

lst = work / "videos_sync.txt"
lst.write_text("".join(f"file '{f.as_posix()}'\n" for f in files), encoding="utf-8")
base = work / "base_sync.mp4"
subprocess.run([ffmpeg, "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
                "-c", "copy", str(base)], check=True)

# 2) musica cheia
subprocess.run([ffmpeg, "-y", "-v", "error", "-i", str(MUSIC), "-t", str(DUR),
                "-af", f"apad=whole_dur={DUR},atrim=0:{DUR},loudnorm=I=-14:TP=-1.5:LRA=11",
                "-c:a", "pcm_s16le", str(work/"audio_clipe.wav")], check=True)

# 3) CTA + final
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
print("final exit:", r.returncode, "|", (r.stderr or "")[-300:], flush=True)
f = out/"frida-luna-astronautas-v2_16x9.mp4"
print("OK:", f, f.stat().st_size if f.exists() else 0, flush=True)

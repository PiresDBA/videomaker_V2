# -*- coding: utf-8 -*-
"""DEFINITIVO: refrao comeca em 45s / 103s / 157s ( usuario: 0:45, 1:43, 2:37 arredondados para blocos).
Trio sc_12->sc_06->sc_07 com 8s CHEIOS. Tchauzinho sc_19 no FINAL (sem tpad/congelamento).
Musica cheia, 2 CTAs, base video com duracao EXATA da musica.
"""
import json, subprocess
from pathlib import Path
root = Path("E:/videos/videomaker_v2").resolve()
ffmpeg = root / "bin/ffmpeg.exe"
proj = root / "projects/frida-luna-astronautas-v2"
vid = proj / "assets/videos"; out = proj / "output"; work = proj / "work"
seg = work / "blocos_final"; seg.mkdir(parents=True, exist_ok=True)
MUSIC = proj / "public/assets/music/musica_clube_estrelas.wav"
DUR = 182.5
TRIO = ["sc_12", "sc_06", "sc_07"]

# Tempos exatos do usuario (segundos): refrao 45, 103, 157 ; tchau no fim
# blocos: antes do refrao 1 = 45s (sc_01..sc_05 + um pedaco)
# refrao 1: 45-69 | refrao 2: 103-127 | refrao final: 157-181 | tchau: 181-182.5
TIMELINE = [
    (0.0,   "sc_01", 8.0), (8.0,  "sc_02", 8.0), (16.0, "sc_03", 8.0),
    (24.0,  "sc_04", 8.0), (32.0, "sc_05", 13.0),                        # 32-45 (antes do refrao)
    (45.0,  "sc_12", 8.0), (53.0, "sc_06", 8.0), (61.0, "sc_07", 8.0),   # REFRÃO 1 45-69
    (69.0,  "sc_08", 8.0), (77.0, "sc_09", 8.0), (85.0, "sc_10", 9.0),   # 69-94
    (94.0,  "sc_11", 9.0),                                                # 94-103
    (103.0, "sc_12", 8.0), (111.0,"sc_06", 8.0), (119.0,"sc_07", 8.0),   # REFRÃO 2 103-127
    (127.0, "sc_13", 7.5), (134.5,"sc_14", 7.5), (142.0,"sc_15", 7.5),   # 127-149.5
    (149.5, "sc_16", 7.5),                                                # 149.5-157
    (157.0, "sc_12", 8.0), (165.0,"sc_06", 8.0), (173.0,"sc_07", 8.0),   # REFRÃO FINAL 157-181
    (181.0, "sc_19", 1.5),                                                # TCHAUZINHO no ultimo 1.5s
]
total = sum(d for _,_,d in TIMELINE)
print("blocos:", len(TIMELINE), "| soma:", total, "| alvo:", DUR, flush=True)
assert abs(total - DUR) < 0.05, f"soma {total} != {DUR}"

files = []
for i,(st,sid,d) in enumerate(TIMELINE):
    dst = seg / f"b_{i:02d}_{sid}.mp4"
    if not dst.exists() or dst.stat().st_size < 100000:
        subprocess.run([ffmpeg, "-y", "-v", "error", "-i", str(vid/f"{sid}.mp4"),
                        "-t", f"{d:.3f}", "-vf", "scale=1920:1080:flags=lanczos,fps=30,setsar=1",
                        "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                        "-pix_fmt", "yuv420p", str(dst)], check=True)
    files.append(dst)
    if sid in TRIO or sid == "sc_19":
        print(f"  {st:6.1f}s {sid} {d:.1f}s", flush=True)

lst = work / "videos_final.txt"
lst.write_text("".join(f"file '{f.as_posix()}'\n" for f in files), encoding="utf-8")
base = work / "base_final.mp4"
subprocess.run([ffmpeg, "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
                "-c", "copy", str(base)], check=True)
print("base:", base, base.stat().st_size, flush=True)

subprocess.run([ffmpeg, "-y", "-v", "error", "-i", str(MUSIC), "-t", str(DUR),
                "-af", f"apad=whole_dur={DUR},atrim=0:{DUR},loudnorm=I=-14:TP=-1.5:LRA=11",
                "-c:a", "pcm_s16le", str(work/"audio_clipe.wav")], check=True)

plan = json.loads((work/"cta/cta_plan.json").read_text(encoding="utf-8"))
events = plan["events"]
cmd = [ffmpeg, "-y", "-v", "error", "-i", str(base)]
for e in events:
    name = "cta_mid_00.mov" if e["position"]=="middle" else "cta_final.mov"
    cmd += ["-itsoffset", str(e["timeline_start"]), "-i", str(work/"cta"/name)]
cmd += ["-i", str(work/"audio_clipe.wav")]
filt = []
prev = "0:v"
for i,e in enumerate(events,1):
    filt.append(f"[{prev}][{i}:v]overlay=x={e['x']}:y={e['y']}:enable='between(t,{e['timeline_start']},{e['timeline_start']+e['duration']})':eof_action=pass[v{i}]")
    prev = f"v{i}"
aidx = 1 + len(events)
cmd += ["-filter_complex", ";".join(filt), "-map", f"[{prev}]", "-map", f"{aidx}:a",
        "-c:v","libx264","-preset","medium","-crf","18","-pix_fmt","yuv420p",
        "-c:a","aac","-b:a","192k","-movflags","+faststart",
        str(out/"frida-luna-astronautas-v2_16x9.mp4")]
r = subprocess.run(cmd, capture_output=True, text=True)
print("final exit:", r.returncode, "|", (r.stderr or "")[-300:], flush=True)
f = out/"frida-luna-astronautas-v2_16x9.mp4"
print("OK:", f, f.stat().st_size if f.exists() else 0, flush=True)

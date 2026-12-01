# -*- coding: utf-8 -*-
"""Precisao maxima: trio comeca nos segundos exatos da letra (41, 100.5, 151.5) com 8s cheios.
Despedida sc_19 no ultimo bloco. Musica cheia, CTA.
"""
import json, subprocess
from pathlib import Path
root = Path("E:/videos/videomaker_v2").resolve()
ffmpeg = root / "bin/ffmpeg.exe"
proj = root / "projects/frida-luna-astronautas-v2"
vid = proj / "assets/videos"; out = proj / "output"; work = proj / "work"
seg = work / "blocos_precisos"; seg.mkdir(parents=True, exist_ok=True)
MUSIC = proj / "public/assets/music/musica_clube_estrelas.wav"
DUR = 182.5
TRIO = ["sc_12", "sc_06", "sc_07"]

# (inicio, clipe, duracao) - trio em 41/100.5/151.5 com 8s cada; despedida no fim
TIMELINE = [
    (0.0,   "sc_01", 8.0), (8.0,  "sc_02", 8.0), (16.0, "sc_03", 8.0),
    (24.0,  "sc_04", 8.0), (32.0, "sc_05", 9.0),                       # 32-41 (9s so neste)
    (41.0,  "sc_12", 8.0), (49.0, "sc_06", 8.0), (57.0, "sc_07", 8.0), # REFRÃO 1 (41-65)
    (65.0,  "sc_08", 8.0), (73.0, "sc_09", 8.0), (81.0, "sc_10", 8.0), (89.0, "sc_11", 11.5),
    (100.5, "sc_12", 8.0), (108.5,"sc_06", 8.0), (116.5,"sc_07", 8.0), # REFRÃO 2 (100.5-124.5)
    (124.5, "sc_13", 7.0), (131.5,"sc_14", 7.0), (138.5,"sc_15", 6.5), (145.0,"sc_16", 6.5),
    (151.5, "sc_12", 8.0), (159.5,"sc_06", 8.0), (167.5,"sc_07", 8.0), # REFRÃO FINAL (151.5-175.5)
    (175.5, "sc_19", 7.0),                                              # DESPEDIDA (tchauzinho)
]
print("blocos:", len(TIMELINE), "| trio em 41 / 100.5 / 151.5 | despedida 175.5", flush=True)

files = []
for i,(st,sid,d) in enumerate(TIMELINE):
    dst = seg / f"b_{i:02d}_{sid}_{st:.1f}.mp4"
    if not dst.exists() or dst.stat().st_size < 100000:
        subprocess.run([ffmpeg, "-y", "-v", "error", "-i", str(vid/f"{sid}.mp4"),
                        "-t", f"{d:.3f}", "-vf", "scale=1920:1080:flags=lanczos,fps=30,setsar=1",
                        "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                        "-pix_fmt", "yuv420p", str(dst)], check=True)
    files.append(dst)
    if sid in ("sc_12","sc_06","sc_07","sc_19"):
        print(f"  {st:6.1f}s {sid} {d:.1f}s", flush=True)

lst = work / "videos_precisos.txt"
lst.write_text("".join(f"file '{f.as_posix()}'\n" for f in files), encoding="utf-8")
base = work / "base_preciso.mp4"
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

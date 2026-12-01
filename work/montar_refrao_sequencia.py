# -*- coding: utf-8 -*-
"""Videoclipe V2: refrao = SEQUENCIA FIXA sc_09,sc_12,sc_06,sc_07,sc_17 (3x).
Fora do refrao, TODOS os outros clipes aparecem (ordem original). Musica cheia, sem ducking. CTAs.
A music manda no tempo: 182.5s.
"""
import json, subprocess
from pathlib import Path
root = Path("E:/videos/videomaker_v2").resolve()
ffmpeg = root / "bin/ffmpeg.exe"
proj = root / "projects/frida-luna-astronautas-v2"
vid = proj / "assets/videos"; out = proj / "output"; work = proj / "work"
seg = work / "segmentos_refrao"; seg.mkdir(parents=True, exist_ok=True)
MUSIC = proj / "public/assets/music/musica_clube_estrelas.wav"
DUR = 182.5
REFR = ["sc_09", "sc_12", "sc_06", "sc_07", "sc_17"]

# Timeline (s): (inicio, fim, clipes em sequencia) — refrao começa 2s antes do "Vem"
TIMELINE = [
    (0.0,   43.0, ["sc_01","sc_02","sc_03","sc_04","sc_05","sc_08"]),      # verso 1
    (43.0,  70.0, REFR),                                                    # REFRÃO 1
    (70.0, 103.0, ["sc_10","sc_11","sc_13","sc_14","sc_15"]),               # verso 2
    (103.0,130.0, REFR),                                                    # REFRÃO 2
    (130.0,153.0, ["sc_16","sc_18","sc_19","sc_20"]),                       # ponte
    (153.0,182.5, REFR),                                                    # REFRÃO FINAL
]
usados = [s for _,_,clips in TIMELINE for s in clips]
print("clipes usados:", len(usados), "| unicos:", len(set(usados)), "| refrao:", REFR, flush=True)

# 1) gera cada segmento com duracao exata (1920x1080@30)
files = []
i = 0
for st, en, clips in TIMELINE:
    per = (en - st) / len(clips)
    for sid in clips:
        dst = seg / f"s_{i:03d}_{sid}.mp4"
        if not dst.exists() or dst.stat().st_size < 100000:
            subprocess.run([ffmpeg, "-y", "-v", "error", "-i", str(vid/f"{sid}.mp4"),
                            "-t", f"{per:.3f}", "-vf", "scale=1920:1080:flags=lanczos,fps=30,setsar=1",
                            "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                            "-pix_fmt", "yuv420p", str(dst)], check=True)
        files.append(dst); i += 1
        print(f"{i:02d} {sid} {st+(i-1)*per:.1f}s ({per:.2f}s)", flush=True)

# 2) concat
lst = work / "videos_refrao.txt"
lst.write_text("".join(f"file '{f.as_posix()}'\n" for f in files), encoding="utf-8")
base = work / "base_refrao.mp4"
subprocess.run([ffmpeg, "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
                "-c", "copy", str(base)], check=True)
print("base:", base, base.stat().st_size, flush=True)

# 3) audio musica cheia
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

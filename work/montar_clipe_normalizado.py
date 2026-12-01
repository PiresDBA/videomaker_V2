# -*- coding: utf-8 -*-
"""Refaz o clipe musical: normaliza TODOS os blocos a 1920x1080@30fps antes do concat.
- 23 blocos x 8s = 184s cobrindo os 182.5s da musica
- musica em volume cheio (sem ducking), 2 CTAs
"""
import json, subprocess
from pathlib import Path
root = Path("E:/videos/videomaker_v2").resolve()
ffmpeg = root / "bin/ffmpeg.exe"
proj = root / "projects/frida-luna-astronautas-v2"
vid = proj / "assets/videos"; out = proj / "output"; work = proj / "work"
blocos = work / "blocos"; blocos.mkdir(parents=True, exist_ok=True)
MUSIC = proj / "public/assets/music/musica_clube_estrelas.wav"
MUSIC_DUR = 182.5
MAPA = ["sc_02","sc_03","sc_04","sc_05","sc_06","sc_07","sc_08","sc_09","sc_10",
        "sc_06","sc_07","sc_11","sc_12","sc_13","sc_14","sc_15","sc_16",
        "sc_17","sc_18","sc_06","sc_07","sc_19","sc_20"]

# 1) normaliza cada bloco (1920x1080, 30fps, 8s) - reencode
for i, sid in enumerate(MAPA):
    dst = blocos / f"b_{i:02d}.mp4"
    if dst.exists() and dst.stat().st_size > 100000:
        continue
    src = vid / f"{sid}.mp4"
    subprocess.run([ffmpeg, "-y", "-v", "error", "-i", str(src), "-t", "8",
                    "-vf", "scale=1920:1080:flags=lanczos,fps=30,setsar=1",
                    "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                    "-pix_fmt", "yuv420p", str(dst)], check=True)
    print(f"bloco {i+1}/{len(MAPA)} {sid} -> {dst.stat().st_size} bytes", flush=True)

# 2) concat dos blocos normalizados
lst = work / "videos_norm.txt"
lst.write_text("".join(f"file '{(blocos/f'b_{i:02d}.mp4').as_posix()}'\n" for i in range(len(MAPA))), encoding="utf-8")
base = work / "base_clipe_norm.mp4"
subprocess.run([ffmpeg, "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
                "-c", "copy", str(base)], check=True)
print("base normalizado:", base, base.stat().st_size, flush=True)

# 3) audio musica cheia
subprocess.run([ffmpeg, "-y", "-v", "error", "-i", str(MUSIC), "-t", str(MUSIC_DUR),
                "-af", f"apad=whole_dur={MUSIC_DUR},atrim=0:{MUSIC_DUR},loudnorm=I=-14:TP=-1.5:LRA=11",
                "-c:a", "pcm_s16le", str(work / "audio_clipe.wav")], check=True)

# 4) CTAs + junta final
plan = json.loads((work / "cta/cta_plan.json").read_text(encoding="utf-8"))
events = plan["events"]
cmd = [ffmpeg, "-y", "-v", "error", "-i", str(base)]
for e in events:
    name = "cta_mid_00.mov" if e["position"] == "middle" else "cta_final.mov"
    cmd += ["-itsoffset", str(e["timeline_start"]), "-i", str(work / "cta" / name)]
cmd += ["-i", str(work / "audio_clipe.wav")]
filt = ["[0:v]tpad=stop_mode=clone:stop_duration=2.0[vbase]"]
prev = "vbase"
for i, e in enumerate(events, 1):
    filt.append(f"[{prev}][{i}:v]overlay=x={e['x']}:y={e['y']}:enable='between(t,{e['timeline_start']},{e['timeline_start']+e['duration']})':eof_action=pass[v{i}]")
    prev = f"v{i}"
aidx = 1 + len(events)
cmd += ["-filter_complex", ";".join(filt), "-map", f"[{prev}]", "-map", f"{aidx}:a",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-t", str(MUSIC_DUR), "-movflags", "+faststart",
        str(out / "frida-luna-astronautas-v2_16x9.mp4")]
r = subprocess.run(cmd, capture_output=True, text=True)
print("final exit:", r.returncode, "|", (r.stderr or "")[-400:], flush=True)
f = out / "frida-luna-astronautas-v2_16x9.mp4"
print("OK:", f, f.stat().st_size, "bytes", flush=True)

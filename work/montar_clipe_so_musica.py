# -*- coding: utf-8 -*-
"""Monta clipe musical V2 SEM fala (Voice Studio fica para depois):
- 23 blocos de 8s com videos repetidos nos refraos (182.5s = duracao da musica)
- MUSICA EM VOLUME CHEIO (sem ducking, sem sidechain na musica)
- CTAs like-sem-som (meio) e like-com-som (final) do jeito que ja estao (plan + .mov renderizados)
"""
import json, subprocess
from pathlib import Path
root = Path("E:/videos/videomaker_v2").resolve()
ffmpeg = root / "bin/ffmpeg.exe"
proj = root / "projects/frida-luna-astronautas-v2"
vid = proj / "assets/videos"; out = proj / "output"; work = proj / "work"
out.mkdir(parents=True, exist_ok=True)
MUSIC = proj / "public/assets/music/musica_clube_estrelas.wav"
MUSIC_DUR = 182.5

# Mapa: refrao repete video de proposito (estilo videoclipe)
MAPA = [
    "sc_02","sc_03","sc_04","sc_05","sc_06","sc_07",   # 0-48 verso 1
    "sc_08","sc_09","sc_10",                            # 48-72 verso 2
    "sc_06","sc_07","sc_11","sc_12",                    # 72-104 refrao (repite sc_06/07)
    "sc_13","sc_14","sc_15","sc_16",                    # 104-136 ponte
    "sc_17","sc_18","sc_06","sc_07","sc_19","sc_20",    # 136-184 refrao final (repete)
]
print("blocos:", len(MAPA), "| dur video:", len(MAPA)*8, "s | musica:", MUSIC_DUR, flush=True)

# 1) video base (concat dos 23 blocos)
lst = work / "videos_clipe.txt"
lst.write_text("".join(f"file '{(vid/(s+'.mp4')).as_posix()}'\n" for s in MAPA), encoding="utf-8")
base = work / "base_clipe_musical.mp4"
subprocess.run([ffmpeg, "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
                "-an", "-c", "copy", str(base)], check=True)
print("video base pronto", flush=True)

# 2) audio = MUSICA EM VOLUME CHEIO (sem ducking, sem fala)
subprocess.run([ffmpeg, "-y", "-v", "error", "-i", str(MUSIC), "-t", str(MUSIC_DUR),
                "-af", f"apad=whole_dur={MUSIC_DUR},atrim=0:{MUSIC_DUR},loudnorm=I=-14:TP=-1.5:LRA=11",
                "-c:a", "pcm_s16le", str(work / "audio_clipe.wav")], check=True)
print("audio (musica cheia) pronto", flush=True)

# 3) aplica CTAs renderizados (meio e final) - mesmo plan do clipe anterior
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
print("CTA:", [(e["position"], e["timeline_start"]) for e in events], flush=True)
r = subprocess.run(cmd, capture_output=True, text=True)
print("exit:", r.returncode, "|", (r.stderr or "")[-400:], flush=True)
f = out / "frida-luna-astronautas-v2_16x9.mp4"
if f.exists(): print("OK:", f, f.stat().st_size, "bytes", flush=True)

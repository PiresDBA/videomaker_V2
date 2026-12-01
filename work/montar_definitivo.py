# -*- coding: utf-8 -*-
"""MONTAGEM DEFINITIVA:
- Refroes sc_12->sc_06->sc_07 em 45s / 103s / 157s
- CROSSFADE de 0.5s entre TODOS os clipes (sem corte seco)
- Tchauzinho sc_19 estendido ATE 189s (musica termina 182.5, sobra 6.5s para ouvir o tchau)
- Musica cheia (sem ducking), 2 CTAs
"""
import json, subprocess
from pathlib import Path
root = Path("E:/videos/videomaker_v2").resolve()
ffmpeg = root / "bin/ffmpeg.exe"
proj = root / "projects/frida-luna-astronautas-v2"
vid = proj / "assets/videos"; out = proj / "output"; work = proj / "work"
seg = work / "blocos_def"; seg.mkdir(parents=True, exist_ok=True)
MUSIC = proj / "public/assets/music/musica_clube_estrelas.wav"
MUSIC_DUR = 182.5
FADE = 0.5
VIDEO_END = 189.0   # tchau continua 6.5s apos a musica
TRIO = ["sc_12", "sc_06", "sc_07"]

# Tempos de INICIO desejados na timeline final (posicao do 1o frame visivel de cada bloco)
# Com crossfade, inicio_i = soma(dur_0..dur_{i-1}) - i*FADE
# => dur_i = (inicio_{i+1} - inicio_i) + FADE ; ultimo = VIDEO_END - inicio_ultimo
INICIOS = [
    (0.0,"sc_01"),(8.0,"sc_02"),(16.0,"sc_03"),(24.0,"sc_04"),(32.0,"sc_05"),
    (45.0,"sc_12"),(53.0,"sc_06"),(61.0,"sc_07"),      # REFRÃO 1 (45)
    (69.0,"sc_08"),(77.0,"sc_09"),(85.0,"sc_10"),(93.0,"sc_11"),
    (103.0,"sc_12"),(111.0,"sc_06"),(119.0,"sc_07"),   # REFRÃO 2 (103)
    (127.0,"sc_13"),(135.0,"sc_14"),(143.0,"sc_15"),(151.0,"sc_16"),
    (157.0,"sc_12"),(165.0,"sc_06"),(173.0,"sc_07"),   # REFRÃO FINAL (157)
    (181.0,"sc_19"),                                    # TCHAU (continua ate 189)
]
durs = []
for i,(st,sid) in enumerate(INICIOS):
    prox = INICIOS[i+1][0] if i+1 < len(INICIOS) else VIDEO_END
    durs.append(round((prox - st) + FADE, 3) if i+1 < len(INICIOS) else round(VIDEO_END - st, 3))
print("blocos:", len(INICIOS), "| video fim:", VIDEO_END, "| fade:", FADE, flush=True)

# 1) gera cada bloco com a duracao calculada
files = []
for i,((st,sid),d) in enumerate(zip(INICIOS,durs)):
    dst = seg / f"b_{i:02d}_{sid}.mp4"
    # regera sempre (duracoes mudaram)
    subprocess.run([ffmpeg, "-y", "-v", "error", "-i", str(vid/f"{sid}.mp4"),
                    "-t", f"{d:.3f}", "-vf", "scale=1920:1080:flags=lanczos,fps=30,setsar=1",
                    "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                    "-pix_fmt", "yuv420p", str(dst)], check=True)
    files.append(dst)
    if sid in TRIO or sid == "sc_19":
        print(f"  {st:6.1f}s {sid} dur={d:.1f}s", flush=True)

# 2) xfade encadeado
inputs = []
for f in files: inputs += ["-i", str(f)]
filters = []
prev = "0:v"
acc = durs[0] - FADE
for i in range(1, len(files)):
    lbl = f"v{i}" if i < len(files)-1 else "vout"
    filters.append(f"[{prev}][{i}:v]xfade=transition=fade:duration={FADE}:offset={acc:.3f}[{lbl}]")
    acc += durs[i] - FADE
    prev = lbl
print("xfade offsets: ultimo", round(acc,2), "| alvo", VIDEO_END-0.0, flush=True)

# 3) audio: musica ate 182.5 + silencio ate 189 (para ouvir tchau depois)
subprocess.run([ffmpeg, "-y", "-v", "error", "-i", str(MUSIC),
                "-af", f"apad=whole_dur={VIDEO_END},atrim=0:{VIDEO_END},loudnorm=I=-14:TP=-1.5:LRA=11",
                "-c:a", "pcm_s16le", str(work/"audio_def.wav")], check=True)

# 4) CTAs + final
plan = json.loads((work/"cta/cta_plan.json").read_text(encoding="utf-8"))
events = plan["events"]
cmd = [ffmpeg, "-y", "-v", "error"] + inputs
for e in events:
    name = "cta_mid_00.mov" if e["position"]=="middle" else "cta_final.mov"
    cmd += ["-itsoffset", str(e["timeline_start"]), "-i", str(work/"cta"/name)]
base_inputs = len(files)
cmd += ["-i", str(work/"audio_def.wav")]
filt = list(filters)
prev = "vout"
for i,e in enumerate(events,1):
    idx = base_inputs + i
    filt.append(f"[{prev}][{idx}:v]overlay=x={e['x']}:y={e['y']}:enable='between(t,{e['timeline_start']},{e['timeline_start']+e['duration']})':eof_action=pass[cta{i}]")
    prev = f"cta{i}"
aidx = base_inputs + len(events) + 1
cmd += ["-filter_complex", ";".join(filt), "-map", f"[{prev}]", "-map", f"{aidx}:a",
        "-c:v","libx264","-preset","medium","-crf","18","-pix_fmt","yuv420p",
        "-c:a","aac","-b:a","192k","-movflags","+faststart",
        str(out/"frida-luna-astronautas-v2_16x9.mp4")]
r = subprocess.run(cmd, capture_output=True, text=True)
print("final exit:", r.returncode, "|", (r.stderr or "")[-400:], flush=True)
f = out/"frida-luna-astronautas-v2_16x9.mp4"
print("OK:", f, f.stat().st_size if f.exists() else 0, flush=True)

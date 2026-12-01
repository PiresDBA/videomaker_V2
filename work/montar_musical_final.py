# -*- coding: utf-8 -*-
"""MONTE FINAL do videoclipe musical V2:
- 23 blocos de 8s cobrindo 182.5s da musica, com VIDEOS REPETIDOS nos refraoes (dica do usuario)
- musica em volume cheio (SEM ducking) + comentarios Voice Studio colados por cima
- 2 CTAs (like-sem-som no meio, like-com-som no final)
"""
import json, subprocess, sys
from pathlib import Path
root = Path("E:/videos/videomaker_v2").resolve()
ffmpeg = root / "bin/ffmpeg.exe"; ffprobe = root / "bin/ffprobe.exe"
proj = root / "projects/frida-luna-astronautas-v2"
vid = proj / "assets/videos"
out = proj / "output"; out.mkdir(exist_ok=True)
work = proj / "work"; work.mkdir(exist_ok=True)
MUSIC = proj / "public/assets/music/musica_clube_estrelas.wav"
MUSIC_DUR = 182.5

# Mapa da musica -> video (refrao repete o mesmo video de propósito, estilo videoclipe)
# 0-45 verso1 / 45-70 refrao / 70-100 verso2 / 100-130 refrao / 130-155 ponte / 155-182 refrao final
MAPA = [
    ("sc_02", 0), ("sc_03", 8), ("sc_04", 16), ("sc_05", 24), ("sc_06", 32), ("sc_07", 40),
    ("sc_08", 48), ("sc_09", 56), ("sc_10", 64),
    ("sc_06", 72), ("sc_07", 80), ("sc_11", 88), ("sc_12", 96),
    ("sc_13", 104), ("sc_14", 112), ("sc_15", 120), ("sc_16", 128),
    ("sc_17", 136), ("sc_18", 144), ("sc_06", 152), ("sc_07", 160), ("sc_19", 168), ("sc_20", 176),
]
print("blocos:", len(MAPA), "| ultimo termina em", MAPA[-1][1]+8, "s", flush=True)

# 1) concatena os videos (com revisitacao) em um unico base video mudo
lst = work / "videos_musical.txt"
with lst.open("w", encoding="utf-8") as f:
    for sid, _ in MAPA:
        f.write(f"file '{str(vid / (sid + '.mp4')).replace(chr(92), '/')}'\n")
base = work / "base_musical.mp4"
subprocess.run([ffmpeg, "-y", "-v", "error", "-f", "concat", "-safe", "0",
                "-i", str(lst), "-an", "-c", "copy", str(base)], check=True)
print("base video pronto", flush=True)

# 2) mix de audio: MUSICA CHEIA + comentarios Voice Studio por cima (sem sidechain/ducking)
timings_path = proj / "artifacts/tts_timings_v2.json"
timings = json.loads(timings_path.read_text(encoding="utf-8")) if timings_path.exists() else []
# posicao de cada cena no mapa
pos = {sid: t for sid, t in MAPA}
cmd = [ffmpeg, "-y", "-v", "error", "-i", str(MUSIC)]
filt = ["[0:a]volume=1.0[mus]"]
idx = 1
coment = []
for t in timings:
    sid = t["scene_id"]; wav = Path(t["wav_path"])
    if sid in pos and wav.exists():
        cmd += ["-i", str(wav)]
        at = pos[sid]
        filt.append(f"[{idx}:a]adelay={int(at*1000)}|{int(at*1000)},volume=1.0[c{idx}]")
        coment.append(f"[c{idx}]"); idx += 1
if coment:
    filt.append("[mus]" + "".join(coment) + f"amix=inputs={1+len(coment)}:normalize=0[mixx]")
    last = "mixx"
else:
    last = "mus"
filt.append(f"[{last}]apad=whole_dur={MUSIC_DUR},atrim=0:{MUSIC_DUR},loudnorm=I=-14:TP=-1.5:LRA=11[out]")
audio = work / "audio_musical.wav"
cmd += ["-filter_complex", ";".join(filt), "-map", "[out]", "-c:a", "pcm_s16le", str(audio)]
subprocess.run(cmd, check=True)
print("audio mixado (sem ducking):", len(coment), "comentarios", flush=True)

# 3) junta video + audio (sem -shortest, tpad se precisar)
final = out / "frida-luna-astronautas-v2_16x9.mp4"
cmd = [ffmpeg, "-y", "-v", "error", "-i", str(base), "-i", str(audio),
       "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
       "-t", str(MUSIC_DUR), "-movflags", "+faststart", str(final)]
subprocess.run(cmd, check=True)
print("OK final:", final, final.stat().st_size, "bytes", flush=True)

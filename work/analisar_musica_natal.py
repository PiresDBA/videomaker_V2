# -*- coding: utf-8 -*-
"""Analisa a música de Natal: earshot (metrologia) + Whisper pt-BR (letra/SRT)."""
import json, subprocess, sys
from pathlib import Path
ROOT=Path(r"E:\videos\videomaker_v2")
sys.path.insert(0,str(ROOT))
proj=ROOT/"projects/frida-luna-natal"
music_dir=proj/"public/assets/music"
files=[p for p in music_dir.glob("musica_treno_do_coracao.*") if p.stat().st_size>10000]
if not files: raise SystemExit("Música ainda não baixada.")
src=sorted(files,key=lambda p:p.stat().st_mtime)[-1]
wav=music_dir/"musica_treno_do_coracao.wav"
ff=ROOT/"bin/ffmpeg.exe"
subprocess.run([ff,"-y","-v","error","-i",str(src),"-vn","-ac","2","-ar","48000","-c:a","pcm_s16le",str(wav)],check=True)
print("fonte:",src.name,"| wav:",wav.stat().st_size,flush=True)

# earshot measure
ear=ROOT/"bin/earshot.exe"
r=subprocess.run([str(ear),"measure",str(wav),"--json"],capture_output=True,text=True,encoding="utf-8",errors="replace")
try: meas=json.loads(r.stdout)
except Exception: meas={"raw":r.stdout,"err":r.stderr}
(music_dir/"analise_earshot.json").write_text(json.dumps(meas,ensure_ascii=False,indent=2),encoding="utf-8")
print("earshot:",{k:meas.get(k) for k in ("duration","lufs","true_peak_dbtp","lra","tempo_bpm") if k in meas},flush=True)

# Whisper pt-BR
from faster_whisper import WhisperModel
model=WhisperModel("small",device="cpu",compute_type="int8",cpu_threads=6)
segments,info=model.transcribe(str(wav),language="pt",vad_filter=True,beam_size=5)
rows=[]
def ts(t):
    ms=int(round(t*1000)); h=ms//3600000; ms%=3600000; m=ms//60000; ms%=60000; s=ms//1000; ms%=1000
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"
for seg in segments:
    text=seg.text.strip()
    if not text: continue
    rows.append({"start":round(seg.start,2),"end":round(seg.end,2),"text":text})
    print(f"{seg.start:7.2f}-{seg.end:7.2f} | {text}",flush=True)
srt=music_dir/"letra_musica.srt"
srt.write_text("\n\n".join(f"{i}\n{ts(x['start'])} --> {ts(x['end'])}\n{x['text']}" for i,x in enumerate(rows,1))+"\n",encoding="utf-8")
(music_dir/"letra_musica.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding="utf-8")
print("SRT:",srt,"| segmentos:",len(rows),flush=True)

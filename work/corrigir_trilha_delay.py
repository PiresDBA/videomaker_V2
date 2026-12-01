# -*- coding: utf-8 -*-
"""Corrige o audio SEM re-renderizar o video:
- trilha com adelay=8500 (sem apad/atrim, que zeravam os timestamps)
- sc_19 no começo (som proprio x5), trilha entra no sc_01 (8.5s)
- sc_20 no fim (189.5s, som proprio x3)
"""
import subprocess
from pathlib import Path
root=Path("E:/videos/videomaker_v2").resolve()
ff=root/"bin/ffmpeg.exe"
proj=root/"projects/frida-luna-astronautas-v2"
vid=proj/"assets/videos"; out=proj/"output"; work=proj/"work"
music=proj/"public/assets/music/musica_clube_estrelas.wav"
final=out/"frida-luna-astronautas-v2_16x9.mp4"
tmp=work/"audio_corrigido_remux.mp4"

# trilha: loudnorm + adelay SEM apad/atrim (foi isso que cancelava o atraso)
subprocess.run([ff,"-y","-v","error","-i",str(music),
    "-af","loudnorm=I=-14:TP=-1.5:LRA=11,adelay=8500|8500",
    "-c:a","pcm_s16le",str(work/"fx_musica.wav")],check=True)
# intro sc_19 com som proprio; sc_20 no fim
subprocess.run([ff,"-y","-v","error","-i",str(vid/"sc_19.mp4"),
    "-af","volume=5.0","-c:a","pcm_s16le",str(work/"fx_intro.wav")],check=True)
subprocess.run([ff,"-y","-v","error","-i",str(vid/"sc_20.mp4"),
    "-af","adelay=189500|189500,volume=3.0","-c:a","pcm_s16le",str(work/"fx_fim.wav")],check=True)
subprocess.run([ff,"-y","-v","error","-i",str(work/"fx_intro.wav"),
    "-i",str(work/"fx_musica.wav"),"-i",str(work/"fx_fim.wav"),
    "-filter_complex","[0:a][1:a][2:a]amix=inputs=3:normalize=0[m];[m]loudnorm=I=-14:TP=-1.5:LRA=11[out]",
    "-map","[out]","-c:a","pcm_s16le",str(work/"fx_audio_final.wav")],check=True)

r=subprocess.run([ff,"-y","-v","error","-i",str(final),"-i",str(work/"fx_audio_final.wav"),
    "-map","0:v:0","-map","1:a:0","-c:v","copy","-c:a","aac","-b:a","192k",
    "-movflags","+faststart",str(tmp)],capture_output=True,text=True)
print("remux exit:",r.returncode,"|",(r.stderr or "")[-300:])
if r.returncode==0:
    tmp.replace(final)
    print("OK:",final,final.stat().st_size)

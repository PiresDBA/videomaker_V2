# -*- coding: utf-8 -*-
"""Corrige o timing do BYE BYE: audio do sc_19 comeca em 181s (entrada do clipe),
para o 'bye bye' do 4o segundo cair em 185s. Remuxa o video final sem re-encode."""
import subprocess
from pathlib import Path
root=Path("E:/videos/videomaker_v2").resolve()
ffmpeg=root/"bin/ffmpeg.exe"
proj=root/"projects/frida-luna-astronautas-v2"
vid=proj/"assets/videos"; out=proj/"output"; work=proj/"work"
MUSIC=proj/"public/assets/music/musica_clube_estrelas.wav"
END=189.0
final=out/"frida-luna-astronautas-v2_16x9.mp4"
tmp=work/"remux_bye.mp4"

# musica ate 182.5 e silencio ate 189
subprocess.run([ffmpeg,"-y","-v","error","-i",str(MUSIC),
    "-af",f"apad=whole_dur={END},atrim=0:{END},loudnorm=I=-14:TP=-1.5:LRA=11",
    "-c:a","pcm_s16le",str(work/"bye_musica.wav")],check=True)
# clipe sc_19 INTEIRO a partir de 181s -> bye bye (4o segundo) em 185s
subprocess.run([ffmpeg,"-y","-v","error","-i",str(vid/"sc_19.mp4"),
    "-af","adelay=181000|181000,volume=5.0,apad=whole_dur=189,atrim=0:189",
    "-c:a","pcm_s16le",str(work/"bye_voz.wav")],check=True)
subprocess.run([ffmpeg,"-y","-v","error","-i",str(work/"bye_musica.wav"),
    "-i",str(work/"bye_voz.wav"),
    "-filter_complex","[0:a][1:a]amix=inputs=2:normalize=0[m];[m]loudnorm=I=-14:TP=-1.5:LRA=11[out]",
    "-map","[out]","-c:a","pcm_s16le",str(work/"bye_audio_final.wav")],check=True)
# remux: video copiado (CTAs e crossfades intactos), so audio trocado
r=subprocess.run([ffmpeg,"-y","-v","error","-i",str(final),"-i",str(work/"bye_audio_final.wav"),
    "-map","0:v:0","-map","1:a:0","-c:v","copy","-c:a","aac","-b:a","192k",
    "-movflags","+faststart",str(tmp)],capture_output=True,text=True)
print("remux exit:",r.returncode,"|",(r.stderr or "")[-300:])
if r.returncode==0:
    tmp.replace(final)
    print("OK:",final,final.stat().st_size)

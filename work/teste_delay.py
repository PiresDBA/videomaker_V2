# -*- coding: utf-8 -*-
"""Testa onde o adelay esta sendo perdido."""
import subprocess
from pathlib import Path
root=Path("E:/videos/videomaker_v2").resolve()
ff=root/"bin/ffmpeg.exe"; work=root/"work"
music=root/"projects/frida-luna-astronautas-v2/public/assets/music/musica_clube_estrelas.wav"

def rms(t,d,f):
    r=subprocess.run([ff,"-hide_banner","-nostats","-ss",str(t),"-i",str(f),"-t",str(d),
        "-vn","-af","volumedetect","-f","null","NUL"],capture_output=True,text=True)
    for l in r.stderr.splitlines():
        if "mean_volume" in l: return l.split("mean_volume:")[-1].strip()
    return "?"

casos={
 "so_adelay":"adelay=8500|8500",
 "adelay_apad_atrim":"adelay=8500|8500,apad=whole_dur=197.5,atrim=0:197.5",
 "loudnorm_adelay":"loudnorm=I=-14:TP=-1.5:LRA=11,adelay=8500|8500",
 "completo":"loudnorm=I=-14:TP=-1.5:LRA=11,adelay=8500|8500,apad=whole_dur=197.5,atrim=0:197.5",
}
for nome,af in casos.items():
    dst=work/f"td_{nome}.wav"
    subprocess.run([ff,"-y","-v","error","-i",str(music),"-af",af,
        "-c:a","pcm_s16le",str(dst)],check=True)
    print(nome,"| 0-7s:",rms(0,7,dst),"| 9-16s:",rms(9,7,dst),flush=True)

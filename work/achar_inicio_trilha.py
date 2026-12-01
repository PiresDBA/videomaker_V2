# -*- coding: utf-8 -*-
"""Descobre em qual segundo da trilha corresponde ao audio do master em 9-16s."""
import subprocess, numpy as np, soundfile as sf
from pathlib import Path
root=Path("E:/videos/videomaker_v2").resolve()
ff=root/"bin/ffmpeg.exe"; work=root/"work"
proj=root/"projects/frida-luna-astronautas-v2"
master=proj/"output/frida-luna-astronautas-v2_16x9.mp4"
music=proj/"public/assets/music/musica_clube_estrelas.wav"
def wav(src,t,d,out):
    subprocess.run([ff,"-y","-v","error","-ss",str(t),"-i",str(src),"-t",str(d),
        "-vn","-ac","1","-ar","48000","-c:a","pcm_s16le",str(out)],check=True)
    return sf.read(str(out),dtype="float64")[0]
def norm(x):
    x=x[:48000*6]
    return (x-np.mean(x))/(np.std(x)+1e-12)
alvo=norm(wav(master,9.0,6.5,work/"ai_alvo.wav"))
print("RMS alvo:",round(float(np.sqrt(np.mean(wav(master,9.0,6.5,work/"ai_alvo.wav")**2))),4))
melhores=[]
for off in np.arange(0,22.5,0.5):
    x=wav(music,float(off),6.5,work/"ai_off.wav")
    if len(x)<48000*6: continue
    c=float(np.mean(alvo[:len(norm(x))]*norm(x)))
    melhores.append((round(c,3),round(float(off),2)))
melhores.sort(reverse=True)
print("melhores correlacoes (music_offset, corr):",melhores[:10])

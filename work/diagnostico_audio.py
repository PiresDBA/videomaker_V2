# -*- coding: utf-8 -*-
"""Compara a faixa do master com as fontes para achar onde a trilha entrou."""
import subprocess, numpy as np, soundfile as sf
from pathlib import Path
root=Path("E:/videos/videomaker_v2").resolve()
ff=root/"bin/ffmpeg.exe"
proj=root/"projects/frida-luna-astronautas-v2"
master=proj/"output/frida-luna-astronautas-v2_16x9.mp4"
music=proj/"public/assets/music/musica_clube_estrelas.wav"
sc19=proj/"assets/videos/sc_19.mp4"
sc20=proj/"assets/videos/sc_20.mp4"
work=root/"work"
def wav(src,t,d,out):
    subprocess.run([ff,"-y","-v","error","-ss",str(t),"-i",str(src),"-t",str(d),
        "-vn","-ac","1","-ar","48000","-c:a","pcm_s16le",str(out)],check=True)
    x,_=sf.read(str(out),dtype="float64")
    return x
def corr(a,b):
    n=min(len(a),len(b)); a=a[:n]; b=b[:n]
    if np.std(a)<1e-9 or np.std(b)<1e-9: return 0.0
    return float(np.corrcoef(a,b)[0,1])

# trechos do master
m0=wav(master,0.5,7.0,work/"d_m0.wav")        # intro
m1=wav(master,9.0,7.0,work/"d_m1.wav")        # sc_01/sc_02 com trilha
# fontes
s19=wav(sc19,0.5,7.0,work/"d_s19.wav")
mu0=wav(music,0.5,7.0,work/"d_mu0.wav")
mu8=wav(music,0.5,7.0,work/"d_mu8.wav")       # mesma fonte, so nome diferente
print("intro (0.5-7.5s) x som do sc_19:",round(corr(m0,s19),3))
print("intro (0.5-7.5s) x trilha 0-7s :",round(corr(m0,mu0),3))
print("master 9-16s x trilha 0-7s     :",round(corr(m1,mu0),3))
print("intro RMS:",round(float(np.sqrt(np.mean(m0**2))),4),
      "| sc_19 RMS:",round(float(np.sqrt(np.mean(s19**2))),4),
      "| trilha RMS:",round(float(np.sqrt(np.mean(mu0**2))),4))

# -*- coding: utf-8 -*-
import subprocess, numpy as np, soundfile as sf
from pathlib import Path
root=Path("E:/videos/videomaker_v2").resolve()
ff=root/"bin/ffmpeg.exe"; w=root/"work"
p=root/"projects/frida-luna-astronautas-v2"
m=p/"output/frida-luna-astronautas-v2_16x9.mp4"
mu=p/"public/assets/music/musica_clube_estrelas.wav"
s19=p/"assets/videos/sc_19.mp4"; s20=p/"assets/videos/sc_20.mp4"
def x(src,t,d,n):
    o=w/n
    subprocess.run([ff,"-y","-v","error","-ss",str(t),"-i",str(src),"-t",str(d),
        "-vn","-ac","1","-ar","48000","-c:a","pcm_s16le",str(o)],check=True)
    return sf.read(str(o),dtype="float64")[0]
def c(a,b):
    n=min(len(a),len(b)); a=a[:n]; b=b[:n]
    a=(a-a.mean())/(a.std()+1e-12); b=(b-b.mean())/(b.std()+1e-12)
    return round(float(np.mean(a*b)),3)
intro=x(m,0.5,7,"v_intro.wav"); som19=x(s19,0.5,7,"v_s19.wav")
mu0=x(mu,0.5,7,"v_mu0.wav")
corpo=x(m,9,7,"v_corpo.wav"); comp=x(m,9,7,"v_comp.wav")
fim=x(m,190,6,"v_fim.wav"); som20=x(s20,0.5,6,"v_s20.wav")
print("ABERTURA x som do sc_19 :",c(intro,som19),"(esperado alto)")
print("ABERTURA x trilha       :",c(intro,mu0),"(esperado ~0)")
print("9-16s x trilha 0-7s     :",c(corpo,mu0),"(esperado alto)")
print("9-16s x trilha 9-16s    :",c(comp,x(mu,9,7,"v_mu9.wav")),"(baixo = trilha nao deslocada)")
print("FIM x som do sc_20      :",c(fim,som20),"(esperado alto)")

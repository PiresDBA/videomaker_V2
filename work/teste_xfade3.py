# -*- coding: utf-8 -*-
"""Teste: 3 blocos de 8.5s, xfade 0.5 -> esperado ~24.5s. Verifica frames."""
import subprocess
from pathlib import Path
root=Path("E:/videos/videomaker_v2").resolve()
ffmpeg=root/"bin/ffmpeg.exe"; ffprobe=root/"bin/ffprobe.exe"
seg=root/"projects/frida-luna-astronautas-v2/work/blocos_unico"
files=[seg/f"b_{i:02d}_sc_0{i+1}.mp4" for i in range(3)]
print("existem:",[(f.name,f.exists()) for f in files])
cmd=[ffmpeg,"-y","-v","error"]
for f in files: cmd += ["-i",str(f)]
cmd += ["-filter_complex","[0:v][1:v]xfade=transition=fade:duration=0.5:offset=8.0[v1];[v1][2:v]xfade=transition=fade:duration=0.5:offset=16.0[vout]",
        "-map","[vout]","-c:v","libx264","-preset","veryfast","-crf","18","-pix_fmt","yuv420p",
        str(root/"work/teste_xfade3.mp4")]
r=subprocess.run(cmd,capture_output=True,text=True)
print("exit:",r.returncode,"|",(r.stderr or "")[:400])
p=root/"work/teste_xfade3.mp4"
if p.exists():
    o=subprocess.run([str(ffprobe),"-v","error","-show_entries","format=duration:stream=nb_frames","-of","csv=p=0",str(p)],capture_output=True,text=True)
    print("resultado:",o.stdout.strip())

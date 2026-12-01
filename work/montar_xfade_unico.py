# -*- coding: utf-8 -*-
"""XFADE CORRETO EM UM UNICO FILTRO (sem re-encadeamento):
Todos os 23 blocos como inputs, xfade encadeado com offsets acumulados das duracoes ORIGINAIS.
Duracao final = soma(durs) - 22*FADE. Queremos 189s => soma(durs) = 189 + 11 = 200s.
"""
import json, subprocess
from pathlib import Path
root=Path("E:/videos/videomaker_v2").resolve()
ffmpeg=root/"bin/ffmpeg.exe"; ffprobe=root/"bin/ffprobe.exe"
proj=root/"projects/frida-luna-astronautas-v2"
vid=proj/"assets/videos"; out=proj/"output"; work=proj/"work"
seg=work/"blocos_unico"; seg.mkdir(parents=True,exist_ok=True)
MUSIC=proj/"public/assets/music/musica_clube_estrelas.wav"
FADE=0.5; VIDEO_END=189.0
TRIO=["sc_12","sc_06","sc_07"]
INICIOS=[
 (0,"sc_01"),(8,"sc_02"),(16,"sc_03"),(24,"sc_04"),(32,"sc_05"),
 (45,"sc_12"),(53,"sc_06"),(61,"sc_07"),
 (69,"sc_08"),(77,"sc_09"),(85,"sc_10"),(93,"sc_11"),
 (103,"sc_12"),(111,"sc_06"),(119,"sc_07"),
 (127,"sc_13"),(135,"sc_14"),(143,"sc_15"),(151,"sc_16"),
 (157,"sc_12"),(165,"sc_06"),(173,"sc_07"),
 (181,"sc_19"),
]
def dur(p):
    return float(subprocess.run([str(ffprobe),"-v","error","-show_entries","format=duration",
        "-of","csv=p=0",str(p)],capture_output=True,text=True).stdout.strip() or 0)
# bloco i: duracao = (inicio_{i+1} - inicio_i) + FADE ; ultimo = (VIDEO_END - inicio) + FADE
durs=[]
for i,(st,sid) in enumerate(INICIOS):
    prox=INICIOS[i+1][0] if i+1<len(INICIOS) else VIDEO_END
    durs.append(round((prox-st)+FADE,3))
print("soma:",round(sum(durs),2),"| transicoes:",len(durs)-1,
      "| final esperado:",round(sum(durs)-(len(durs)-1)*FADE,2),flush=True)

files=[]
for i,((st,sid),d) in enumerate(zip(INICIOS,durs)):
    dst=seg/f"b_{i:02d}_{sid}.mp4"
    subprocess.run([ffmpeg,"-y","-v","error","-i",str(vid/f"{sid}.mp4"),
                    "-t",f"{d:.3f}","-vf",f"scale=1920:1080:flags=lanczos,fps=30,setsar=1,tpad=stop_mode=clone:stop_duration={FADE:.3f}",
                    "-an","-c:v","libx264","-preset","veryfast","-crf","20","-pix_fmt","yuv420p",str(dst)],check=True)
    files.append(dst)
print("blocos prontos",flush=True)

# UM unico comando: 23 inputs + xfade encadeado
cmd=[ffmpeg,"-y","-v","error"]
for f in files: cmd += ["-i",str(f)]
filt=[]; prev="0:v"; acc=durs[0]-FADE
for i in range(1,len(files)):
    lbl=f"v{i}" if i<len(files)-1 else "vout"
    filt.append(f"[{prev}][{i}:v]xfade=transition=fade:duration={FADE}:offset={acc:.3f}[{lbl}]")
    acc += durs[i]-FADE
    prev=lbl
print("ultimo offset:",round(acc,2),flush=True)

plan=json.loads((work/"cta/cta_plan.json").read_text(encoding="utf-8"))
events=plan["events"]
for e in events:
    name="cta_mid_00.mov" if e["position"]=="middle" else "cta_final.mov"
    cmd += ["-itsoffset",str(e["timeline_start"]),"-i",str(work/"cta"/name)]
nb=len(files)
cmd += ["-i",str(work/"aud_final.wav")]  # audio ja mixado (musica + bye bye) do script anterior
prev="vout"
for i,e in enumerate(events,1):
    idx=nb+i-1
    filt.append(f"[{prev}][{idx}:v]overlay=x={e['x']}:y={e['y']}:enable='between(t,{e['timeline_start']},{e['timeline_start']+e['duration']})':eof_action=pass[c{i}]")
    prev=f"c{i}"
aidx=nb+len(events)
cmd += ["-filter_complex",";".join(filt),"-map",f"[{prev}]","-map",f"{aidx}:a",
        "-c:v","libx264","-preset","medium","-crf","18","-pix_fmt","yuv420p",
        "-c:a","aac","-b:a","192k","-movflags","+faststart",
        str(out/"frida-luna-astronautas-v2_16x9.mp4")]
r=subprocess.run(cmd,capture_output=True,text=True)
print("final exit:",r.returncode,"|",(r.stderr or "")[-300:],flush=True)
print("video:",round(dur(out/"frida-luna-astronautas-v2_16x9.mp4"),2),"s",flush=True)

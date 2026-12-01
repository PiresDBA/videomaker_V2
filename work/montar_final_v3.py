# -*- coding: utf-8 -*-
"""MONTAGEM DEFINITIVA v3:
- cada bloco e esticado com tpad=clone ate a duracao EXATA do intervalo (+0.5s de overlap)
- xfade em grupos de 5 blocos (limite empirico), depois xfade entre os 5 grupos
- refraos em 45/103/157 (trio sc_12-sc_06-sc_07, 8s cheios cada)
- bye bye do proprio sc_19 em 185s (4o segundo do clipe, audio x5)
- musica cheia + 2 CTAs
"""
import json, subprocess
from pathlib import Path
root=Path("E:/videos/videomaker_v2").resolve()
ffmpeg=root/"bin/ffmpeg.exe"; ffprobe=root/"bin/ffprobe.exe"
proj=root/"projects/frida-luna-astronautas-v2"
vid=proj/"assets/videos"; out=proj/"output"; work=proj/"work"
seg=work/"blocos_v3"; seg.mkdir(parents=True,exist_ok=True)
MUSIC=proj/"public/assets/music/musica_clube_estrelas.wav"
FADE=0.5; VIDEO_END=189.0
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

# 1) blocos com duracao exata (intervalo + FADE)
print("gerando blocos...",flush=True)
files=[]
for i,(st,sid) in enumerate(INICIOS):
    prox=INICIOS[i+1][0] if i+1<len(INICIOS) else VIDEO_END
    want=round((prox-st)+FADE,3)
    src=vid/f"{sid}.mp4"
    sd=dur(src)
    pad=round(max(0.0,want-sd+0.03),3)
    dst=seg/f"b_{i:02d}_{sid}.mp4"
    vf=f"scale=1920:1080:flags=lanczos,fps=30,setsar=1"
    if pad>0: vf+=f",tpad=stop_mode=clone:stop_duration={pad:.3f}"
    subprocess.run([ffmpeg,"-y","-v","error","-i",str(src),"-t",f"{want:.3f}",
                    "-vf",vf,"-an","-c:v","libx264","-preset","veryfast","-crf","20",
                    "-pix_fmt","yuv420p",str(dst)],check=True)
    files.append(dst)
    print(f"  {i:02d} {sid}: src={sd:.2f} want={want:.2f} pad={pad:.2f} -> {dur(dst):.2f}s",flush=True)
print("soma blocos:",round(sum(dur(f) for f in files),2),flush=True)

# 2) xfade em grupos de 5, depois entre grupos
def xfade_chain(fs,dest):
    cmd=[ffmpeg,"-y","-v","error"]
    for f in fs: cmd += ["-i",str(f)]
    flt=[]; prev="0:v"; acc=dur(fs[0])-FADE
    for i in range(1,len(fs)):
        lbl=f"v{i}" if i<len(fs)-1 else "vout"
        flt.append(f"[{prev}][{i}:v]xfade=transition=fade:duration={FADE}:offset={acc:.3f}[{lbl}]")
        acc += dur(fs[i])-FADE
        prev=lbl
    cmd += ["-filter_complex",";".join(flt),"-map","[vout]","-c:v","libx264",
            "-preset","veryfast","-crf","18","-pix_fmt","yuv420p",str(dest)]
    r=subprocess.run(cmd,capture_output=True,text=True)
    if r.returncode: raise RuntimeError(r.stderr[-500:])
    return dur(dest)

chunks=[]
for gi in range(0,len(files),5):
    grp=files[gi:gi+5]; dst=work/f"v3_chunk_{gi//5:02d}.mp4"
    d=xfade_chain(grp,dst); chunks.append(dst)
    print(f"grupo {gi//5}: {d:.2f}s",flush=True)
video=xfade_chain(chunks,work/"v3_video.mp4")
print("VIDEO BASE:",round(video,2),"s (alvo 189)",flush=True)

# 3) audio musica + bye bye
subprocess.run([ffmpeg,"-y","-v","error","-i",str(MUSIC),
                "-af",f"apad=whole_dur={VIDEO_END},atrim=0:{VIDEO_END},loudnorm=I=-14:TP=-1.5:LRA=11",
                "-c:a","pcm_s16le",str(work/"v3_musica.wav")],check=True)
subprocess.run([ffmpeg,"-y","-v","error","-i",str(vid/"sc_19.mp4"),
                "-af","adelay=185000|185000,volume=5.0,apad=whole_dur=189,atrim=0:189",
                "-c:a","pcm_s16le",str(work/"v3_bye.wav")],check=True)
subprocess.run([ffmpeg,"-y","-v","error","-i",str(work/"v3_musica.wav"),"-i",str(work/"v3_bye.wav"),
                "-filter_complex","[0:a][1:a]amix=inputs=2:normalize=0[m];[m]loudnorm=I=-14:TP=-1.5:LRA=11[out]",
                "-map","[out]","-c:a","pcm_s16le",str(work/"v3_audio.wav")],check=True)

# 4) CTAs + junta
plan=json.loads((work/"cta/cta_plan.json").read_text(encoding="utf-8"))
events=plan["events"]
cmd=[ffmpeg,"-y","-v","error","-i",str(work/"v3_video.mp4")]
for e in events:
    name="cta_mid_00.mov" if e["position"]=="middle" else "cta_final.mov"
    cmd += ["-itsoffset",str(e["timeline_start"]),"-i",str(work/"cta"/name)]
cmd += ["-i",str(work/"v3_audio.wav")]
flt=[]; prev="0:v"
for i,e in enumerate(events,1):
    flt.append(f"[{prev}][{i}:v]overlay=x={e['x']}:y={e['y']}:enable='between(t,{e['timeline_start']},{e['timeline_start']+e['duration']})':eof_action=pass[c{i}]")
    prev=f"c{i}"
cmd += ["-filter_complex",";".join(flt),"-map",f"[{prev}]","-map",f"{1+len(events)}:a",
        "-c:v","libx264","-preset","medium","-crf","18","-pix_fmt","yuv420p",
        "-c:a","aac","-b:a","192k","-movflags","+faststart",
        str(out/"frida-luna-astronautas-v2_16x9.mp4")]
r=subprocess.run(cmd,capture_output=True,text=True)
print("final exit:",r.returncode,"|",(r.stderr or "")[-200:],flush=True)
print("VIDEO FINAL:",round(dur(out/"frida-luna-astronautas-v2_16x9.mp4"),2),"s",flush=True)

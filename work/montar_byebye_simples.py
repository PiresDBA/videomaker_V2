# -*- coding: utf-8 -*-
"""ABORDAGEM QUE FUNCIONA: concat -c copy (111MB, 5475 frames) + ajustes definidos:
- refraos em 45/103/157 (trio 8s cheios)
- crossfade 0.5s ENTRE cenas: feito via xfade em PARES de blocos ja prontos (2 a 2), nao encadeado global
- bye bye do proprio sc_19 (audio x5) a partir de 185s
- musica cheia, CTAs
"""
import json, subprocess
from pathlib import Path
root = Path("E:/videos/videomaker_v2").resolve()
ffmpeg = root / "bin/ffmpeg.exe"
proj = root / "projects/frida-luna-astronautas-v2"
vid = proj / "assets/videos"; out = proj / "output"; work = proj / "work"
seg = work / "blocos_final2"; seg.mkdir(parents=True, exist_ok=True)
MUSIC = proj / "public/assets/music/musica_clube_estrelas.wav"
MUSIC_DUR=182.5; FADE=0.5; VIDEO_END=189.0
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
durs=[]
for i,(st,sid) in enumerate(INICIOS):
    prox=INICIOS[i+1][0] if i+1<len(INICIOS) else VIDEO_END
    durs.append(round((prox-st)+FADE,3) if i+1<len(INICIOS) else round(VIDEO_END-st,3))

# 1) blocos (video puro, todos sem audio - o bye bye entram via mix de audio)
files=[]
for i,((st,sid),d) in enumerate(zip(INICIOS,durs)):
    dst=seg/f"b_{i:02d}_{sid}.mp4"
    subprocess.run([ffmpeg,"-y","-v","error","-i",str(vid/f"{sid}.mp4"),
                    "-t",f"{d:.3f}","-vf","scale=1920:1080:flags=lanczos,fps=30,setsar=1",
                    "-an","-c:v","libx264","-preset","veryfast","-crf","20","-pix_fmt","yuv420p",str(dst)],check=True)
    files.append(dst)
print("blocos:",len(files),flush=True)

# 2) xfade em PARES: junta blocos 0+1 -> p0, depois p0+2 -> p1... (crossfade real entre cenas)
cur=files[0]
for i in range(1,len(files)):
    nxt=files[i]
    outp=seg/f"mix_{i:02d}.mp4"
    dcur=float(subprocess.run([str(Path(ffmpeg).with_name("ffprobe.exe")),"-v","error",
        "-show_entries","format=duration","-of","csv=p=0",str(cur)],capture_output=True,text=True).stdout.strip())
    off=round(dcur-FADE,3)
    subprocess.run([ffmpeg,"-y","-v","error","-i",str(cur),"-i",str(nxt),
                    "-filter_complex",f"[0:v][1:v]xfade=transition=fade:duration={FADE}:offset={off}[v]",
                    "-map","[v]","-c:v","libx264","-preset","veryfast","-crf","18","-pix_fmt","yuv420p",str(outp)],check=True)
    cur=outp
print("video final montado:",cur.stat().st_size,"bytes",flush=True)

# 3) audio: musica + bye bye do sc_19 em 185s (4o segundo do clipe)
subprocess.run([ffmpeg,"-y","-v","error","-i",str(MUSIC),
                "-af",f"apad=whole_dur={VIDEO_END},atrim=0:{VIDEO_END},loudnorm=I=-14:TP=-1.5:LRA=11",
                "-c:a","pcm_s16le",str(work/"aud_musica.wav")],check=True)
subprocess.run([ffmpeg,"-y","-v","error","-i",str(vid/"sc_19.mp4"),
                "-af","adelay=185000|185000,volume=5.0,apad=whole_dur=189,atrim=0:189",
                "-c:a","pcm_s16le",str(work/"aud_bye.wav")],check=True)
subprocess.run([ffmpeg,"-y","-v","error","-i",str(work/"aud_musica.wav"),"-i",str(work/"aud_bye.wav"),
                "-filter_complex","[0:a][1:a]amix=inputs=2:normalize=0[m];[m]loudnorm=I=-14:TP=-1.5:LRA=11[out]",
                "-map","[out]","-c:a","pcm_s16le",str(work/"aud_final.wav")],check=True)

# 4) CTAs + junta (SEM -t, o video base ja tem 189s)
plan=json.loads((work/"cta/cta_plan.json").read_text(encoding="utf-8"))
events=plan["events"]
cmd=[ffmpeg,"-y","-v","error","-i",str(cur)]
for e in events:
    name="cta_mid_00.mov" if e["position"]=="middle" else "cta_final.mov"
    cmd += ["-itsoffset",str(e["timeline_start"]),"-i",str(work/"cta"/name)]
cmd += ["-i",str(work/"aud_final.wav")]
filt=[]; prev="0:v"
for i,e in enumerate(events,1):
    filt.append(f"[{prev}][{i}:v]overlay=x={e['x']}:y={e['y']}:enable='between(t,{e['timeline_start']},{e['timeline_start']+e['duration']})':eof_action=pass[c{i}]")
    prev=f"c{i}"
aidx=1+len(events)
cmd += ["-filter_complex",";".join(filt),"-map",f"[{prev}]","-map",f"{aidx}:a",
        "-c:v","libx264","-preset","medium","-crf","18","-pix_fmt","yuv420p",
        "-c:a","aac","-b:a","192k","-movflags","+faststart",
        str(out/"frida-luna-astronautas-v2_16x9.mp4")]
r=subprocess.run(cmd,capture_output=True,text=True)
print("final exit:",r.returncode,"|",(r.stderr or "")[-200:],flush=True)
f=out/"frida-luna-astronautas-v2_16x9.mp4"
print("OK:",f,f.stat().st_size if f.exists() else 0,flush=True)

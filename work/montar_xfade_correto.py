# -*- coding: utf-8 -*-
"""XFADE CORRETO: offsets acumulados baseados na duracao REAL do video resultante.
video final deve terminar em 189s (mesmo que o audio). bye bye em 185s com imagem.
"""
import json, subprocess
from pathlib import Path
root=Path("E:/videos/videomaker_v2").resolve()
ffmpeg=root/"bin/ffmpeg.exe"; ffprobe=root/"bin/ffprobe.exe"
proj=root/"projects/frida-luna-astronautas-v2"
vid=proj/"assets/videos"; out=proj/"output"; work=proj/"work"
seg=work/"blocos_xf"; seg.mkdir(parents=True,exist_ok=True)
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
# cada bloco: duracao = (proximo inicio - inicio) + FADE ; ultimo = VIDEO_END - inicio
durs=[]
for i,(st,sid) in enumerate(INICIOS):
    prox=INICIOS[i+1][0] if i+1<len(INICIOS) else VIDEO_END
    durs.append(round((prox-st)+FADE,3) if i+1<len(INICIOS) else round(VIDEO_END-st,3))

files=[]
for i,((st,sid),d) in enumerate(zip(INICIOS,durs)):
    dst=seg/f"b_{i:02d}_{sid}.mp4"
    subprocess.run([ffmpeg,"-y","-v","error","-i",str(vid/f"{sid}.mp4"),
                    "-t",f"{d:.3f}","-vf","scale=1920:1080:flags=lanczos,fps=30,setsar=1",
                    "-an","-c:v","libx264","-preset","veryfast","-crf","20","-pix_fmt","yuv420p",str(dst)],check=True)
    files.append(dst)
print("blocos prontos | soma durs:",round(sum(durs),2),flush=True)

# xfade EM PARES com offset = duracao REAL do cur - FADE
cur=files[0]
for i in range(1,len(files)):
    p=seg/f"m_{i:02d}.mp4"
    off=round(dur(cur)-FADE,3)
    subprocess.run([ffmpeg,"-y","-v","error","-i",str(cur),"-i",str(files[i]),
                    "-filter_complex",f"[0:v][1:v]xfade=transition=fade:duration={FADE}:offset={off}[v]",
                    "-map","[v]","-c:v","libx264","-preset","veryfast","-crf","18","-pix_fmt","yuv420p",str(p)],check=True)
    cur=p
    print(f"  xfade {i}: off={off} -> video agora {dur(cur):.2f}s",flush=True)
print("VIDEO FINAL:",round(dur(cur),2),"s (alvo",VIDEO_END,")",flush=True)

# audio musica + bye bye
subprocess.run([ffmpeg,"-y","-v","error","-i",str(MUSIC),
                "-af",f"apad=whole_dur={VIDEO_END},atrim=0:{VIDEO_END},loudnorm=I=-14:TP=-1.5:LRA=11",
                "-c:a","pcm_s16le",str(work/"aud_musica.wav")],check=True)
subprocess.run([ffmpeg,"-y","-v","error","-i",str(vid/"sc_19.mp4"),
                "-af","adelay=185000|185000,volume=5.0,apad=whole_dur=189,atrim=0:189",
                "-c:a","pcm_s16le",str(work/"aud_bye.wav")],check=True)
subprocess.run([ffmpeg,"-y","-v","error","-i",str(work/"aud_musica.wav"),"-i",str(work/"aud_bye.wav"),
                "-filter_complex","[0:a][1:a]amix=inputs=2:normalize=0[m];[m]loudnorm=I=-14:TP=-1.5:LRA=11[out]",
                "-map","[out]","-c:a","pcm_s16le",str(work/"aud_final.wav")],check=True)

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
print("video final:",round(dur(out/"frida-luna-astronautas-v2_16x9.mp4"),2),"s",flush=True)

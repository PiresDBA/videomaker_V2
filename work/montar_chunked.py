# -*- coding: utf-8 -*-
"""MONTAGEM FINAL: xfade em grupos de 5 blocos (limite empirico do ffmpeg),
depois xfade entre os 5 grupos. Resultado esperado: 189s de video com crossfades.
Refraos 45/103/157 (trio sc_12-sc_06-sc_07), bye bye em 185s, musica + CTAs.
"""
import json, subprocess
from pathlib import Path
root=Path("E:/videos/videomaker_v2").resolve()
ffmpeg=root/"bin/ffmpeg.exe"; ffprobe=root/"bin/ffprobe.exe"
proj=root/"projects/frida-luna-astronautas-v2"
vid=proj/"assets/videos"; out=proj/"output"; work=proj/"work"
seg=work/"blocos_unico"  # blocos ja com tpad de 0.5s
FADE=0.5; VIDEO_END=189.0

def dur(p):
    return float(subprocess.run([str(ffprobe),"-v","error","-show_entries","format=duration",
        "-of","csv=p=0",str(p)],capture_output=True,text=True).stdout.strip() or 0)

blocks=sorted(seg.glob("b_*.mp4"))
print("blocos:",len(blocks),flush=True)

def xfade_chain(files, dest):
    """xfade encadeado dentro de um grupo (<=5 inputs)."""
    cmd=[ffmpeg,"-y","-v","error"]
    for f in files: cmd += ["-i",str(f)]
    filt=[]; prev="0:v"; acc=dur(files[0])-FADE
    for i in range(1,len(files)):
        lbl=f"v{i}" if i<len(files)-1 else "vout"
        filt.append(f"[{prev}][{i}:v]xfade=transition=fade:duration={FADE}:offset={acc:.3f}[{lbl}]")
        acc += dur(files[i])-FADE
        prev=lbl
    cmd += ["-filter_complex",";".join(filt),"-map","[vout]","-c:v","libx264",
            "-preset","veryfast","-crf","18","-pix_fmt","yuv420p",str(dest)]
    r=subprocess.run(cmd,capture_output=True,text=True)
    if r.returncode: raise RuntimeError(r.stderr[-500:])
    return dur(dest)

# 1) grupos de 5 blocos
chunks=[]
for gi in range(0,len(blocks),5):
    grp=blocks[gi:gi+5]
    dst=work/f"chunk_{gi//5:02d}.mp4"
    d=xfade_chain(grp,dst)
    chunks.append(dst)
    print(f"  grupo {gi//5}: {len(grp)} blocos -> {d:.2f}s",flush=True)

# 2) xfade entre os grupos (5 grupos, dentro do limite)
video=xfade_chain(chunks, work/"video_base.mp4")
print("VIDEO BASE:",round(video,2),"s (alvo 189)",flush=True)

# 3) audio: musica + bye bye do sc_19 em 185s (ja pronto, mas refazemos para garantir)
MUSIC=proj/"public/assets/music/musica_clube_estrelas.wav"
subprocess.run([ffmpeg,"-y","-v","error","-i",str(MUSIC),
                "-af",f"apad=whole_dur={VIDEO_END},atrim=0:{VIDEO_END},loudnorm=I=-14:TP=-1.5:LRA=11",
                "-c:a","pcm_s16le",str(work/"aud_musica.wav")],check=True)
subprocess.run([ffmpeg,"-y","-v","error","-i",str(vid/"sc_19.mp4"),
                "-af","adelay=185000|185000,volume=5.0,apad=whole_dur=189,atrim=0:189",
                "-c:a","pcm_s16le",str(work/"aud_bye.wav")],check=True)
subprocess.run([ffmpeg,"-y","-v","error","-i",str(work/"aud_musica.wav"),"-i",str(work/"aud_bye.wav"),
                "-filter_complex","[0:a][1:a]amix=inputs=2:normalize=0[m];[m]loudnorm=I=-14:TP=-1.5:LRA=11[out]",
                "-map","[out]","-c:a","pcm_s16le",str(work/"aud_final.wav")],check=True)

# 4) CTAs + junta final
plan=json.loads((work/"cta/cta_plan.json").read_text(encoding="utf-8"))
events=plan["events"]
cmd=[ffmpeg,"-y","-v","error","-i",str(work/"video_base.mp4")]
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
print("VIDEO FINAL:",round(dur(out/"frida-luna-astronautas-v2_16x9.mp4"),2),"s",flush=True)

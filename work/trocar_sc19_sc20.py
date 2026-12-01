# -*- coding: utf-8 -*-
"""SO 2 CORTES:
1) sc_19 (com o som dele) vai para o COMECO -- musica entra depois dele (8.5s)
2) sc_20 (tchau tchau, com o som dele) entra no lugar do sc_19 no FIM
Todo o resto (clipes, refraos, crossfades, CTAs) e mantido, apenas deslocado de 8.5s.
"""
import json, subprocess
from pathlib import Path
root=Path("E:/videos/videomaker_v2").resolve()
ffmpeg=root/"bin/ffmpeg.exe"; ffprobe=root/"bin/ffprobe.exe"
proj=root/"projects/frida-luna-astronautas-v2"
vid=proj/"assets/videos"; out=proj/"output"; work=proj/"work"
seg_old=work/"blocos_v3"; seg_new=work/"blocos_troca"; seg_new.mkdir(parents=True,exist_ok=True)
MUSIC=proj/"public/assets/music/musica_clube_estrelas.wav"
FADE=0.5; SHIFT=8.5; END=197.5

def dur(p):
    return float(subprocess.run([str(ffprobe),"-v","error","-show_entries","format=duration",
        "-of","csv=p=0",str(p)],capture_output=True,text=True).stdout.strip() or 0)

# 1) bloco do sc_20 com a mesma duracao do bloco antigo do sc_19 (8.5s)
src=vid/"sc_20.mp4"; want=8.5
pad=round(max(0.0,want-dur(src)+0.03),3)
novo=seg_new/"b_sc_20.mp4"
subprocess.run([ffmpeg,"-y","-v","error","-i",str(src),"-t",f"{want:.3f}",
    "-vf",f"scale=1920:1080:flags=lanczos,fps=30,setsar=1,tpad=stop_mode=clone:stop_duration={pad:.3f}",
    "-an","-c:v","libx264","-preset","veryfast","-crf","20","-pix_fmt","yuv420p",str(novo)],check=True)
print(f"sc_20: src={dur(src):.2f} pad={pad:.2f} -> {dur(novo):.2f}s",flush=True)

# 2) ordem: sc_19 no comeco, todos os outros (sc_01..sc_07), sc_20 no fim
old=sorted(seg_old.glob("b_*.mp4"))
assert len(old)==23, len(old)
blocks=[old[22]] + old[:22] + [novo]
print("blocos:",len(blocks),"| soma:",round(sum(dur(b) for b in blocks),2),
      "| final esperado:",round(sum(dur(b) for b in blocks)-23*FADE,2),flush=True)

# 3) xfade em grupos de 5 (limite do ffmpeg), depois entre grupos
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
for gi in range(0,len(blocks),5):
    grp=blocks[gi:gi+5]; dst=work/f"troca_chunk_{gi//5:02d}.mp4"
    d=xfade_chain(grp,dst); chunks.append(dst)
    print(f"grupo {gi//5}: {d:.2f}s",flush=True)
video=xfade_chain(chunks,work/"troca_video.mp4")
print("VIDEO BASE:",round(video,2),"s (alvo 197.5)",flush=True)

# 4) audio: sc_19 no comeco (sem musica), musica a partir de 8.5s, sc_20 no fim
subprocess.run([ffmpeg,"-y","-v","error","-i",str(vid/"sc_19.mp4"),
    "-af",f"adelay=0,volume=5.0,apad=whole_dur={END},atrim=0:{END}",
    "-c:a","pcm_s16le",str(work/"t_audio_intro.wav")],check=True)
subprocess.run([ffmpeg,"-y","-v","error","-i",str(MUSIC),
    "-af",f"loudnorm=I=-14:TP=-1.5:LRA=11,adelay=8500|8500,apad=whole_dur={END},atrim=0:{END}",
    "-c:a","pcm_s16le",str(work/"t_audio_musica.wav")],check=True)
subprocess.run([ffmpeg,"-y","-v","error","-i",str(vid/"sc_20.mp4"),
    "-af",f"adelay=189500|189500,volume=3.0,apad=whole_dur={END},atrim=0:{END}",
    "-c:a","pcm_s16le",str(work/"t_audio_fim.wav")],check=True)
subprocess.run([ffmpeg,"-y","-v","error","-i",str(work/"t_audio_intro.wav"),
    "-i",str(work/"t_audio_musica.wav"),"-i",str(work/"t_audio_fim.wav"),
    "-filter_complex","[0:a][1:a][2:a]amix=inputs=3:normalize=0[m];[m]loudnorm=I=-14:TP=-1.5:LRA=11[out]",
    "-map","[out]","-c:a","pcm_s16le",str(work/"t_audio_final.wav")],check=True)

# 5) CTAs deslocados junto com as cenas (+8.5s) e junta final
plan=json.loads((work/"cta/cta_plan.json").read_text(encoding="utf-8"))
events=plan["events"]
cmd=[ffmpeg,"-y","-v","error","-i",str(work/"troca_video.mp4")]
for e in events:
    name="cta_mid_00.mov" if e["position"]=="middle" else "cta_final.mov"
    cmd += ["-itsoffset",str(e["timeline_start"]+SHIFT),"-i",str(work/"cta"/name)]
cmd += ["-i",str(work/"t_audio_final.wav")]
flt=[]; prev="0:v"
for i,e in enumerate(events,1):
    st=e["timeline_start"]+SHIFT
    flt.append(f"[{prev}][{i}:v]overlay=x={e['x']}:y={e['y']}:enable='between(t,{st},{st+e['duration']})':eof_action=pass[c{i}]")
    prev=f"c{i}"
cmd += ["-filter_complex",";".join(flt),"-map",f"[{prev}]","-map",f"{1+len(events)}:a",
    "-c:v","libx264","-preset","medium","-crf","18","-pix_fmt","yuv420p",
    "-c:a","aac","-b:a","192k","-movflags","+faststart",
    str(out/"frida-luna-astronautas-v2_16x9.mp4")]
r=subprocess.run(cmd,capture_output=True,text=True)
print("final exit:",r.returncode,"|",(r.stderr or "")[-250:],flush=True)
print("VIDEO FINAL:",round(dur(out/"frida-luna-astronautas-v2_16x9.mp4"),2),"s",flush=True)

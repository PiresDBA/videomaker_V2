# -*- coding: utf-8 -*-
"""Monta o musical de Natal a partir da timeline real da música.
- 26 blocos, 184s, crossfade 0.5s hierarquico (grupos <=5)
- musica cheia; fala only sc_01 e sc_20; demais sem audio
- CTAs do motor no meio e no fim
- excecao aprovada: sc_03 e sc_10 usam Ken Burns local de 8s (_derived)
"""
import json, shutil, subprocess, sys
from pathlib import Path
ROOT=Path(r"E:\videos\videomaker_v2")
sys.path.insert(0,str(ROOT))
from core.cta_video_overlay import plan_ctas
proj=ROOT/"projects/frida-luna-natal"
art=proj/"artifacts"; vid=proj/"assets/videos"; out=proj/"output"; work=proj/"work"
out.mkdir(parents=True,exist_ok=True)
seg=work/"blocos"; seg.mkdir(parents=True,exist_ok=True)
ff=ROOT/"bin/ffmpeg.exe"; fp=ROOT/"bin/ffprobe.exe"
FADE=0.5; END=184.0
tl=json.loads((art/"timeline_final.json").read_text(encoding="utf-8"))
blocks=tl["blocks"]

def dur(p):
    return float(subprocess.run([str(fp),"-v","error","-show_entries","format=duration","-of","csv=p=0",str(p)],capture_output=True,text=True).stdout.strip() or 0)

# 1) blocos normalizados, com duracao exata (+0.5s para o xfade seguinte)
files=[]
for i,b in enumerate(blocks):
    src=vid/f"{b['scene_id']}.mp4"
    if not src.exists() or src.stat().st_size<50000:
        derived=vid/"_derived"/f"{b['scene_id']}_kenburns.mp4"
        if derived.exists() and derived.stat().st_size>=50000:
            src=derived
            print(f"bloco {i:02d} {b['scene_id']}: excecao local Ken Burns aprovada",flush=True)
        else:
            raise FileNotFoundError(src)
    # Todo bloco recebe 0,5s de handle, inclusive o ultimo, para que o
    # dissolve antecipado nao encurte a timeline final.
    want=round(b["duration"]+FADE,3)
    sd=dur(src)
    dst=seg/f"b_{i:02d}_{b['scene_id']}.mp4"
    # Nunca congelar o ultimo quadro: se o Veo for mais curto que o bloco,
    # alonga a parte com movimento para cobrir o periodo do crossfade.
    if sd < want:
        ratio=want/sd
        vf=(f"setpts={ratio:.8f}*(PTS-STARTPTS),"
            "scale=1920:1080:flags=lanczos,fps=30,setsar=1")
        mode=f"alongado {ratio:.3f}x"
    else:
        vf=(f"trim=duration={want:.3f},setpts=PTS-STARTPTS,"
            "scale=1920:1080:flags=lanczos,fps=30,setsar=1")
        mode="trimado"
    subprocess.run([ff,"-y","-v","error","-i",str(src),"-t",f"{want:.3f}","-vf",vf,
                    "-an","-c:v","libx264","-preset","veryfast","-crf","20","-pix_fmt","yuv420p",str(dst)],check=True)
    files.append(dst)
    print(f"bloco {i:02d} {b['scene_id']}: {sd:.2f}s -> {dur(dst):.2f}s ({mode})",flush=True)

# 2) xfade hierarquico: nunca mais de 5 inputs por filtro
def xfade_chain(fs,dest):
    if len(fs)==1:
        shutil.copyfile(fs[0],dest); return dur(dest)
    cmd=[ff,"-y","-v","error"]
    for f in fs: cmd += ["-i",str(f)]
    # O dissolve comeca 0,5s ANTES do corte nominal e termina nele.
    # Assim o proximo clipe entra durante o antigo tempo de "handle",
    # sem deixar o quadro final isolado antes da transicao.
    flt=[]; prev="0:v"; acc=dur(fs[0])-(2*FADE)
    for i in range(1,len(fs)):
        lbl=f"v{i}" if i<len(fs)-1 else "vout"
        flt.append(f"[{prev}][{i}:v]xfade=transition=fade:duration={FADE}:offset={acc:.3f}[{lbl}]")
        acc += dur(fs[i])-FADE; prev=lbl
    cmd += ["-filter_complex",";".join(flt),"-map","[vout]","-c:v","libx264",
            "-preset","veryfast","-crf","18","-pix_fmt","yuv420p",str(dest)]
    r=subprocess.run(cmd,capture_output=True,text=True)
    if r.returncode: raise RuntimeError(r.stderr[-500:])
    return dur(dest)

# Cadeia unica: cada transicao comeca 0,5s antes do corte nominal.
# O handle extra de todos os blocos (inclusive o ultimo) compensa exatamente
# essa antecipacao e mantem a duracao final em 184s.
video=work/"xf_final.mp4"
d=xfade_chain(files,video)
print(f"xfade cadeia unica: {len(files)} blocos -> {d:.2f}s",flush=True)
print("VIDEO BASE:",round(dur(video),2),"s",flush=True)
if abs(dur(video)-END)>0.05:
    raise RuntimeError(f"Timeline visual incorreta: {dur(video):.3f}s != {END:.3f}s")

# 3) audio: musica + fala do sc_01 em 0 + fala do sc_20 em 176
music=proj/"public/assets/music/musica_treno_do_coracao.wav"
subprocess.run([ff,"-y","-v","error","-i",str(music),
    "-af",f"loudnorm=I=-14:TP=-1.5:LRA=11,apad=whole_dur={END},atrim=0:{END}",
    "-c:a","pcm_s16le",str(work/"aud_musica.wav")],check=True)
subprocess.run([ff,"-y","-v","error","-i",str(vid/"sc_01.mp4"),
    "-af",f"volume=2.0,apad=whole_dur={END},atrim=0:{END}",
    "-c:a","pcm_s16le",str(work/"aud_intro.wav")],check=True)
subprocess.run([ff,"-y","-v","error","-i",str(vid/"sc_20.mp4"),
    "-af","adelay=176000|176000,volume=2.5",
    "-c:a","pcm_s16le",str(work/"aud_fim.wav")],check=True)
subprocess.run([ff,"-y","-v","error","-i",str(work/"aud_musica.wav"),
    "-i",str(work/"aud_intro.wav"),"-i",str(work/"aud_fim.wav"),
    "-filter_complex","[0:a][1:a][2:a]amix=inputs=3:normalize=0[m];[m]loudnorm=I=-14:TP=-1.5:LRA=11[out]",
    "-map","[out]","-c:a","pcm_s16le",str(work/"aud_final.wav")],check=True)

# 4) CTAs do motor + junta final
cta=plan_ctas(proj,END,blocks)
events=(json.loads((work/"cta/cta_plan.json").read_text(encoding="utf-8"))["events"] if cta.get("enabled") else [])
cmd=[ff,"-y","-v","error","-i",str(video)]
for e in events:
    name="cta_mid_00.mov" if e["position"]=="middle" else "cta_final.mov"
    cmd += ["-itsoffset",str(e["timeline_start"]),"-i",str(work/"cta"/name)]
cmd += ["-i",str(work/"aud_final.wav")]
flt=[]; prev="0:v"
for i,e in enumerate(events,1):
    st=e["timeline_start"]
    flt.append(f"[{prev}][{i}:v]overlay=x={e['x']}:y={e['y']}:enable='between(t,{st},{st+e['duration']})':eof_action=pass[c{i}]")
    prev=f"c{i}"
if flt:
    cmd += ["-filter_complex",";".join(flt),"-map",f"[{prev}]"]
else:
    cmd += ["-map","0:v:0"]
cmd += ["-map",f"{1+len(events)}:a:0",
    "-c:v","libx264","-preset","medium","-crf","18","-pix_fmt","yuv420p",
    "-c:a","aac","-b:a","192k","-movflags","+faststart",str(out/"frida-luna-natal_16x9.mp4")]
r=subprocess.run(cmd,capture_output=True,text=True)
if r.returncode:
    raise RuntimeError((r.stderr or "")[-1200:])
final_path=out/"frida-luna-natal_16x9.mp4"
if not final_path.exists() or final_path.stat().st_size<100000:
    raise RuntimeError("Montagem final nao produziu um MP4 valido")
print("final exit:",r.returncode,"|",(r.stderr or "")[-250:],flush=True)
print("VIDEO FINAL:",round(dur(final_path),2),"s",flush=True)

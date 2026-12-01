# -*- coding: utf-8 -*-
"""Troca abertura/despedida do musical de praia sem misturar áudio sobre elas."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
PROJ = ROOT / "projects/frida-luna-praia-musical"
FF = ROOT / "bin/ffmpeg.exe"
FP = ROOT / "bin/ffprobe.exe"
WORK = PROJ / "work"
OUT = PROJ / "output"
FADE = 1.0
INTRO = PROJ / "source_videos/01_sc_01welcome_.mp4"
OUTRO = PROJ / "source_videos/20_sc_25goodbye.mp4"
BODY = WORK / "body_musical_720.mp4"
MUSIC = PROJ / "public/assets/music/musica_praia_frida_luna.mp4"
FINAL = OUT / "frida-luna-praia-musical_16x9.mp4"


def run(command, timeout=7200):
    result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    if result.returncode:
        raise RuntimeError((result.stderr or result.stdout or "FFmpeg falhou")[-1600:])
    return result


def duration(path):
    return float(run([str(FP), "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)], timeout=60).stdout.strip() or 0)


def normalize_video(source, output):
    vf = "scale=1280:720:force_original_aspect_ratio=decrease:flags=lanczos,pad=1280:720:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1,fps=30,settb=AVTB,format=yuv420p,setpts=PTS-STARTPTS"
    run([str(FF), "-y", "-v", "error", "-i", str(source), "-t", f"{duration(source):.3f}", "-an", "-vf", vf,
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", str(output)])


def xfade_three(intro, body, outro, output, durations):
    command = [str(FF), "-y", "-v", "error", "-filter_complex_threads", "2",
               "-i", str(intro), "-i", str(body), "-i", str(outro)]
    d0, d1, d2 = durations
    offset1 = d0 - FADE
    offset2 = offset1 + d1 - FADE
    filters = (
        f"[0:v][1:v]xfade=transition=fade:duration={FADE:.3f}:offset={offset1:.3f}[v1];"
        f"[v1][2:v]xfade=transition=fade:duration={FADE:.3f}:offset={offset2:.3f}[vout]"
    )
    command += ["-filter_complex", filters, "-map", "[vout]", "-an",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", str(output)]
    run(command)


if not BODY.exists():
    raise FileNotFoundError(BODY)
intro_n = WORK / "intro_correta_720.mp4"
outro_n = WORK / "outro_correta_720.mp4"
normalize_video(INTRO, intro_n)
normalize_video(OUTRO, outro_n)
intro_dur, body_dur, outro_dur = duration(intro_n), duration(BODY), duration(outro_n)
full = WORK / "video_completo_corrigido_720.mp4"
xfade_three(intro_n, BODY, outro_n, full, [intro_dur, body_dur, outro_dur])
total = intro_dur + body_dur + outro_dur - 2 * FADE
if abs(duration(full) - total) > 0.08:
    raise RuntimeError(f"Duração visual incorreta: {duration(full):.3f}s != {total:.3f}s")

# Áudio sem sobreposição: boas-vinda termina antes da música; a música termina
# exatamente quando o goodbye/CTA começa. Nenhum som extra entra na abertura ou saída.
music_body_dur = total - intro_dur - outro_dur
music_wav = WORK / "musica_corpo_sem_overlap.wav"
intro_wav = WORK / "intro_correta_audio.wav"
outro_wav = WORK / "outro_correto_audio.wav"
run([str(FF), "-y", "-v", "error", "-i", str(MUSIC), "-vn",
     "-af", f"aresample=48000,loudnorm=I=-14:TP=-2.0:LRA=11,atrim=0:{music_body_dur:.3f}",
     "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", str(music_wav)])
run([str(FF), "-y", "-v", "error", "-i", str(INTRO), "-vn", "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", str(intro_wav)])
run([str(FF), "-y", "-v", "error", "-i", str(OUTRO), "-vn", "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", str(outro_wav)])
outro_start = intro_dur + music_body_dur
filters = [
    f"[1:a]atrim=0:{intro_dur:.3f},asetpts=PTS-STARTPTS[intro]",
    f"[2:a]atrim=0:{music_body_dur:.3f},asetpts=PTS-STARTPTS,adelay={int(round(intro_dur*1000))}|{int(round(intro_dur*1000))}[music]",
    f"[3:a]atrim=0:{outro_dur:.3f},asetpts=PTS-STARTPTS,adelay={int(round(outro_start*1000))}|{int(round(outro_start*1000))}[outro]",
    f"[intro][music][outro]amix=inputs=3:duration=longest:normalize=0,apad=whole_dur={total:.3f},atrim=0:{total:.3f},loudnorm=I=-14:TP=-2.0:LRA=11[aout]",
]
archive = OUT / "_archive"
archive.mkdir(parents=True, exist_ok=True)
previous = archive / "frida-luna-praia-musical_antes_intro_outro_corretos.mp4"
if FINAL.exists() and not previous.exists():
    shutil.copy2(FINAL, previous)
run([str(FF), "-y", "-v", "error", "-i", str(full), "-i", str(intro_wav), "-i", str(music_wav), "-i", str(outro_wav),
     "-filter_complex_threads", "2", "-filter_complex", ";".join(filters), "-map", "0:v:0", "-map", "[aout]",
     "-vf", "scale=1920:1080:flags=lanczos,fps=30,setsar=1", "-t", f"{total:.3f}",
     "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
     "-c:a", "aac", "-ar", "48000", "-b:a", "192k", "-movflags", "+faststart", str(FINAL)])

playlist_path = PROJ / "playlist_visual.json"
playlist = json.loads(playlist_path.read_text(encoding="utf-8"))
playlist["intro"] = {"path": str(INTRO), "duration": intro_dur, "audio": "original", "outside_music": True}
playlist["outro"] = {"path": str(OUTRO), "duration": outro_dur, "audio": "original", "outside_music": True, "cta": "built-in like/inscreva/YouTube"}
playlist["planned_total_seconds"] = round(total, 3)
playlist["audio_overlap"] = False
playlist["music_body_duration_seconds"] = round(music_body_dur, 3)
playlist_path.write_text(json.dumps(playlist, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({"output": str(FINAL), "duration": duration(FINAL), "intro_duration": intro_dur,
                  "body_duration": body_dur, "outro_duration": outro_dur, "music_body_duration": music_body_dur,
                  "audio_overlap": False}, ensure_ascii=False, indent=2))

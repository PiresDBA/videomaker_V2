# -*- coding: utf-8 -*-
"""Monta o musical do campeonato v2: CTA-BOM_DIA (welcome) + 25+ videos + musica inteira + CTA-Final."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROJ = ROOT / "projects/o-campeonato-de-caes-mais-maluco-do-mundo"
FF = Path(r"D:\Utilitarios\ffmpeg7\bin\ffmpeg.exe")
FP = Path(r"D:\Utilitarios\ffmpeg7\bin\ffprobe.exe")
WORK = PROJ / "work/musical_campeonato_v2"
SEG = WORK / "segments"
WORK.mkdir(parents=True, exist_ok=True)
SEG.mkdir(parents=True, exist_ok=True)
OUT = PROJ / "output"
OUT.mkdir(parents=True, exist_ok=True)

VIDEOS = PROJ / "assets/videos"
MUSIC = PROJ / "assets/audio/Campeonato_das_Patinhas.wav"
CTA_BOMDIA = VIDEOS / "CTA-BOM_DIA.mp4"
CTA_FINAL = VIDEOS / "CTA-Final.mp4"
FADE = 1.0
CLIP_DUR = 8.0


def run(command, timeout=7200):
    result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    if result.returncode:
        raise RuntimeError((result.stderr or result.stdout or "FFmpeg falhou")[-1600:])
    return result


def duration(path):
    return float(run([str(FP), "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)], timeout=60).stdout.strip() or 0)


def normalize_video(source, output, dur=None):
    t = f"-t {dur:.3f} " if dur else ""
    vf = "scale=1280:720:force_original_aspect_ratio=decrease:flags=lanczos,pad=1280:720:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1,fps=30,settb=AVTB,format=yuv420p,setpts=PTS-STARTPTS"
    cmd = [str(FF), "-y", "-v", "error", "-i", str(source)]
    if dur:
        cmd += ["-t", f"{dur:.3f}"]
    cmd += ["-an", "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", str(output)]
    run(cmd, timeout=300)


def xfade_chain(inputs, output, durations):
    command = [str(FF), "-y", "-v", "error", "-filter_complex_threads", "2"]
    for path in inputs:
        command += ["-i", str(path)]
    filters = []
    previous = "0:v"
    offset = durations[0] - FADE
    for index in range(1, len(inputs)):
        label = f"v{index}" if index < len(inputs) - 1 else "vout"
        filters.append(f"[{previous}][{index}:v]xfade=transition=fade:duration={FADE:.3f}:offset={offset:.3f}[{label}]")
        offset += durations[index] - FADE
        previous = label
    command += ["-filter_complex", ";".join(filters), "-map", "[vout]", "-an",
                "-c:v", "h264_nvenc", "-preset", "p7", "-cq", "21", "-maxrate", "8M", "-pix_fmt", "yuv420p", str(output)]
    run(command, timeout=7200)


def main():
    music_dur = duration(MUSIC)
    print(f"MUSIC: {music_dur:.3f}s", flush=True)

    # 1. Intro (CTA-BOM_DIA) normalizado
    intro = SEG / "intro_720.mp4"
    if not intro.exists():
        normalize_video(CTA_BOMDIA, intro, dur=duration(CTA_BOMDIA))
    intro_dur = duration(intro)
    print(f"intro: {intro_dur:.3f}s", flush=True)

    # 2. Body: todos os 25 videos + repetir sc_01 para cobrir a musica
    body_videos = [VIDEOS / f"sc_{i:02d}.mp4" for i in range(1, 26)]
    # Calcula quantos clips precisamos para cobrir music_dur
    # N clips: dur = N*CLIP_DUR - (N-1)*FADE = CLIP_DUR + (N-1)*(CLIP_DUR-FADE)
    needed = int((music_dur - CLIP_DUR) / (CLIP_DUR - FADE)) + 1
    print(f"clips necessarios para {music_dur:.1f}s: {needed}", flush=True)
    # Repete sc_01 (ou sc_25) ate atingir needed
    while len(body_videos) < needed:
        body_videos.append(VIDEOS / "sc_01.mp4")
    body_videos = body_videos[:needed]
    print(f"body videos: {len(body_videos)}", flush=True)

    normalized = []
    for i, v in enumerate(body_videos, 1):
        out = SEG / f"body_{i:02d}.mp4"
        if not out.exists():
            normalize_video(v, out)
        normalized.append(out)
        if i % 5 == 0 or i == len(body_videos):
            print(f"  normalizados: {i}/{len(body_videos)}", flush=True)

    body_video = WORK / "body_720.mp4"
    durations = [CLIP_DUR] * len(normalized)
    body_dur = sum(durations) - (len(durations) - 1) * FADE
    print(f"body_dur: {body_dur:.3f}s", flush=True)
    if not body_video.exists() or abs(duration(body_video) - body_dur) > 0.5:
        print("Renderizando corpo (xfade)...", flush=True)
        xfade_chain(normalized, body_video, durations)
    bd = duration(body_video)
    print(f"body real: {bd:.3f}s", flush=True)

    # 3. Hold/crossfade 5s: ultima frame do body -> primeira frame do CTA-BOM_DIA
    hold = SEG / "hold_720.mp4"
    if not hold.exists():
        # extrai ultima frame do body e primeira frame do intro
        last_frame = SEG / "last_frame.jpg"
        first_frame = SEG / "first_frame.jpg"
        run([str(FF), "-y", "-v", "error", "-sseof", "-1", "-i", str(body_video), "-frames:v", "1", str(last_frame)], timeout=60)
        run([str(FF), "-y", "-v", "error", "-i", str(intro), "-frames:v", "1", str(first_frame)], timeout=60)
        # crossfade 5s
        run([str(FF), "-y", "-v", "error",
             "-loop", "1", "-t", "5", "-i", str(last_frame),
             "-loop", "1", "-t", "5", "-i", str(first_frame),
             "-filter_complex", "[0][1]xfade=transition=fade:duration=5:offset=0,format=yuv420p",
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
             "-t", "5", str(hold)], timeout=120)
    hold_dur = duration(hold)
    print(f"hold: {hold_dur:.3f}s", flush=True)

    # 4. CTA-Final normalizado
    cta_final = SEG / "cta_final_720.mp4"
    if not cta_final.exists():
        normalize_video(CTA_FINAL, cta_final, dur=duration(CTA_FINAL))
    cta_dur = duration(cta_final)
    print(f"cta_final: {cta_dur:.3f}s", flush=True)

    # 5. Encadeia: intro -> body -> hold -> cta_final (xfade 1s)
    full_video = WORK / "full_musical_720.mp4"
    if not full_video.exists():
        print("Renderizando full (intro+body+hold+cta)...", flush=True)
        xfade_chain([intro, body_video, hold, cta_final], full_video, [intro_dur, bd, hold_dur, cta_dur])
    full_dur = duration(full_video)
    print(f"full real: {full_dur:.3f}s", flush=True)

    # 6. Audio: intro (CTA-BOM_DIA audio) + music (body) + CTA-Final audio
    intro_wav = WORK / "intro_audio.wav"
    outro_wav = WORK / "cta_final_audio.wav"
    run([str(FF), "-y", "-v", "error", "-i", str(CTA_BOMDIA), "-vn", "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", str(intro_wav)], timeout=120)
    run([str(FF), "-y", "-v", "error", "-i", str(CTA_FINAL), "-vn", "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", str(outro_wav)], timeout=120)
    music_wav = WORK / "musica_normalizada.wav"
    body_start = intro_dur - FADE
    cta_start = body_start + bd - FADE + hold_dur - FADE
    total_dur = body_start + bd + hold_dur + cta_dur - 3 * FADE
    print(f"total_dur: {total_dur:.3f}s", flush=True)
    run([str(FF), "-y", "-v", "error", "-i", str(MUSIC), "-vn",
         "-af", f"aresample=48000,loudnorm=I=-14:TP=-1.5:LRA=11,apad=whole_dur={bd:.3f},atrim=0:{bd:.3f}",
         "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", str(music_wav)], timeout=600)

    filters = [
        f"[1:a]atrim=0:{intro_dur:.3f},asetpts=PTS-STARTPTS,afade=t=out:st={intro_dur-FADE:.3f}:d={FADE:.3f}[intro]",
        f"[2:a]atrim=0:{bd:.3f},asetpts=PTS-STARTPTS,afade=t=in:st=0:d={FADE:.3f},afade=t=out:st={bd-FADE:.3f}:d={FADE:.3f},adelay={int(round(body_start*1000))}|{int(round(body_start*1000))}[music]",
        f"[3:a]atrim=0:{cta_dur:.3f},asetpts=PTS-STARTPTS,afade=t=in:st=0:d={FADE:.3f},adelay={int(round(cta_start*1000))}|{int(round(cta_start*1000))}[cta]",
        f"[intro][music][cta]amix=inputs=3:duration=longest:normalize=0,apad=whole_dur={total_dur:.3f},atrim=0:{total_dur:.3f},loudnorm=I=-14:TP=-2.0:LRA=11[aout]",
    ]
    final = OUT / "o-campeonato-de-caes-mais-maluco-do-mundo_musical_16x9.mp4"
    run([str(FF), "-y", "-v", "error", "-i", str(full_video), "-i", str(intro_wav), "-i", str(music_wav), "-i", str(outro_wav),
         "-filter_complex_threads", "2", "-filter_complex", ";".join(filters), "-map", "0:v:0", "-map", "[aout]",
         "-vf", "scale=1920:1080:flags=lanczos,fps=30,setsar=1", "-t", f"{total_dur:.3f}",
         "-c:v", "h264_nvenc", "-preset", "p7", "-cq", "21", "-maxrate", "8M", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-ar", "48000", "-b:a", "192k", "-movflags", "+faststart", str(final)], timeout=7200)

    probe = json.loads(run([str(FP), "-v", "error", "-show_entries", "format=duration,size:stream=codec_type,width,height,r_frame_rate,sample_rate,channels", "-of", "json", str(final)], timeout=60).stdout)
    video = next(s for s in probe["streams"] if s["codec_type"] == "video")
    audio = next(s for s in probe["streams"] if s["codec_type"] == "audio")
    print(json.dumps({"output": str(final), "duration": float(probe["format"]["duration"]), "bytes": final.stat().st_size,
                      "video": video, "audio": audio}, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()

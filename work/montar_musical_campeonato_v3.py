# -*- coding: utf-8 -*-
"""Monta o musical do campeonato v3: CTA-BOM_DIA + todos os videos (musica inteira) + CTA-Final."""
import json
import math
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROJ = ROOT / "projects/o-campeonato-de-caes-mais-maluco-do-mundo"
FF = Path(r"D:\Utilitarios\ffmpeg7\bin\ffmpeg.exe")
FP = Path(r"D:\Utilitarios\ffmpeg7\bin\ffprobe.exe")
WORK = PROJ / "work/musical_campeonato_v3"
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


def run(command, timeout=7200):
    result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    if result.returncode:
        raise RuntimeError((result.stderr or result.stdout or "FFmpeg falhou")[-1600:])
    return result


def duration(path):
    return float(run([str(FP), "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)], timeout=60).stdout.strip() or 0)


def normalize_video(source, output):
    vf = "scale=1280:720:force_original_aspect_ratio=decrease:flags=lanczos,pad=1280:720:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1,fps=30,settb=1/15360,format=yuv420p,setpts=PTS-STARTPTS"
    run([str(FF), "-y", "-v", "error", "-i", str(source), "-an", "-vf", vf,
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", str(output)], timeout=300)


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

    # 1. Intro (CTA-BOM_DIA)
    intro = SEG / "intro_720.mp4"
    if not intro.exists():
        normalize_video(CTA_BOMDIA, intro)
    intro_dur = duration(intro)
    print(f"intro: {intro_dur:.3f}s", flush=True)

    # 2. Body: todos os 25 videos (duração real ~7.93s cada) + repetir para cobrir a musica
    base_videos = [VIDEOS / f"sc_{i:02d}.mp4" for i in range(1, 26)]
    clip_dur = duration(base_videos[0])  # 7.93
    # quantos clips para cobrir music_dur?
    needed = math.ceil((music_dur - clip_dur) / (clip_dur - FADE)) + 1
    print(f"clips necessarios para {music_dur:.1f}s: {needed} (de {len(base_videos)} disponiveis)", flush=True)
    body_videos = list(base_videos)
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
    durations = [duration(n) for n in normalized]
    body_dur = sum(durations) - (len(durations) - 1) * FADE
    print(f"body_dur: {body_dur:.3f}s", flush=True)
    if not body_video.exists() or abs(duration(body_video) - body_dur) > 0.5:
        print("Renderizando corpo (xfade)...", flush=True)
        xfade_chain(normalized, body_video, durations)
    bd = duration(body_video)
    print(f"body real: {bd:.3f}s", flush=True)

    # 3. Hold/crossfade 5s: REMOVIDO. Crossfade direto body -> CTA-Final (5s) no passo 5.

    # 4. CTA-Final
    cta_final = SEG / "cta_final_720.mp4"
    if not cta_final.exists():
        normalize_video(CTA_FINAL, cta_final)
    cta_dur = duration(cta_final)
    print(f"cta_final: {cta_dur:.3f}s", flush=True)

    # 5. Encadeia: intro -> body (1s) -> cta_final (5s crossfade)
    full_video = WORK / "full_musical_720.mp4"
    if not full_video.exists():
        print("Renderizando full (intro+body+cta, crossfade 5s no fim)...", flush=True)
        # Step 1: intro + body (1s fade)
        step1 = WORK / "step1_720.mp4"
        if not step1.exists():
            xfade_chain([intro, body_video], step1, [intro_dur, bd])
        # Step 2: step1 + cta_final (5s fade)
        command = [str(FF), "-y", "-v", "error", "-filter_complex_threads", "2",
                   "-i", str(step1), "-i", str(cta_final)]
        offset = duration(step1) - 5.0
        filters = [f"[0:v][1:v]xfade=transition=fade:duration=5.0:offset={offset:.3f}[vout]"]
        command += ["-filter_complex", ";".join(filters), "-map", "[vout]", "-an",
                    "-c:v", "h264_nvenc", "-preset", "p7", "-cq", "21", "-maxrate", "8M", "-pix_fmt", "yuv420p", str(full_video)]
        run(command, timeout=7200)
    full_dur = duration(full_video)
    print(f"full real: {full_dur:.3f}s", flush=True)

    # 6. Audio
    intro_wav = WORK / "intro_audio.wav"
    cta_wav = WORK / "cta_final_audio.wav"
    run([str(FF), "-y", "-v", "error", "-i", str(CTA_BOMDIA), "-vn", "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", str(intro_wav)], timeout=120)
    run([str(FF), "-y", "-v", "error", "-i", str(CTA_FINAL), "-vn", "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", str(cta_wav)], timeout=120)
    music_wav = WORK / "musica_normalizada.wav"
    body_start = intro_dur - FADE
    cta_start = body_start + bd - FADE + hold_dur - FADE
    total_dur = body_start + bd + hold_dur + cta_dur - 3 * FADE
    print(f"total_dur: {total_dur:.3f}s (music: {music_dur:.3f}s)", flush=True)
    run([str(FF), "-y", "-v", "error", "-i", str(MUSIC), "-vn",
         "-af", f"aresample=48000,loudnorm=I=-14:TP=-1.5:LRA=11,atrim=0:{music_dur:.3f},afade=t=out:st={music_dur-4.8:.3f}:d=4.8",
         "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", str(music_wav)], timeout=600)

    filters = [
        f"[1:a]atrim=0:{intro_dur:.3f},asetpts=PTS-STARTPTS,afade=t=out:st={intro_dur-FADE:.3f}:d={FADE:.3f}[intro]",
        f"[2:a]atrim=0:{music_dur:.3f},asetpts=PTS-STARTPTS,afade=t=in:st=0:d={FADE:.3f},adelay={int(round(body_start*1000))}|{int(round(body_start*1000))}[music]",
        f"[3:a]atrim=0:{cta_dur:.3f},asetpts=PTS-STARTPTS,afade=t=in:st=0:d={FADE:.3f},adelay={int(round(cta_start*1000))}|{int(round(cta_start*1000))}[cta]",
        f"[intro][music][cta]amix=inputs=3:duration=longest:normalize=0,apad=whole_dur={total_dur:.3f},atrim=0:{total_dur:.3f},loudnorm=I=-14:TP=-2.0:LRA=11[aout]",
    ]
    final = OUT / "o-campeonato-de-caes-mais-maluco-do-mundo_musical_16x9.mp4"
    run([str(FF), "-y", "-v", "error", "-i", str(full_video), "-i", str(intro_wav), "-i", str(music_wav), "-i", str(cta_wav),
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

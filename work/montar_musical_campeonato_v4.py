# -*- coding: utf-8 -*-
"""Monta o musical do campeonato v4: total 3:00, CTA-BOM_DIA + videos + musica (fade) + crossfade 5s + CTA-com-som (ultimos 10s) + CTA-sem-som a cada 1 min."""
import json
import math
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROJ = ROOT / "projects/o-campeonato-de-caes-mais-maluco-do-mundo"
FF = Path(r"D:\Utilitarios\ffmpeg7\bin\ffmpeg.exe")
FP = Path(r"D:\Utilitarios\ffmpeg7\bin\ffprobe.exe")
WORK = PROJ / "work/musical_campeonato_v4"
SEG = WORK / "segments"
WORK.mkdir(parents=True, exist_ok=True)
SEG.mkdir(parents=True, exist_ok=True)
OUT = PROJ / "output"
OUT.mkdir(parents=True, exist_ok=True)

VIDEOS = PROJ / "assets/videos"
MUSIC = PROJ / "assets/audio/Campeonato_das_Patinhas.wav"
CTA_BOMDIA = VIDEOS / "CTA-BOM_DIA.mp4"
CTA_FINAL = VIDEOS / "CTA-Final.mp4"
CTA_COMSOM = ROOT / "assets/reference/overlays/like-com-som.mp4"
CTA_SEMSOM = ROOT / "assets/reference/overlays/like-sem-som.mp4"
FADE = 1.0
TOTAL_TARGET = 180.0  # 3:00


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
    cta_bomdia_dur = duration(CTA_BOMDIA)
    cta_final_dur = duration(CTA_FINAL)  # ~4.96
    cta_comsom_dur = duration(CTA_COMSOM)  # 10.0
    print(f"MUSIC: {music_dur:.3f}s | CTA-BOMDIA: {cta_bomdia_dur:.3f}s | CTA-FINAL: {cta_final_dur:.3f}s | CTA-COMSOM: {cta_comsom_dur:.3f}s", flush=True)

    # Estrutura: intro -> body -> crossfade 5s -> CTA (ultimos 10s)
    # CTA-com-som toca nos ultimos 10s
    cta_dur = 10.0
    crossfade = 5.0
    intro_dur = cta_bomdia_dur
    # body ends when crossfade starts
    body_end = TOTAL_TARGET - cta_dur - crossfade + FADE  # crossfade overlaps
    # body_start = intro_dur - FADE
    body_start = intro_dur - FADE
    body_dur = body_end - body_start + FADE  # body duration (with xfade)
    print(f"body_dur target: {body_dur:.3f}s (start={body_start:.3f}, end={body_end:.3f})", flush=True)

    clip_dur = duration(VIDEOS / "sc_01.mp4")  # 7.93
    # N clips: body_dur = N*clip_dur - (N-1)*FADE
    needed = math.ceil((body_dur - clip_dur) / (clip_dur - FADE)) + 1
    print(f"clips necessarios: {needed}", flush=True)

    # 1. Intro (CTA-BOM_DIA)
    intro = SEG / "intro_720.mp4"
    if not intro.exists():
        normalize_video(CTA_BOMDIA, intro)
    intro_dur = duration(intro)
    print(f"intro: {intro_dur:.3f}s", flush=True)

    # 2. Body: sc_01..sc_N (all videos, repeat sc_01 if needed)
    base_videos = [VIDEOS / f"sc_{i:02d}.mp4" for i in range(1, 26)]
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
    print(f"body_dur real: {body_dur:.3f}s", flush=True)
    if not body_video.exists() or abs(duration(body_video) - body_dur) > 0.5:
        print("Renderizando corpo (xfade)...", flush=True)
        # xfade chain
        command = [str(FF), "-y", "-v", "error", "-filter_complex_threads", "2"]
        for path in normalized:
            command += ["-i", str(path)]
        filters = []
        previous = "0:v"
        offset = durations[0] - FADE
        for index in range(1, len(normalized)):
            label = f"v{index}" if index < len(normalized) - 1 else "vout"
            filters.append(f"[{previous}][{index}:v]xfade=transition=fade:duration={FADE:.3f}:offset={offset:.3f}[{label}]")
            offset += durations[index] - FADE
            previous = label
        command += ["-filter_complex", ";".join(filters), "-map", "[vout]", "-an",
                    "-c:v", "h264_nvenc", "-preset", "p7", "-cq", "21", "-maxrate", "8M", "-pix_fmt", "yuv420p", str(body_video)]
        run(command, timeout=7200)
    bd = duration(body_video)
    print(f"body real: {bd:.3f}s", flush=True)

    # 3. Crossfade 5s: body -> CTA-com-som (ultima frame body -> primeira frame CTA-com-som)
    hold = SEG / "hold_720.mp4"
    if not hold.exists():
        last_frame = SEG / "last_frame.jpg"
        first_frame = SEG / "first_frame.jpg"
        run([str(FF), "-y", "-v", "error", "-sseof", "-1", "-i", str(body_video), "-frames:v", "1", str(last_frame)], timeout=60)
        run([str(FF), "-y", "-v", "error", "-i", str(CTA_COMSOM), "-frames:v", "1", str(first_frame)], timeout=60)
        run([str(FF), "-y", "-v", "error",
             "-loop", "1", "-t", "5", "-i", str(last_frame),
             "-loop", "1", "-t", "5", "-i", str(first_frame),
             "-filter_complex", "[0][1]xfade=transition=fade:duration=5:offset=0,format=yuv420p,settb=1/15360",
             "-r", "30", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
             "-t", "5", str(hold)], timeout=120)
    hold_dur = duration(hold)
    print(f"hold: {hold_dur:.3f}s", flush=True)

    # 4. CTA-com-som (ultimos 10s) - usar o clip original
    cta_comsom = SEG / "cta_comsom_720.mp4"
    if not cta_comsom.exists():
        normalize_video(CTA_COMSOM, cta_comsom)
    cta_dur = duration(cta_comsom)
    print(f"cta_comsom: {cta_dur:.3f}s", flush=True)

    # 5. Encadeia: intro -> body (1s) -> hold (5s crossfade) -> cta (1s)
    full_video = WORK / "full_musical_720.mp4"
    if not full_video.exists():
        print("Renderizando full...", flush=True)
        # Step 1: intro + body
        step1 = WORK / "step1_720.mp4"
        if not step1.exists():
            xfade_chain([intro, body_video], step1, [intro_dur, bd])
        # Step 2: step1 + hold (5s fade)
        step2 = WORK / "step2_720.mp4"
        if not step2.exists():
            command = [str(FF), "-y", "-v", "error", "-filter_complex_threads", "2", "-i", str(step1), "-i", str(hold)]
            offset = duration(step1) - 5.0
            filters = [f"[0:v][1:v]xfade=transition=fade:duration=5.0:offset={offset:.3f}[vout]"]
            command += ["-filter_complex", ";".join(filters), "-map", "[vout]", "-an",
                        "-c:v", "h264_nvenc", "-preset", "p7", "-cq", "21", "-maxrate", "8M", "-pix_fmt", "yuv420p", str(step2)]
            run(command, timeout=7200)
        # Step 3: step2 + cta_comsom (1s fade)
        command = [str(FF), "-y", "-v", "error", "-filter_complex_threads", "2", "-i", str(step2), "-i", str(cta_comsom)]
        offset = duration(step2) - FADE
        filters = [f"[0:v][1:v]xfade=transition=fade:duration={FADE:.3f}:offset={offset:.3f}[vout]"]
        command += ["-filter_complex", ";".join(filters), "-map", "[vout]", "-an",
                    "-c:v", "h264_nvenc", "-preset", "p7", "-cq", "21", "-maxrate", "8M", "-pix_fmt", "yuv420p", str(full_video)]
        run(command, timeout=7200)
    full_dur = duration(full_video)
    print(f"full real: {full_dur:.3f}s (target {TOTAL_TARGET}s)", flush=True)

    # 6. Audio
    intro_wav = WORK / "intro_audio.wav"
    cta_wav = WORK / "cta_final_audio.wav"
    run([str(FF), "-y", "-v", "error", "-i", str(CTA_BOMDIA), "-vn", "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", str(intro_wav)], timeout=120)
    run([str(FF), "-y", "-v", "error", "-i", str(CTA_FINAL), "-vn", "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", str(cta_wav)], timeout=120)
    music_wav = WORK / "musica_normalizada.wav"
    body_start = intro_dur - FADE
    # music trimmed to body_dur with fade-out
    run([str(FF), "-y", "-v", "error", "-i", str(MUSIC), "-vn",
         "-af", f"aresample=48000,loudnorm=I=-14:TP=-1.5:LRA=11,atrim=0:{body_dur:.3f},afade=t=out:st={body_dur-4.8:.3f}:d=4.8",
         "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", str(music_wav)], timeout=600)

    # CTA-com-som audio (ultimos 10s)
    cta_comsom_wav = WORK / "cta_comsom_audio.wav"
    run([str(FF), "-y", "-v", "error", "-i", str(CTA_COMSOM), "-vn", "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", str(cta_comsom_wav)], timeout=120)

    cta_start = full_dur - cta_dur
    total_dur = full_dur
    print(f"total_dur: {total_dur:.3f}s (target {TOTAL_TARGET}s)", flush=True)

    filters = [
        f"[1:a]atrim=0:{intro_dur:.3f},asetpts=PTS-STARTPTS,afade=t=out:st={intro_dur-FADE:.3f}:d={FADE:.3f}[intro]",
        f"[2:a]atrim=0:{body_dur:.3f},asetpts=PTS-STARTPTS,afade=t=in:st=0:d={FADE:.3f},adelay={int(round(body_start*1000))}|{int(round(body_start*1000))}[music]",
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

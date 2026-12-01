# -*- coding: utf-8 -*-
"""Monta o musical do campeonato: 25 videos + musica original, NVENC (ffmpeg7)."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROJ = ROOT / "projects/o-campeonato-de-caes-mais-maluco-do-mundo"
FF = Path(r"D:\Utilitarios\ffmpeg7\bin\ffmpeg.exe")
FP = Path(r"D:\Utilitarios\ffmpeg7\bin\ffprobe.exe")
WORK = PROJ / "work/musical_campeonato"
SEG = WORK / "segments"
WORK.mkdir(parents=True, exist_ok=True)
SEG.mkdir(parents=True, exist_ok=True)
OUT = PROJ / "output"
OUT.mkdir(parents=True, exist_ok=True)

MUSIC = PROJ / "assets/audio/Campeonato_das_Patinhas.wav"
VIDEOS = PROJ / "assets/videos"
FADE = 1.0
CLIP_DUR = 8.0


def run(command, timeout=7200):
    result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    if result.returncode:
        raise RuntimeError((result.stderr or result.stdout or "FFmpeg falhou")[-1600:])
    return result


def duration(path):
    return float(run([str(FP), "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)], timeout=60).stdout.strip() or 0)


def normalize_video(source, output):
    vf = "scale=1280:720:force_original_aspect_ratio=decrease:flags=lanczos,pad=1280:720:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1,fps=30,settb=AVTB,format=yuv420p,setpts=PTS-STARTPTS"
    run([str(FF), "-y", "-v", "error", "-i", str(source), "-t", f"{CLIP_DUR:.3f}", "-an", "-vf", vf,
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
    # Seleciona 25 videos (sc_01..sc_25), um por cena
    videos = []
    for i in range(1, 26):
        p = VIDEOS / f"sc_{i:02d}.mp4"
        if not p.exists():
            raise FileNotFoundError(f"Video ausente: {p}")
        videos.append(p)
    print(f"Videos: {len(videos)}", flush=True)

    # Normaliza cada video para 720p
    normalized = []
    for i, v in enumerate(videos, 1):
        out = SEG / f"v{i:02d}.mp4"
        if not out.exists():
            normalize_video(v, out)
        normalized.append(out)
        if i % 5 == 0 or i == len(videos):
            print(f"  normalizados: {i}/{len(videos)}", flush=True)

    # Encadeia com xfade
    body_video = WORK / "body_musical_720.mp4"
    durations = [CLIP_DUR] * len(normalized)
    body_dur = sum(durations) - (len(durations) - 1) * FADE
    print(f"body_dur: {body_dur:.3f}s (music: {duration(MUSIC):.3f}s)", flush=True)
    if not body_video.exists():
        print("Renderizando corpo (xfade)...", flush=True)
        xfade_chain(normalized, body_video, durations)
    else:
        print("Corpo ja renderizado; reaproveitando.", flush=True)
    bd = duration(body_video)
    print(f"body real: {bd:.3f}s", flush=True)

    # Normaliza musica para a duracao do body
    music_wav = WORK / "musica_normalizada.wav"
    target_dur = min(bd, duration(MUSIC))
    run([str(FF), "-y", "-v", "error", "-i", str(MUSIC), "-vn",
         "-af", f"aresample=48000,loudnorm=I=-14:TP=-1.5:LRA=11,apad=whole_dur={target_dur:.3f},atrim=0:{target_dur:.3f}",
         "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", str(music_wav)], timeout=600)

    # Mux: video 720p + musica -> 1080p final com NVENC
    final = OUT / "o-campeonato-de-caes-mais-maluco-do-mundo_musical_16x9.mp4"
    run([str(FF), "-y", "-v", "error", "-i", str(body_video), "-i", str(music_wav),
         "-map", "0:v:0", "-map", "1:a:0",
         "-vf", "scale=1920:1080:flags=lanczos,fps=30,setsar=1",
         "-t", f"{target_dur:.3f}",
         "-c:v", "h264_nvenc", "-preset", "p7", "-cq", "21", "-maxrate", "8M", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-ar", "48000", "-b:a", "192k", "-movflags", "+faststart", str(final)], timeout=7200)

    probe = json.loads(run([str(FP), "-v", "error", "-show_entries", "format=duration,size:stream=codec_type,width,height,r_frame_rate,sample_rate,channels", "-of", "json", str(final)], timeout=60).stdout)
    video = next(s for s in probe["streams"] if s["codec_type"] == "video")
    audio = next(s for s in probe["streams"] if s["codec_type"] == "audio")
    print(json.dumps({"output": str(final), "duration": float(probe["format"]["duration"]), "bytes": final.stat().st_size,
                      "video": video, "audio": audio}, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()

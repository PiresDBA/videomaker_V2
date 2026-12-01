# -*- coding: utf-8 -*-
"""Monta o musical de praia com abertura/despedida fora da música."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
PROJ = ROOT / "projects/frida-luna-praia-musical"
FF = ROOT / "bin/ffmpeg.exe"
FP = ROOT / "bin/ffprobe.exe"
WORK = PROJ / "work"
SEG = WORK / "segments"
SEG.mkdir(parents=True, exist_ok=True)
OUT = PROJ / "output"
OUT.mkdir(parents=True, exist_ok=True)
MANIFEST = json.loads((PROJ / "playlist_visual.json").read_text(encoding="utf-8"))
FADE = float(MANIFEST["crossfade_seconds"])
BODY_DUR = float(MANIFEST["body_duration_seconds"])
TOTAL = float(MANIFEST["planned_total_seconds"])


def run(command, *, timeout=3600):
    result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    if result.returncode:
        raise RuntimeError((result.stderr or result.stdout or "FFmpeg falhou")[-1600:])
    return result


def duration(path):
    value = run([str(FP), "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)], timeout=60).stdout.strip()
    return float(value or 0)


def find_music():
    music_dir = PROJ / "public/assets/music"
    candidates = [p for p in music_dir.iterdir() if p.is_file() and p.suffix.lower() in (".mp3", ".wav", ".m4a", ".mp4", ".webm", ".ogg") and not p.name.startswith(".")]
    if not candidates:
        raise FileNotFoundError("Nenhuma música baixada ainda")
    return sorted(candidates, key=lambda p: (p.suffix.lower() != ".wav", p.name))[0]


def normalize_video(source, output):
    vf = "scale=1280:720:force_original_aspect_ratio=decrease:flags=lanczos,pad=1280:720:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1,fps=30,settb=AVTB,format=yuv420p,setpts=PTS-STARTPTS"
    run([str(FF), "-y", "-v", "error", "-i", str(source), "-t", f"{duration(source):.3f}", "-an", "-vf", vf,
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", str(output)])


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
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", str(output)]
    run(command, timeout=7200)


music = find_music()
print("MÚSICA:", music, flush=True)
normalized_by_index = {}
body_inputs = []
body_durations = []
for row in MANIFEST["body"]:
    index = int(row["source_index"])
    if index not in normalized_by_index:
        normalized = SEG / f"src_{index:02d}.mp4"
        if not normalized.exists():
            normalize_video(Path(row["source_path"]), normalized)
        normalized_by_index[index] = normalized
    body_inputs.append(normalized_by_index[index])
    body_durations.append(float(row["duration"]))

body_video = WORK / "body_musical_720.mp4"
if not body_video.exists() or abs(duration(body_video) - BODY_DUR) > 0.08:
    print(f"Renderizando corpo com {len(body_inputs)} clipes...", flush=True)
    xfade_chain(body_inputs, body_video, body_durations)
else:
    print("Corpo musical já renderizado; reaproveitando.", flush=True)
if abs(duration(body_video) - BODY_DUR) > 0.08:
    raise RuntimeError(f"Corpo musical incorreto: {duration(body_video):.3f}s != {BODY_DUR:.3f}s")

intro = WORK / "intro_720.mp4"
outro = WORK / "outro_720.mp4"
normalize_video(Path(MANIFEST["intro"]["path"]), intro)
normalize_video(Path(MANIFEST["outro"]["path"]), outro)
intro_dur = duration(intro)
outro_dur = duration(outro)
full_video = WORK / "video_completo_720.mp4"
if not full_video.exists() or abs(duration(full_video) - TOTAL) > 0.08:
    print("Renderizando abertura + corpo + despedida...", flush=True)
    xfade_chain([intro, body_video, outro], full_video, [intro_dur, duration(body_video), outro_dur])
else:
    print("Vídeo completo já renderizado; reaproveitando.", flush=True)
if abs(duration(full_video) - TOTAL) > 0.08:
    raise RuntimeError(f"Vídeo completo incorreto: {duration(full_video):.3f}s != {TOTAL:.3f}s")

music_wav = WORK / "musica_normalizada.wav"
run([str(FF), "-y", "-v", "error", "-i", str(music), "-vn",
     "-af", f"aresample=48000,loudnorm=I=-14:TP=-1.5:LRA=11,apad=whole_dur={BODY_DUR:.3f},atrim=0:{BODY_DUR:.3f}",
     "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", str(music_wav)])
intro_wav = WORK / "intro_audio.wav"
outro_wav = WORK / "outro_audio.wav"
run([str(FF), "-y", "-v", "error", "-i", str(MANIFEST["intro"]["path"]), "-vn", "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", str(intro_wav)])
run([str(FF), "-y", "-v", "error", "-i", str(MANIFEST["outro"]["path"]), "-vn", "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", str(outro_wav)])

body_start = intro_dur - FADE
outro_start = body_start + BODY_DUR - FADE
filters = [
    f"[1:a]atrim=0:{intro_dur:.3f},asetpts=PTS-STARTPTS,afade=t=out:st={intro_dur-FADE:.3f}:d={FADE:.3f}[intro]",
    f"[2:a]atrim=0:{BODY_DUR:.3f},asetpts=PTS-STARTPTS,afade=t=in:st=0:d={FADE:.3f},afade=t=out:st={BODY_DUR-FADE:.3f}:d={FADE:.3f},adelay={int(round(body_start*1000))}|{int(round(body_start*1000))}[music]",
    f"[3:a]atrim=0:{outro_dur:.3f},asetpts=PTS-STARTPTS,volume=1.58,afade=t=in:st=0:d={FADE:.3f},adelay={int(round(outro_start*1000))}|{int(round(outro_start*1000))}[outro]",
    f"[intro][music][outro]amix=inputs=3:duration=longest:normalize=0,apad=whole_dur={TOTAL:.3f},atrim=0:{TOTAL:.3f},loudnorm=I=-14:TP=-2.0:LRA=11[aout]",
]
final = OUT / "frida-luna-praia-musical_16x9.mp4"
run([str(FF), "-y", "-v", "error", "-i", str(full_video), "-i", str(intro_wav), "-i", str(music_wav), "-i", str(outro_wav),
     "-filter_complex_threads", "2", "-filter_complex", ";".join(filters), "-map", "0:v:0", "-map", "[aout]",
     "-vf", "scale=1920:1080:flags=lanczos,fps=30,setsar=1", "-t", f"{TOTAL:.3f}",
     "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
     "-c:a", "aac", "-ar", "48000", "-b:a", "192k", "-movflags", "+faststart", str(final)], timeout=7200)

probe = json.loads(run([str(FP), "-v", "error", "-show_entries", "format=duration,size:stream=codec_type,width,height,r_frame_rate,sample_rate,channels", "-of", "json", str(final)], timeout=60).stdout)
video = next(s for s in probe["streams"] if s["codec_type"] == "video")
audio = next(s for s in probe["streams"] if s["codec_type"] == "audio")
if abs(float(probe["format"]["duration"]) - TOTAL) > 0.08 or video["width"] != 1920 or video["height"] != 1080 or not audio:
    raise RuntimeError(f"Validação final falhou: {probe}")
print(json.dumps({"output": str(final), "duration": float(probe["format"]["duration"]), "bytes": final.stat().st_size,
                  "video": video, "audio": audio}, ensure_ascii=False, indent=2), flush=True)

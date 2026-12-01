# -*- coding: utf-8 -*-
"""Reformula o musical de praia: refrão reservado e saída após o fim da música."""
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
SEG = WORK / "segments"
NEW = WORK / "reformulado"
NEW.mkdir(parents=True, exist_ok=True)
OUT = PROJ / "output"
FADE = 1.0
INTRO = PROJ / "source_videos/01_sc_01welcome_.mp4"
OUTRO = PROJ / "source_videos/20_sc_25goodbye.mp4"
MUSIC = PROJ / "public/assets/music/musica_praia_frida_luna.mp4"
FINAL = OUT / "frida-luna-praia-musical_16x9.mp4"


def run(command, timeout=7200):
    result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    if result.returncode:
        raise RuntimeError((result.stderr or result.stdout or "FFmpeg falhou")[-1800:])
    return result


def duration(path):
    return float(run([str(FP), "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)], timeout=60).stdout.strip() or 0)


def normalize_source(index):
    source = SEG / f"src_{index:02d}.mp4"
    if source.exists():
        return source
    inv = json.loads((PROJ / "inventario_videos.json").read_text(encoding="utf-8"))
    original = Path(inv["files"][index - 1]["path"])
    vf = "scale=1280:720:force_original_aspect_ratio=decrease:flags=lanczos,pad=1280:720:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1,fps=30,settb=AVTB,format=yuv420p,setpts=PTS-STARTPTS"
    run([str(FF), "-y", "-v", "error", "-i", str(original), "-an", "-vf", vf,
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", str(source)])
    return source


def render_scaled(index, target, output):
    source = normalize_source(index)
    source_dur = duration(source)
    if source_dur < target:
        ratio = target / source_dur
        vf = f"setpts={ratio:.8f}*(PTS-STARTPTS),scale=1280:720,fps=30,setsar=1,format=yuv420p"
    else:
        vf = f"trim=duration={target:.3f},setpts=PTS-STARTPTS,scale=1280:720,fps=30,setsar=1,format=yuv420p"
    run([str(FF), "-y", "-v", "error", "-i", str(source), "-t", f"{target:.3f}", "-an", "-vf", vf,
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", str(output)])


def render_segment(name, indices, target):
    segment_dir = NEW / name
    segment_dir.mkdir(parents=True, exist_ok=True)
    source_durs = [duration(normalize_source(index)) for index in indices]
    sum_targets = target + FADE * (len(indices) - 1)
    scale = sum_targets / sum(source_durs)
    targets = [value * scale for value in source_durs]
    clips = []
    for position, (index, clip_target) in enumerate(zip(indices, targets), 1):
        clip = segment_dir / f"{position:02d}_src_{index:02d}.mp4"
        render_scaled(index, clip_target, clip)
        clips.append(clip)
    output = segment_dir / "segment.mp4"
    if len(clips) == 1:
        shutil.copy2(clips[0], output)
    else:
        command = [str(FF), "-y", "-v", "error", "-filter_complex_threads", "2"]
        for clip in clips:
            command += ["-i", str(clip)]
        filters = []
        previous = "0:v"
        offset = duration(clips[0]) - FADE
        for index in range(1, len(clips)):
            label = f"v{index}" if index < len(clips) - 1 else "vout"
            filters.append(f"[{previous}][{index}:v]xfade=transition=fade:duration={FADE:.3f}:offset={offset:.3f}[{label}]")
            offset += duration(clips[index]) - FADE
            previous = label
        command += ["-filter_complex", ";".join(filters), "-map", "[vout]", "-an",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", str(output)]
        run(command)
    actual = duration(output)
    if abs(actual - target) > 0.06:
        raise RuntimeError(f"Segmento {name} incorreto: {actual:.3f}s != {target:.3f}s")
    print(f"[SEG] {name}: {len(indices)} clipes -> {actual:.3f}s", flush=True)
    return output


def concat_files(files, output):
    list_file = NEW / f"{output.stem}.txt"
    list_file.write_text("".join(f"file '{str(path.resolve()).replace(chr(39), chr(39)*2)}'\n" for path in files), encoding="utf-8")
    run([str(FF), "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(list_file), "-c", "copy", str(output)])
    list_file.unlink(missing_ok=True)


# Fora do refrão: todos os 16 clipes restantes + 1 repetição curta.
# Dentro do refrão: somente 02_sc_02 -> 09_sc_06 -> 15_sc_26.
segments_spec = [
    ("A_antes_refrao_1", [1, 3, 4, 5, 6, 7, 8, 10, 11, 12, 13], 74.0),
    ("B_refrao_1", [2, 9, 15], 21.79),
    ("C_entre_refrao_1_2", [14, 17, 18], 23.21),
    ("D_refrao_2", [2, 9, 15], 21.79),
    ("E_entre_refrao_2_3", [19, 20], 16.21),
    ("F_refrao_3", [2, 9, 15], 21.79),
    ("G_final_curto", [13], 2.977),
]
segment_files = [render_segment(name, indices, target) for name, indices, target in segments_spec]
body = NEW / "body_musical_reformulado.mp4"
concat_files(segment_files, body)
body_dur = duration(body)
if abs(body_dur - 181.767) > 0.08:
    raise RuntimeError(f"Corpo incorreto: {body_dur:.3f}s")

# Abertura e saída em cortes limpos, sem sobreposição com a música.
intro_n = NEW / "intro_720.mp4"
outro_n = NEW / "outro_720.mp4"
for source, output in ((INTRO, intro_n), (OUTRO, outro_n)):
    vf = "scale=1280:720:force_original_aspect_ratio=decrease:flags=lanczos,pad=1280:720:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1,fps=30,settb=AVTB,format=yuv420p,setpts=PTS-STARTPTS"
    run([str(FF), "-y", "-v", "error", "-i", str(source), "-an", "-vf", vf,
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", str(output)])
full = NEW / "video_completo_reformulado.mp4"
concat_files([intro_n, body, outro_n], full)
intro_dur, outro_dur = duration(intro_n), duration(outro_n)
total = intro_dur + body_dur + outro_dur
if abs(duration(full) - total) > 0.08:
    raise RuntimeError(f"Vídeo completo incorreto: {duration(full):.3f}s != {total:.3f}s")

music_wav = NEW / "musica_inteira.wav"
intro_wav = NEW / "intro_audio.wav"
outro_wav = NEW / "outro_audio.wav"
run([str(FF), "-y", "-v", "error", "-i", str(MUSIC), "-vn",
     "-af", f"aresample=48000,loudnorm=I=-14:TP=-2.0:LRA=11,apad=whole_dur={body_dur:.3f},atrim=0:{body_dur:.3f}",
     "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", str(music_wav)])
run([str(FF), "-y", "-v", "error", "-i", str(INTRO), "-vn", "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", str(intro_wav)])
run([str(FF), "-y", "-v", "error", "-i", str(OUTRO), "-vn", "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", str(outro_wav)])
outro_start = intro_dur + body_dur
filters = [
    f"[1:a]atrim=0:{intro_dur:.3f},asetpts=PTS-STARTPTS[intro]",
    f"[2:a]atrim=0:{body_dur:.3f},asetpts=PTS-STARTPTS,adelay={int(round(intro_dur*1000))}|{int(round(intro_dur*1000))}[music]",
    f"[3:a]atrim=0:{outro_dur:.3f},asetpts=PTS-STARTPTS,adelay={int(round(outro_start*1000))}|{int(round(outro_start*1000))}[outro]",
    f"[intro][music][outro]amix=inputs=3:duration=longest:normalize=0,apad=whole_dur={total:.3f},atrim=0:{total:.3f},loudnorm=I=-14:TP=-2.0:LRA=11[aout]",
]
archive = OUT / "_archive"
archive.mkdir(parents=True, exist_ok=True)
previous = archive / "frida-luna-praia-musical_antes_reformulacao_refrao.mp4"
if FINAL.exists() and not previous.exists():
    shutil.copy2(FINAL, previous)
run([str(FF), "-y", "-v", "error", "-i", str(full), "-i", str(intro_wav), "-i", str(music_wav), "-i", str(outro_wav),
     "-filter_complex_threads", "2", "-filter_complex", ";".join(filters), "-map", "0:v:0", "-map", "[aout]",
     "-vf", "scale=1920:1080:flags=lanczos,fps=30,setsar=1", "-t", f"{total:.3f}",
     "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
     "-c:a", "aac", "-ar", "48000", "-b:a", "192k", "-movflags", "+faststart", str(FINAL)])

playlist_path = PROJ / "playlist_visual.json"
playlist = json.loads(playlist_path.read_text(encoding="utf-8"))
playlist["body_segments"] = [{"name": name, "source_indices": indices, "duration": target} for name, indices, target in segments_spec]
playlist["chorus_sequence"] = [2, 9, 15]
playlist["chorus_final_timeline_starts"] = [82.0, 127.0, 165.0]
playlist["chorus_reserved_only"] = True
playlist["body_duration_seconds"] = round(body_dur, 3)
playlist["planned_total_seconds"] = round(total, 3)
playlist["audio_overlap"] = False
playlist["hard_cut_intro_body"] = True
playlist["hard_cut_body_outro"] = True
playlist["outro_starts_after_music_and_video"] = True
playlist_path.write_text(json.dumps(playlist, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({"output": str(FINAL), "duration": duration(FINAL), "intro": intro_dur, "body": body_dur,
                  "outro": outro_dur, "outro_start": outro_start, "chorus_starts": [82.0, 127.0, 165.0],
                  "hard_cuts": True}, ensure_ascii=False, indent=2))

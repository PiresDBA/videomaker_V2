# -*- coding: utf-8 -*-
"""Aplica crossfade de 5s após a apresentação e marca animada no canto superior direito."""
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
WORK = PROJ / "work/reformulado"
OUT = PROJ / "output"
FINAL = OUT / "frida-luna-praia-musical_16x9.mp4"
INTRO = WORK / "intro_720.mp4"
BODY = WORK / "body_musical_reformulado.mp4"
OUTRO = WORK / "outro_720.mp4"
FADE = 5.0


def run(command, timeout=7200, cwd=None):
    result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, cwd=cwd)
    if result.returncode:
        raise RuntimeError((result.stderr or result.stdout or "FFmpeg falhou")[-1800:])
    return result


def duration(path):
    return float(run([str(FP), "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)], timeout=60).stdout.strip() or 0)


def ass_time(seconds):
    seconds = max(0.0, seconds)
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    cs = min(99, int(round((seconds - int(seconds)) * 100)))
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def build_brand_ass(total):
    colors = ["&H002E8BFF", "&H0000C8FF", "&H0000FFFF", "&H0038E86B", "&H00FFD84A", "&H00825BFF", "&H00FF6BC1", "&H004DCFFF"]
    letters = list("FRIDA&LUNA")
    lines = [
        "[Script Info]",
        "ScriptType: v4.00+",
        "PlayResX: 1920",
        "PlayResY: 1080",
        "WrapStyle: 2",
        "ScaledBorderAndShadow: yes",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        "Style: Brand,Comic Sans MS,64,&H00FFFFFF,&H000000FF,&H00101010,&H80000000,-1,0,0,0,100,100,0,0,1,5,3,7,0,0,0,1",
        "Style: Tag,Comic Sans MS,30,&H00FFFFFF,&H000000FF,&H00101010,&H80000000,-1,0,0,0,100,100,2,0,1,4,2,7,0,0,0,1",
        "Style: Spark,Comic Sans MS,44,&H00FFFF00,&H000000FF,&H00101010,&H80000000,-1,0,0,0,100,100,0,0,1,3,2,7,0,0,0,1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    cycle = 0.0
    while cycle < total:
        for index, letter in enumerate(letters):
            start = cycle + index * 0.035
            end = min(total, start + 3.65)
            if end <= start:
                continue
            x = 1250 + index * 49
            y = 66 + (index % 3) * 3
            color = colors[index % len(colors)]
            tags = (
                r"{\an7\pos(" + f"{x},{y}" + r")\fad(160,220)"
                r"\t(0,260,\fscx116\fscy116)\t(260,520,\fscx100\fscy100)"
                r"\c" + color + r"}" + letter
            )
            lines.append(f"Dialogue: 2,{ass_time(start)},{ass_time(end)},Brand,,0,0,0,,{tags}")
        for spark_index, (x, y, glyph, color) in enumerate((
            (1836, 58, "✦", "&H0000FFFF"),
            (1212, 148, "★", "&H00FF70C8"),
            (1868, 166, "✦", "&H0060FF70"),
        )):
            st = cycle + 0.25 + spark_index * 0.12
            en = min(total, st + 3.25)
            if en <= st:
                continue
            spark = (
                r"{\an7\pos(" + f"{x},{y}" + r")\fad(120,180)"
                r"\t(0,900,\frz160\fscx135\fscy135)\c" + color + "}" + glyph
            )
            lines.append(f"Dialogue: 3,{ass_time(st)},{ass_time(en)},Spark,,0,0,0,,{spark}")
        cycle += 4.0
    path = WORK / "mixa_praia.ass"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


intro_hold = WORK / "intro_hold_5s_720.mp4"
run([str(FF), "-y", "-v", "error", "-i", str(INTRO), "-vf", "tpad=stop_mode=clone:stop_duration=5",
     "-t", f"{duration(INTRO)+FADE:.3f}", "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
     "-pix_fmt", "yuv420p", str(intro_hold)])
transition = WORK / "intro_body_crossfade_5s_720.mp4"
offset = duration(INTRO)
filters = f"[0:v][1:v]xfade=transition=fade:duration={FADE:.3f}:offset={offset:.3f}[vout]"
run([str(FF), "-y", "-v", "error", "-i", str(intro_hold), "-i", str(BODY),
     "-filter_complex", filters, "-map", "[vout]", "-an", "-c:v", "libx264", "-preset", "veryfast",
     "-crf", "18", "-pix_fmt", "yuv420p", str(transition)])
full = WORK / "video_completo_com_marca_720.mp4"
list_file = WORK / "concat_marca.txt"
list_file.write_text(f"file '{transition.resolve()}'\nfile '{OUTRO.resolve()}'\n", encoding="utf-8")
run([str(FF), "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(list_file), "-c", "copy", str(full)])
list_file.unlink(missing_ok=True)
total = duration(full)
brand = build_brand_ass(total)
archive = OUT / "_archive"
archive.mkdir(parents=True, exist_ok=True)
previous = archive / "frida-luna-praia-musical_antes_transicao_marca.mp4"
if FINAL.exists() and not previous.exists():
    shutil.copy2(FINAL, previous)
tmp = OUT / "frida-luna-praia-musical_marca_tmp.mp4"
run([str(FF), "-y", "-v", "error", "-i", str(full), "-i", str(FINAL),
     "-map", "0:v:0", "-map", "1:a:0", "-vf", f"scale=1920:1080:flags=lanczos,fps=30,setsar=1,ass={brand.name}",
     "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
     "-c:a", "copy", "-t", f"{total:.3f}", "-movflags", "+faststart", str(tmp)], cwd=str(WORK))
shutil.move(str(tmp), str(FINAL))
print(json.dumps({"output": str(FINAL), "duration": duration(FINAL), "intro_crossfade_start": offset,
                  "intro_crossfade_end": offset+FADE, "brand": str(brand), "chorus_starts_preserved": [82.0,127.0,165.0],
                  "outro_start": round(offset+FADE+duration(BODY)-FADE,3)}, ensure_ascii=False, indent=2))

# -*- coding: utf-8 -*-
"""Aplica marca pequena e fixa FRIDA/LUNA com estrelas animadas."""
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
CLEAN = WORK / "video_completo_com_marca_720.mp4"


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


def build_ass(total):
    colors = ["&H002E8BFF", "&H0000C8FF", "&H0000FFFF", "&H0038E86B", "&H00FFD84A", "&H00825BFF", "&H00FF6BC1", "&H004DCFFF"]
    lines = [
        "[Script Info]", "ScriptType: v4.00+", "PlayResX: 1920", "PlayResY: 1080",
        "WrapStyle: 2", "ScaledBorderAndShadow: yes", "", "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        "Style: Brand,Comic Sans MS,20,&H00FFFFFF,&H000000FF,&H00101010,&H80000000,-1,0,0,0,100,100,0,0,1,3,1,7,0,0,0,1",
        "Style: Spark,Comic Sans MS,26,&H00FFFF00,&H000000FF,&H00101010,&H80000000,-1,0,0,0,100,100,0,0,1,2,1,7,0,0,0,1",
        "", "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    end = ass_time(total)
    # Caixa translúcida de marca no canto superior direito.
    box = r"{\an7\pos(1738,34)\p1\alpha&H28&\c&H18203A&}m 0 0 l 152 0 152 66 0 66{\p0}"
    lines.append(f"Dialogue: 0,0:00:00.00,{end},Brand,,0,0,0,,{box}")
    # Texto fixo, empilhado e colorido.
    for row, word in enumerate(("FRIDA", "LUNA")):
        for index, letter in enumerate(word):
            x = 1752 + index * 25
            y = 42 + row * 27
            color = colors[(row * 5 + index) % len(colors)]
            text = r"{\an7\pos(" + f"{x},{y}" + r")\c" + color + "}" + letter
            lines.append(f"Dialogue: 2,0:00:00.00,{end},Brand,,0,0,0,,{text}")
    # Somente as estrelas ficam animadas.
    cycle = 0.0
    sparks = ((1712, 48, "✦", "&H0000FFFF"), (1902, 86, "★", "&H00FF70C8"), (1898, 30, "✦", "&H0060FF70"))
    while cycle < total:
        for index, (x, y, glyph, color) in enumerate(sparks):
            st = cycle + index * 0.18
            en = min(total, st + 3.4)
            if en <= st:
                continue
            spark = (
                r"{\an7\pos(" + f"{x},{y}" + r")\fad(120,160)"
                r"\t(0,900,\frz150\fscx125\fscy125)\c" + color + "}" + glyph
            )
            lines.append(f"Dialogue: 3,{ass_time(st)},{ass_time(en)},Spark,,0,0,0,,{spark}")
        cycle += 3.8
    path = WORK / "marca_frida_luna_pequena.ass"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


total = duration(CLEAN)
brand = build_ass(total)
archive = OUT / "_archive"
archive.mkdir(parents=True, exist_ok=True)
previous = archive / "frida-luna-praia-musical_marca_grande.mp4"
if FINAL.exists() and not previous.exists():
    shutil.copy2(FINAL, previous)
tmp = OUT / "frida-luna-praia-musical_marca_pequena_tmp.mp4"
run([str(FF), "-y", "-v", "error", "-i", str(CLEAN), "-i", str(FINAL),
     "-map", "0:v:0", "-map", "1:a:0", "-vf", f"scale=1920:1080:flags=lanczos,fps=30,setsar=1,ass={brand.name}",
     "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
     "-c:a", "copy", "-t", f"{total:.3f}", "-movflags", "+faststart", str(tmp)], cwd=str(WORK))
shutil.move(str(tmp), str(FINAL))
print(json.dumps({"output": str(FINAL), "duration": duration(FINAL), "brand": str(brand),
                  "text": "FRIDA / LUNA", "font_size": 20, "fixed_text": True, "animated_stars": True}, ensure_ascii=False, indent=2))

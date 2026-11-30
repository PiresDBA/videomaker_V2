# -*- coding: utf-8 -*-
"""Marca transparente (Frida / & / Luna) + CTA sem som, renderizando na GPU (NVENC)."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROJ = ROOT / "projects/frida-luna-praia-musical"
FF = Path(r"D:\Utilitarios\ffmpeg7\bin\ffmpeg.exe")
FP = Path(r"D:\Utilitarios\ffmpeg7\bin\ffprobe.exe")
WORK = PROJ / "work/reformulado"
CTA_DIR = PROJ / "work/cta_sem_som_1min"
OUT = PROJ / "output"
FINAL = OUT / "frida-luna-praia-musical_16x9.mp4"
CLEAN = WORK / "video_completo_com_marca_720.mp4"
TOTAL = 194.733
CX = 1815
LINES = (("Frida", 44), ("&", 78), ("Luna", 112))
COLORS = ["&H002E8BFF", "&H0000C8FF", "&H0000FFFF", "&H0038E86B", "&H00FFD84A",
          "&H00825BFF", "&H00FF6BC1", "&H004DCFFF"]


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
    lines = [
        "[Script Info]", "ScriptType: v4.00+", "PlayResX: 1920", "PlayResY: 1080",
        "WrapStyle: 2", "ScaledBorderAndShadow: yes", "", "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        "Style: Mark,Comic Sans MS,26,&H00FFFFFF,&H000000FF,&H00101010,&H00000000,-1,0,0,0,100,100,1,0,1,3,2,5,0,0,0,1",
        "Style: Spark,Comic Sans MS,30,&H00FFFF00,&H000000FF,&H00101010,&H00000000,-1,0,0,0,100,100,0,0,1,2,1,5,0,0,0,1",
        "", "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    end = ass_time(total)
    color_index = 0
    for word, y in LINES:
        parts = []
        for letter in word:
            color = COLORS[color_index % len(COLORS)]
            color_index += 1
            parts.append("{\\c" + color + "}" + letter)
        text = "{\\an5\\pos(" + f"{CX},{y}" + ")}" + "".join(parts)
        lines.append(f"Dialogue: 1,0:00:00.00,{end},Mark,,0,0,0,,{text}")
    sparks = ((1742, 34, "✦", "&H0000FFFF"), (1896, 124, "★", "&H00FF70C8"), (1898, 28, "✦", "&H0060FF70"))
    cycle = 0.0
    while cycle < total:
        for index, (x, y, glyph, color) in enumerate(sparks):
            st = cycle + index * 0.18
            en = min(total, st + 3.4)
            if en <= st:
                continue
            spark = (
                "{\\an5\\pos(" + f"{x},{y}" + ")\\fad(120,160)"
                "\\t(0,900,\\frz150\\fscx125\\fscy125)\\c" + color + "}" + glyph
            )
            lines.append(f"Dialogue: 2,{ass_time(st)},{ass_time(en)},Spark,,0,0,0,,{spark}")
        cycle += 3.8
    path = WORK / "marca_transparente.ass"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


brand = build_ass(TOTAL)
clips = [CTA_DIR / f"cta_sem_som_{s:03d}.mov" for s in (60, 120, 180)]
for clip in clips:
    if not clip.exists():
        raise FileNotFoundError(clip)

tmp = WORK / "final_marca_transparente.mp4"
if tmp.exists():
    tmp.unlink()

command = [str(FF), "-y", "-v", "error", "-i", str(CLEAN), "-i", str(FINAL)]
for start, clip in zip((60, 120, 180), clips):
    command += ["-itsoffset", str(start), "-i", str(clip)]

filters = ["[0:v]scale=1920:1080:flags=lanczos,fps=30,setsar=1,ass=marca_transparente.ass[v0]"]
previous = "v0"
for index, (start, _) in enumerate(zip((60, 120, 180), clips), 2):
    end = start + 4.5
    label = f"v{index - 1}"
    filters.append(
        f"[{previous}][{index}:v]overlay=x=624:y=573:"
        f"enable='between(t,{start},{end})':eof_action=pass[{label}]"
    )
    previous = label

command += [
    "-filter_complex", ";".join(filters), "-map", f"[{previous}]", "-map", "1:a:0",
    "-c:v", "h264_nvenc", "-preset", "p7", "-rc", "vbr", "-cq", "21", "-b:v", "0",
    "-maxrate", "8M", "-bufsize", "16M", "-spatial_aq", "1", "-temporal_aq", "1",
    "-pix_fmt", "yuv420p", "-c:a", "copy", "-t", f"{TOTAL:.3f}",
    "-movflags", "+faststart", str(tmp),
]
run(command, cwd=str(WORK))

new_dur = duration(tmp)
if abs(new_dur - TOTAL) > 0.2:
    raise RuntimeError(f"Duracao errada: {new_dur:.3f}s")

archive = OUT / "_archive"
archive.mkdir(parents=True, exist_ok=True)
previous_file = archive / "frida-luna-praia-musical_marca_caixa_preta.mp4"
if FINAL.exists() and not previous_file.exists():
    shutil.copy2(FINAL, previous_file)
shutil.move(str(tmp), str(FINAL))

print(json.dumps({"output": str(FINAL), "duration": duration(FINAL), "bytes": FINAL.stat().st_size,
                  "brand": {"lines": ["Frida", "&", "Luna"], "centered": True, "box": "transparente",
                            "text_fixed": True, "stars_animated": True, "center_x": CX},
                  "cta_starts": [60, 120, 180], "encoder": "h264_nvenc p7 cq18 (ffmpeg 7.1.1)"},
                 ensure_ascii=False, indent=2))

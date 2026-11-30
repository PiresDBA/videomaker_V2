# -*- coding: utf-8 -*-
"""Folha de contato do master final do videoclipe musical da praia (1 frame a cada ~20s)."""
from pathlib import Path
import subprocess
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(r"E:\videos\videomaker_v2")
PROJ = ROOT / "projects/frida-luna-praia-musical"
MASTER = PROJ / "output/frida-luna-praia-musical_16x9.mp4"
OUT = PROJ / "work/audit_final"
OUT.mkdir(parents=True, exist_ok=True)
FFMPEG = ROOT / "bin/ffmpeg.exe"
FFPROBE = ROOT / "bin/ffprobe.exe"

import json
probe = json.loads(subprocess.run([str(FFPROBE), "-v", "error", "-show_entries", "format=duration",
                                  "-of", "json", str(MASTER)], capture_output=True, text=True, check=True).stdout)
dur = float(probe["format"]["duration"])

cols, tw, th = 4, 480, 270
gap = 4
times = [t for t in [i * 20 for i in range(int(dur // 20) + 1)] if t < dur - 0.5]
tiles = []
for t in times:
    p = OUT / f"master_{int(t):04d}.jpg"
    subprocess.run([str(FFMPEG), "-y", "-v", "error", "-ss", f"{t:.2f}", "-i", str(MASTER),
                    "-frames:v", "1", "-q:v", "3", str(p)], check=True)
    tiles.append((t, Image.open(p).convert("RGB").resize((tw, th), Image.LANCZOS)))

rows = (len(tiles) + cols - 1) // cols
sheet = Image.new("RGB", (cols * (tw + gap) - gap, rows * (th + 30)), (12, 18, 32))
draw = ImageDraw.Draw(sheet)
font = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 16)
for i, (t, im) in enumerate(tiles):
    x = (i % cols) * (tw + gap)
    y = (i // cols) * (th + 30)
    sheet.paste(im, (x, y))
    draw.text((x + 6, y + th + 4), f"{t:6.1f}s", font=font, fill=(255, 240, 120))
    draw.text((x + 70, y + th + 4), f"({int(t//60)}:{int(t%60):02d})", font=font, fill=(180, 200, 255))

out_path = OUT / "contato_master_praia_musical.jpg"
sheet.save(out_path, quality=92)
print("dur:", round(dur, 3), "frames:", len(tiles), "saved:", out_path)

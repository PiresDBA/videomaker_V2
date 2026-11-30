# -*- coding: utf-8 -*-
"""Verifica os Shorts do videoclipe musical:

1) Prova visual (folha de contato 3x3).
2) Prova objetiva de ausencia de avatares: reconstroi o crop vertical esperado do
   master no mesmo instante e compara (PSNR) com o frame do Short. Se houvesse
   palco de avatares nos 30% inferiores, o PSNR despencaria.
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(r"E:\videos\videomaker_v2")
PROJ = ROOT / "projects/frida-luna-praia-musical"
MASTER = PROJ / "output/frida-luna-praia-musical_16x9.mp4"
OUT = PROJ / "work/audit_shorts_musical"
OUT.mkdir(parents=True, exist_ok=True)
FFMPEG = ROOT / "bin/ffmpeg.exe"
MANIFEST = PROJ / "artifacts/shorts_musical_manifest.json"

SHORT_W, SHORT_H = 1080, 1920


def extract(src: Path, t: float, dst: Path, vf: str | None = None) -> Image.Image:
    cmd = [str(FFMPEG), "-y", "-v", "error", "-ss", f"{t:.3f}", "-i", str(src), "-frames:v", "1"]
    if vf:
        cmd += ["-vf", vf]
    cmd.append(str(dst))
    subprocess.run(cmd, check=True)
    return Image.open(dst).convert("RGB")


def psnr(a: np.ndarray, b: np.ndarray) -> float:
    mse = np.mean((a.astype(np.float64) - b.astype(np.float64)) ** 2)
    if mse <= 1e-9:
        return 99.0
    return float(10.0 * np.log10((255.0 ** 2) / mse))


manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
assert manifest["with_avatars"] is False and manifest["musical"] is True

font = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 20)
rows = []
checks = []

for short in manifest["shorts"]:
    path = Path(short["file"])
    st, dur = short["window_start"], short["duration_s"]
    times = [2.5, dur / 2, max(1.0, dur - 2.5)]

    thumbs = []
    for t in times:
        frame = extract(path, t, OUT / f"{short['name']}_{t:.1f}.jpg")
        thumbs.append((t, frame))

    # PSNR contra o crop esperado do master (t = 10s do Short, sem badge de gancho)
    t_check = 10.0
    abs_t = st + t_check
    crop_w_expr = f"ih*{SHORT_W}/{SHORT_H}"
    x_expr = f"(iw-{crop_w_expr})*(0.5+0.22*sin(2*PI*{t_check}/{8}))"
    expected = extract(
        MASTER, abs_t, OUT / f"{short['name']}_expected.jpg",
        vf=f"crop={crop_w_expr}:ih:{x_expr}:0,scale={SHORT_W}:{SHORT_H}:flags=lanczos,setsar=1",
    )
    actual = extract(path, t_check, OUT / f"{short['name']}_actual.jpg")

    a = np.array(actual)[24:, :, :]
    e = np.array(expected)[24:, :, :]
    score = psnr(e, a)

    # Variancia da faixa inferior (video real tem alta variancia; backdrop pastel de avatar, baixa)
    bottom = np.array(actual)[1344:, :, :].astype(np.float64)
    bottom_std = float(bottom.std())

    checks.append({
        "short": short["name"],
        "psnr_vs_expected_crop_db": round(score, 2),
        "bottom_band_std": round(bottom_std, 2),
        "avatar_band_present": score < 18.0,
        "verdict": "SEM AVATARES (crop puro)" if score >= 22.0 else "REVISAR",
    })
    rows.append((short["name"], thumbs))

cols, tile_w, tile_h = 3, 270, 480
sheet = Image.new("RGB", (cols * tile_w, len(rows) * (tile_h + 34)), (12, 18, 32))
draw = ImageDraw.Draw(sheet)
for r, (name, thumbs) in enumerate(rows):
    y0 = r * (tile_h + 34)
    draw.text((8, y0 + 6), f"{name}  ({checks[r]['psnr_vs_expected_crop_db']} dB vs crop esperado)",
              font=font, fill=(255, 255, 255))
    for c, (t, im) in enumerate(thumbs):
        tile = im.resize((tile_w, tile_h), Image.LANCZOS)
        sheet.paste(tile, (c * tile_w, y0 + 34))
        draw.text((c * tile_w + 8, y0 + 34 + tile_h - 26), f"{t:.1f}s", font=font,
                  fill=(255, 240, 120))
sheet_path = OUT / "contato_shorts_musical.jpg"
sheet.save(sheet_path, quality=92)

report = {
    "manifest": str(MANIFEST),
    "with_avatars": False,
    "method": "PSNR entre o frame do Short e o crop vertical reconstruido do master (sem areas de overlay)",
    "checks": checks,
    "contact_sheet": str(sheet_path),
    "all_without_avatars": all(not c["avatar_band_present"] for c in checks),
}
(OUT / "verify_shorts.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(report, ensure_ascii=False, indent=2))

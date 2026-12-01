# -*- coding: utf-8 -*-
"""Verifica os 3 Shorts musicais do Campeonato v6:

1) Prova visual (folha de contato 3x3).
2) Prova objetiva de ausencia de avatares: reconstroi o crop vertical esperado do
   master no mesmo instante e compara (PSNR) com o frame do Short.
3) Audio vivo (volumedetect longe de -91 dB = Short mudo) e 30 fps.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(r"E:\videos\videomaker_v2")
SLUG = "o-campeonato-de-caes-mais-maluco-do-mundo"
PROJ = ROOT / "projects" / SLUG
MASTER = PROJ / "output" / f"{SLUG}_musical_16x9.mp4"
OUT = PROJ / "work/audit_shorts_musical"
OUT.mkdir(parents=True, exist_ok=True)
FFMPEG = Path(r"D:\Utilitarios\ffmpeg7\bin\ffmpeg.exe")
FFPROBE = Path(r"D:\Utilitarios\ffmpeg7\bin\ffprobe.exe")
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


def probe(path: Path) -> dict:
    out = subprocess.run(
        [str(FFPROBE), "-v", "error", "-show_entries",
         "format=duration,size:stream=codec_type,width,height,avg_frame_rate",
         "-of", "json", str(path)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", check=True).stdout
    data = json.loads(out)
    video = next((s for s in data["streams"] if s.get("codec_type") == "video"), {})
    audio = next((s for s in data["streams"] if s.get("codec_type") == "audio"), None)
    return {
        "duration": float(data["format"]["duration"]),
        "width": int(video.get("width") or 0),
        "height": int(video.get("height") or 0),
        "fps": video.get("avg_frame_rate") or "",
        "has_audio": audio is not None,
    }


def volume(path: Path) -> dict:
    log = subprocess.run(
        [str(FFMPEG), "-hide_banner", "-nostats", "-i", str(path), "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
    mean = re.search(r"mean_volume:\s*(-?[\d.]+) dB", log)
    peak = re.search(r"max_volume:\s*(-?[\d.]+) dB", log)
    return {
        "mean_db": float(mean.group(1)) if mean else None,
        "max_db": float(peak.group(1)) if peak else None,
    }


manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
assert manifest["with_avatars"] is False and manifest["musical"] is True

font = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 20)
rows = []
checks = []

for short in manifest["shorts"]:
    path = Path(short["file"])
    info = probe(path)
    vol = volume(path)
    dur = info["duration"]
    st = short["window_start"]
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

    bottom = np.array(actual)[1344:, :, :].astype(np.float64)
    bottom_std = float(bottom.std())

    geometry_ok = (info["width"], info["height"]) == (SHORT_W, SHORT_H) and info["fps"] == "30/1"
    audio_ok = info["has_audio"] and vol["mean_db"] is not None and vol["mean_db"] > -60.0
    duration_ok = abs(dur - short["expected_duration_s"]) < 0.35

    checks.append({
        "short": short["name"],
        "duration_s": round(dur, 3),
        "expected_duration_s": short["expected_duration_s"],
        "duration_ok": duration_ok,
        "resolution": f"{info['width']}x{info['height']}",
        "fps": info["fps"],
        "geometry_ok": geometry_ok,
        "mean_db": vol["mean_db"],
        "max_db": vol["max_db"],
        "audio_ok": audio_ok,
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
    "all_audio_ok": all(c["audio_ok"] for c in checks),
    "all_geometry_ok": all(c["geometry_ok"] and c["duration_ok"] for c in checks),
}
(report_path := OUT / "verify_shorts.json").write_text(
    json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(report, ensure_ascii=False, indent=2))

failures = [c["short"] for c in checks
            if c["avatar_band_present"] or not c["audio_ok"]
            or not c["geometry_ok"] or not c["duration_ok"]]
if failures:
    print("REPROVADO:", failures)
    sys.exit(1)

# -*- coding: utf-8 -*-
"""Reaplica o CTA sem som a cada 60s reaproveitando os clipes ja renderizados."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.cta_video_overlay import cta_reference, render_overlay_clip

PROJ = ROOT / "projects/frida-luna-praia-musical"
FF = ROOT / "bin/ffmpeg.exe"
FP = ROOT / "bin/ffprobe.exe"
FINAL = PROJ / "output/frida-luna-praia-musical_16x9.mp4"
WORK = PROJ / "work/cta_sem_som_1min"
WORK.mkdir(parents=True, exist_ok=True)


def run(command, timeout=10800):
    result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    if result.returncode:
        raise RuntimeError((result.stderr or result.stdout or "FFmpeg falhou")[-1800:])
    return result


def duration(path):
    return float(run([str(FP), "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)], timeout=60).stdout.strip() or 0)


total = duration(FINAL)
if abs(total - 194.733) > 0.2:
    raise RuntimeError(f"Duracao inesperada do master: {total:.3f}s")

source = cta_reference("like-sem-som.mp4")
if source is None:
    raise FileNotFoundError("CTA sem som nao encontrado")

events = []
for start in range(60, int(total), 60):
    clip_path = WORK / f"cta_sem_som_{start:03d}.mov"
    ok = False
    if clip_path.exists():
        try:
            ok = abs(duration(clip_path) - 4.5) < 0.2
        except Exception:
            ok = False
    if not ok:
        print(f"[CTA] renderizando clipe {start}s", flush=True)
        info = render_overlay_clip(source, 1.0, 4.5, clip_path)
    else:
        info = render_overlay_clip(source, 1.0, 4.5, clip_path) if False else None
        # reaproveita metadados conhecidos do posicionamento padrao
        info = {"path": clip_path, "x": 624, "y": 573, "width": 672, "height": 453, "duration": 4.5}
    info["timeline_start"] = float(start)
    info["position"] = "middle"
    events.append(info)
    print(f"[CTA] clipe pronto {start}s", flush=True)

command = [str(FF), "-y", "-v", "error", "-i", str(FINAL)]
for event in events:
    command += ["-itsoffset", str(event["timeline_start"]), "-i", str(event["path"])]
filters = []
previous_label = "0:v"
for index, event in enumerate(events, 1):
    start = event["timeline_start"]
    end = start + event["duration"]
    label = f"c{index}"
    filters.append(
        f"[{previous_label}][{index}:v]overlay=x={event['x']}:y={event['y']}:"
        f"enable='between(t,{start:.3f},{end:.3f})':eof_action=pass[{label}]"
    )
    previous_label = label

tmp = WORK / "final_com_cta.mp4"
if tmp.exists():
    tmp.unlink()
command += ["-filter_complex", ";".join(filters), "-map", f"[{previous_label}]", "-map", "0:a:0",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
            "-c:a", "copy", "-t", f"{total:.3f}", "-movflags", "+faststart", str(tmp)]
run(command)
new_dur = duration(tmp)
if abs(new_dur - total) > 0.2:
    raise RuntimeError(f"Saida com duracao errada: {new_dur:.3f}s != {total:.3f}s")

archive = FINAL.parent / "_archive"
archive.mkdir(parents=True, exist_ok=True)
previous = archive / "frida-luna-praia-musical_antes_cta_1min.mp4"
if FINAL.exists() and not previous.exists():
    shutil.copy2(FINAL, previous)
shutil.move(str(tmp), str(FINAL))

plan = {
    "interval_seconds": 60,
    "audio": "original",
    "events": [
        {"start": e["timeline_start"], "duration": e["duration"], "x": e["x"], "y": e["y"], "width": e["width"], "height": e["height"]}
        for e in events
    ],
}
(WORK / "cta_plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({"output": str(FINAL), "duration": duration(FINAL), "cta_starts": [e["timeline_start"] for e in events],
                  "cta_duration": 4.5, "audio": "original", "bytes": FINAL.stat().st_size}, ensure_ascii=False, indent=2))

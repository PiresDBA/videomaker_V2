# -*- coding: utf-8 -*-
"""Finaliza o videoclipe: aplica os 2 CTAs (ja gerados) sobre o base_video com o audio mixado."""
import json, subprocess
from pathlib import Path
root = Path("E:/videos/videomaker_v2").resolve()
ffmpeg = root / "bin/ffmpeg.exe"
w = root / "projects/frida-luna-astronautas-v2/work"
out = root / "projects/frida-luna-astronautas-v2/output/frida-luna-astronautas-v2_16x9.mp4"
plan = json.loads((w / "cta/cta_plan.json").read_text(encoding="utf-8"))
events = plan["events"]
base = w / "base_video_16x9.mp4"
audio = w / "final_mix.m4a"
cmd = [str(ffmpeg), "-y", "-v", "error", "-i", str(base)]
files = []
for e in events:
    name = "cta_mid_00.mov" if e["position"] == "middle" else "cta_final.mov"
    f = w / "cta" / name
    files.append(f)
    cmd += ["-itsoffset", str(e["timeline_start"]), "-i", str(f)]
cmd += ["-i", str(audio)]
filters = []
prev = "0:v"
for i, e in enumerate(events, 1):
    at = e["timeline_start"]; dur = e["duration"]; x = e["x"]; y = e["y"]
    filters.append(f"[{prev}][{i}:v]overlay=x={x}:y={y}:enable='between(t,{at},{at+dur})':eof_action=pass[v{i}]")
    prev = f"v{i}"
aidx = 1 + len(events)
cmd += ["-filter_complex", ";".join(filters), "-map", f"[{prev}]", "-map", f"{aidx}:a",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "copy",
        "-shortest", "-movflags", "+faststart", str(out)]
print("CTA events:", [(e["position"], e["timeline_start"], e["duration"]) for e in events], flush=True)
r = subprocess.run(cmd, capture_output=True, text=True)
print("exit:", r.returncode, "|", (r.stderr or "")[-600:], flush=True)
if out.exists():
    print("OK final:", out, out.stat().st_size, "bytes", flush=True)

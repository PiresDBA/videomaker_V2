# -*- coding: utf-8 -*-
"""Refaz a junta final SEM -shortest: video 160s + audio da musica 182.5s (tpad no video)."""
import json, subprocess
from pathlib import Path
root = Path("E:/videos/videomaker_v2").resolve()
ffmpeg = root / "bin/ffmpeg.exe"
w = root / "projects/frida-luna-astronautas-v2/work"
out = root / "projects/frida-luna-astronautas-v2/output/frida-luna-astronautas-v2_16x9.mp4"
tmp = w / "final_completo.mp4"
plan = json.loads((w / "cta/cta_plan.json").read_text(encoding="utf-8"))
events = plan["events"]
base = w / "base_video_16x9.mp4"   # 160s (sem CTA)
audio = w / "final_mix.m4a"        # 182.5s (musica + comentarios)
MUSIC_DUR = 182.5

cmd = [str(ffmpeg), "-y", "-v", "error", "-i", str(base)]
for e in events:
    name = "cta_mid_00.mov" if e["position"] == "middle" else "cta_final.mov"
    cmd += ["-itsoffset", str(e["timeline_start"]), "-i", str(w / "cta" / name)]
cmd += ["-i", str(audio)]
filters = ["[0:v]tpad=stop_mode=clone:stop_duration=22.6[vbase]"]
prev = "vbase"
for i, e in enumerate(events, 1):
    at = e["timeline_start"]; dur = e["duration"]; x = e["x"]; y = e["y"]
    filters.append(f"[{prev}][{i}:v]overlay=x={x}:y={y}:enable='between(t,{at},{at+dur})':eof_action=pass[v{i}]")
    prev = f"v{i}"
aidx = 1 + len(events)
cmd += ["-filter_complex", ";".join(filters), "-map", f"[{prev}]", "-map", f"{aidx}:a",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "copy",
        "-t", str(MUSIC_DUR), "-movflags", "+faststart", str(tmp)]
print("remontando sem -shortest...", flush=True)
r = subprocess.run(cmd, capture_output=True, text=True)
print("exit:", r.returncode, "|", (r.stderr or "")[-500:], flush=True)
if r.returncode == 0 and tmp.exists():
    tmp.replace(out)
    print("OK:", out, out.stat().st_size, "bytes", flush=True)

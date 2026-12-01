# -*- coding: utf-8 -*-
"""Prepara o inventário e o playlist visual do musical de praia."""
import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROJ = ROOT / "projects/frida-luna-praia-musical"
inventory = json.loads((PROJ / "inventario_videos.json").read_text(encoding="utf-8"))
files = inventory["files"]

source_dir = PROJ / "source_videos"
source_dir.mkdir(parents=True, exist_ok=True)
source_rows = []
for index, row in enumerate(files, 1):
    source = Path(row["path"])
    target = source_dir / f"{index:02d}_{source.name}"
    if not target.exists():
        shutil.copy2(source, target)
    source_rows.append({**row, "prepared_path": str(target), "index": index})

intro_src = ROOT / "projects/frida-luna-natal/assets/videos/sc_01.mp4"
outro_visual_src = ROOT / "projects/primeiro-dia-de-praia-v7/assets/videos/sc_30.mp4"
outro_audio_src = ROOT / "projects/frida-luna-natal/assets/videos/sc_20.mp4"
intro_dir = PROJ / "intro"
outro_dir = PROJ / "outro"
intro_dir.mkdir(parents=True, exist_ok=True)
outro_dir.mkdir(parents=True, exist_ok=True)
intro = intro_dir / "boas_vindas_natal.mp4"
outro = outro_dir / "despedida_cta_praia_com_voz_natal.mp4"
if not intro.exists():
    shutil.copy2(intro_src, intro)
outro_duration = next(row["duration"] for row in source_rows if Path(row["path"]).name == "sc_30.mp4")
subprocess.run([
    str(ROOT / "bin/ffmpeg.exe"), "-y", "-v", "error", "-i", str(outro_visual_src), "-i", str(outro_audio_src),
    "-map", "0:v:0", "-map", "1:a:0", "-t", f"{outro_duration:.3f}",
    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(outro),
], check=True)

# 25 clipes: os 19 únicos do corpo + 6 repetições, todas nos refrões.
# O sc_30 (índice 16) é a despedida e fica fora da música.
sequence_indices = [
    1, 2, 3, 4, 6, 9, 10, 11, 17, 18,
    12, 3, 13, 14,
    19, 5, 7, 8,
    20, 3, 14, 13,
    15,
    3, 20,
]
body = []
for position, index in enumerate(sequence_indices, 1):
    row = source_rows[index - 1]
    body.append({
        "position": position,
        "source_index": index,
        "source_path": row["prepared_path"],
        "original_project": row["project"],
        "original_file": Path(row["path"]).name,
        "duration": row["duration"],
    })

crossfade = 1.0
body_duration = round(sum(row["duration"] for row in body) - crossfade * (len(body) - 1), 3)
intro_duration = next(row["duration"] for row in source_rows if Path(row["path"]).name == "sc_01.mp4" and row["project"] == "primeiro-dia-de-praia-v7")
# Abertura e despedida têm áudio original; o corpo usa apenas a música nova.
planned_total = round(intro_duration + body_duration + outro_duration - 2 * crossfade, 3)
manifest = {
    "title": "Frida e Luna na Praia — O Som da Diversão",
    "format": "musical",
    "crossfade_seconds": crossfade,
    "intro": {"path": str(intro), "duration": 7.93, "audio": "original"},
    "body": body,
    "body_duration_seconds": body_duration,
    "outro": {"path": str(outro), "duration": outro_duration, "audio": "original"},
    "planned_total_seconds": planned_total,
    "music_target_seconds": 181.767,
    "unique_body_sources": 19,
    "body_clip_count": len(body),
    "repeated_clips": len(body) - 19,
    "notes": "Abertura e despedida fora da música; áudio original descartado somente no corpo.",
}
(PROJ / "playlist_visual.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({
    "body_clips": len(body),
    "unique_body_sources": 19,
    "repeated_clips": len(body) - 19,
    "body_duration_seconds": body_duration,
    "planned_total_seconds": planned_total,
    "intro": str(intro),
    "outro": str(outro),
}, ensure_ascii=False, indent=2))

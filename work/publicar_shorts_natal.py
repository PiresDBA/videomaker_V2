# -*- coding: utf-8 -*-
"""Publica os 3 Shorts de Natal, todos públicos e MadeForKids=False."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.youtube_publisher import publish_shorts_pack_youtube_pt

PROJ = ROOT / "projects/frida-luna-natal"
script = json.loads((PROJ / "artifacts/script_v2.json").read_text(encoding="utf-8"))
script_pub = dict(script)
script_pub["thumb_hook"] = "O TRENÓ DO CORAÇÃO!"
main_url = json.loads((PROJ / "artifacts/youtube_publish_pt.json").read_text(encoding="utf-8"))["url"]
paths = [
    PROJ / "output/frida-luna-natal_short_01_hook.mp4",
    PROJ / "output/frida-luna-natal_short_02_storybook.mp4",
    PROJ / "output/frida-luna-natal_short_03_final.mp4",
]
for path in paths:
    if not path.is_file() or path.stat().st_size < 1_000_000:
        raise SystemExit(f"Short inválido: {path}")

receipts = publish_shorts_pack_youtube_pt(
    PROJ,
    script_pub,
    paths,
    privacy="public",
    main_video_url=main_url,
)
for receipt in receipts:
    print("SHORT PUBLICADO:", receipt["url"], "|", receipt["title"], flush=True)

# -*- coding: utf-8 -*-
"""Retoma a republicação dos Shorts espaciais após timeout no primeiro upload."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.youtube_publisher import build_short_pt_metadata, publish_shorts_pack_youtube_pt

PROJ = ROOT / "projects/frida-luna-astronautas-v2"
ART = PROJ / "artifacts"
script = json.loads((ART / "script_v2.json").read_text(encoding="utf-8"))
script_pub = dict(script)
script_pub["thumb_hook"] = "O CLUBE DAS ESTRELAS!"
main_url = json.loads((ART / "youtube_publish_pt.json").read_text(encoding="utf-8"))["url"]
paths = [
    PROJ / "output/frida-luna-astronautas-v2_short_01_hook.mp4",
    PROJ / "output/frida-luna-astronautas-v2_short_02_storybook.mp4",
    PROJ / "output/frida-luna-astronautas-v2_short_03_final.mp4",
]

first_title, first_desc, _ = build_short_pt_metadata(script_pub, paths[0].stem, main_video_url=main_url)
first = {
    "file": paths[0].name,
    "video_id": "gehl9Yx0zag",
    "url": "https://youtube.com/shorts/gehl9Yx0zag",
    "watch_url": "https://youtu.be/gehl9Yx0zag",
    "studio_url": "https://studio.youtube.com/video/gehl9Yx0zag/edit",
    "title": first_title,
    "description": first_desc,
    "privacy": "public",
    "selfDeclaredMadeForKids": False,
    "main_video_url": main_url,
    "published_at": "2026-11-28T10:02:38Z",
    "recovered_after_timeout": True,
}
remaining = publish_shorts_pack_youtube_pt(
    PROJ,
    script_pub,
    paths[1:],
    privacy="public",
    main_video_url=main_url,
)
receipts = [first] + remaining
(ART / "youtube_shorts_publish_pt.json").write_text(
    json.dumps(receipts, ensure_ascii=False, indent=2), encoding="utf-8"
)
for receipt in receipts:
    print("SHORT FINAL:", receipt["url"], "|", receipt["title"], flush=True)

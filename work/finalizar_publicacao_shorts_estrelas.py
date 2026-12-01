# -*- coding: utf-8 -*-
"""Publica o terceiro Short espacial e consolida os três recibos novos."""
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
known = [
    ("gehl9Yx0zag", "2026-11-28T10:02:38Z"),
    ("_dY3KBY4p3M", "2026-11-28T10:19:42Z"),
]
receipts = []
for path, (video_id, published_at) in zip(paths[:2], known):
    title, description, _ = build_short_pt_metadata(script_pub, path.stem, main_video_url=main_url)
    receipts.append({
        "file": path.name,
        "video_id": video_id,
        "url": f"https://youtube.com/shorts/{video_id}",
        "watch_url": f"https://youtu.be/{video_id}",
        "studio_url": f"https://studio.youtube.com/video/{video_id}/edit",
        "title": title,
        "description": description,
        "privacy": "public",
        "selfDeclaredMadeForKids": False,
        "main_video_url": main_url,
        "published_at": published_at,
        "recovered_after_timeout": True,
    })

third = publish_shorts_pack_youtube_pt(
    PROJ,
    script_pub,
    [paths[2]],
    privacy="public",
    main_video_url=main_url,
)
receipts.extend(third)
(ART / "youtube_shorts_publish_pt.json").write_text(
    json.dumps(receipts, ensure_ascii=False, indent=2), encoding="utf-8"
)
for receipt in receipts:
    print("SHORT FINAL:", receipt["url"], "|", receipt["title"], flush=True)

# -*- coding: utf-8 -*-
"""Exclui os Shorts antigos do Clube das Estrelas e publica as versões sem avatares."""
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.youtube_publisher import (
    SCOPES,
    publish_shorts_pack_youtube_pt,
    resolve_pt_credentials,
)
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

PROJ = ROOT / "projects/frida-luna-astronautas-v2"
ART = PROJ / "artifacts"
old_receipt_path = ART / "youtube_shorts_publish_pt.json"
old_receipts = json.loads(old_receipt_path.read_text(encoding="utf-8"))
backup = ART / "youtube_shorts_publish_pt_antes_sem_avatar.json"
if not backup.exists():
    shutil.copy2(old_receipt_path, backup)

script = json.loads((ART / "script_v2.json").read_text(encoding="utf-8"))
script_pub = dict(script)
script_pub["thumb_hook"] = "O CLUBE DAS ESTRELAS!"
main_url = json.loads((ART / "youtube_publish_pt.json").read_text(encoding="utf-8"))["url"]
paths = [
    PROJ / "output/frida-luna-astronautas-v2_short_01_hook.mp4",
    PROJ / "output/frida-luna-astronautas-v2_short_02_storybook.mp4",
    PROJ / "output/frida-luna-astronautas-v2_short_03_final.mp4",
]
for path in paths:
    if not path.is_file() or path.stat().st_size < 1_000_000:
        raise SystemExit(f"Short novo inválido: {path}")

cs_path, tk_path = resolve_pt_credentials()
creds = Credentials.from_authorized_user_file(str(tk_path), SCOPES)
if not creds or not creds.valid:
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
        tk_path.write_text(creds.to_json(), encoding="utf-8")
    else:
        raise SystemExit("Credenciais YouTube inválidas; renovação manual necessária.")
service = build("youtube", "v3", credentials=creds)

deleted = []
for old in old_receipts:
    video_id = str(old["video_id"])
    print("EXCLUINDO:", video_id, old["url"], flush=True)
    service.videos().delete(id=video_id).execute()
    deleted.append({"video_id": video_id, "old_url": old["url"], "deleted": True})
    print("EXCLUÍDO:", video_id, flush=True)

(ART / "youtube_shorts_deleted_pt.json").write_text(
    json.dumps(deleted, ensure_ascii=False, indent=2), encoding="utf-8"
)

new_receipts = publish_shorts_pack_youtube_pt(
    PROJ,
    script_pub,
    paths,
    privacy="public",
    main_video_url=main_url,
)
for receipt in new_receipts:
    print("REPUBLICADO:", receipt["url"], "|", receipt["title"], flush=True)

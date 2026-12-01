# -*- coding: utf-8 -*-
"""Analisa o video espacial (mLO4Ok5ahYU): metadados + transcricao via legenda."""
import json, sys, re, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core.youtube_publisher import resolve_pt_credentials, SCOPES
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

VID = "mLO4Ok5ahYU"
_, tk = resolve_pt_credentials()
creds = Credentials.from_authorized_user_file(str(tk), SCOPES)
if creds.expired and creds.refresh_token:
    creds.refresh(Request()); tk.write_text(creds.to_json(), encoding="utf-8")
yt = build("youtube", "v3", credentials=creds)

r = yt.videos().list(part="snippet,contentDetails,statistics", id=VID).execute()
v = r["items"][0]
print("TITULO:", v["snippet"]["title"])
print("DURACAO:", v["contentDetails"]["duration"])
print("VIEWS:", v["statistics"].get("viewCount"))
print("DESCRICAO:\n", v["snippet"]["description"][:3000])

print("\n=== LEGENDAS ===")
try:
    caps = yt.captions().list(part="snippet", videoId=VID).execute()
    for c in caps.get("items", []):
        print(" -", c["snippet"].get("language"), c["snippet"].get("name"), "auto:", c["snippet"].get("isAutoSynced"))
    # pega primeira pt ou primeira disponivel
    pick = next((c for c in caps.get("items", []) if c["snippet"].get("language","").startswith("pt")), None) \
           or (caps.get("items") or [None])[0]
    if pick:
        cid = pick["id"]
        req = urllib.request.Request(f"https://www.youtube.com/api/timedtext?v={VID}&lang={pick['snippet'].get('language')}&kind=asr&fmt=vtt")
        try:
            txt = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "ignore")
            print("\nTRANSCRICAO (vias API timedtext):", len(txt), "chars")
            print(txt[:5000])
        except Exception as e:
            print("timedtext falhou:", e)
except Exception as e:
    print("captions indisponivel:", str(e)[:200])

# -*- coding: utf-8 -*-
"""Lista os videos do canal YouTube PT ordenados por views (para achar o espacial)."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core.youtube_publisher import resolve_pt_credentials, SCOPES
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

_, tk = resolve_pt_credentials()
creds = Credentials.from_authorized_user_file(str(tk), SCOPES)
if creds.expired and creds.refresh_token:
    creds.refresh(Request()); tk.write_text(creds.to_json(), encoding="utf-8")
yt = build("youtube", "v3", credentials=creds)

ch = yt.channels().list(part="id,statistics", mine=True).execute()["items"][0]
cid = ch["id"]
print("canal:", cid, "| inscritos:", ch["statistics"].get("subscriberCount"))

# uploads do canal
r = yt.search().list(part="id", channelId=cid, maxResults=50, order="viewCount", type="video").execute()
ids = [i["id"]["videoId"] for i in r.get("items", [])]
stats = yt.videos().list(part="snippet,statistics", id=",".join(ids)).execute()
rows = []
for v in stats.get("items", []):
    rows.append((int(v["statistics"].get("viewCount", 0)), v["id"], v["snippet"]["title"]))
for views, vid, title in sorted(rows, reverse=True)[:15]:
    print(f"{views:>9,} views | {vid} | {title}")

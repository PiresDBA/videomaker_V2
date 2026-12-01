# -*- coding: utf-8 -*-
"""Publica o filme musical 'Natal em Familia com muito amor' nos canais EN e ES."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.youtube_publisher import publish_episode_youtube_locale

VIDEO = Path(r"D:\biblioteca-de-videos\Natal_em_Familia_source\Natal_em_Familia_com_muito_amor.mp4")
HERO = ROOT / "work" / "hero_familia_en_es.jpg"
ART = ROOT / "work"
FFMPEG = Path(r"E:\videos\videomaker_v2\bin\ffmpeg.exe")

# Extrai um frame hero do proprio video (30s) para a thumbnail
if not HERO.is_file():
    subprocess.run(
        [str(FFMPEG), "-y", "-v", "error", "-ss", "30", "-i", str(VIDEO),
         "-frames:v", "1", "-q:v", "2", str(HERO)],
        check=True,
    )

EN_TITLE = "Christmas with Family and Lots of Love | Merry Christmas"
EN_DESC = """Merry Christmas! 🎄❤️

Natal em Família com muito amor — a Christmas music film celebrating family, togetherness and the magic of the holidays. Smooth crossfades, golden bokeh lights, gentle Ken Burns motion and a warm Merry Christmas watermark accompany a curated Christmas playlist.

💬 What does Christmas with family mean to you? Leave a comment below!

👍 Like, subscribe and share with everyone who loves Christmas music and family moments.

#Christmas #ChristmasMusic #FamilyChristmas #MerryChristmas #HolidayMusic #ChristmasLights #Festive"""

ES_TITLE = "Navidad en Familia con mucho amor | Feliz Navidad"
ES_DESC = """¡Feliz Navidad! 🎄❤️

Navidad en Familia con mucho amor — un videoclip musical navideño que celebra la familia, el cariño y la magia de las fiestas. Transiciones suaves, bokeh dorado, movimiento suave y una marca de agua "Merry Christmas" acompañan una playlist navideña curada.

💬 ¿Qué significa la Navidad en familia para ti? ¡Deja tu comentario abajo!

👍 Dale like, suscríbete y comparte con quien ama la música navideña y los momentos en familia.

#Navidad #MusicaNavideña #NavidadEnFamilia #FelizNavidad #LucesNavideñas #Fiestas"""

EN_SCRIPT = {"title": EN_TITLE, "description": EN_DESC, "tags": ["christmas", "family", "christmas music", "holiday", "merry christmas", "bokeh", "golden lights"]}
ES_SCRIPT = {"title": ES_TITLE, "description": ES_DESC, "tags": ["navidad", "familia", "musica navideña", "feliz navidad", "luces navideñas", "fiestas"]}

print("[1/2] Publicando no canal EN (Christmas songs for kids)")
en_receipt = publish_episode_youtube_locale(
    "en", ROOT, EN_SCRIPT, VIDEO, hero_image=HERO, privacy="public",
    title_override=EN_TITLE, description_override=EN_DESC,
)
print("  EN:", en_receipt["url"], flush=True)

print("[2/2] Publicando no canal ES (Bedtime Lullabies for Kids)")
es_receipt = publish_episode_youtube_locale(
    "es", ROOT, ES_SCRIPT, VIDEO, hero_image=HERO, privacy="public",
    title_override=ES_TITLE, description_override=ES_DESC,
)
print("  ES:", es_receipt["url"], flush=True)

summary = {"en": en_receipt, "es": es_receipt, "video": str(VIDEO)}
(ROOT / "work" / "youtube_publish_familia_en_es.json").write_text(
    json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
)
print("OK:", json.dumps(summary, ensure_ascii=False))

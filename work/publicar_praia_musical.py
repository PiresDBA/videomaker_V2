# -*- coding: utf-8 -*-
"""Publica o videoclipe da praia (master 16:9 + 3 Shorts) no canal PT-BR.

Todo publico, selfDeclaredMadeForKids=False, thumbnail viral e descricoes musicais proprias
(sem o template generico de "cachorro falante").
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.youtube_publisher import (  # noqa: E402
    build_short_pt_metadata,
    publish_episode_youtube_pt,
    publish_shorts_pack_youtube_pt,
)

PROJ = ROOT / "projects/frida-luna-praia-musical"
VIDEO = PROJ / "output/frida-luna-praia-musical_16x9.mp4"
HERO = PROJ / "work/hero/hero_175.jpg"
ART = PROJ / "artifacts"

TITLE = "Frida e Luna na Praia — O Som da Diversão | Videoclipe Musical 🐶🌊🎵"

DESC = """O Som da Diversão é o videoclipe musical de verão da Frida e da Luna! 🐶🌊🎵

A aventura começa com a chegada das duas na praia, passa pelo castelo de areia, pela bola, pelo banho de mar e pela dança na areia, e termina com uma despedida cheia de carinho. São clipes de animação 3D costurados em transições suaves, com sol, ondas, areia e um refrão dançante que volta em três momentos especiais da história.

A música original acompanha o vídeo do começo ao fim. Não há narrador: as vozes aparecem somente nas boas-vindas e na despedida, e o resto do videoclipe deixa a música e as imagens contarem a aventura.

Frases como "Olha! Fridóca, vem cá!" e as caretas da Luninha na areia mostram por que essa dupla é a mais divertida da praia.

💬 Qual parte você mais gostou: o castelo de areia, a corrida atrás da bola ou o refrão na beira do mar? Comenta aqui embaixo!

👍 Deixe seu like, se inscreva no canal e compartilhe com quem ama praia, cachorros e videoclipes divertidos.

▶️ Episódios da praia:
• Parte 1 — O Primeiro Dia de Praia: https://youtu.be/oR7Z4NMsFgM
• Parte 2 — O Biscoito Roubado: https://youtu.be/ZKiQg1ideAs

🤖 Transparência criativa: animação 3D e trilha geradas com ferramentas de inteligência artificial. Vídeo feito com carinho para entretenimento familiar, sem promoção paga.

#FridaELuna #SomDaDiversao #Praia #Verao #VideoclipeMusical #Animacao3D #Cachorros #BuldogueIngles #Dachshund #Musica #Familia"""

SCRIPT = {
    "title": "Frida e Luna na Praia — O Som da Diversão | Videoclipe Musical",
    "format": "videoclipe musical",
    "genre": "musical",
    "description": (
        "Videoclipe musical de verão da Frida e da Luna na praia: sol, areia, castelo, bola, "
        "banho de mar e o refrão O Som da Diversão."
    ),
    "thumb_hook": "O SOM DA DIVERSÃO",
    "tags": ["praia", "verao", "videoclipe musical", "som da diversao"],
}

SHORTS = [
    PROJ / "output/frida-luna-praia-musical_short_01_refrao.mp4",
    PROJ / "output/frida-luna-praia-musical_short_02_refrao.mp4",
    PROJ / "output/frida-luna-praia-musical_short_03_refrao.mp4",
]


def main() -> int:
    if not VIDEO.is_file() or VIDEO.stat().st_size < 100_000_000:
        raise SystemExit(f"Master invalido: {VIDEO}")
    if not HERO.is_file():
        raise SystemExit(f"Frame hero ausente: {HERO}")
    missing = [str(p) for p in SHORTS if not p.is_file()]
    if missing:
        raise SystemExit(f"Shorts ausentes: {missing}")

    print("[1/2] Master 16:9")
    print("  TITULO:", TITLE)
    receipt = publish_episode_youtube_pt(
        PROJ,
        SCRIPT,
        VIDEO,
        srt_path=None,
        hero_image=HERO,
        privacy="public",
        title_override=TITLE,
        description_override=DESC,
        badge_text="FRIDA & LUNA NA PRAIA!",
    )
    print("  MASTER:", receipt["url"], flush=True)

    print("[2/2] Shorts 9:16 (sem avatares)")
    for sp in SHORTS:
        t, _d, _tg = build_short_pt_metadata(SCRIPT, sp.stem, main_video_url=receipt["url"])
        print("  -", sp.name, "->", t, flush=True)
    shorts = publish_shorts_pack_youtube_pt(
        PROJ,
        SCRIPT,
        SHORTS,
        privacy="public",
        main_video_url=receipt["url"],
    )
    for rec in shorts:
        print("  SHORT:", rec["url"], flush=True)

    summary = {
        "master": receipt,
        "shorts": shorts,
        "source_episodes": [
            "https://youtu.be/oR7Z4NMsFgM",
            "https://youtu.be/ZKiQg1ideAs",
        ],
    }
    (ART / "youtube_publish_praia_musical.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("OK master +", len(shorts), "shorts")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

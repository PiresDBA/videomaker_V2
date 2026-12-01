# -*- coding: utf-8 -*-
"""Publica o videoclipe de Natal no canal PT-BR, todo público, MadeForKids=False."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.youtube_publisher import publish_episode_youtube_pt

PROJ = ROOT / "projects/frida-luna-natal"
script = json.loads((PROJ / "artifacts/script_v2.json").read_text(encoding="utf-8"))
script_pub = dict(script)
script_pub["thumb_hook"] = "TRENÓ DO CORAÇÃO"
video = PROJ / "output/frida-luna-natal_16x9.mp4"
hero = PROJ / "assets/images/sc_01_p1.jpg"

TITLE = "Frida e Luna no Natal — O Trenó do Coração | Videoclipe Musical 🐶🎅🎵"
DESC = """O Trenó do Coração é um videoclipe musical de Natal com Frida, Luna e o Papai Noel! 🐶🎅🎵

A aventura começa na oficina do Papai Noel, passa pelo voo sobre a cidade nevada, chega aos telhados para entregar presentes e volta para uma despedida cheia de carinho. São 20 clipes de animação 3D, com transições suaves, neve, luzinhas e um refrão dançante que se repete em três momentos especiais.

A música original acompanha a história do começo ao fim. Não há narrador: as vozes aparecem somente nas boas-vindas e na despedida, enquanto o restante do videoclipe deixa a música e as imagens contarem a aventura.

💬 Qual parte você mais gostou: o trenó voando, a entrega dos presentes ou o refrão da Frida e da Luna? Comenta aqui embaixo!

👍 Deixe seu like, se inscreva no canal e compartilhe com quem ama Natal, cachorros e videoclipes divertidos.

🤖 Transparência criativa: animação 3D e trilha geradas com ferramentas de inteligência artificial. Vídeo feito com carinho para entretenimento familiar, sem promoção paga.

#FridaELuna #TrenoDoCoracao #Natal #PapaiNoel #VideoclipeMusical #Animacao3D #Cachorros #BuldogueIngles #Dachshund #Musica #Presentes #Familia"""

if not video.is_file() or video.stat().st_size < 100_000_000:
    raise SystemExit(f"Vídeo final inválido: {video}")
if not hero.is_file():
    raise SystemExit(f"Thumbnail base ausente: {hero}")

receipt = publish_episode_youtube_pt(
    PROJ,
    script_pub,
    video,
    srt_path=None,
    hero_image=hero,
    privacy="public",
    title_override=TITLE,
    description_override=DESC,
    badge_text="NATAL MÁGICO!",
)
print("PUBLICADO:", receipt["url"], flush=True)
print("STUDIO:", receipt["studio_url"], flush=True)

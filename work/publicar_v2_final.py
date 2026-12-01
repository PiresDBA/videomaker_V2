# -*- coding: utf-8 -*-
"""Publica o videoclipe V2 final e os 3 Shorts no canal PT-BR (todo publico)."""
import json, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT))
from core.youtube_publisher import publish_episode_youtube_pt, publish_shorts_pack_youtube_pt

PROJ=ROOT/"projects"/"frida-luna-astronautas-v2"
script=json.loads((PROJ/"artifacts"/"script_v2.json").read_text(encoding="utf-8"))
video=PROJ/"output"/"frida-luna-astronautas-v2_16x9.mp4"
srt=PROJ/"output"/"frida-luna-astronautas-v2.srt"
hero=PROJ/"assets"/"images"/"sc_01_p1.jpg"
assert video.is_file() and video.stat().st_size>50_000_000, video

TITLE="Frida e Luna no Espaço — O Clube das Estrelas | Videoclipe Musical 🐶🚀🎵"
DESC="""O Clube das Estrelas é um videoclipe musical da Frida e da Luna — sem narração, com a música como protagonista do começo ao fim. 🐶🚀🎵

A aventura começa com um encontro especial, segue pela viagem no espaço, passa por aliens, bailes e cambalhotas e chega ao refrão que não sai da cabeça. A sequência do refrão traz a estrela de patinha, o giro da Luna e a cambalhota da Frida — cada cena inteira, com transições suaves e muita dança. No final, as duas acenam e dizem tchau tchau: é a despedida mais fofa do clube das estrelas. ✨💛

A trilha original foi feita especialmente para este episódio e acompanha cada movimento das personagens. É música o tempo todo, sem pausas e sem narração por cima — só一些小 interjeições das cachorras para dar graça.

💬 Qual parte do refrão você mais gostou: a estrela, o giro da Luna ou a cambalhota da Frida? Comenta aqui embaixo!

👉 Inscreva-se no canal para acompanhar as próximas aventuras da Frida e da Luna no espaço e em toda a galáxia.

🤖 Transparência criativa: animação 3D gerada com inteligência artificial e ferramentas digitais, sem humanos no set. Feito com carinho para quem ama pets, música e histórias divertidas para todas as idades. Não contém promoção paga — apenas entretenimento.

#FridaELuna #ClubeDasEstrelas #VideoclipeMusical #cachorros #animacao3d #musica #pets #humorpet #espaco #dachshund #buldogueingles #shorts""".replace("一些小","pequenas ")

print("[publicar] video principal:",video.name,video.stat().st_size,flush=True)
rec=publish_episode_youtube_pt(
    PROJ, script, video,
    srt_path=srt if srt.is_file() else None,
    hero_image=hero if hero.is_file() else None,
    privacy="public",
    badge_text="O CLUBE DAS ESTRELAS!",
    title_override=TITLE,
    description_override=DESC,
)
print("[publicar] PRINCIPAL:",rec["url"],flush=True)

names=["01_hook","02_storybook","03_final"]
paths=[PROJ/"output"/f"frida-luna-astronautas-v2_short_{n}.mp4" for n in names]
for p in paths:
    if not p.is_file(): raise FileNotFoundError(p)
recs=publish_shorts_pack_youtube_pt(PROJ, script, paths, privacy="public", main_video_url=rec["url"])
for r in recs:
    print("[publicar] SHORT:",r["url"],"|",r["title"],flush=True)
print("[publicar] OK — principal +",len(recs),"Shorts",flush=True)

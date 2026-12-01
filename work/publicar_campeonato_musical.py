# -*- coding: utf-8 -*-
"""Publica o videoclipe musical do Campeonato (master 16:9 + 3 Shorts 9:16).

- Todo publico (selfDeclaredMadeForKids=False).
- Master: titulo/descricao musicais proprios, thumbnail do trofeu de palhacas.
- Shorts: titulos e descricoes especificos de cada arco, linkando o master.
- Preserva os recibos anteriores do episodio narrado (youtube_publish_pt.json).

Uso:
    python work/publicar_campeonato_musical.py [--privacy public|unlisted|private]
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.youtube_publisher import (  # noqa: E402
    SCOPES,
    publish_episode_youtube_pt,
    resolve_pt_credentials,
)

SLUG = "o-campeonato-de-caes-mais-maluco-do-mundo"
PROJ = ROOT / "projects" / SLUG
VIDEO = PROJ / "output" / f"{SLUG}_musical_16x9.mp4"
HERO = PROJ / "work/hero/hero_171.jpg"
ART = PROJ / "artifacts"
FF = Path(r"D:\Utilitarios\ffmpeg7\bin\ffmpeg.exe")
HERO_TIME = 171.5

TITLE = "Frida e Luna no Campeonato Mais Maluco do Mundo! 🐶🏆🎵 Videoclipe Musical"

DESC = """O Campeonato de Cães Mais Maluco do Mundo virou VIDEO CLIPE MUSICAL! 🐶🏆🎵

Frida e Luna encaram a Montanha de Almofadas Gigantes, a Pista de Sabão, a Ponte de Biscoito e o Túnel de Lençóis — sempre com o Pipoca passando na frente — até o juiz anunciar o Troféu de Maiores Palhaças. São 25 cenas de animação 3D costuradas com transições suaves, no ritmo da música original "Campeonato das Patinhas".

🎵 Como funciona: a abertura e a despedida têm voz; no meio, a música toca do começo ao fim sem narrador. É só deixar rolar e cantar junto!

🐾 Momentos do clipe:
• 0:07 — A largada no estádio canino
• 0:29 — A Montanha de Almofadas Gigantes
• 1:05 — A Pista de Sabão e o espirro da Frida
• 2:11 — O Túnel de Lençóis
• 2:33 — A meia na orelha da Frida
• 2:55 — O Troféu de Maiores Palhaças

💬 Qual prova você encararia: as almofadas, as bolinhas de sabão ou a ponte de biscoito? Comenta aqui embaixo!

👍 Deixe seu like, se inscreva no canal e compartilhe com quem ama cachorros e música divertida.

▶️ A história completa, narrada pela Frida e pela Luna: https://youtu.be/KttQvaipMAE

🤖 Transparência criativa: animação 3D e música geradas com ferramentas de inteligência artificial. Entretenimento familiar, sem promoção paga.

#FridaELuna #VideoclipeMusical #CampeonatoDeCaes #Animacao3D #Cachorros #BuldogueIngles #Dachshund #MusicaInfantil #Familia"""

SCRIPT = {
    "title": "O Campeonato de Cães Mais Maluco do Mundo",
    "format": "musical",
    "genre": "videoclipe musical infantil",
    "thumb_hook": "QUEM VENCERÁ?",
    "description": (
        "Videoclipe musical do Campeonato de Patinhas: Frida e Luna na Montanha de Almofadas, "
        "na Pista de Sabão, na Ponte de Biscoito e no Túnel de Lençóis até o Troféu de Maiores Palhaças."
    ),
    "tags": ["campeonato de caes", "videoclipe musical", "frida e luna", "musica infantil"],
}

SHORTS = [
    {
        "path": PROJ / "output" / f"{SLUG}_musical_short_01_refrao_almofadas.mp4",
        "title": "O Campeonato Mais Maluco do Mundo! 🐶🏆 #Shorts",
        "lead": "A Montanha de Almofadas Gigantes derrubou todo mundo — inclusive a Luna! 😂🐶",
        "question": "💬 Você pularia nessa montanha de almofadas? Comenta aqui!",
    },
    {
        "path": PROJ / "output" / f"{SLUG}_musical_short_02_refrao_bolinhas.mp4",
        "title": "O Espirro que Salvou o Campeonato! 🐶💨 #Shorts",
        "lead": "A Pista de Sabão virou uma nuvem de bolinhas... até o espirro-potência da Frida! 💨🐶",
        "question": "💬 Você já viu um espirro resolver tudo assim? Conta nos comentários!",
    },
    {
        "path": PROJ / "output" / f"{SLUG}_musical_short_03_refrao_trofeu.mp4",
        "title": "O Troféu de Maiores Palhaças! 🐶🤡 #Shorts",
        "lead": "Do Túnel de Lençóis direto para o pódio: Frida saiu com uma meia na orelha e as duas levaram o Troféu de Maiores Palhaças! 🤡🏆",
        "question": "💬 Qual prêmio a Frida e a Luna mereciam? Deixe seu like e comenta!",
    },
]


def extract_hero() -> None:
    if HERO.is_file():
        return
    HERO.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [str(FF), "-y", "-v", "error", "-ss", f"{HERO_TIME:.3f}", "-i", str(VIDEO),
         "-frames:v", "1", "-q:v", "2", str(HERO)],
        check=True,
    )
    print("  hero:", HERO, flush=True)


def build_short_description(item: dict, main_url: str) -> str:
    return "\n\n".join([
        item["lead"],
        f"🎬 ASSISTA O VIDEOCLIPE COMPLETO AQUI: {main_url}\n"
        "👉 Clique no vídeo relacionado aqui no Short para ver o musical inteiro!",
        item["question"],
        "🤖 Transparência criativa: animação 3D e música geradas com ferramentas de inteligência artificial. "
        "Entretenimento familiar, sem promoção paga.",
        "#Shorts #FridaELuna #VideoclipeMusical #CampeonatoDeCaes #Animacao3D #Cachorros "
        "#BuldogueIngles #Dachshund #MusicaInfantil",
    ])[:4950]


def publish_shorts(main_url: str, privacy: str) -> list[dict]:
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
    import datetime as dt

    cs_path, tk_path = resolve_pt_credentials()
    creds = Credentials.from_authorized_user_file(str(tk_path), SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
            tk_path.write_text(creds.to_json(), encoding="utf-8")
        else:
            raise SystemExit("Credenciais PT invalidas; rode o fluxo OAuth antes.")
    service = build("youtube", "v3", credentials=creds)

    receipts = []
    for item in SHORTS:
        path = item["path"]
        if not path.is_file():
            raise FileNotFoundError(path)
        body = {
            "snippet": {
                "title": item["title"][:100],
                "description": build_short_description(item, main_url),
                "tags": [
                    "shorts", "frida e luna", "videoclipe musical", "campeonato de caes",
                    "animacao 3d", "cachorros", "buldogue ingles", "dachshund", "musica infantil",
                ],
                "categoryId": "24",
                "defaultLanguage": "pt-BR",
                "defaultAudioLanguage": "pt-BR",
            },
            "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False},
        }
        media = MediaFileUpload(str(path), chunksize=8 * 1024 * 1024, resumable=True, mimetype="video/mp4")
        req = service.videos().insert(part="snippet,status", body=body, media_body=media)
        response = None
        while response is None:
            status, response = req.next_chunk()
            if status:
                print(f"  [Short {path.name}] upload {int(status.progress() * 100)}%", flush=True)
        vid = response["id"]
        print(f"  [Short] {item['title']} -> https://youtube.com/shorts/{vid}", flush=True)
        receipts.append({
            "file": path.name,
            "video_id": vid,
            "url": f"https://youtube.com/shorts/{vid}",
            "watch_url": f"https://youtu.be/{vid}",
            "studio_url": f"https://studio.youtube.com/video/{vid}/edit",
            "title": item["title"],
            "description": body["snippet"]["description"],
            "privacy": privacy,
            "selfDeclaredMadeForKids": False,
            "main_video_url": main_url,
            "published_at": dt.datetime.now().isoformat(timespec="seconds"),
        })
    return receipts


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--privacy", default="public", choices=["public", "unlisted", "private"])
    args = parser.parse_args()

    if not VIDEO.is_file() or VIDEO.stat().st_size < 100_000_000:
        raise SystemExit(f"Master invalido: {VIDEO}")
    missing = [str(i["path"]) for i in SHORTS if not i["path"].is_file()]
    if missing:
        raise SystemExit(f"Shorts ausentes: {missing}")

    extract_hero()

    # Preserva o recibo do episodio narrado antes de publicar o musical.
    canon = ART / "youtube_publish_pt.json"
    narrative = ART / "youtube_publish_narrative_pt.json"
    if canon.is_file() and not narrative.is_file():
        shutil.copy2(canon, narrative)
        print("  backup do recibo narrado:", narrative.name, flush=True)
    if narrative.is_file():
        shutil.copy2(narrative, canon)  # garante que o fluxo escreva o novo recibo a partir do canon

    # Preserva a thumbnail do episodio narrado (o publisher escreve sempre em thumbs/thumb_viral_pt.jpg).
    thumbs_dir = PROJ / "output" / "thumbs"
    current_thumb = thumbs_dir / "thumb_viral_pt.jpg"
    narrative_thumb = ART / "thumb_narrative_pt.jpg"
    if current_thumb.is_file() and not narrative_thumb.is_file():
        shutil.copy2(current_thumb, narrative_thumb)
        print("  backup da thumbnail narrada:", narrative_thumb.name, flush=True)

    print("[1/2] Master 16:9 musical")
    print("  TITULO:", TITLE, flush=True)
    receipt = publish_episode_youtube_pt(
        PROJ,
        SCRIPT,
        VIDEO,
        srt_path=None,
        hero_image=HERO,
        privacy=args.privacy,
        title_override=TITLE,
        description_override=DESC,
        badge_text="O CAMPEONATO MAIS MALUCO!",
    )
    print("  MASTER:", receipt["url"], flush=True)

    # Guarda o recibo musical e restaura o canon (episodio narrado).
    (ART / "youtube_publish_musical_pt.json").write_text(
        json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
    if current_thumb.is_file():
        shutil.copy2(current_thumb, ART / "thumb_musical_pt.jpg")
    if narrative.is_file():
        shutil.copy2(narrative, canon)

    print("[2/2] Shorts 9:16 (crop musical, sem avatares)")
    shorts = publish_shorts(receipt["url"], args.privacy)
    (ART / "youtube_shorts_musical_publish_pt.json").write_text(
        json.dumps(shorts, ensure_ascii=False, indent=2), encoding="utf-8")

    summary = {
        "master": receipt,
        "shorts": shorts,
        "narrative_episode": "https://youtu.be/KttQvaipMAE",
        "privacy": args.privacy,
    }
    (ART / "youtube_publish_campeonato_musical.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("OK master +", len(shorts), "shorts", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

# -*- coding: utf-8 -*-
"""Regra 38 — Layout obrigatorio dos videoclipes musicais.

Todo videoclipe musical tem QUATRO camadas:

  1. **video de apresentacao (intro)** — com o audio proprio (ex.: CTA-BOM_DIA);
  2. **corpo musical** — clipes Veo + a musica original do episodio;
  3. **video final de despedida ("bye bye")** — video real das personagens
     acenando (ex.: `assets/reference/goodbye/despedida_subscribe.mp4`);
  4. **CTA de joinha/sininho como OVERLAY TRANSPARENTE**:
       - `like-sem-som.mp4` a cada **60 s** no meio do filme;
       - `like-com-som.mp4` nos **ultimos 10 s**, com o som do sininho.

O CTA NAO e um clipe da timeline. O fundo verde `#00FF00` e removido por
chroma key em `core/cta_video_overlay.render_overlay_clip`, que devolve um
`.mov` qtrle/argb; o overlay entra por cima com `-itsoffset` +
`overlay=...:enable=between(t, inicio, fim)`.

Colar o `.mp4` verde direto no `xfade`/`concat` (erro da v4 do campeonato) e
proibido: o fundo verde fica impresso no filme. Aplicar o overlay sem
`-itsoffset` (ou com `setpts` errado) tambem e proibido: o clipe de 10 s
termina antes do tempo alvo e o CTA nunca aparece.

O video de despedida e DIFERENTE do overlay: o overlay e so a maozinha/sininho
pequeno e transparente; a despedida e um video inteiro de "tchau tchau".
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Any, Iterable

# ---------------------------------------------------------------------------
# Politica (numeros travados pela Regra 38)
# ---------------------------------------------------------------------------
MUSICAL_CTA_INTERVAL_SECONDS = 60      # um CTA sem som a cada minuto
MUSICAL_FINAL_CTA_SECONDS = 10.0       # CTA com som nos ultimos 10 s
MUSICAL_REQUIRE_INTRO_VIDEO = True     # sempre existe video de apresentacao
MUSICAL_REQUIRE_OUTRO_VIDEO = True     # sempre existe video final de "bye bye"
MUSICAL_CTA_LAYER_MODE = "alpha_overlay"  # chroma key + canal alpha, nunca "baked"
MUSICAL_FADE_SECONDS = 1.0             # xfade entre intro/corpo/outro
# O CTA final com som fecha a MUSICA: a despedida (epilogo) entra limpa depois.
MUSICAL_FINAL_CTA_ANCHOR = "music_end"

MIN_MID_CTA_SECONDS = 2.0
MAX_MID_CTA_SECONDS = 5.0
GREEN_BAKE_RATIO = 0.25                # >25% de pixels verdes = CTA vazado

_RAW_CTA_RE = re.compile(
    r"(?:^|[\\/])(?:like-(?:sem|com)-som|cta[-_](?:sem|com)[-_]?som)[^\\/]*\.(?:mp4|mov|webm)$",
    re.IGNORECASE,
)


class MusicalLayoutError(RuntimeError):
    """Layout de musical fora da Regra 38 (CTA vazado, intro/outro ausente...)."""


def is_raw_cta_reference(path: str | Path) -> bool:
    """True para os MP4 originais com fundo verde (nunca entram na timeline)."""
    return bool(_RAW_CTA_RE.search(str(path)))


def musical_cta_targets(
    total_duration: float,
    *,
    interval: float = MUSICAL_CTA_INTERVAL_SECONDS,
    final_seconds: float = MUSICAL_FINAL_CTA_SECONDS,
    music_end: float | None = None,
) -> list[float]:
    """Instantes do CTA sem som: 60, 120, 180... antes da janela final.

    `music_end` (opcional) ancora o CTA final no fim da MUSICA em vez do fim
    do filme — assim a despedida ("bye bye") entra limpa, sem overlay por cima.
    """
    if total_duration <= 0:
        return []
    content_end = float(music_end) if music_end else float(total_duration)
    final_start = max(0.0, content_end - final_seconds)
    targets: list[float] = []
    step = max(1.0, float(interval))
    value = step
    while value + MIN_MID_CTA_SECONDS <= final_start - 0.5:
        targets.append(round(value, 3))
        value += step
    return targets


def validate_timeline_inputs(sources: Iterable[str | Path]) -> list[str]:
    """Reprova CTA verde cru como entrada de xfade/concat (fundo vazado)."""
    errors: list[str] = []
    for source in sources:
        if is_raw_cta_reference(source):
            errors.append(
                f"CTA verde cru na timeline: {source}. Use render_overlay_clip() e aplique "
                "como overlay alpha com -itsoffset; nunca xfade/concat no mp4 com fundo verde."
            )
    return errors


def validate_musical_plan(plan: dict[str, Any], *, total_duration: float) -> list[str]:
    """Valida o plano de montagem de um musical contra a Regra 38.

    Schema minimo do plano::

        {
          "intro": {"path": "...", "duration": 7.9},
          "outro": {"path": "...", "duration": 7.8},
          "overlay_mode": "alpha_overlay",
          "events": [
            {"position": "middle", "timeline_start": 60.0,
             "duration": 4.5, "path": ".../cta_060.mov", "mode": "alpha_overlay"},
            {"position": "final", "timeline_start": 186.5,
             "duration": 10.0, "path": ".../cta_final.mov", "mode": "alpha_overlay"},
          ],
        }
    """
    errors: list[str] = []
    if total_duration <= 0:
        return ["Duracao total invalida para o musical."]

    intro = plan.get("intro") or {}
    outro = plan.get("outro") or {}
    if MUSICAL_REQUIRE_INTRO_VIDEO:
        intro_path = intro.get("path")
        if not intro_path or not Path(intro_path).exists():
            errors.append("Musical sem video de apresentacao (intro) existente.")
        elif float(intro.get("duration") or 0) <= 0.5:
            errors.append("Video de apresentacao sem duracao valida.")
    if MUSICAL_REQUIRE_OUTRO_VIDEO:
        outro_path = outro.get("path")
        if not outro_path or not Path(outro_path).exists():
            errors.append("Musical sem video final de despedida ('bye bye') existente.")
        elif float(outro.get("duration") or 0) <= 0.5:
            errors.append("Video final de despedida sem duracao valida.")
        elif is_raw_cta_reference(outro_path):
            errors.append("O video final nao pode ser o CTA verde; use a despedida real.")

    if plan.get("overlay_mode") != MUSICAL_CTA_LAYER_MODE:
        errors.append(
            f"CTA do musical deve ser '{MUSICAL_CTA_LAYER_MODE}' (chroma key + alpha), "
            f"nao '{plan.get('overlay_mode')}'."
        )

    events = list(plan.get("events") or [])
    if not events:
        errors.append("Musical sem nenhum evento de CTA.")
        return errors

    for event in events:
        if event.get("mode") != MUSICAL_CTA_LAYER_MODE:
            errors.append(f"Evento CTA em {event.get('timeline_start')} nao e overlay alpha.")
        if Path(str(event.get("path") or "")).suffix.lower() != ".mov":
            errors.append(
                f"Evento CTA em {event.get('timeline_start')} deve ser .mov com canal alpha."
            )
        if is_raw_cta_reference(str(event.get("path") or "")):
            errors.append(f"Evento CTA em {event.get('timeline_start')} aponta para o mp4 verde cru.")

    anchor = str(plan.get("final_cta_anchor") or MUSICAL_FINAL_CTA_ANCHOR)
    music_end = plan.get("body", {}).get("end")
    if music_end is None:
        music_end = None
    elif anchor == MUSICAL_FINAL_CTA_ANCHOR:
        music_end = float(music_end)
    content_end = float(music_end) if (anchor == MUSICAL_FINAL_CTA_ANCHOR and music_end) else total_duration

    finals = [event for event in events if event.get("position") == "final"]
    if not finals:
        errors.append("Musical sem CTA final (com som) nos ultimos segundos.")
    else:
        final = finals[-1]
        final_start = float(final.get("timeline_start") or 0.0)
        floor = content_end - MUSICAL_FINAL_CTA_SECONDS - 1.0
        if final_start < floor:
            errors.append(
                f"CTA final comeca em {final_start:.2f}s; deve ficar nos ultimos "
                f"{MUSICAL_FINAL_CTA_SECONDS:.0f}s (>= {floor:.2f}s)."
            )

    found = [
        float(event.get("timeline_start") or 0.0)
        for event in events
        if event.get("position") == "middle"
    ]
    for target in musical_cta_targets(total_duration, music_end=content_end):
        if not any(abs(found_at - target) <= 1.25 for found_at in found):
            errors.append(
                f"Falta CTA sem som em {target:.0f}s (regra: um por minuto nos musicais)."
            )
    for event in events:
        if event.get("position") != "middle":
            continue
        duration = float(event.get("duration") or 0.0)
        if not (MIN_MID_CTA_SECONDS - 0.01 <= duration <= MAX_MID_CTA_SECONDS + 0.01):
            errors.append(
                f"CTA em {event.get('timeline_start')} dura {duration:.2f}s; "
                f"faixa permitida {MIN_MID_CTA_SECONDS:.1f}-{MAX_MID_CTA_SECONDS:.1f}s."
            )
    # Nenhum CTA de meio pode invadir a janela do CTA final.
    final_start = max((float(e.get("timeline_start") or 0.0) for e in finals), default=None)
    if final_start is not None:
        for event in events:
            if event.get("position") != "middle":
                continue
            if float(event.get("timeline_start") or 0.0) + float(event.get("duration") or 0.0) > final_start + 0.01:
                errors.append(
                    f"CTA em {event.get('timeline_start')} invade o CTA final ({final_start:.2f}s)."
                )
    return errors


def assert_musical_plan(plan: dict[str, Any], *, total_duration: float) -> None:
    """Versao que levanta `MusicalLayoutError` (fail-closed)."""
    errors = validate_musical_plan(plan, total_duration=total_duration)
    if errors:
        raise MusicalLayoutError("; ".join(errors))


def detect_green_baked_frames(
    video: str | Path,
    *,
    fps: float = 0.5,
    max_frames: int = 480,
    ratio: float = GREEN_BAKE_RATIO,
) -> dict[str, Any]:
    """Procura fundo verde vazado no master (CTA colado cru).

    Amostra o filme em `fps` quadros por segundo (escala 96x54) e mede a fracao
    de pixels claramente verdes. Qualquer quadro acima de `ratio` reprova.
    """
    from config import FFMPEG_EXE

    proc = subprocess.run(
        [FFMPEG_EXE, "-v", "error", "-i", str(video), "-vf", f"fps={fps},scale=96:54",
         "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        capture_output=True,
        check=True,
    )
    frame_bytes = 96 * 54 * 3
    data = memoryview(proc.stdout)
    total = min(len(data) // frame_bytes, max_frames)
    worst = 0.0
    worst_at = 0.0
    offenders: list[float] = []
    for index in range(total):
        chunk = data[index * frame_bytes:(index + 1) * frame_bytes]
        green = 0
        for offset in range(0, frame_bytes, 3):
            r = chunk[offset]
            g = chunk[offset + 1]
            b = chunk[offset + 2]
            if g > 120 and g - max(r, b) > 60:
                green += 1
        fraction = green / (96 * 54)
        if fraction > worst:
            worst = fraction
            worst_at = index / fps
        if fraction > ratio:
            offenders.append(round(index / fps, 2))
    return {"frames": total, "worst_ratio": round(worst, 4), "worst_at": round(worst_at, 2),
            "offenders": offenders[:20], "passed": not offenders}

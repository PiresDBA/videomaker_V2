# -*- coding: utf-8 -*-
"""Filme musical de Natal: playlist numerada + loop de vídeos + 3vídeo/3imagem.

Modo isolado (como a Regra 35), sem TTS/Flow/Veo/Avatar/legendas. Diferenças
em relação a ``long_music_video.py``:

* a playlist é planejada: faixas ``01, 02, ...`` primeiro, depois as demais
  ordenadas pela data de criação do arquivo, com uma faixa numerada repetida
  a cada 5 faixas normais;
* a duração é a da própria playlist (com as repetições), não um alvo em horas;
* os vídeos são todos exibidos em sequência com crossfade de 0,5 s; em seguida
  entram blocos de 3 vídeos + 3 imagens (até esgotar as imagens), com Ken Burns
  suave e overlays de partículas (neve, estrelas, fumo, folhas) gerados no Blender;
* o CTA sem som entra a cada 300 s e o CTA com som nos últimos segundos.

Uso:
    C:\\Docling\\venv\\Scripts\\python.exe core/natal_music_film.py \
        --source E:\\natal-vintage --output E:\\natal-vintage\\natal_vintage_musical.mp4
"""
from __future__ import annotations

import argparse
import json
import math
import os
import random
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from config import FFMPEG_EXE, VIDEO_FPS, get_h264_encoder_args

from core.long_music_video import (
    _build_cycle,
    _concat_files,
    _encode_video,
    _file_sha256,
    _normalize_track,
    _probe_streams,
    _render_audio_body,
    _render_audio_transition,
    _run,
    _trim_media,
    probe_duration,
)

ROOT = Path(__file__).resolve().parent.parent
PARTICLE_CACHE = ROOT / "assets" / "reference" / "natal_particles"
BLENDER_CANDIDATES = [
    Path("D:/Blender/blender.exe"),
    Path("C:/Program Files/Blender Foundation/Blender/blender.exe"),
]

VIDEO_SUFFIXES = (".mp4", ".mov", ".mkv", ".webm", ".avi")
IMAGE_SUFFIXES = (".jpg", ".jpeg", ".png", ".webp", ".bmp")
AUDIO_SUFFIXES = (".mp3", ".wav", ".m4a", ".flac", ".ogg", ".aac")
NUMBERED_RE = re.compile(r"^(\d{2})(?=[A-Za-z])")
PARTICLE_KINDS = (
    "snowflakes_v", "snowflakes_d", "snowballs_v", "snowballs_d",
    "stars", "smoke", "leaves", "hearts", "notes", "lights",
    "bokeh", "watermark", "opening",
)
WATERMARK_KIND = "watermark"
OPENING_KIND = "opening"
PROCEDURAL_KINDS = {
    "snowflakes_v", "snowflakes_d", "snowballs_v", "snowballs_d",
    "hearts", "notes", "lights", "stars", "smoke", "leaves", "snow",
    "bokeh",
}
# Partículas que caem/flutuam usam loop procedural com wrap-around: em cada
# frame os elementos estão distribuídos por toda a tela, nunca em faixa.
PROCEDURAL_KINDS = {
    "snowflakes_v", "snowflakes_d", "snowballs_v", "snowballs_d",
    "hearts", "notes", "lights", "stars", "smoke", "leaves", "snow",
}

VIDEO_CROSSFADE = 0.5
AUDIO_CROSSFADE = 10.0
IMAGE_SECONDS = 5.0
PARTICLE_SIZE = "1280x720"
PARTICLE_FRAMES = 192
PARTICLE_FPS = 24


def log(message: str) -> None:
    print(f"[NatalFilm] {message}", flush=True)


def natural_key(path: Path) -> tuple[list[Any], int]:
    parts = [int(part) if part.isdigit() else part.casefold() for part in re.split(r"(\d+)", path.name)]
    return parts, len(path.name)


def _unique(paths: list[Path], label: str) -> list[Path]:
    seen: set[str] = set()
    result: list[Path] = []
    for path in paths:
        digest = _file_sha256(path)
        if digest in seen:
            log(f"{label} duplicado ignorado: {path.name}")
            continue
        seen.add(digest)
        result.append(path)
    return result


def collect_sources(source_dir: Path) -> tuple[list[Path], list[Path], list[Path]]:
    source_dir = Path(source_dir).resolve()
    if not source_dir.is_dir():
        raise FileNotFoundError(f"Pasta de origem não encontrada: {source_dir}")
    videos = sorted(
        (p for p in source_dir.iterdir()
         if p.is_file() and p.suffix.casefold() in VIDEO_SUFFIXES
         and not p.name.startswith(".")
         and not p.name.casefold().startswith("natal_vintage_musical")
         and not any(k in p.name.casefold() for k in ("mais-um", "stop-motion", "corrigido", "15-minutos"))),
        key=natural_key,
    )
    image_dirs = sorted((p for p in source_dir.iterdir() if p.is_dir() and p.name.casefold().startswith("imagens")),
                        key=lambda p: p.name.casefold())
    images: list[Path] = []
    for directory in image_dirs:
        images.extend(sorted(
            (p for p in directory.rglob("*") if p.is_file() and p.suffix.casefold() in IMAGE_SUFFIXES and not p.name.startswith(".")),
            key=natural_key,
        ))
    music_dir = source_dir / "musicas"
    if not music_dir.is_dir():
        raise FileNotFoundError(f"Pasta de músicas não encontrada: {music_dir}")
    tracks = sorted(
        (p for p in music_dir.iterdir() if p.is_file() and p.suffix.casefold() in AUDIO_SUFFIXES and not p.name.startswith(".")),
        key=natural_key,
    )
    videos = _unique(videos, "vídeo")
    images = _unique(images, "imagem")
    tracks = _unique(tracks, "música")
    if not videos:
        raise ValueError(f"Nenhum vídeo em {source_dir}")
    if not images:
        raise ValueError(f"Nenhuma imagem em {source_dir}")
    if not tracks:
        raise ValueError(f"Nenhuma música em {music_dir}")
    log(f"coletados {len(videos)} vídeos, {len(images)} imagens, {len(tracks)} músicas")
    return videos, images, tracks


def plan_playlist(tracks: list[Path]) -> tuple[list[Path], list[Path], int]:
    """Numeradas (01,02...) primeiro; normais por data de criação; 1 numerada a cada 5."""
    numbered: list[Path] = []
    normal: list[Path] = []
    for path in tracks:
        (numbered if NUMBERED_RE.match(path.name) else normal).append(path)
    numbered.sort(key=lambda p: int(NUMBERED_RE.match(p.name).group(1)))
    normal.sort(key=lambda p: (p.stat().st_ctime_ns, natural_key(p)[0], p.name.casefold()))
    if not numbered:
        raise ValueError("Nenhuma música numerada (01, 02, ...) encontrada")
    playlist = list(numbered)
    repeat_cursor = 0
    repeats = 0
    for index, path in enumerate(normal, start=1):
        playlist.append(path)
        if index % 5 == 0 and index < len(normal):
            playlist.append(numbered[repeat_cursor % len(numbered)])
            repeat_cursor += 1
            repeats += 1
    log(f"playlist: {len(numbered)} numeradas + {len(normal)} normais + {repeats} repetições = {len(playlist)} faixas")
    return playlist, numbered, repeats


def classify_particles(path: Path, index: int = 0) -> list[str]:
    """Escolhe os overlays de uma foto: clima/base + um acento natalino."""
    name = path.name.casefold()
    words = lambda *items: any(word in name for word in items)
    motion = words("walk", "stroll", "carriage", "sleigh", "flying", "moving", "passing", "skating", "sledding")
    snowy = words("snow", "winter", "ice", "sleigh", "frost", "alpine", "blizzard")
    night = words("night", "midnight", "star", "evening", "twilight", "lantern", "lit")
    outdoor = words("street", "square", "market", "village", "town", "plaza", "outside", "festival", "bridge")
    music = words("choir", "band", "music", "sing", "concert", "orchestra", "musician", "carol", "piano", "brass", "accordion", "jukebox", "vinyl")
    love = words("couple", "romantic", "hugging", "kiss", "love", "sharing", "together", "toast", "champagne")
    warm = words("fire", "fireplace", "warm", "dinner", "food", "cocoa", "baking", "table", "supper", "cocktail", "cookies")

    # Camada base (movimento principal da imagem parada).
    if snowy:
        balls = index % 3 == 0
        base = ("snowballs_d" if balls else "snowflakes_d") if motion else \
               ("snowballs_v" if balls else "snowflakes_v")
    elif night:
        base = "stars"
    elif warm:
        base = "smoke"
    elif outdoor:
        base = "lights"
    else:
        base = "leaves"
    kinds = [base]

    # Acento: notas para coral/banda, corações para amor/carinho, luzes para rua/praca.
    if music and "notes" not in kinds:
        kinds.append("notes")
    elif love and "hearts" not in kinds:
        kinds.append("hearts")
    elif outdoor and "lights" not in kinds and base != "stars":
        kinds.append("lights")
    return kinds[:2]


def _find_blender() -> Path | None:
    found = shutil.which("blender")
    if found:
        return Path(found)
    for candidate in BLENDER_CANDIDATES:
        if candidate.is_file():
            return candidate
    return None


def _fallback_particle_frames(target: Path, kind: str, frames: int, width: int, height: int) -> None:
    """Fallback determinístico em PIL se o Blender não estiver disponível."""
    from PIL import Image, ImageDraw, ImageFont, ImageFilter

    target.mkdir(parents=True, exist_ok=True)
    rng = random.Random({
        "snow": 11, "stars": 22, "smoke": 33, "leaves": 44,
        "snowflakes_v": 55, "snowflakes_d": 66, "snowballs_v": 77,
        "snowballs_d": 88, "hearts": 99, "notes": 111, "lights": 222,
        "watermark": 333, "opening": 444,
    }.get(kind, 999))
    count = {
        "snow": 150, "stars": 110, "smoke": 45, "leaves": 100,
        "snowflakes_v": 190, "snowflakes_d": 190, "snowballs_v": 170,
        "snowballs_d": 170, "hearts": 55, "notes": 90, "lights": 120,
    "bokeh": 60,
        "watermark": 0, "opening": 90,
    }[kind]
    particles = []
    for _ in range(count):
        particles.append({
            "x": rng.uniform(0, width), "y": rng.uniform(0, height),
            "r": rng.uniform(1.5, 5.0) if kind != "smoke" else rng.uniform(18, 55),
            "v": rng.uniform(0.4, 1.6), "drift": rng.uniform(-0.6, 0.6),
            "phase": rng.uniform(0, math.tau),
        })
    colors = {
        "snow": (255, 255, 255, 220), "stars": (255, 246, 200, 235),
        "smoke": (190, 195, 205, 45), "leaves": (120, 165, 70, 220),
        "snowflakes_v": (245, 250, 255, 235), "snowflakes_d": (245, 250, 255, 235),
        "snowballs_v": (255, 255, 255, 245), "snowballs_d": (255, 255, 255, 245),
        "hearts": (255, 70, 115, 220), "notes": (255, 220, 110, 235),
        "lights": (255, 200, 80, 235), "opening": (255, 246, 200, 235),
        "watermark": (255, 220, 160, 80), "bokeh": (255, 215, 90, 200),
    }
    for frame in range(1, frames + 1):
        layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(layer)
        color = colors[kind]
        if kind == "watermark":
            font_path = Path("C:/Windows/Fonts/SCRIPTBL.TTF")
            font = ImageFont.truetype(str(font_path), max(11, height // 24)) if font_path.is_file() else None
            silver = (220, 227, 240, 235)
            for line, y in (("Merry", height - 62), ("Christmas", height - 44)):
                box = draw.textbbox((0, 0), line, font=font)
                draw.text((width - (box[2] - box[0]) - 20, y), line, font=font, fill=silver)
            for sx, sy in ((width - 22, height - 66), (width - 95, height - 66),
                           (width - 22, height - 30), (width - 95, height - 30)):
                pulse = 1 + int(2 * abs(math.sin(frame / 7 + sx)))
                # estrela +/x piscando
                draw.line((sx - 6, sy, sx + 6, sy), fill=(255, 255, 255, 240), width=1)
                draw.line((sx, sy - 6, sx, sy + 6), fill=(255, 255, 255, 240), width=1)
                draw.line((sx - 4, sy - 4, sx + 4, sy + 4), fill=(255, 255, 255, 200), width=1)
                draw.line((sx - 4, sy + 4, sx + 4, sy - 4), fill=(255, 255, 255, 200), width=1)
                if pulse > 2:
                    draw.ellipse((sx - 2, sy - 2, sx + 2, sy + 2), fill=(255, 255, 255, 255))
            layer.save(target / f"frame_{frame:04d}.png")
            continue
        if kind == "opening":
            font_path = Path("C:/Windows/Fonts/SCRIPTBL.TTF")
            font = ImageFont.truetype(str(font_path), max(28, height // 5)) if font_path.is_file() else None
            text = "Merry Christmas"
            box = draw.textbbox((0, 0), text, font=font)
            alpha = int(255 * min(1.0, frame / (frames * 0.1), (frames - frame) / (frames * 0.2)))
            draw.text(((width - (box[2] - box[0])) // 2, height // 3), text,
                      font=font, fill=(255, 220, 140, max(0, alpha)))
            sub = "Natal em Familia"
            sub_font = ImageFont.truetype("C:/Windows/Fonts/BASKVILL.TTF", max(16, height // 12))
            sub_box = draw.textbbox((0, 0), sub, font=sub_font)
            draw.text(((width - (sub_box[2] - sub_box[0])) // 2, height // 2 + 10), sub,
                      font=sub_font, fill=(255, 240, 205, max(0, alpha // 2)))
        for p in particles:
            y = (p["y"] + frame * p["v"] * (1 if kind in ("snow", "leaves", "snowflakes_v", "snowballs_v") else -1)) % height
            if kind in ("snowflakes_d", "snowballs_d"):
                x = (p["x"] + frame * p["v"] * 0.7) % width
            else:
                x = (p["x"] + math.sin(frame / 18 + p["phase"]) * p["drift"] * 18) % width
            r = p["r"]
            if kind in ("stars", "lights", "opening"):
                alpha = int(color[3] * (0.45 + 0.55 * abs(math.sin(frame / 10 + p["phase"]))))
                draw.ellipse((x - r, y - r, x + r, y + r), fill=(*color[:3], alpha))
            elif kind in ("snowflakes_v", "snowflakes_d"):
                for angle in range(3):
                    theta = angle * math.pi / 3
                    dx, dy = math.cos(theta) * r * 1.8, math.sin(theta) * r * 1.8
                    draw.line((x - dx, y - dy, x + dx, y + dy), fill=color, width=2)
            elif kind == "bokeh":
                draw.ellipse((x - r, y - r, x + r, y + r), fill=color)
            elif kind == "hearts":
                draw.polygon([(x, y + r), (x - r * 1.3, y - r * 0.6),
                              (x, y - r * 0.1), (x + r * 1.3, y - r * 0.6)], fill=color)
            elif kind == "notes":
                draw.ellipse((x - r, y + r, x + r, y + r * 2), fill=color)
                draw.rectangle((x + r - 1, y - r * 2, x + r + 1, y + r), fill=color)
            elif kind == "leaves":
                draw.polygon([(x - r, y), (x, y - r * 1.6), (x + r, y), (x, y + r * 1.6)], fill=color)
            else:
                draw.ellipse((x - r, y - r, x + r, y + r), fill=color)
        if kind == "bokeh":
            blur = 1.5 + 2.5 * abs(math.sin(frame / 14.0))
            layer = layer.filter(ImageFilter.GaussianBlur(radius=blur))
        layer.save(target / f"frame_{frame:04d}.png")


def ensure_particle_overlays(
    work_dir: Path, *, force: bool = False, force_kinds: set[str] | None = None,
) -> dict[str, Path]:
    """Renderiza (e cacheia) os overlays RGBA; permite regerar só alguns tipos."""
    cache = PARTICLE_CACHE
    cache.mkdir(parents=True, exist_ok=True)
    outputs = {kind: cache / f"overlay_{kind}.mov" for kind in PARTICLE_KINDS}
    requested = set(force_kinds or ())
    if force and not requested:
        requested = set(PARTICLE_KINDS)
    missing = [
        kind for kind in PARTICLE_KINDS
        if kind in requested or not outputs[kind].is_file() or outputs[kind].stat().st_size <= 1000
    ]
    if not missing:
        log("overlays de partículas reaproveitados do cache")
        return outputs
    log(f"regerando overlays: {', '.join(missing)}")
    width, height = (int(v) for v in PARTICLE_SIZE.lower().split("x"))
    frames_dir = work_dir / "particles_png"
    frames_dir.mkdir(parents=True, exist_ok=True)
    procedural = [kind for kind in missing if kind in PROCEDURAL_KINDS]
    blender_missing = [kind for kind in missing if kind not in PROCEDURAL_KINDS]
    for kind in procedural:
        log(f"partícula procedural (tela cheia): {kind}")
        _fallback_particle_frames(frames_dir / kind, kind, PARTICLE_FRAMES, width, height)
    ok = not blender_missing
    blender = _find_blender() if blender_missing else None
    if blender:
        try:
            command = [
                str(blender), "-b", "-P", str(ROOT / "scripts" / "render_natal_particles.py"), "--",
                "--out", str(frames_dir), "--size", PARTICLE_SIZE,
                "--frames", str(PARTICLE_FRAMES), "--fps", str(PARTICLE_FPS),
                "--kinds", ",".join(blender_missing),
            ]
            log(f"gerando overlays no Blender: {blender}")
            subprocess.run(command, check=True, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=1800)
            ok = all(list((frames_dir / kind).glob("frame_*.png")) for kind in blender_missing)
        except Exception as exc:
            log(f"Blender falhou ({exc}); usando fallback PIL")
    if not ok:
        for kind in blender_missing:
            _fallback_particle_frames(frames_dir / kind, kind, PARTICLE_FRAMES, width, height)
    for kind in missing:
        pngs = sorted((frames_dir / kind).glob("frame_*.png"))
        if not pngs:
            raise RuntimeError(f"Nenhum frame de partícula para {kind}")
        _run([
            FFMPEG_EXE, "-y", "-v", "error", "-framerate", str(PARTICLE_FPS),
            "-start_number", "1", "-i", str(frames_dir / kind / "frame_%04d.png"),
            "-c:v", "qtrle", "-pix_fmt", "argb", "-an", str(outputs[kind]),
        ])
        log(f"overlay {kind}: {outputs[kind].name} ({outputs[kind].stat().st_size // 1024} KB)")
    return outputs


def _base_video_filter(width: int, height: int, fps: int) -> str:
    return (
        f"scale={width}:{height}:force_original_aspect_ratio=decrease:flags=lanczos,"
        f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={fps},"
        f"settb=AVTB,format=yuv420p,setpts=PTS-STARTPTS"
    )


def _ken_burns_filter(duration: float, width: int, height: int, fps: int, index: int = 0) -> str:
    """Foto parada com movimento lento e suave (sem rotacao, sem tontura)."""
    d = max(duration, 0.1)
    zoom = 1.06
    sw, sh = int(width * zoom), int(height * zoom)
    sw += sw % 2
    sh += sh % 2
    direction = -1 if (index % 2) else 1
    pan_x = f"'((iw-ow)/2)+(iw-ow)*0.12*sin(2*PI*t/{(2*d):.3f})*{direction}'"
    pan_y = f"'((ih-oh)/2)+(ih-oh)*0.08*cos(2*PI*t/{(2*d):.3f})*{direction}'"
    return (
        f"scale={sw}:{sh}:force_original_aspect_ratio=increase:flags=lanczos,"
        f"crop={width}:{height}:x={pan_x}:y={pan_y},"
        f"setsar=1,fps={fps},settb=AVTB,format=yuv420p,setpts=PTS-STARTPTS"
    )


def _render_group(
    items: list[dict[str, Any]],
    overlays: dict[str, Path],
    output: Path,
    *,
    width: int,
    height: int,
    fps: int,
    fade: float,
    allow_nvenc: bool,
    watermark: Path | None = None,
    opening: Path | None = None,
    apply_opening: bool = False,
    watermark_scale: float = 1.0,
) -> float:
    """Renderiza clipes com partículas, marca d'água e xfade suave num único ffmpeg."""
    if not items:
        raise ValueError("Grupo vazio")
    command = [FFMPEG_EXE, "-y", "-v", "error"]
    for item in items:
        if item["kind"] == "video":
            command += ["-ss", f"{float(item.get('start') or 0.0):.3f}", "-t", f"{item['duration']:.3f}",
                        "-i", str(item["path"])]
        else:
            command += ["-loop", "1", "-framerate", str(fps), "-t", f"{item['duration']:.3f}",
                        "-i", str(item["path"])]

    # Overlays por foto (somente imagens estáticas) — até dois por foto.
    overlay_index: dict[int, list[int]] = {}
    for position, item in enumerate(items):
        if item["kind"] != "image":
            continue
        particles = item.get("particle") or ["leaves"]
        if isinstance(particles, str):
            particles = [particles]
        overlay_index[position] = []
        for kind in particles:
            if kind not in overlays:
                continue
            overlay_index[position].append(sum(1 for token in command if token == "-i"))
            command += ["-stream_loop", "-1", "-i", str(overlays[kind])]

    watermark_index = None
    if watermark is not None:
        watermark_index = sum(1 for token in command if token == "-i")
        command += ["-stream_loop", "-1", "-i", str(watermark)]
    opening_index = None
    if apply_opening and opening is not None:
        opening_index = sum(1 for token in command if token == "-i")
        command += ["-i", str(opening)]

    filters: list[str] = []
    durations: list[float] = []
    final_labels: list[str] = []
    for i, item in enumerate(items):
        duration = float(item["duration"])
        durations.append(duration)
        label = f"c{i}"
        if item["kind"] == "video":
            filters.append(
                f"[{i}:v]{_base_video_filter(width, height, fps)},"
                f"trim=duration={duration:.3f},setpts=PTS-STARTPTS[{label}]"
            )
        else:
            filters.append(f"[{i}:v]{_ken_burns_filter(duration, width, height, fps, i)}[im{i}]")
            label = f"im{i}"
            for seq, ov in enumerate(overlay_index.get(i, [])):
                out = f"pic{i}_{seq}"
                filters.append(
                    f"[{ov}:v]scale={width}:{height}:flags=lanczos,format=rgba,"
                    f"trim=duration={duration:.3f},setpts=PTS-STARTPTS[ov{i}_{seq}]"
                )
                filters.append(f"[{label}][ov{i}_{seq}]overlay=0:0:format=auto[{out}]")
                label = out
        final_labels.append(label)

    # Marca d'água discreta em TODO o vídeo (fotos e clipes).
    if watermark_index is not None:
        branches = "".join(f"[wm{k}]" for k in range(len(items)))
        filters.append(f"[{watermark_index}:v]format=rgba,split={len(items)}{branches}")
        wm_w = max(1, int(width * watermark_scale))
        wm_h = max(1, int(height * watermark_scale))
        wm_x = width - wm_w - 12
        wm_y = height - wm_h - 12
        for i, duration in enumerate(durations):
            filters.append(
                f"[wm{i}]scale={wm_w}:{wm_h}:flags=lanczos,colorchannelmixer=aa=0.95,"
                f"trim=duration={duration:.3f},setpts=PTS-STARTPTS[wmf{i}]"
            )
            filters.append(
                f"[{final_labels[i]}][wmf{i}]overlay={wm_x}:{wm_y}:format=auto[cl{i}]"
            )
            final_labels[i] = f"cl{i}"

    # Saudação animada anos 50 apenas nos primeiros segundos do primeiro clipe.
    if opening_index is not None:
        duration = durations[0]
        filters.append(
            f"[{opening_index}:v]scale={width}:{height}:flags=lanczos,format=rgba,"
            f"trim=duration={duration:.3f},setpts=PTS-STARTPTS[intro]"
        )
        filters.append(f"[{final_labels[0]}][intro]overlay=0:0:format=auto:eof_action=pass[intro_clip]")
        final_labels[0] = "intro_clip"

    previous = final_labels[0]
    offset = durations[0] - fade
    for i in range(1, len(items)):
        name = f"x{i}"
        filters.append(
            f"[{previous}][{final_labels[i]}]xfade=transition=fade:duration={fade:.3f}:offset={offset:.3f}[{name}]"
        )
        previous = name
        offset += durations[i] - fade
    total = sum(durations) - fade * (len(items) - 1)
    command += ["-filter_complex", ";".join(filters), "-map", f"[{previous}]", "-an",
                "-t", f"{total:.3f}"]
    _encode_video(command, output, allow_nvenc=allow_nvenc)
    return probe_duration(output)


def _render_audio_transition(current: Path, next_track: Path, current_start: float,
                             duration: float, output: Path) -> None:
    """Crossfade suave (sentença S): a faixa que sai cai e a que entra sobe."""
    output.parent.mkdir(parents=True, exist_ok=True)
    filters = (
        f"[0:a]atrim=duration={duration:.3f},asetpts=PTS-STARTPTS[a];"
        f"[1:a]atrim=duration={duration:.3f},asetpts=PTS-STARTPTS[b];"
        f"[a][b]acrossfade=d={duration:.3f}:c1=qsin:c2=qsin[out]"
    )
    _run([
        FFMPEG_EXE, "-y", "-v", "error",
        "-ss", f"{current_start:.3f}", "-i", str(current),
        "-i", str(next_track),
        "-filter_complex", filters, "-map", "[out]", "-t", f"{duration:.3f}",
        "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", str(output),
    ])


def build_audio(playlist: list[Path], work_dir: Path, *, fade: float) -> tuple[Path, float]:
    """Normaliza e concatena a playlist com acrossfade, sem loop integral."""
    normalized_dir = work_dir / "audio_normalized"
    normalized_dir.mkdir(parents=True, exist_ok=True)
    normalized: list[Path] = []
    for index, track in enumerate(playlist):
        out = normalized_dir / f"track_{index:03d}.wav"
        log(f"normalizando música {index + 1}/{len(playlist)}: {track.name}")
        _normalize_track(track, out)
        normalized.append(out)
    durations = [probe_duration(path) for path in normalized]
    segments_dir = work_dir / "audio_segments"
    segments_dir.mkdir(parents=True, exist_ok=True)
    pieces: list[Path] = []
    for index, duration in enumerate(durations):
        if index == 0:
            start, length = 0.0, duration - (fade if len(durations) > 1 else 0.0)
        elif index == len(durations) - 1:
            start, length = fade, duration - fade
        else:
            start, length = fade, duration - 2 * fade
        if length <= 0.05:
            raise ValueError(f"Música curta demais para crossfade: {playlist[index].name}")
        out = segments_dir / f"body_{index:03d}.wav"
        _render_audio_body(normalized[index], start, length, out)
        pieces.append(out)
        if index < len(durations) - 1:
            trans = segments_dir / f"xfade_{index:03d}.wav"
            _render_audio_transition(normalized[index], normalized[index + 1],
                                     durations[index] - fade, fade, trans)
            pieces.append(trans)
    audio = work_dir / "audio_playlist.wav"
    _concat_files(pieces, audio, work_dir=work_dir, label="audio_playlist")
    actual = probe_duration(audio)
    expected = sum(durations) - fade * (len(durations) - 1)
    if abs(actual - expected) > 0.5:
        raise RuntimeError(f"Duração de áudio inesperada: {actual:.3f}s vs {expected:.3f}s")
    log(f"trilha sonora: {len(playlist)} faixas, {actual:.1f}s ({actual / 60:.2f} min)")
    return audio, actual


def _video_groups(
    videos: list[Path], images: list[Path], video_durations: list[float],
    overlay_override: list[str] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Fase 1 = todos os vídeos; fase 2 = 3 vídeos + 3 imagens por bloco."""
    phase1 = [
        {"kind": "video", "path": path, "start": 0.0, "duration": duration}
        for path, duration in zip(videos, video_durations)
    ]
    phase2: list[list[dict[str, Any]]] = []
    image_count = len(images)
    for group_index in range(math.ceil(image_count / 3)):
        group: list[dict[str, Any]] = []
        for slot in range(3):
            index = (group_index * 3 + slot) % len(videos)
            group.append({"kind": "video", "path": videos[index], "start": 0.0,
                          "duration": video_durations[index], "particle": None})
        for slot in range(3):
            index = (group_index * 3 + slot) % image_count
            path = images[index]
            group.append({"kind": "image", "path": path, "start": 0.0,
                          "duration": IMAGE_SECONDS,
                           "particle": (overlay_override if overlay_override else classify_particles(path, index)),
        })
        phase2.append(group)
    return phase1, phase2


def build_video(
    phase1: list[dict[str, Any]],
    phase2_groups: list[list[dict[str, Any]]],
    overlays: dict[str, Path],
    work_dir: Path,
    target_seconds: float,
    *,
    width: int,
    height: int,
    fps: int,
    fade: float,
    allow_nvenc: bool,
    watermark_scale: float = 1.0,
) -> Path:
    group_dir = work_dir / "video_groups"
    group_dir.mkdir(parents=True, exist_ok=True)

    watermark = overlays.get(WATERMARK_KIND)
    opening = overlays.get(OPENING_KIND)
    log(f"fase 1: {len(phase1)} vídeos em sequência (crossfade {fade:.2f}s)")
    phase1_file = group_dir / "phase_01.mp4"
    _render_group(phase1, overlays, phase1_file, width=width, height=height, fps=fps,
                  fade=fade, allow_nvenc=allow_nvenc, watermark=watermark,
                  opening=opening, apply_opening=True, watermark_scale=watermark_scale)
    rendered_groups: list[Path] = []
    for index, group in enumerate(phase2_groups):
        out = group_dir / f"phase2_{index:04d}.mp4"
        log(f"fase 2: bloco {index + 1}/{len(phase2_groups)} (3 vídeos + 3 imagens)")
        _render_group(group, overlays, out, width=width, height=height, fps=fps,
                      fade=fade, allow_nvenc=allow_nvenc, watermark=watermark,
                      watermark_scale=watermark_scale)
        rendered_groups.append(out)

    group_durations = [probe_duration(path) for path in rendered_groups]
    intro, loop, _plan = _build_cycle(
        rendered_groups, group_durations, fade, work_dir,
        kind="video", width=width, height=height, allow_nvenc=allow_nvenc,
    )
    intro_duration = probe_duration(intro)
    head_dir = work_dir / "video_head"
    head_dir.mkdir(parents=True, exist_ok=True)
    phase1_cut = head_dir / "phase1_cut.mp4"
    transition = head_dir / "phase1_to_phase2.mp4"
    intro_cut = head_dir / "phase2_intro_cut.mp4"
    _trim_media(phase1_file, max(0.1, probe_duration(phase1_file) - fade), phase1_cut,
                kind="video", width=width, height=height, allow_nvenc=allow_nvenc)
    from core.long_music_video import _render_video_transition
    _render_video_transition(phase1_file, intro, probe_duration(phase1_file) - fade, fade,
                             transition, width, height, allow_nvenc=allow_nvenc)
    # Corta o começo do intro (já consumido pelo crossfade) sem reencodear o restante.
    _run([
        FFMPEG_EXE, "-y", "-v", "error", "-ss", f"{fade:.3f}", "-i", str(intro),
        "-map", "0:v:0", "-c:v", "copy", "-avoid_negative_ts", "make_zero", str(intro_cut),
    ])
    head_parts = [phase1_cut, transition, intro_cut]
    head = work_dir / "video_head.mp4"
    _concat_files(head_parts, head, work_dir=work_dir, label="video_head")

    remaining = target_seconds - probe_duration(head)
    if remaining <= 0:
        final = work_dir / "video_filled.mp4"
        _trim_media(head, target_seconds, final, kind="video", width=width, height=height,
                    allow_nvenc=allow_nvenc)
        return final
    # O intro já foi consumido pela cabeça; repetimos somente o ciclo sem salto.
    loop_duration = probe_duration(loop)
    full_loops = int(remaining // loop_duration)
    parts: list[Path] = [loop] * full_loops
    partial_remaining = remaining - full_loops * loop_duration
    if partial_remaining > 0.05:
        partial = work_dir / "loop_partial.mp4"
        _trim_media(loop, partial_remaining, partial, kind="video", width=width,
                    height=height, allow_nvenc=allow_nvenc)
        parts.append(partial)
    if not parts:
        raise RuntimeError("Não foi possível preencher a duração restante do vídeo")
    loop_filled = work_dir / "video_loop_filled.mp4"
    _concat_files(parts, loop_filled, work_dir=work_dir, label="video_loop_filled")
    final = work_dir / "video_filled.mp4"
    _concat_files([head, loop_filled], final, work_dir=work_dir, label="video_final")
    return final


def render_natal_music_film(
    source_dir: Path,
    output_path: Path,
    *,
    resolution: str = "1080",
    allow_nvenc: bool = True,
    with_cta: bool = True,
    force_particles: bool = False,
    force_overlay_kinds: set[str] | None = None,
    max_minutes: float | None = None,
    watermark_scale: float = 1.0,
    overlay_kinds_override: list[str] | None = None,
) -> dict[str, Any]:
    started = time.perf_counter()
    source_dir = Path(source_dir).resolve()
    output_path = Path(output_path).resolve()
    if output_path.exists():
        raise FileExistsError(f"Saída já existe: {output_path} (use --force para sobrescrever)")
    if resolution not in ("1080", "720"):
        raise ValueError("Resolução inválida; use 1080 ou 720")
    width, height = (1920, 1080) if resolution == "1080" else (1280, 720)

    videos, images, tracks = collect_sources(source_dir)
    playlist, numbered, repeats = plan_playlist(tracks)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    work_dir = output_path.parent / f".{output_path.stem}_natal_{stamp}"
    work_dir.mkdir(parents=True, exist_ok=False)
    log(f"área de trabalho: {work_dir}")
    manifest: dict[str, Any] = {
        "source": str(source_dir), "output": str(output_path),
        "resolution": f"{width}x{height}", "fps": VIDEO_FPS,
        "video_crossfade": VIDEO_CROSSFADE, "audio_crossfade": AUDIO_CROSSFADE,
        "numbered": [p.name for p in numbered], "repeats": repeats,
        "videos": len(videos), "images": len(images),
    }
    try:
        if max_minutes is not None and max_minutes > 0:
            cap = float(max_minutes) * 60.0
            durations = [probe_duration(p) for p in playlist]
            keep = 0
            cum = 0.0
            for i, d in enumerate(durations):
                cum += d
                keep = i + 1
                if cum - AUDIO_CROSSFADE * max(0, keep - 1) >= cap:
                    break
            if keep < len(playlist):
                playlist = playlist[:keep]
                log(f"teste: usando {keep} faixas (~{cum:.0f}s) para {max_minutes:.2f} min")
        audio, target_seconds = build_audio(playlist, work_dir, fade=AUDIO_CROSSFADE)
        if max_minutes is not None and max_minutes > 0:
            cap = float(max_minutes) * 60.0
            if target_seconds > cap:
                trimmed = work_dir / "audio_trimmed.wav"
                _trim_media(audio, cap, trimmed, kind="audio", width=width, height=height,
                            allow_nvenc=allow_nvenc)
                audio = trimmed
                target_seconds = cap
                log(f"duração limitada a {max_minutes:.2f} min ({target_seconds:.1f}s)")
        manifest["playlist"] = [
            {"index": i + 1, "file": p.name,
             "role": ("numerada" if NUMBERED_RE.match(p.name) else "normal")}
            for i, p in enumerate(playlist)
        ]
        manifest["target_seconds"] = round(target_seconds, 3)

        overlays = ensure_particle_overlays(
            work_dir, force=force_particles, force_kinds=force_overlay_kinds,
        )
        video_durations = [probe_duration(path) for path in videos]
        phase1, phase2 = _video_groups(videos, images, video_durations, overlay_kinds_override)
        manifest["phase1_videos"] = len(phase1)
        manifest["phase2_blocks"] = len(phase2)
        filled_video = build_video(
            phase1, phase2, overlays, work_dir, target_seconds,
            width=width, height=height, fps=VIDEO_FPS, fade=VIDEO_CROSSFADE,
            allow_nvenc=allow_nvenc, watermark_scale=watermark_scale,
        )

        temporary = output_path.with_name(f".{output_path.stem}.tmp.mp4")
        _run([
            FFMPEG_EXE, "-y", "-v", "error", "-i", str(filled_video), "-i", str(audio),
            "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
            "-af", f"apad=whole_dur={target_seconds:.3f}", "-c:a", "aac", "-b:a", "192k",
            "-t", f"{target_seconds:.3f}", "-movflags", "+faststart", str(temporary),
        ])
        final_source = temporary
        if with_cta:
            from core.cta_video_overlay import plan_long_music_ctas
            from core.long_music_video import _apply_long_music_ctas

            cta_plan = plan_long_music_ctas(target_seconds, work_dir / "cta", width=width, height=height)
            log(f"CTA: {len(cta_plan['events'])} eventos (a cada 300 s + final com áudio)")
            cta_output = work_dir / "final_com_cta.mp4"
            _apply_long_music_ctas(
                temporary, cta_plan, cta_output, work_dir,
                width=width, height=height, target_seconds=target_seconds,
                allow_nvenc=allow_nvenc,
            )
            final_source = cta_output
            manifest["cta_events"] = len(cta_plan["events"])
        streams = _probe_streams(final_source)
        if not streams["has_audio"]:
            raise RuntimeError("Arquivo final sem áudio")
        if abs(streams["duration"] - target_seconds) > 0.75:
            raise RuntimeError(f"Duração final incorreta: {streams['duration']:.3f}s != {target_seconds:.3f}s")
        if streams["width"] != width or streams["height"] != height:
            raise RuntimeError(f"Resolução final incorreta: {streams['width']}x{streams['height']}")
        manifest.update({
            "ok": True, "duration": round(streams["duration"], 3),
            "duration_minutes": round(streams["duration"] / 60, 2),
            "width": streams["width"], "height": streams["height"],
            "elapsed_seconds": round(time.perf_counter() - started, 1),
        })
        os.replace(str(final_source), str(output_path))
        (output_path.parent / f".{output_path.stem}_natal_manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        shutil.rmtree(work_dir, ignore_errors=True)
        log(f"CONCLUÍDO: {output_path} ({manifest['duration_minutes']} min, "
            f"{manifest['elapsed_seconds']}s de render)")
        return manifest
    except Exception:
        log(f"FALHA: área de trabalho preservada em {work_dir}")
        (work_dir / "manifest_parcial.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        raise


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Filme musical de Natal com playlist numerada e overlays Blender")
    parser.add_argument("--source", required=True, help="Pasta com vídeos, imagens e musicas/")
    parser.add_argument("--output", default="", help="MP4 final (padrão: <source>/natal_vintage_musical.mp4)")
    parser.add_argument("--resolution", choices=("1080", "720"), default="1080")
    parser.add_argument("--disable-nvenc", action="store_true")
    parser.add_argument("--no-cta", action="store_true")
    parser.add_argument("--force-particles", action="store_true")
    parser.add_argument("--force-opening", action="store_true", help="Regera somente a saudação de abertura")
    parser.add_argument("--force-overlay-kind", action="append", default=[],
                        help="Regera só este tipo de overlay (pode repetir): snowflakes_v, notes, watermark...")
    parser.add_argument("--max-minutes", type=float, default=None, help="Limita a duração (ex.: 5 para teste)")
    parser.add_argument("--watermark-scale", type=float, default=1.0, help="Escala do logo Merry Christmas (0.5 = metade)")
    parser.add_argument("--overlay-kind", action="append", default=None,
                        help="Força este overlay em todas as imagens (pode repetir): bokeh, notes...")
    parser.add_argument("--force", action="store_true", help="Sobrescreve saída existente")
    args = parser.parse_args(argv)
    source = Path(args.source).resolve()
    output = Path(args.output).resolve() if args.output else source / "natal_vintage_musical.mp4"
    if output.exists():
        if not args.force:
            parser.error(f"Saída já existe: {output} (use --force)")
        output.unlink()
    render_natal_music_film(
        source, output, resolution=args.resolution,
        allow_nvenc=not args.disable_nvenc, with_cta=not args.no_cta,
        force_particles=args.force_particles,
        force_overlay_kinds=({OPENING_KIND} if args.force_opening else None)
        or (set(args.force_overlay_kind) if args.force_overlay_kind else None),
        max_minutes=args.max_minutes,
        watermark_scale=args.watermark_scale,
        overlay_kinds_override=args.overlay_kind,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

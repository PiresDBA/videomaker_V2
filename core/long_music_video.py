# -*- coding: utf-8 -*-
"""Filmes musicais longos, sem narração ou avatares, com loop e crossfade.

A opção é isolada do pipeline principal. Ela normaliza os vídeos para 16:9,
descarta o áudio original, mixa as músicas em uma trilha contínua e repete o
playlist até a duração-alvo. O ciclo em loop começa e termina no mesmo estado
visual/sonoro, incluindo o crossfade do último vídeo/música para o primeiro.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from config import FFMPEG_EXE, FFPROBE_EXE, VIDEO_FPS, get_h264_encoder_args

VIDEO_EXTENSIONS = (".mp4", ".mov", ".mkv", ".webm", ".avi")
AUDIO_EXTENSIONS = (".mp3", ".wav", ".m4a", ".flac", ".ogg", ".aac")


def _natural_key(path: Path) -> tuple[int, list[Any], int]:
    parts = [int(part) if part.isdigit() else part.casefold() for part in re.split(r"(\d+)", path.name)]
    copy_penalty = 1 if re.search(r"\s*\(\d+\)$", path.stem) else 0
    return copy_penalty, parts, len(path.name)


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _is_visible_media(path: Path, extensions: tuple[str, ...]) -> bool:
    """Ignora intermediários ocultos/temporários que não fazem parte do playlist."""
    name = path.name.casefold()
    return (
        path.is_file()
        and not name.startswith(".")
        and ".tmp." not in name
        and path.suffix.casefold() in extensions
    )


def collect_media(
    video_dir: Path,
    music_dir: Path,
    *,
    output_path: Path | None = None,
    excluded_paths: list[Path] | None = None,
    extra_music_dirs: list[Path] | None = None,
) -> tuple[list[Path], list[Path]]:
    """Lista mídia em ordem natural, sem saída/CTAs e sem duplicatas exatas."""
    video_dir = Path(video_dir).resolve()
    music_dirs = [Path(music_dir).resolve()] + [Path(path).resolve() for path in (extra_music_dirs or [])]
    if not video_dir.is_dir():
        raise FileNotFoundError(f"Diretório de vídeos não encontrado: {video_dir}")
    for directory in music_dirs:
        if not directory.is_dir():
            raise FileNotFoundError(f"Diretório de músicas não encontrado: {directory}")
    excluded = {Path(path).resolve() for path in (excluded_paths or [])}
    if output_path:
        excluded.add(Path(output_path).resolve())
    video_candidates = sorted(
        (p for p in video_dir.iterdir() if _is_visible_media(p, VIDEO_EXTENSIONS) and p.resolve() not in excluded),
        key=_natural_key,
    )
    videos: list[Path] = []
    seen_hashes: set[str] = set()
    for path in video_candidates:
        digest = _file_sha256(path)
        if digest in seen_hashes:
            print(f"[LongMusic] vídeo duplicado ignorado: {path.name}", flush=True)
            continue
        seen_hashes.add(digest)
        videos.append(path)
    track_candidates: list[Path] = []
    for directory in music_dirs:
        track_candidates.extend(sorted(
            (p for p in directory.iterdir() if _is_visible_media(p, AUDIO_EXTENSIONS) and p.resolve() not in excluded),
            key=_natural_key,
        ))
    tracks: list[Path] = []
    seen_track_hashes: set[str] = set()
    for path in track_candidates:
        digest = _file_sha256(path)
        if digest in seen_track_hashes:
            print(f"[LongMusic] música duplicada ignorada: {path.name}", flush=True)
            continue
        seen_track_hashes.add(digest)
        tracks.append(path)
    if not videos:
        raise ValueError(f"Nenhum vídeo suportado em {video_dir}. Use: {', '.join(VIDEO_EXTENSIONS)}")
    if not tracks:
        raise ValueError(f"Nenhuma música suportada nos diretórios informados. Use: {', '.join(AUDIO_EXTENSIONS)}")
    return videos, tracks


def probe_duration(path: Path) -> float:
    command = [
        FFPROBE_EXE,
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(path),
    ]
    result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
    if result.returncode != 0:
        raise RuntimeError(f"ffprobe falhou em {path.name}: {(result.stderr or '')[-400:]}")
    try:
        duration = float((result.stdout or "").strip())
    except ValueError as exc:
        raise RuntimeError(f"Duração inválida para {path.name}") from exc
    if duration <= 0:
        raise RuntimeError(f"Arquivo sem duração válida: {path.name}")
    return duration


def _probe_streams(path: Path) -> dict[str, Any]:
    command = [
        FFPROBE_EXE,
        "-v",
        "error",
        "-show_entries",
        "format=duration:stream=codec_type,width,height",
        "-of",
        "json",
        str(path),
    ]
    result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
    if result.returncode != 0:
        raise RuntimeError(f"ffprobe final falhou: {(result.stderr or '')[-400:]}")
    data = json.loads(result.stdout or "{}")
    streams = data.get("streams") or []
    video = next((row for row in streams if row.get("codec_type") == "video"), {})
    return {
        "duration": float(data.get("format", {}).get("duration") or 0.0),
        "width": int(video.get("width") or 0),
        "height": int(video.get("height") or 0),
        "has_audio": any(row.get("codec_type") == "audio" for row in streams),
    }


def effective_crossfade(durations: list[float], requested: float) -> float:
    """Limita o dissolve para não consumir o corpo de clipes muito curtos."""
    if not durations:
        raise ValueError("Lista de durações vazia")
    minimum = min(durations)
    if requested <= 0:
        return 0.0
    return round(min(float(requested), minimum * 0.25, 5.0), 3)


def build_cycle_plan(durations: list[float], crossfade: float) -> dict[str, Any]:
    """Monta a introdução e um ciclo perfeito com último -> primeiro.

    O primeiro clipe da introdução não tem crossfade de entrada. Os cicculos
    seguintes começam depois do crossfade de entrada, no mesmo estado em que o
    ciclo anterior termina. Por isso o arquivo de ciclo pode ser repetido sem
    salto na emenda.
    """
    values = [float(value) for value in durations]
    if not values or any(value <= 0 for value in values):
        raise ValueError("Durações inválidas para o ciclo")
    fade = effective_crossfade(values, crossfade)
    body_specs: dict[str, tuple[int, float, float]] = {}
    transition_specs: dict[str, tuple[int, int, float]] = {}
    if fade <= 0:
        for index, duration in enumerate(values):
            body_specs[f"body_{index}"] = (index, 0.0, duration)
        intro_order = [f"body_{index}" for index in range(len(values))]
        loop_order = list(intro_order)
    else:
        body_specs["intro_0"] = (0, 0.0, values[0] - fade)
        body_specs["loop_0"] = (0, fade, values[0] - 2 * fade)
        for index in range(1, len(values)):
            body_specs[f"body_{index}"] = (index, fade, values[index] - 2 * fade)
        for index in range(len(values)):
            transition_specs[f"transition_{index}"] = (index, (index + 1) % len(values), fade)
        shared_order: list[str] = []
        for index in range(len(values)):
            shared_order.append(f"transition_{index}")
            if index + 1 < len(values):
                shared_order.append(f"body_{index + 1}")
        intro_order = ["intro_0", *shared_order]
        loop_order = ["loop_0", *shared_order]
    invalid = [name for name, (_index, _start, duration) in body_specs.items() if duration <= 0.05]
    if invalid:
        raise ValueError(f"Crossfade grande demais para os clipes: {invalid}")
    def _segment_duration(name: str) -> float:
        if name in body_specs:
            return body_specs[name][2]
        return transition_specs[name][2]

    intro_duration = sum(_segment_duration(name) for name in intro_order)
    loop_duration = sum(_segment_duration(name) for name in loop_order)
    return {
        "crossfade": fade,
        "body_specs": body_specs,
        "transition_specs": transition_specs,
        "intro_order": intro_order,
        "loop_order": loop_order,
        "intro_duration": round(intro_duration, 3),
        "loop_duration": round(loop_duration, 3),
    }


def _run(command: list[str], *, timeout: int = 3600) -> None:
    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    if result.returncode != 0:
        raise RuntimeError((result.stderr or result.stdout or "FFmpeg falhou")[-1200:])


def _video_filter(width: int, height: int) -> str:
    return (
        f"scale={width}:{height}:force_original_aspect_ratio=decrease:flags=lanczos,"
        f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=black,"
        f"setsar=1,fps={VIDEO_FPS},settb=AVTB,format=yuv420p,setpts=PTS-STARTPTS"
    )


def _encode_video(command: list[str], output: Path, *, allow_nvenc: bool) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    encoder = get_h264_encoder_args(quality="fast", allow_nvenc=allow_nvenc)
    try:
        _run(command + encoder + [str(output)])
    except Exception:
        if "h264_nvenc" not in encoder:
            raise
        _run(command + get_h264_encoder_args(quality="fast", allow_nvenc=False) + [str(output)])


def _render_video_body(
    source: Path,
    start: float,
    duration: float,
    output: Path,
    width: int,
    height: int,
    *,
    allow_nvenc: bool,
) -> None:
    command = [
        FFMPEG_EXE, "-y", "-v", "error", "-ss", f"{start:.3f}", "-i", str(source),
        "-t", f"{duration:.3f}", "-an", "-vf", _video_filter(width, height),
    ]
    _encode_video(command, output, allow_nvenc=allow_nvenc)


def _render_video_transition(
    current: Path,
    next_video: Path,
    current_start: float,
    duration: float,
    output: Path,
    width: int,
    height: int,
    *,
    allow_nvenc: bool,
) -> None:
    filters = (
        f"[0:v]{_video_filter(width, height)},trim=duration={duration:.3f},setpts=PTS-STARTPTS[a];"
        f"[1:v]{_video_filter(width, height)},trim=duration={duration:.3f},setpts=PTS-STARTPTS[b];"
        f"[a][b]xfade=transition=fade:duration={duration:.3f}:offset=0[v]"
    )
    command = [
        FFMPEG_EXE, "-y", "-v", "error",
        "-ss", f"{current_start:.3f}", "-i", str(current),
        "-i", str(next_video),
        "-filter_complex", filters, "-map", "[v]", "-t", f"{duration:.3f}", "-an",
    ]
    _encode_video(command, output, allow_nvenc=allow_nvenc)


def _normalize_track(source: Path, output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    _run([
        FFMPEG_EXE, "-y", "-v", "error", "-i", str(source), "-vn",
        "-af", "aresample=48000,loudnorm=I=-14:TP=-1.5:LRA=11",
        "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", str(output),
    ])


def _render_audio_body(source: Path, start: float, duration: float, output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    _run([
        FFMPEG_EXE, "-y", "-v", "error", "-ss", f"{start:.3f}", "-i", str(source),
        "-t", f"{duration:.3f}", "-vn", "-ac", "2", "-ar", "48000",
        "-c:a", "pcm_s16le", str(output),
    ])


def _render_audio_transition(current: Path, next_track: Path, current_start: float, duration: float, output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    filters = (
        f"[0:a]atrim=duration={duration:.3f},asetpts=PTS-STARTPTS[a];"
        f"[1:a]atrim=duration={duration:.3f},asetpts=PTS-STARTPTS[b];"
        f"[a][b]acrossfade=d={duration:.3f}:c1=tri:c2=tri[out]"
    )
    _run([
        FFMPEG_EXE, "-y", "-v", "error",
        "-ss", f"{current_start:.3f}", "-i", str(current),
        "-i", str(next_track),
        "-filter_complex", filters, "-map", "[out]", "-t", f"{duration:.3f}",
        "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", str(output),
    ])


def _concat_files(files: list[Path], output: Path, *, work_dir: Path, label: str) -> None:
    if not files:
        raise ValueError(f"Nenhum arquivo para concatenar: {label}")
    output.parent.mkdir(parents=True, exist_ok=True)
    if len(files) == 1:
        shutil.copy2(files[0], output)
        return
    list_file = work_dir / f"{label}.concat.txt"
    list_file.write_text(
        "".join(f"file '{str(path.resolve()).replace(chr(39), chr(39) * 2)}'\n" for path in files),
        encoding="utf-8",
    )
    try:
        _run([
            FFMPEG_EXE, "-y", "-v", "error", "-f", "concat", "-safe", "0",
            "-i", str(list_file), "-c", "copy", str(output),
        ])
    finally:
        list_file.unlink(missing_ok=True)


def _build_cycle(
    sources: list[Path],
    durations: list[float],
    crossfade: float,
    work_dir: Path,
    *,
    kind: str,
    width: int = 1920,
    height: int = 1080,
    allow_nvenc: bool = True,
) -> tuple[Path, Path, dict[str, Any]]:
    plan = build_cycle_plan(durations, crossfade)
    segment_dir = work_dir / f"{kind}_segments"
    segment_dir.mkdir(parents=True, exist_ok=True)
    rendered: dict[str, Path] = {}
    total = len(plan["body_specs"]) + len(plan["transition_specs"])
    done = 0
    for name, (index, start, duration) in plan["body_specs"].items():
        output = segment_dir / f"{name}.{'mp4' if kind == 'video' else 'wav'}"
        if kind == "video":
            _render_video_body(sources[index], start, duration, output, width, height, allow_nvenc=allow_nvenc)
        else:
            _render_audio_body(sources[index], start, duration, output)
        rendered[name] = output
        done += 1
        print(f"[LongMusic:{kind}] segmento {done}/{total}: {name} ({duration:.2f}s)", flush=True)
    for name, (current_index, next_index, duration) in plan["transition_specs"].items():
        output = segment_dir / f"{name}.{'mp4' if kind == 'video' else 'wav'}"
        current_start = durations[current_index] - duration
        if kind == "video":
            _render_video_transition(
                sources[current_index], sources[next_index], current_start, duration,
                output, width, height, allow_nvenc=allow_nvenc,
            )
        else:
            _render_audio_transition(sources[current_index], sources[next_index], current_start, duration, output)
        rendered[name] = output
        done += 1
        print(f"[LongMusic:{kind}] segmento {done}/{total}: {name} ({duration:.2f}s)", flush=True)
    extension = "mp4" if kind == "video" else "wav"
    intro = work_dir / f"{kind}_cycle_intro.{extension}"
    loop = work_dir / f"{kind}_cycle_loop.{extension}"
    _concat_files([rendered[name] for name in plan["intro_order"]], intro, work_dir=work_dir, label=f"{kind}_intro")
    _concat_files([rendered[name] for name in plan["loop_order"]], loop, work_dir=work_dir, label=f"{kind}_loop")
    plan["intro_actual_duration"] = probe_duration(intro)
    plan["loop_actual_duration"] = probe_duration(loop)
    return intro, loop, plan


def _trim_media(
    source: Path,
    duration: float,
    output: Path,
    *,
    kind: str,
    width: int,
    height: int,
    allow_nvenc: bool,
) -> Path:
    if kind == "video":
        command = [
            FFMPEG_EXE, "-y", "-v", "error", "-i", str(source), "-t", f"{duration:.3f}",
            "-an", "-vf", _video_filter(width, height),
        ]
        _encode_video(command, output, allow_nvenc=allow_nvenc)
    else:
        _run([
            FFMPEG_EXE, "-y", "-v", "error", "-i", str(source), "-t", f"{duration:.3f}",
            "-vn", "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", str(output),
        ])
    return output


def _fill_to_target(
    intro: Path,
    loop: Path,
    target_seconds: float,
    work_dir: Path,
    *,
    kind: str,
    width: int,
    height: int,
    allow_nvenc: bool,
) -> Path:
    intro_duration = probe_duration(intro)
    loop_duration = probe_duration(loop)
    extension = "mp4" if kind == "video" else "wav"
    if target_seconds <= intro_duration + 0.001:
        output = work_dir / f"{kind}_filled.{extension}"
        return _trim_media(intro, target_seconds, output, kind=kind, width=width, height=height, allow_nvenc=allow_nvenc)
    remaining = target_seconds - intro_duration
    full_loops = int(remaining // loop_duration)
    remainder = remaining - full_loops * loop_duration
    files: list[Path] = [intro] + [loop] * full_loops
    if remainder > 0.05:
        partial = work_dir / f"{kind}_partial.{extension}"
        _trim_media(loop, remainder, partial, kind=kind, width=width, height=height, allow_nvenc=allow_nvenc)
        files.append(partial)
    output = work_dir / f"{kind}_filled.{extension}"
    _concat_files(files, output, work_dir=work_dir, label=f"{kind}_filled")
    return output


def _is_complete_cta_chunk(path: Path, duration: float, width: int, height: int) -> bool:
    """Valida um bloco existente antes de reaproveitá-lo numa retomada."""
    if not path.is_file():
        return False
    try:
        streams = _probe_streams(path)
    except Exception:
        return False
    return (
        streams["has_audio"]
        and streams["width"] == width
        and streams["height"] == height
        and abs(streams["duration"] - duration) <= 0.08
    )


def _archive_incomplete_cta(path: Path, archive_dir: Path, label: str) -> Path:
    """Preserva blocos/saídas incompletos; FFmpeg nunca sobrescreve a evidência."""
    archive_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    archived = archive_dir / f"{path.stem}.{label}_{stamp}{path.suffix}"
    shutil.move(str(path), str(archived))
    print(f"[LongMusic:CTA] preservado: {archived}", flush=True)
    return archived


def _apply_long_music_ctas(
    base_video: Path,
    cta_plan: dict[str, Any],
    output_path: Path,
    work_dir: Path,
    *,
    width: int,
    height: int,
    target_seconds: float,
    allow_nvenc: bool,
    reuse_complete_chunks: bool = False,
) -> Path:
    """Aplica CTAs em blocos de 5 minutos, sem criar um filtergraph gigante."""
    events = list(cta_plan.get("events") or [])
    if not events:
        shutil.copy2(base_video, output_path)
        return output_path
    chunk_dir = work_dir / "cta_chunks"
    chunk_dir.mkdir(parents=True, exist_ok=True)
    chunk_seconds = 300.0
    chunk_count = max(1, int((target_seconds + chunk_seconds - 0.001) // chunk_seconds))
    chunks: list[Path] = []
    final_audio = cta_plan.get("audio_wav")
    for index in range(chunk_count):
        start = index * chunk_seconds
        duration = min(chunk_seconds, target_seconds - start)
        if duration <= 0:
            continue
        end = start + duration
        local_events = [
            event for event in events
            if float(event.get("timeline_start") or 0.0) < end - 0.001
            and float(event.get("timeline_start") or 0.0) + float(event.get("duration") or 0.0) > start + 0.001
        ]
        chunk_path = chunk_dir / f"chunk_{index:04d}.mp4"
        if reuse_complete_chunks and _is_complete_cta_chunk(chunk_path, duration, width, height):
            chunks.append(chunk_path)
            print(f"[LongMusic:CTA] bloco {index + 1}/{chunk_count} reaproveitado ({len(local_events)} CTA)", flush=True)
            continue
        if chunk_path.exists():
            _archive_incomplete_cta(chunk_path, chunk_dir / "_archive", "incomplete")
        if not local_events:
            command = [
                FFMPEG_EXE, "-y", "-v", "error", "-ss", f"{start:.3f}", "-i", str(base_video),
                "-t", f"{duration:.3f}", "-map", "0:v:0", "-map", "0:a:0",
                "-vf", _video_filter(width, height), "-c:a", "copy",
            ]
            _encode_video(command, chunk_path, allow_nvenc=allow_nvenc)
        else:
            command = [
                FFMPEG_EXE, "-y", "-v", "error", "-ss", f"{start:.3f}", "-i", str(base_video),
            ]
            for event in local_events:
                command += ["-i", str(event["path"])]
            has_final_audio = any(event.get("position") == "final" for event in local_events) and final_audio
            audio_index = 1 + len(local_events)
            if has_final_audio:
                command += ["-i", str(final_audio)]
            filters = ["[0:v]setpts=PTS-STARTPTS[base]"]
            previous = "base"
            for event_index, event in enumerate(local_events, start=1):
                local_start = float(event["timeline_start"]) - start
                local_end = local_start + float(event["duration"])
                overlay_label = f"ov{event_index}"
                video_label = f"v{event_index}"
                filters.append(
                    f"[{event_index}:v]setpts=PTS-STARTPTS+{local_start:.3f}/TB[{overlay_label}]"
                )
                filters.append(
                    f"[{previous}][{overlay_label}]overlay=x={int(event['x'])}:y={int(event['y'])}:"
                    f"enable='between(t,{local_start:.3f},{local_end:.3f})':eof_action=pass[{video_label}]"
                )
                previous = video_label
            if has_final_audio:
                final_event = next(event for event in local_events if event.get("position") == "final")
                local_start = max(0.0, float(final_event["timeline_start"]) - start)
                delay_ms = int(round(local_start * 1000))
                filters.extend([
                    "[0:a]asetpts=PTS-STARTPTS[a0]",
                    f"[{audio_index}:a]asetpts=PTS-STARTPTS,adelay={delay_ms}|{delay_ms}[cta]",
                    "[a0][cta]amix=inputs=2:duration=first:normalize=0,alimiter=level=false:limit=0.95[aout]",
                ])
                command += [
                    "-filter_complex", ";".join(filters), "-map", f"[{previous}]", "-map", "[aout]",
                    "-t", f"{duration:.3f}", "-c:a", "aac", "-b:a", "192k",
                ]
            else:
                command += [
                    "-filter_complex", ";".join(filters), "-map", f"[{previous}]", "-map", "0:a:0",
                    "-t", f"{duration:.3f}", "-c:a", "copy",
                ]
            _encode_video(command, chunk_path, allow_nvenc=allow_nvenc)
        chunks.append(chunk_path)
        print(f"[LongMusic:CTA] bloco {index + 1}/{chunk_count} processado ({len(local_events)} CTA)", flush=True)
    if reuse_complete_chunks and output_path.exists():
        _archive_incomplete_cta(output_path, work_dir / "cta_archive", "previous")
    _concat_files(chunks, output_path, work_dir=work_dir, label="cta_final")
    return output_path


def render_long_music_video(
    video_dir: Path,
    output_path: Path,
    *,
    music_dir: Path | None = None,
    extra_music_dirs: list[Path] | None = None,
    target_hours: float = 2.5,
    crossfade_seconds: float = 1.0,
    resolution: str = "1080",
    allow_nvenc: bool = True,
    keep_work: bool = False,
    overwrite: bool = False,
    with_cta: bool = True,
    cta_silent_path: Path | None = None,
    cta_sounded_path: Path | None = None,
) -> dict[str, Any]:
    """Renderiza um filme musical longo com loop, crossfade e CTA, sem Avatar/TTS."""
    started = time.perf_counter()
    video_dir = Path(video_dir).resolve()
    music_dir = Path(music_dir or video_dir).resolve()
    extra_music_dirs = [Path(path).resolve() for path in (extra_music_dirs or [])]
    output_path = Path(output_path).resolve()
    if float(target_hours) <= 0:
        raise ValueError("--long-music-target-hours deve ser maior que zero")
    if float(crossfade_seconds) < 0:
        raise ValueError("--long-music-crossfade não pode ser negativo")
    if resolution not in ("1080", "720"):
        raise ValueError("Resolução inválida; use 1080 ou 720")
    width, height = (1920, 1080) if resolution == "1080" else (1280, 720)
    target_seconds = round(float(target_hours) * 3600.0, 3)
    if target_seconds < 1:
        raise ValueError("Duração-alvo muito curta")
    if output_path.exists() and not overwrite:
        raise FileExistsError(f"Saída já existe: {output_path}. Use --force para sobrescrever.")
    cta_silent_path = Path(cta_silent_path).resolve() if cta_silent_path else None
    cta_sounded_path = Path(cta_sounded_path).resolve() if cta_sounded_path else None
    excluded = [path for path in (cta_silent_path, cta_sounded_path) if path]
    videos, tracks = collect_media(
        video_dir,
        music_dir,
        output_path=output_path,
        excluded_paths=excluded,
        extra_music_dirs=extra_music_dirs,
    )
    video_durations = [probe_duration(path) for path in videos]
    print(
        f"[LongMusic] {len(videos)} vídeos + {len(tracks)} músicas | alvo {target_hours:.2f}h "
        f"| {width}x{height}@{VIDEO_FPS} | crossfade {crossfade_seconds:.2f}s",
        flush=True,
    )

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    work_dir = output_path.parent / f".{output_path.stem}_long_music_{stamp}"
    work_dir.mkdir(parents=True, exist_ok=False)
    print(f"[LongMusic] área de trabalho: {work_dir}", flush=True)
    try:
        cta_plan = None
        if with_cta:
            from core.cta_video_overlay import plan_long_music_ctas

            cta_plan = plan_long_music_ctas(
                target_seconds,
                work_dir / "cta",
                width=width,
                height=height,
                silent_ref=cta_silent_path,
                sounded_ref=cta_sounded_path,
            )
            print(
                f"[LongMusic:CTA] {len(cta_plan['events'])} evento(s): "
                f"sem som a cada {cta_plan['interval_seconds']}s e final com áudio",
                flush=True,
            )
        normalized_dir = work_dir / "audio_normalized"
        normalized_tracks: list[Path] = []
        for index, track in enumerate(tracks):
            normalized = normalized_dir / f"track_{index:03d}.wav"
            print(f"[LongMusic] normalizando música {index + 1}/{len(tracks)}: {track.name}", flush=True)
            _normalize_track(track, normalized)
            normalized_tracks.append(normalized)
        audio_durations = [probe_duration(path) for path in normalized_tracks]

        audio_intro, audio_loop, audio_plan = _build_cycle(
            normalized_tracks, audio_durations, crossfade_seconds, work_dir,
            kind="audio", width=width, height=height, allow_nvenc=allow_nvenc,
        )
        audio_filled = _fill_to_target(
            audio_intro, audio_loop, target_seconds, work_dir,
            kind="audio", width=width, height=height, allow_nvenc=allow_nvenc,
        )

        video_intro, video_loop, video_plan = _build_cycle(
            videos, video_durations, crossfade_seconds, work_dir,
            kind="video", width=width, height=height, allow_nvenc=allow_nvenc,
        )
        video_filled = _fill_to_target(
            video_intro, video_loop, target_seconds, work_dir,
            kind="video", width=width, height=height, allow_nvenc=allow_nvenc,
        )

        temporary_output = output_path.with_name(f".{output_path.stem}.tmp.mp4")
        _run([
            FFMPEG_EXE, "-y", "-v", "error", "-i", str(video_filled), "-i", str(audio_filled),
            "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
            "-af", f"apad=whole_dur={target_seconds:.3f}", "-c:a", "aac", "-b:a", "192k",
            "-t", f"{target_seconds:.3f}", "-movflags", "+faststart", str(temporary_output),
        ])
        final_source = temporary_output
        if cta_plan:
            cta_output = work_dir / "final_com_cta.mp4"
            _apply_long_music_ctas(
                temporary_output,
                cta_plan,
                cta_output,
                work_dir,
                width=width,
                height=height,
                target_seconds=target_seconds,
                allow_nvenc=allow_nvenc,
            )
            final_source = cta_output
        streams = _probe_streams(final_source)
        if not streams["has_audio"]:
            raise RuntimeError("Arquivo final ficou sem áudio")
        if abs(streams["duration"] - target_seconds) > 0.75:
            raise RuntimeError(
                f"Duração final incorreta: {streams['duration']:.3f}s != {target_seconds:.3f}s"
            )
        if streams["width"] != width or streams["height"] != height:
            raise RuntimeError(
                f"Resolução final incorreta: {streams['width']}x{streams['height']} != {width}x{height}"
            )
        os.replace(str(final_source), str(output_path))
        elapsed = round(time.perf_counter() - started, 1)
        result = {
            "ok": True,
            "output": str(output_path),
            "target_hours": float(target_hours),
            "target_seconds": target_seconds,
            "duration": streams["duration"],
            "width": width,
            "height": height,
            "fps": VIDEO_FPS,
            "crossfade": video_plan["crossfade"],
            "music_crossfade": audio_plan["crossfade"],
            "videos": len(videos),
            "tracks": len(tracks),
            "video_loop_seconds": video_plan["loop_actual_duration"],
            "music_loop_seconds": audio_plan["loop_actual_duration"],
            "cta_events": len(cta_plan["events"]) if cta_plan else 0,
            "cta_interval_seconds": cta_plan["interval_seconds"] if cta_plan else 0,
            "cta_audio_muted": cta_plan["audio_muted"] if cta_plan else None,
            "elapsed_s": elapsed,
            "bytes": output_path.stat().st_size,
            "work_dir": str(work_dir),
        }
        print(
            f"[LongMusic] concluído: {output_path} | {streams['duration'] / 3600:.2f}h "
            f"| {output_path.stat().st_size / (1024 * 1024):.1f} MiB | {elapsed:.1f}s",
            flush=True,
        )
        if not keep_work:
            shutil.rmtree(work_dir, ignore_errors=True)
            result["work_dir"] = ""
        return result
    except Exception:
        print(f"[LongMusic] falhou; arquivos de trabalho preservados em {work_dir}", flush=True)
        raise

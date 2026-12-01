# -*- coding: utf-8 -*-
"""Musical do Campeonato de Caes v6 — abertura + musica inteira + despedida + CTAs.

Estrutura (Regra 38, `core/musical_layout.py`):
  CTA-BOM_DIA (apresentacao, audio proprio)
    -> 25 clipes Veo com xfade (corpo = musica inteira)
    -> despedida_subscribe.mp4 (video final "bye bye", audio proprio)
    -> CTAs TRANSPARENTES por cima: like-sem-som em 60/120/180 s e
       like-com-som nos ultimos 10 s (com o som do sininho).

O fundo verde nunca entra na timeline: `render_overlay_clip` gera `.mov`
qtrle/argb e o overlay e aplicado com `-itsoffset` + `enable=between`.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.cta_video_overlay import cta_reference, render_overlay_clip  # noqa: E402
from core.musical_layout import (  # noqa: E402
    MUSICAL_CTA_LAYER_MODE,
    MUSICAL_FADE_SECONDS,
    MUSICAL_FINAL_CTA_ANCHOR,
    MUSICAL_FINAL_CTA_SECONDS,
    assert_musical_plan,
    detect_green_baked_frames,
    musical_cta_targets,
    validate_timeline_inputs,
)

PROJ = ROOT / "projects/o-campeonato-de-caes-mais-maluco-do-mundo"
FF = Path(r"D:\Utilitarios\ffmpeg7\bin\ffmpeg.exe")
FP = Path(r"D:\Utilitarios\ffmpeg7\bin\ffprobe.exe")
WORK = PROJ / "work/musical_campeonato_v6"
SEG = WORK / "segments"
CTA_WORK = WORK / "cta_overlay"
OUT = PROJ / "output"
FINAL = OUT / "o-campeonato-de-caes-mais-maluco-do-mundo_musical_16x9.mp4"

VIDEOS = PROJ / "assets/videos"
MUSIC = PROJ / "assets/audio/Campeonato_das_Patinhas.wav"
INTRO = VIDEOS / "CTA-BOM_DIA.mp4"
OUTRO = ROOT / "assets/reference/goodbye/despedida_subscribe.mp4"

X = MUSICAL_FADE_SECONDS       # xfade intro/body/outro
MID_DUR = 4.5
FINAL_DUR = MUSICAL_FINAL_CTA_SECONDS

CX = 1815
LINES = (("Frida", 44), ("&", 78), ("Luna", 112))
COLORS = ["&H002E8BFF", "&H0000C8FF", "&H0000FFFF", "&H0038E86B", "&H00FFD84A",
          "&H00825BFF", "&H00FF6BC1", "&H004DCFFF"]


def run(command, timeout=7200, cwd=None):
    result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8",
                            errors="replace", timeout=timeout, cwd=cwd)
    if result.returncode:
        raise RuntimeError((result.stderr or result.stdout or "FFmpeg falhou")[-2000:])
    return result


def duration(path):
    try:
        out = run([str(FP), "-v", "error", "-show_entries", "format=duration",
                   "-of", "csv=p=0", str(path)], timeout=60).stdout.strip()
        return float(out or 0)
    except Exception:
        return 0.0  # arquivo parcial/corrompido de uma execucao interrompida


def ass_time(seconds):
    seconds = max(0.0, seconds)
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    cs = min(99, int(round((seconds - int(seconds)) * 100)))
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def build_ass(total):
    lines = [
        "[Script Info]", "ScriptType: v4.00+", "PlayResX: 1920", "PlayResY: 1080",
        "WrapStyle: 2", "ScaledBorderAndShadow: yes", "", "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        "Style: Mark,Comic Sans MS,26,&H00FFFFFF,&H000000FF,&H00101010,&H00000000,-1,0,0,0,100,100,1,0,1,3,2,5,0,0,0,1",
        "Style: Spark,Comic Sans MS,30,&H00FFFF00,&H000000FF,&H00101010,&H00000000,-1,0,0,0,100,100,0,0,1,2,1,5,0,0,0,1",
        "", "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    end = ass_time(total)
    color_index = 0
    for word, y in LINES:
        parts = []
        for letter in word:
            parts.append("{\\c" + COLORS[color_index % len(COLORS)] + "}" + letter)
            color_index += 1
        text = "{\\an5\\pos(" + f"{CX},{y}" + ")}" + "".join(parts)
        lines.append(f"Dialogue: 1,0:00:00.00,{end},Mark,,0,0,0,,{text}")
    sparks = ((1742, 34, "✦", "&H0000FFFF"), (1896, 124, "★", "&H00FF70C8"), (1898, 28, "✦", "&H0060FF70"))
    cycle = 0.0
    while cycle < total:
        for index, (x, y, glyph, color) in enumerate(sparks):
            start = cycle + index * 0.18
            stop = min(total, start + 3.4)
            if stop <= start:
                continue
            spark = (
                "{\\an5\\pos(" + f"{x},{y}" + ")\\fad(120,160)"
                "\\t(0,900,\\frz150\\fscx125\\fscy125)\\c" + color + "}" + glyph
            )
            lines.append(f"Dialogue: 2,{ass_time(start)},{ass_time(stop)},Spark,,0,0,0,,{spark}")
        cycle += 3.8
    path = WORK / "marca_transparente_campeonato.ass"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def normalize_video(source, output):
    vf = ("scale=1280:720:force_original_aspect_ratio=decrease:flags=lanczos,"
          "pad=1280:720:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1,"
          "fps=30,settb=1/15360,format=yuv420p,setpts=PTS-STARTPTS")
    run([str(FF), "-y", "-v", "error", "-i", str(source), "-an", "-vf", vf,
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
         str(output)], timeout=600)


def xfade_chain(inputs, durations, output, fade):
    command = [str(FF), "-y", "-v", "error", "-filter_complex_threads", "2"]
    for path in inputs:
        command += ["-i", str(path)]
    filters = []
    previous = "0:v"
    offset = durations[0] - fade
    for index in range(1, len(inputs)):
        label = f"v{index}" if index < len(inputs) - 1 else "vout"
        filters.append(f"[{previous}][{index}:v]xfade=transition=fade:duration={fade:.4f}:offset={offset:.4f}[{label}]")
        offset += durations[index] - fade
        previous = label
    command += ["-filter_complex", ";".join(filters), "-map", "[vout]", "-an",
                "-c:v", "h264_nvenc", "-preset", "p7", "-cq", "20", "-maxrate", "10M",
                "-pix_fmt", "yuv420p", str(output)]
    run(command, timeout=7200)


def main():
    for folder in (WORK, SEG, CTA_WORK, OUT):
        folder.mkdir(parents=True, exist_ok=True)

    # ---------- 1. Segmentos normalizados (reaproveita v5) ----------
    intro_seg = SEG / "intro_720.mp4"
    if not intro_seg.exists():
        normalize_video(INTRO, intro_seg)
    outro_seg = SEG / "outro_720.mp4"
    if not outro_seg.exists():
        normalize_video(OUTRO, outro_seg)

    segs = []
    v5_seg = PROJ / "work/musical_campeonato_v5/segments"
    for index in range(1, 26):
        target = SEG / f"body_{index:02d}.mp4"
        if not target.exists():
            source = v5_seg / (f"closing_raw_720.mp4" if index == 25 else f"body_{index:02d}.mp4")
            if source.exists():
                shutil.copy2(source, target)
            else:
                normalize_video(VIDEOS / f"sc_{index:02d}.mp4", target)
        segs.append(target)

    validate_timeline_inputs(segs + [intro_seg, outro_seg])
    intro_dur = duration(intro_seg)
    outro_dur = duration(outro_seg)
    music_dur = duration(MUSIC)
    seg_durs = [duration(seg) for seg in segs]
    body_dur = music_dur
    fade_body = (sum(seg_durs) - body_dur) / max(1, len(segs) - 1)
    print(f"intro={intro_dur:.3f}s outro={outro_dur:.3f}s music={music_dur:.3f}s "
          f"clips={len(segs)} soma={sum(seg_durs):.3f}s fade_body={fade_body:.4f}s", flush=True)

    body = WORK / "body_720.mp4"
    body_expected = sum(seg_durs) - (len(segs) - 1) * fade_body
    if not body.exists() or abs(duration(body) - body_expected) > 0.35:
        print("render body (25 clipes)...", flush=True)
        xfade_chain(segs, seg_durs, body, fade_body)
    body_dur = duration(body)

    # ---------- 2. Master 720p: intro + corpo + despedida ----------
    master = WORK / "master_720.mp4"
    total_expected = intro_dur + body_dur + outro_dur - 2 * X
    print(f"body={body_dur:.3f}s total_esperado={total_expected:.3f}s", flush=True)
    if not master.exists() or abs(duration(master) - total_expected) > 0.3:
        print("render master (intro + corpo + despedida)...", flush=True)
        xfade_chain([intro_seg, body, outro_seg], [intro_dur, body_dur, outro_dur], master, X)
    total = round(duration(master), 3)
    print(f"master={total:.3f}s", flush=True)

    # ---------- 3. CTAs alpha (Regra 38) ----------
    silent = cta_reference("like-sem-som.mp4")
    sounded = cta_reference("like-com-som.mp4")
    if silent is None or sounded is None:
        raise FileNotFoundError("faltam like-sem-som.mp4 / like-com-som.mp4")

    events = []
    music_start = round(intro_dur - X, 3)
    music_end = round(music_start + body_dur, 3)
    for start in musical_cta_targets(total, interval=60, final_seconds=FINAL_DUR, music_end=music_end):
        clip = render_overlay_clip(silent, 1.0, MID_DUR, CTA_WORK / f"cta_mid_{int(start):03d}.mov")
        clip["timeline_start"] = float(start)
        clip["position"] = "middle"
        clip["mode"] = MUSICAL_CTA_LAYER_MODE
        events.append(clip)
    final_clip = render_overlay_clip(sounded, 0.0, FINAL_DUR, CTA_WORK / "cta_final.mov")
    final_clip["timeline_start"] = round(music_end - FINAL_DUR, 3)
    final_clip["position"] = "final"
    final_clip["mode"] = MUSICAL_CTA_LAYER_MODE
    events.append(final_clip)
    for event in events:
        print(f"  CTA {event['timeline_start']:.2f}s dur={event['duration']}s "
              f"pos=({event['x']},{event['y']}) {event['width']}x{event['height']}", flush=True)

    plan = {
        "version": 6,
        "intro": {"path": str(intro_seg), "duration": intro_dur},
        "body": {"duration": body_dur, "end": music_end, "music": str(MUSIC)},
        "outro": {"path": str(outro_seg), "duration": outro_dur},
        "overlay_mode": MUSICAL_CTA_LAYER_MODE,
        "final_cta_anchor": MUSICAL_FINAL_CTA_ANCHOR,
        "events": [
            {key: event[key] for key in ("position", "timeline_start", "duration",
                                         "x", "y", "width", "height", "mode")}
            | {"path": str(event["path"]), "source": Path(str(event["path"])).name,
               "origin": "like-com-som.mp4" if event is final_clip else "like-sem-som.mp4"}
            for event in events
        ],
    }
    assert_musical_plan(plan, total_duration=total)
    (WORK / "musical_plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---------- 4. Audio (intro + musica inteira + despedida + sininho) ----------
    outro_start = round(music_start + body_dur - X, 3)
    cta_start = round(music_end - FINAL_DUR, 3)

    intro_wav = WORK / "intro_audio.wav"
    music_wav = WORK / "musica_normalizada.wav"
    outro_wav = WORK / "outro_audio.wav"
    bell_wav = WORK / "cta_audio.wav"
    run([str(FF), "-y", "-v", "error", "-i", str(INTRO), "-vn", "-ac", "2", "-ar", "48000",
         "-c:a", "pcm_s16le", str(intro_wav)], timeout=180)
    run([str(FF), "-y", "-v", "error", "-i", str(MUSIC), "-vn",
         "-af", f"aresample=48000,atrim=0:{body_dur:.3f},asetpts=PTS-STARTPTS,"
                f"afade=t=in:st=0:d={X:.3f},"
                f"afade=t=out:st={max(0.0, body_dur - 5.0):.3f}:d=5.0",
         "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", str(music_wav)], timeout=600)
    run([str(FF), "-y", "-v", "error", "-i", str(OUTRO), "-vn",
         "-af", f"atrim=0:{outro_dur:.3f},asetpts=PTS-STARTPTS,volume=1.5,"
                f"afade=t=in:st=0:d=0.25,aresample=48000",
         "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", str(outro_wav)], timeout=180)
    run([str(FF), "-y", "-v", "error", "-i", str(sounded), "-vn",
         "-af", f"atrim=0:{FINAL_DUR:.3f},asetpts=PTS-STARTPTS,volume=0.9,aresample=48000",
         "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", str(bell_wav)], timeout=180)

    mix_wav = WORK / "mix_master.wav"
    ms_music = int(round(music_start * 1000))
    ms_outro = int(round(outro_start * 1000))
    ms_bell = int(round(cta_start * 1000))
    afilters = [
        f"[0:a]atrim=0:{intro_dur:.3f},asetpts=PTS-STARTPTS,"
        f"afade=t=out:st={max(0.0, intro_dur - X):.3f}:d={X:.3f}[a0]",
        f"[1:a]asetpts=PTS-STARTPTS,adelay={ms_music}|{ms_music}[a1]",
        f"[2:a]asetpts=PTS-STARTPTS,adelay={ms_outro}|{ms_outro}[a2]",
        f"[3:a]asetpts=PTS-STARTPTS,adelay={ms_bell}|{ms_bell}[a3]",
        "[a0][a1][a2][a3]amix=inputs=4:duration=longest:normalize=0,"
        f"apad=whole_dur={total:.3f},atrim=0:{total:.3f},"
        "loudnorm=I=-14:TP=-2.0:LRA=11[aout]",
    ]
    run([str(FF), "-y", "-v", "error", "-i", str(intro_wav), "-i", str(music_wav),
         "-i", str(outro_wav), "-i", str(bell_wav), "-filter_complex", ";".join(afilters),
         "-map", "[aout]", "-ar", "48000", "-c:a", "pcm_s16le", str(mix_wav)], timeout=900)

    # ---------- 5. Pass final: marca + CTAs + audio ----------
    brand = build_ass(total)
    tmp = WORK / "final_v6.mp4"
    if tmp.exists():
        tmp.unlink()

    command = [str(FF), "-y", "-v", "error", "-i", str(master), "-i", str(mix_wav)]
    for event in events:
        command += ["-itsoffset", f"{event['timeline_start']:.3f}", "-i", str(event["path"])]

    filters = [f"[0:v]scale=1920:1080:flags=lanczos,fps=30,setsar=1,ass={brand.name}[v0]"]
    previous = "v0"
    for index, event in enumerate(events, start=2):
        start = event["timeline_start"]
        end = start + event["duration"]
        label = f"v{index - 1}"
        filters.append(
            f"[{previous}][{index}:v]overlay=x={event['x']}:y={event['y']}:"
            f"enable='between(t,{start:.3f},{end:.3f})':eof_action=pass[{label}]"
        )
        previous = label

    command += ["-filter_complex", ";".join(filters),
                "-map", f"[{previous}]", "-map", "1:a",
                "-c:v", "h264_nvenc", "-preset", "p7", "-cq", "20", "-maxrate", "10M",
                "-pix_fmt", "yuv420p", "-c:a", "aac", "-ar", "48000", "-b:a", "192k",
                "-t", f"{total:.3f}", "-movflags", "+faststart", str(tmp)]
    print("render final (marca + CTAs alpha + audio)...", flush=True)
    run(command, timeout=7200, cwd=str(WORK))

    # ---------- 6. Portas de entrega (Regra 38) ----------
    new_dur = duration(tmp)
    if abs(new_dur - total) > 0.25:
        raise RuntimeError(f"duracao final errada: {new_dur:.3f}s (esperado {total:.3f})")
    green = detect_green_baked_frames(tmp, fps=0.5, max_frames=240)
    print(f"green_check={json.dumps(green)}", flush=True)
    if not green["passed"]:
        raise RuntimeError(f"fundo verde vazado no master: {green['offenders'][:5]}")

    archive = OUT / "_archive"
    archive.mkdir(parents=True, exist_ok=True)
    previous_master = archive / "o-campeonato-musical_v5_180s.mp4"
    if FINAL.exists() and not previous_master.exists():
        shutil.copy2(FINAL, previous_master)
    shutil.move(str(tmp), str(FINAL))

    result = {
        "output": str(FINAL),
        "duration": duration(FINAL),
        "bytes": FINAL.stat().st_size,
        "intro": intro_dur,
        "body": body_dur,
        "outro": outro_dur,
        "outro_start": outro_start,
        "music_start": music_start,
        "cta_starts": [event["timeline_start"] for event in events],
        "green_check": green,
    }
    (WORK / "resultado_v6.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()

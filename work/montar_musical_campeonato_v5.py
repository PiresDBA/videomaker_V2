# -*- coding: utf-8 -*-
"""Musical do Campeonato de Caes v5 — 3:00 exatos, CTAs como OVERLAY chroma-key.

Estrutura:
  CTA-BOM_DIA (audio proprio) -> 24 videos com xfade -> crossfade 5s -> cena final (sc_25, 10s)

CTAs (mesmo modulo canonico do episodio da praia, `core/cta_video_overlay.py`):
  * like-sem-som.mp4  -> overlay transparente aos 60s e 120s (4,5 s cada);
  * like-com-som.mp4  -> overlay transparente nos ultimos 10s, COM o som do sininho.

O fundo verde NUNCA entra na timeline: o `.mov` gerado pelo modulo ja tem canal
alpha (qtrle/argb) e e aplicado com `-itsoffset` + `overlay` + `enable=between`.
"""
from __future__ import annotations

import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.cta_video_overlay import render_overlay_clip, cta_reference  # noqa: E402

PROJ = ROOT / "projects/o-campeonato-de-caes-mais-maluco-do-mundo"
FF = Path(r"D:\Utilitarios\ffmpeg7\bin\ffmpeg.exe")
FP = Path(r"D:\Utilitarios\ffmpeg7\bin\ffprobe.exe")
WORK = PROJ / "work/musical_campeonato_v5"
SEG = WORK / "segments"
CTA_WORK = WORK / "cta_overlay"
OUT = PROJ / "output"
FINAL = OUT / "o-campeonato-de-caes-mais-maluco-do-mundo_musical_16x9.mp4"

VIDEOS = PROJ / "assets/videos"
MUSIC = PROJ / "assets/audio/Campeonato_das_Patinhas.wav"
CTA_BOMDIA = VIDEOS / "CTA-BOM_DIA.mp4"

TOTAL_TARGET = 180.0
X_MAIN = 1.0          # xfade entre intro/body
X_FINAL = 5.0         # crossfade quando a musica acaba
CLOSING_TARGET = 10.0  # cena final (ultimos 10s, ja com CTA por cima)
MID_CTA_AT = (60.0, 120.0)
MID_CTA_DUR = 4.5
FINAL_CTA_DUR = 10.0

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
    return float(run([str(FP), "-v", "error", "-show_entries", "format=duration",
                      "-of", "csv=p=0", str(path)], timeout=60).stdout.strip() or 0)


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
            color = COLORS[color_index % len(COLORS)]
            color_index += 1
            parts.append("{\\c" + color + "}" + letter)
        text = "{\\an5\\pos(" + f"{CX},{y}" + ")}" + "".join(parts)
        lines.append(f"Dialogue: 1,0:00:00.00,{end},Mark,,0,0,0,,{text}")
    sparks = ((1742, 34, "✦", "&H0000FFFF"), (1896, 124, "★", "&H00FF70C8"), (1898, 28, "✦", "&H0060FF70"))
    cycle = 0.0
    while cycle < total:
        for index, (x, y, glyph, color) in enumerate(sparks):
            st = cycle + index * 0.18
            en = min(total, st + 3.4)
            if en <= st:
                continue
            spark = (
                "{\\an5\\pos(" + f"{x},{y}" + ")\\fad(120,160)"
                "\\t(0,900,\\frz150\\fscx125\\fscy125)\\c" + color + "}" + glyph
            )
            lines.append(f"Dialogue: 2,{ass_time(st)},{ass_time(en)},Spark,,0,0,0,,{spark}")
        cycle += 3.8
    path = WORK / "marca_transparente_campeonato.ass"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def normalize_video(source, output, extra_vf=""):
    vf = ("scale=1280:720:force_original_aspect_ratio=decrease:flags=lanczos,"
          "pad=1280:720:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1,"
          + (extra_vf + "," if extra_vf else "")
          + "fps=30,settb=1/15360,format=yuv420p,setpts=PTS-STARTPTS")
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
    WORK.mkdir(parents=True, exist_ok=True)
    SEG.mkdir(parents=True, exist_ok=True)
    CTA_WORK.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)

    # ---------- 1. Segmentos normalizados ----------
    intro = SEG / "intro_720.mp4"
    if not intro.exists():
        normalize_video(CTA_BOMDIA, intro)
    intro_dur = duration(intro)

    clips = [VIDEOS / f"sc_{i:02d}.mp4" for i in range(1, 25)]  # sc_01..sc_24
    segs = []
    for i, src in enumerate(clips, 1):
        out = SEG / f"body_{i:02d}.mp4"
        cached = PROJ / "work/musical_campeonato_v4/segments" / f"body_{i:02d}.mp4"
        if not out.exists():
            if cached.exists():
                shutil.copy2(cached, out)
            else:
                normalize_video(src, out)
        segs.append(out)
    seg_durs = [duration(s) for s in segs]
    print(f"intro={intro_dur:.3f}s  clips={len(segs)}  soma={sum(seg_durs):.3f}s", flush=True)

    # Alvo: step1 (intro+body) = TOTAL - CLOSING + X_FINAL
    step1_target = TOTAL_TARGET - CLOSING_TARGET + X_FINAL
    body_target = step1_target - intro_dur + X_MAIN
    fade_body = (sum(seg_durs) - body_target) / max(1, len(segs) - 1)
    fade_body = max(0.5, min(X_MAIN, fade_body))
    print(f"step1_target={step1_target:.3f}s body_target={body_target:.3f}s fade_body={fade_body:.4f}s", flush=True)

    body = WORK / "body_720.mp4"
    body_expected = sum(seg_durs) - (len(segs) - 1) * fade_body
    if not body.exists() or abs(duration(body) - body_expected) > 0.35:
        print("render body...", flush=True)
        xfade_chain(segs, seg_durs, body, fade_body)
    body_dur = duration(body)
    print(f"body={body_dur:.3f}s", flush=True)

    step1 = WORK / "step1_720.mp4"
    step1_expected = intro_dur + body_dur - X_MAIN
    if not step1.exists() or abs(duration(step1) - step1_expected) > 0.3:
        print("render step1 (intro+body)...", flush=True)
        xfade_chain([intro, body], [intro_dur, body_dur], step1, X_MAIN)
    step1_dur = duration(step1)
    print(f"step1={step1_dur:.3f}s", flush=True)

    # ---------- 2. Cena final (sc_25 esticada ate fechar 3:00) ----------
    closing_raw = SEG / "closing_raw_720.mp4"
    if not closing_raw.exists():
        normalize_video(VIDEOS / "sc_25.mp4", closing_raw)
    closing_src_dur = duration(closing_raw)
    closing_len = TOTAL_TARGET - step1_dur + X_FINAL
    factor = closing_len / closing_src_dur
    closing = SEG / "closing_720.mp4"
    if not closing.exists() or abs(duration(closing) - closing_len) > 0.2:
        print(f"render closing ({closing_src_dur:.3f}s x{factor:.3f} = {closing_len:.3f}s)...", flush=True)
        run([str(FF), "-y", "-v", "error", "-i", str(closing_raw),
             "-vf", f"setpts={factor:.6f}*PTS,fps=30,settb=1/15360,format=yuv420p",
             "-an", "-c:v", "h264_nvenc", "-preset", "p7", "-cq", "20", "-maxrate", "10M",
             "-t", f"{closing_len:.3f}", "-pix_fmt", "yuv420p", str(closing)], timeout=900)
    closing_dur = duration(closing)
    print(f"closing={closing_dur:.3f}s", flush=True)

    # ---------- 3. Master 720p (sem CTA, sem audio) ----------
    master = WORK / "master_720.mp4"
    total_expected = step1_dur + closing_dur - X_FINAL
    if not master.exists() or abs(duration(master) - total_expected) > 0.3:
        print("render master...", flush=True)
        xfade_chain([step1, closing], [step1_dur, closing_dur], master, X_FINAL)
    master_dur = duration(master)
    print(f"master={master_dur:.3f}s (alvo {TOTAL_TARGET}s)", flush=True)
    total = min(master_dur, TOTAL_TARGET)

    # ---------- 4. Overlays CTA com chroma key (canonico) ----------
    silent = cta_reference("like-sem-som.mp4")
    sounded = cta_reference("like-com-som.mp4")
    if silent is None or sounded is None:
        raise FileNotFoundError("faltam like-sem-som.mp4 / like-com-som.mp4")

    cta_events = []
    for start in MID_CTA_AT:
        clip = render_overlay_clip(silent, 1.0, MID_CTA_DUR,
                                   CTA_WORK / f"cta_mid_{int(start):03d}.mov")
        clip["timeline_start"] = float(start)
        cta_events.append(clip)
    final_cta = render_overlay_clip(sounded, 0.0, FINAL_CTA_DUR, CTA_WORK / "cta_final.mov")
    final_cta["timeline_start"] = round(total - FINAL_CTA_DUR, 3)
    cta_events.append(final_cta)
    for ev in cta_events:
        print(f"  CTA {ev['timeline_start']:.2f}s dur={ev['duration']}s pos=({ev['x']},{ev['y']}) {ev['width']}x{ev['height']}", flush=True)

    # ---------- 5. Audio ----------
    intro_wav = WORK / "intro_audio.wav"
    music_wav = WORK / "musica_fade.wav"
    cta_wav = WORK / "cta_final_audio.wav"
    run([str(FF), "-y", "-v", "error", "-i", str(CTA_BOMDIA), "-vn", "-ac", "2", "-ar", "48000",
         "-c:a", "pcm_s16le", str(intro_wav)], timeout=180)

    music_start = intro_dur - X_MAIN
    music_len = max(0.1, total - music_start)
    run([str(FF), "-y", "-v", "error", "-i", str(MUSIC), "-vn",
         "-af", (f"aresample=48000,atrim=0:{music_len:.3f},asetpts=PTS-STARTPTS,"
                 f"afade=t=in:st=0:d={X_MAIN},afade=t=out:st={max(0.0, music_len - X_FINAL):.3f}:d={X_FINAL}"),
         "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", str(music_wav)], timeout=600)

    runs_sound = render_cta_audio(sounded, FINAL_CTA_DUR, cta_wav)

    # ---------- 6. Pass final: marca + CTAs + mix ----------
    brand = build_ass(total)
    tmp = WORK / "final_v5.mp4"
    if tmp.exists():
        tmp.unlink()

    command = [str(FF), "-y", "-v", "error", "-i", str(master), "-i", str(intro_wav),
               "-i", str(music_wav), "-i", str(cta_wav)]
    for ev in cta_events:
        command += ["-itsoffset", f"{ev['timeline_start']:.3f}", "-i", str(ev["path"])]

    filters = [f"[0:v]scale=1920:1080:flags=lanczos,fps=30,setsar=1,ass={brand.name}[v0]"]
    previous = "v0"
    for index, ev in enumerate(cta_events, 4):
        start = ev["timeline_start"]
        end = start + ev["duration"]
        label = f"v{index - 3}"
        filters.append(
            f"[{previous}][{index}:v]overlay=x={ev['x']}:y={ev['y']}:"
            f"enable='between(t,{start:.3f},{end:.3f})':eof_action=pass[{label}]"
        )
        previous = label

    geo = [f"[1:a]atrim=0:{intro_dur:.3f},asetpts=PTS-STARTPTS,afade=t=out:st={max(0.0, intro_dur - X_MAIN):.3f}:d={X_MAIN}[a1]"]
    geo.append(f"[2:a]asetpts=PTS-STARTPTS,adelay={int(round(music_start * 1000))}|{int(round(music_start * 1000))}[a2]")
    geo.append(f"[3:a]asetpts=PTS-STARTPTS,adelay={int(round(final_cta['timeline_start'] * 1000))}|{int(round(final_cta['timeline_start'] * 1000))}[a3]")
    geo.append("[a1][a2][a3]amix=inputs=3:duration=longest:normalize=0,"
               f"apad=whole_dur={total:.3f},atrim=0:{total:.3f},"
               "loudnorm=I=-14:TP=-2.0:LRA=11[aout]")

    command += ["-filter_complex", ";".join(filters + geo),
                "-map", f"[{previous}]", "-map", "[aout]",
                "-c:v", "h264_nvenc", "-preset", "p7", "-cq", "20", "-maxrate", "10M",
                "-pix_fmt", "yuv420p", "-c:a", "aac", "-ar", "48000", "-b:a", "192k",
                "-t", f"{total:.3f}", "-movflags", "+faststart", str(tmp)]
    print("render final (marca + CTAs overlay + audio)...", flush=True)
    run(command, timeout=7200, cwd=str(WORK))

    new_dur = duration(tmp)
    if abs(new_dur - total) > 0.25:
        raise RuntimeError(f"duracao final errada: {new_dur:.3f}s (esperado {total:.3f})")

    archive = OUT / "_archive"
    archive.mkdir(parents=True, exist_ok=True)
    prev = archive / "o-campeonato-musical_v4_green_baked.mp4"
    if FINAL.exists() and not prev.exists():
        shutil.copy2(FINAL, prev)
    shutil.move(str(tmp), str(FINAL))

    plan = {"version": 5, "total_target": TOTAL_TARGET, "duration": duration(FINAL),
            "crossfade_final_s": X_FINAL, "music_start": round(music_start, 3),
            "events": [{"start": e["timeline_start"], "duration": e["duration"],
                        "x": e["x"], "y": e["y"], "width": e["width"], "height": e["height"],
                        "kind": "final_sound" if e is final_cta else "mid_silent"} for e in cta_events],
            "cta_final_audio": runs_sound, "chroma": "colorkey=0x00FF00:0.28:0.12 (modulo canonico)"}
    (WORK / "cta_plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"output": str(FINAL), "duration": duration(FINAL), "bytes": FINAL.stat().st_size,
                      "cta_starts": [e["timeline_start"] for e in cta_events]}, ensure_ascii=False, indent=2), flush=True)


def render_cta_audio(src: Path, dur: float, out_wav: Path):
    """Som do sininho do CTA final (audivel, sem abafar a musica)."""
    run([str(FF), "-y", "-v", "error", "-i", str(src), "-vn",
         "-af", f"atrim=0:{dur:.3f},asetpts=PTS-STARTPTS,aresample=48000,volume=-3dB",
         "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", str(out_wav)], timeout=180)
    return {"path": str(out_wav), "gain_db": -3.0, "duration": dur}


if __name__ == "__main__":
    main()

# -*- coding: utf-8 -*-
"""[SUPERSEDIDO por work/montar_musical_campeonato_v5.py]

Este script tinha dois defeitos descobertos em 2026-12-01:
  1) faltava `-itsoffset` nos overlays -> os CTAs de 60s/120s terminavam antes do
     tempo alvo e NUNCA apareciam (o `enable=between(t,...)` ficava sem frames);
  2) o musical v4 tinha o CTA COM SOM verde colado cru na timeline (xfade), entao
     o fundo verde ficava no filme.
Use `montar_musical_campeonato_v5.py` (modulo canonico core/cta_video_overlay.py).

Marca transparente (Frida / & / Luna) + CTA chroma-key (sem som 60/120s + com som ultimos 10s) no musical do campeonato, NVENC (ffmpeg7)."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROJ = ROOT / "projects/o-campeonato-de-caes-mais-maluco-do-mundo"
FF = Path(r"D:\Utilitarios\ffmpeg7\bin\ffmpeg.exe")
FP = Path(r"D:\Utilitarios\ffmpeg7\bin\ffprobe.exe")
WORK = PROJ / "work/musical_campeonato"
OUT = PROJ / "output"
FINAL = OUT / "o-campeonato-de-caes-mais-maluco-do-mundo_musical_16x9.mp4"
SRC_VIDEO = FINAL
TOTAL = None

CX = 1815
LINES = (("Frida", 44), ("&", 78), ("Luna", 112))
COLORS = ["&H002E8BFF", "&H0000C8FF", "&H0000FFFF", "&H0038E86B", "&H00FFD84A",
          "&H00825BFF", "&H00FF6BC1", "&H004DCFFF"]


def run(command, timeout=7200, cwd=None):
    result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, cwd=cwd)
    if result.returncode:
        raise RuntimeError((result.stderr or result.stdout or "FFmpeg falhou")[-1800:])
    return result


def duration(path):
    return float(run([str(FP), "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)], timeout=60).stdout.strip() or 0)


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


def main():
    total = duration(SRC_VIDEO)
    print(f"TOTAL: {total:.3f}s", flush=True)
    brand = build_ass(total)
    print("ASS:", brand, flush=True)

    tmp = WORK / "final_marca_campeonato.mp4"
    if tmp.exists():
        tmp.unlink()

    # CTA sem som a cada 1 min (chroma key verde -> transparente)
    cta_clips = []
    cta_dir = ROOT / "assets/reference/overlays"
    for s in (60, 120):
        mov = cta_dir / "like-sem-som.mp4"
        if mov.exists():
            cta_clips.append((s, mov))

    # CTA com som nos ultimos 10s (chroma key verde -> transparente)
    cta_comsom = ROOT / "assets/reference/overlays/like-com-som.mp4"
    has_comsom = cta_comsom.exists()

    command = [str(FF), "-y", "-v", "error", "-i", str(SRC_VIDEO)]
    for _, clip in cta_clips:
        command += ["-i", str(clip)]
    if has_comsom:
        command += ["-i", str(cta_comsom)]

    filters = [f"[0:v]scale=1920:1080:flags=lanczos,fps=30,setsar=1,ass=marca_transparente_campeonato.ass[v0]"]
    previous = "v0"
    for idx, (start, _) in enumerate(cta_clips, 1):
        end = start + 4.5
        label = f"v{idx}"
        # chroma key verde + escala 40% (768x432)
        filters.append(f"[{idx}:v]colorkey=0x00FF00:0.28:0.12,scale=768:432[cta{idx}]")
        filters.append(
            f"[{previous}][cta{idx}]overlay=x=1100:y=600:"
            f"enable='between(t,{start},{end})':eof_action=pass[{label}]"
        )
        previous = label

    # CTA com som nos ultimos 10s (chroma key)
    if has_comsom:
        idx = len(cta_clips) + 1
        start = total - 10.0
        end = total
        label = f"v{idx}"
        filters.append(f"[{idx}:v]colorkey=0x00FF00:0.28:0.12,scale=768:432[ctacomsom]")
        filters.append(
            f"[{previous}][ctacomsom]overlay=x=1100:y=600:"
            f"enable='between(t,{start},{end})':eof_action=pass[{label}]"
        )
        previous = label

    command += [
        "-filter_complex", ";".join(filters), "-map", f"[{previous}]", "-map", "0:a:0",
        "-c:v", "h264_nvenc", "-preset", "p7", "-cq", "21", "-maxrate", "8M",
        "-pix_fmt", "yuv420p", "-c:a", "copy", "-t", f"{total:.3f}",
        "-movflags", "+faststart", str(tmp),
    ]
    run(command, cwd=str(WORK))

    new_dur = duration(tmp)
    if abs(new_dur - total) > 0.2:
        raise RuntimeError(f"Duracao errada: {new_dur:.3f}s")
    archive = OUT / "_archive"
    archive.mkdir(parents=True, exist_ok=True)
    prev = archive / "o-campeonato-de-caes-mais-maluco-do-mundo_musical_sem_marca.mp4"
    if FINAL.exists() and not prev.exists():
        import shutil
        shutil.copy2(FINAL, prev)
    import shutil
    shutil.move(str(tmp), str(FINAL))
    print(json.dumps({"output": str(FINAL), "duration": duration(FINAL), "bytes": FINAL.stat().st_size,
                      "brand": {"lines": ["Frida", "&", "Luna"], "centered": True, "box": "transparente",
                                "text_fixed": True, "stars_animated": True, "center_x": CX},
                      "cta_starts": [s for s, _ in cta_clips], "cta_comsom": has_comsom,
                      "encoder": "h264_nvenc p7 cq21 (ffmpeg 7.1.1)"},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

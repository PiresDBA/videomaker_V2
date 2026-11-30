# -*- coding: utf-8 -*-
"""Gera os 3 Shorts do videoclipe musical da praia SEM avatares (crop vertical 9:16).

Contrato:
- Videoclipe musical => Shorts usam crop vertical do filme, sem avatares/PiP.
- Nenhum Short corta fala: janelas alinhadas nas fronteiras dos segmentos.
- Nenhum Short captura o encerramento/CTA final (outro em 189.733s).
- Os 3 Shorts usam os 3 refrões reservados (82.0 / 127.0 / 165.0).
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.motion_shorts import export_split_short_70_30, is_musical_script

PROJ = ROOT / "projects/frida-luna-praia-musical"
MASTER = PROJ / "output/frida-luna-praia-musical_16x9.mp4"
OUT_DIR = PROJ / "output"
PLAYLIST = PROJ / "playlist_visual.json"
FFPROBE = ROOT / "bin/ffprobe.exe"
TOTAL = 194.733
INTRO_END = 8.0
OUTRO_START = 189.733

playlist = json.loads(PLAYLIST.read_text(encoding="utf-8"))

# 1) Trava contratual: o projeto É videoclipe musical.
assert is_musical_script(playlist) is True, "is_musical_script deveria ser True para videoclipe"
assert playlist.get("format") == "musical"

# 2) Timeline: intro + segmentos do corpo + despedida (fronteiras exatas dos segmentos).
segments = playlist["body_segments"]
cursor = INTRO_END
seg_bounds = []
for seg in segments:
    st = cursor
    en = cursor + float(seg["duration"])
    seg_bounds.append((seg["name"], st, en, seg["source_indices"]))
    cursor = en
assert abs(cursor - OUTRO_START) < 0.2, f"corpo termina em {cursor}, esperado {OUTRO_START}"


def build_clips():
    clips = [{
        "clip_id": "intro",
        "scene_id": "intro",
        "scene_audio_start": 0.0,
        "scene_audio_dur": INTRO_END,
        "start": 0.0,
        "end": INTRO_END,
        "speaker": "narrador",
        "text": "",
    }]
    body = playlist["body"]
    for name, st, en, source_indices in seg_bounds:
        indices = [i for i in source_indices if 1 <= i <= len(body)]
        step = (en - st) / max(1, len(indices))
        for k, idx in enumerate(indices):
            cst = st + k * step
            clips.append({
                "clip_id": f"{name}_{k + 1}",
                "scene_id": f"{name}_{k + 1}",
                "scene_audio_start": round(cst, 3),
                "scene_audio_dur": round(step, 3),
                "start": round(cst, 3),
                "end": round(cst + step, 3),
                "speaker": "narrador",
                "text": "",
                "source_index": idx,
            })
    clips.append({
        "clip_id": "outro",
        "scene_id": "outro",
        "scene_audio_start": OUTRO_START,
        "scene_audio_dur": TOTAL - OUTRO_START,
        "start": OUTRO_START,
        "end": TOTAL,
        "speaker": "narrador",
        "text": "",
    })
    return clips


clips = build_clips()

chorus = {seg[0]: (seg[1], seg[2]) for seg in seg_bounds if seg[0].startswith("B_") or seg[0].startswith("D_") or seg[0].startswith("F_")}
windows = [
    {"name": "01_refrao", "variant": "hook", "badge": "O REFRÃO DA FRIDA & LUNA!",
     "start": chorus["B_refrao_1"][0], "end": chorus["B_refrao_1"][1]},
    {"name": "02_refrao", "variant": "storybook", "badge": "DANÇA NA AREIA!",
     "start": chorus["D_refrao_2"][0], "end": chorus["D_refrao_2"][1]},
    {"name": "03_refrao", "variant": "final", "badge": "O SOM DA DIVERSÃO!",
     "start": chorus["F_refrao_3"][0], "end": chorus["F_refrao_3"][1]},
]
for win in windows:
    assert win["end"] <= OUTRO_START, f"Short {win['name']} invadiria a despedida"
    assert 12.0 <= (win["end"] - win["start"]) <= 60.0, f"janela invalida {win}"


def probe(path: Path) -> dict:
    out = subprocess.run(
        [str(FFPROBE), "-v", "error", "-show_entries",
         "format=duration,size:stream=codec_type,width,height,r_frame_rate",
         "-of", "json", str(path)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", check=True,
    ).stdout
    data = json.loads(out)
    streams = data.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), {})
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    return {
        "duration": float(data["format"]["duration"]),
        "bytes": int(data["format"]["size"]),
        "width": int(video.get("width") or 0),
        "height": int(video.get("height") or 0),
        "fps": video.get("avg_frame_rate"),
        "has_audio": audio is not None,
    }


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


master_info = probe(MASTER)
assert abs(master_info["duration"] - TOTAL) < 0.2, master_info

results = []
for win in windows:
    out_path = OUT_DIR / f"frida-luna-praia-musical_short_{win['name']}.mp4"
    export_split_short_70_30(
        MASTER,
        clips,
        out_path,
        st=win["start"],
        en=win["end"],
        hook_badge=win["badge"],
        variant=win["variant"],
        with_avatars=False,  # videoclipe musical: crop vertical, sem avatares/PiP
    )
    info = probe(out_path)
    expected = round(win["end"] - win["start"], 3)
    assert abs(info["duration"] - expected) < 0.35, (out_path.name, info["duration"], expected)
    assert (info["width"], info["height"]) == (1080, 1920), (out_path.name, info["width"], info["height"])
    assert info["has_audio"], f"{out_path.name} sem audio"
    assert info["bytes"] > 400_000, f"{out_path.name} suspeito de vazio"
    results.append({
        "name": win["name"],
        "file": str(out_path),
        "sha256": sha256(out_path),
        "window_start": win["start"],
        "window_end": win["end"],
        "duration_s": round(info["duration"], 3),
        "expected_duration_s": expected,
        "resolution": f"{info['width']}x{info['height']}",
        "fps": info["fps"],
        "bytes": info["bytes"],
        "audio": True,
        "badge": win["badge"],
        "variant": win["variant"],
    })
    print(f"[SHORT] {out_path.name} {info['duration']:.2f}s {info['width']}x{info['height']} "
          f"{info['bytes'] / 1e6:.1f} MB", flush=True)

manifest = {
    "kind": "musical_shorts",
    "musical": True,
    "is_musical_script": is_musical_script(playlist),
    "with_avatars": False,
    "layout": "crop vertical 9:16 do filme (sem avatares, sem PiP, sem faixa inferior 70/30)",
    "master": str(MASTER),
    "master_duration_s": master_info["duration"],
    "windows_source": "3 refrões reservados (B/D/F) alinhados nas fronteiras dos segmentos",
    "outro_guard_s": OUTRO_START,
    "shorts": results,
}
manifest_path = PROJ / "artifacts/shorts_musical_manifest.json"
manifest_path.parent.mkdir(parents=True, exist_ok=True)
manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(manifest, ensure_ascii=False, indent=2))

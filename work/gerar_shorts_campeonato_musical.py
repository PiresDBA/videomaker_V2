# -*- coding: utf-8 -*-
"""Gera os 3 Shorts do videoclipe musical do Campeonato v6 SEM avatares (crop 9:16).

Contrato (Regra 38 + AGENTS.md item 8):
- Videoclipe musical => Shorts usam crop vertical do filme, sem avatares/PiP.
- Nenhum Short invade a despedida (outro comeca em 188.733 s).
- Nenhum Short captura o CTA final (179.733 s) nem os CTAs de 60/120 s.
- Janelas alinhadas nas fronteiras dos clipes (25 clipes de 7.9 s com xfade 0.6111 s).

Timeline v6:
  intro 0..7.9 (audio proprio) | musica 6.9..189.733 | despedida 188.733..196.533
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.motion_shorts import export_split_short_70_30, is_musical_script  # noqa: E402

SLUG = "o-campeonato-de-caes-mais-maluco-do-mundo"
PROJ = ROOT / "projects" / SLUG
MASTER = PROJ / "output" / f"{SLUG}_musical_16x9.mp4"
OUT_DIR = PROJ / "output"
SCRIPT = PROJ / "artifacts/script_musical.json"
SEG = PROJ / "work/musical_campeonato_v6/segments"
PLAN = PROJ / "work/musical_campeonato_v6/musical_plan.json"
FFPROBE = ROOT / "bin/ffprobe.exe"

TOTAL = 196.533
MUSIC_START = 6.9
OUTRO_START = 188.733
FINAL_CTA_START = 179.733
MID_CTA = ((59.0, 64.65), (119.0, 124.65))  # 60s/120s + 4.5s de overlay (folga)

script_data = json.loads(SCRIPT.read_text(encoding="utf-8"))
plan = json.loads(PLAN.read_text(encoding="utf-8"))

# 1) Trava contratual: o projeto E videoclipe musical.
assert is_musical_script(script_data) is True, "is_musical_script deveria ser True para videoclipe"
assert plan["overlay_mode"] == "alpha_overlay"


def duration(path: Path) -> float:
    out = subprocess.run(
        [str(FFPROBE), "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    return float(out or 0)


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


# 2) Timeline: 25 clipes iguais, xfade calculado como no montador v6.
seg_paths = [SEG / f"body_{i:02d}.mp4" for i in range(1, 26)]
seg_durs = [duration(p) for p in seg_paths]
body_dur = float(plan["body"]["duration"])
fade = (sum(seg_durs) - body_dur) / (len(seg_durs) - 1)

clips = []
cursor = 0.0
for index, (path, dur) in enumerate(zip(seg_paths, seg_durs), start=1):
    start = MUSIC_START + cursor
    end = MUSIC_START + cursor + dur
    clips.append({
        "clip_id": f"sc_{index:02d}",
        "scene_id": f"sc_{index:02d}",
        "scene_audio_start": round(start, 3),
        "scene_audio_dur": round(dur, 3),
        "start": round(start, 3),
        "end": round(end, 3),
        "speaker": "narrador",
        "text": "",  # videoclipe: sem legenda de dialogo, so o badge
    })
    cursor += dur - fade

body_end = clips[-1]["end"]
assert abs(body_end - (MUSIC_START + body_dur)) < 0.35, body_end
by_scene = {c["scene_id"]: c for c in clips}

# 3) Janelas: 3 arcos curtos, sem CTA e sem despedida.
windows = [
    {
        "name": "01_refrao_almofadas",
        "variant": "hook",
        "badge": "O CAMPEONATO MAIS MALUCO!",
        "scenes": ("sc_04", "sc_07"),
        "story": "Montanha de almofadas gigantes + tombos do Pipoca e da Luna",
    },
    {
        "name": "02_refrao_bolinhas",
        "variant": "storybook",
        "badge": "O ESPIRRO QUE SALVOU TUDO!",
        "scenes": ("sc_09", "sc_12"),
        "story": "Pista de sabao, bolinhas flutuantes e o espirro-potencia da Frida",
    },
    {
        "name": "03_refrao_trofeu",
        "variant": "final",
        "badge": "O TROFEU DE PALHACAS!",
        "scenes": ("sc_20", "sc_23"),
        "story": "Tunel de lencois, Frida com a meia na orelha e o anuncio do trofeu de palhacas",
    },
]

for win in windows:
    first, last = win["scenes"]
    win["start"] = by_scene[first]["start"]
    win["end"] = by_scene[last]["end"]
    dur = win["end"] - win["start"]
    assert 12.0 <= dur <= 60.0, f"janela invalida {win['name']}: {dur}"
    assert win["end"] <= FINAL_CTA_START, f"Short {win['name']} invadiria o CTA final"
    assert win["end"] <= OUTRO_START, f"Short {win['name']} invadiria a despedida"
    for cta_st, cta_en in MID_CTA:
        assert win["end"] <= cta_st or win["start"] >= cta_en, \
            f"Short {win['name']} sobrepoe CTA {cta_st}-{cta_en}"
    win["duration"] = round(dur, 3)

master_info = probe(MASTER)
assert abs(master_info["duration"] - TOTAL) < 0.4, master_info
assert (master_info["width"], master_info["height"]) == (1920, 1080), master_info

# 4) Render + validacao de cada Short.
results = []
for win in windows:
    out_path = OUT_DIR / f"{SLUG}_musical_short_{win['name']}.mp4"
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
    assert abs(info["duration"] - win["duration"]) < 0.35, (out_path.name, info["duration"], win["duration"])
    assert (info["width"], info["height"]) == (1080, 1920), (out_path.name, info["width"], info["height"])
    assert info["has_audio"], f"{out_path.name} sem audio"
    assert info["bytes"] > 800_000, f"{out_path.name} suspeito de vazio"
    results.append({
        "name": win["name"],
        "file": str(out_path),
        "sha256": sha256(out_path),
        "window_start": win["start"],
        "window_end": win["end"],
        "duration_s": round(info["duration"], 3),
        "expected_duration_s": win["duration"],
        "resolution": f"{info['width']}x{info['height']}",
        "fps": info["fps"],
        "bytes": info["bytes"],
        "audio": True,
        "badge": win["badge"],
        "variant": win["variant"],
        "scenes": list(win["scenes"]),
        "story": win["story"],
    })
    print(f"[SHORT] {out_path.name} {info['duration']:.2f}s {info['width']}x{info['height']} "
          f"{info['bytes'] / 1e6:.1f} MB", flush=True)

manifest = {
    "kind": "musical_shorts",
    "musical": True,
    "is_musical_script": is_musical_script(script_data),
    "with_avatars": False,
    "layout": "crop vertical 9:16 do filme (sem avatares, sem PiP, sem faixa inferior 70/30)",
    "master": str(MASTER),
    "master_duration_s": master_info["duration"],
    "music_start_s": MUSIC_START,
    "outro_start_s": OUTRO_START,
    "final_cta_start_s": FINAL_CTA_START,
    "windows_source": "3 arcos da competicao alinhados nas fronteiras dos clipes (fora dos CTAs)",
    "shorts": results,
}
manifest_path = PROJ / "artifacts/shorts_musical_manifest.json"
manifest_path.parent.mkdir(parents=True, exist_ok=True)
manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(manifest, ensure_ascii=False, indent=2))

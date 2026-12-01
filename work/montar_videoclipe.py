# -*- coding: utf-8 -*-
"""Monta o videoclipe V2: 20 videos Veo (8s) + musica (3:02) + comentarios curtos + CTA."""
import json, sys, subprocess
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config import FFMPEG_EXE
from core.video_assembler import assemble_video
from core.motion_shorts import export_3_shorts_pack
# CTA aplicado dentro de assemble_video via core.cta_video_overlay (plan_ctas/mix_cta_audio)

root = Path(".")
proj = root / "projects/frida-luna-astronautas-v2"
art = proj / "artifacts"
out = proj / "output"
img = proj / "assets/images"
vid = proj / "assets/videos"
out.mkdir(parents=True, exist_ok=True)
work = proj / "work"; work.mkdir(parents=True, exist_ok=True)

script = json.loads((art / "script_v2.json").read_text(encoding="utf-8"))
timings = json.loads((art / "tts_timings_v2.json").read_text(encoding="utf-8"))
MUSIC = proj / "public/assets/music/musica_clube_estrelas.wav"
DUR = 182.5

# 1) constroi visual_clips sequenciando os 20 videos de 8s ao longo da musica
# cada clip com falaCarrega o wav do comentario (build_narration_track usa scene_audio_start/dur)
clips = []
t = 0.0
n_com = 0
for i, sc in enumerate(script["scenes"]):
    sid = sc["scene_id"]
    wav = next((w for w in timings if w["scene_id"] == sid and Path(w["wav_path"]).exists()), None)
    if wav:
        wav_path = wav["wav_path"]
        adur = float(wav["duration"])
        n_com += 1
    else:
        wav_path = ""
        adur = 0.0
    d = 8.0
    clips.append({"clip_id": f"{sid}_p1", "scene_id": sid, "act": sc["act"],
                  "speaker": sc["speaker"], "text": sc["text"],
                  "visual_action": sc["visual_action"], "location": sc["location"],
                  "start": t, "end": t + d, "duration": d,
                  "scene_audio_start": t, "scene_audio_dur": adur,
                  "wav_path": wav_path, "avatar_mode": "none", "sfx": None})
    t += d
(art / "pacing_plan_v2.json").write_text(json.dumps(clips, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"pacing: {len(clips)} clips x 8s = {t:.1f}s | comentarios: {n_com} | musica {DUR}s", flush=True)

# 2) assemble_video: musica como BGM + narracao = comentarios curtos (via wav_path dos clips)
final = out / "frida-luna-astronautas-v2_16x9.mp4"
assemble_video(clips, img, work, final, out / "frida-luna-astronautas-v2.srt",
               bgm_wav=MUSIC, bgm_volume=0.55, target_lufs=-14.0,
               sfx_volume=0.18, with_avatar=False, burn_captions=False,
               overlay_style="auto", cpu_workers=8, disable_nvenc=False)
print("16:9 pronto:", final, flush=True)

# 4) 3 Shorts reaproveitando o master
shorts = export_3_shorts_pack(final, clips, out, "frida-luna-astronautas-v2",
                              hook_badge="O CLUBE DAS ESTRELAS!")
print("Shorts:", [s.name for s in shorts], flush=True)

# -*- coding: utf-8 -*-
"""Gera os 20 videos Veo de 8s do videoclipe V2, 5 por conta (failover automatico)."""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core.pacing_planner import build_pacing_plan
from core.media_studio import generate_veo_videos_for_episode

root = Path(".")
proj = root / "projects/frida-luna-astronautas-v2"
art = proj / "artifacts"
img = proj / "assets/images"
vid = proj / "assets/videos"
img.mkdir(parents=True, exist_ok=True)
vid.mkdir(parents=True, exist_ok=True)

script = json.loads((art / "script_v2.json").read_text(encoding="utf-8"))
# timings sinteticos: 8s por cena (o Veo e sempre 8s)
timings = [{"scene_id": s["scene_id"], "speaker": s["speaker"], "duration": 8.0,
            "wav_path": "", "voice": "secundario"} for s in script["scenes"]]
clips, prompts = build_pacing_plan(script, timings)
(art / "pacing_plan_v2.json").write_text(json.dumps(clips, ensure_ascii=False, indent=2), encoding="utf-8")
(art / "image_prompts_v2.json").write_text(json.dumps(prompts, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"pacing: {len(clips)} clips em {len({c['scene_id'] for c in clips})} cenas", flush=True)

# imagens de referencia: usa as copiadas do projeto antigo para cada cena
src = Path(r"E:\videos\frida-luna-astronautas\assets\images\gemini\scenes")
import shutil
refs = sorted(src.glob("*.jpg"))
for i, c in enumerate(clips):
    sid = c["scene_id"]
    dst = img / f"{sid}_p1.jpg"
    if not dst.exists() and refs:
        shutil.copy2(refs[(i // 3) % len(refs)], dst)
print(f"imagens de referencia: {len(list(img.glob('*.jpg')))}", flush=True)

print("=== GERANDO 20 VEOS (5 por conta) ===", flush=True)
t0 = time.time()
generated = generate_veo_videos_for_episode(script, clips, img, vid, target_count=20, force=False, proj_dir=proj)
print(f"=== CONCLUIDO: {len(generated)} videos em {(time.time()-t0)/60:.1f} min ===", flush=True)
for sid, p in sorted(generated.items()):
    print(f"  {sid}: {p.name} ({p.stat().st_size if p.exists() else 0} bytes)", flush=True)

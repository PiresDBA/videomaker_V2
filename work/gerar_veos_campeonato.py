# -*- coding: utf-8 -*-
"""Gera os videos Veo do campeonato (5 por conta, failover automatico)."""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core.pacing_planner import build_pacing_plan
from core.media_studio import generate_veo_videos_for_episode

ROOT = Path(__file__).resolve().parent.parent
PROJ = ROOT / "projects/o-campeonato-de-caes-mais-maluco-do-mundo"
ART = PROJ / "artifacts"
IMG = PROJ / "assets/images"
VID = PROJ / "assets/videos"
IMG.mkdir(parents=True, exist_ok=True)
VID.mkdir(parents=True, exist_ok=True)

script = json.loads((ART / "script_v2.json").read_text(encoding="utf-8"))
# Timings sinteticos: 8s por cena (Veo e sempre 8s)
timings = [{"scene_id": s["scene_id"], "speaker": s["speaker"], "duration": 8.0,
            "wav_path": "", "voice": "secundario"} for s in script["scenes"]]
clips, prompts = build_pacing_plan(script, timings)
(ART / "pacing_plan_v2.json").write_text(json.dumps(clips, ensure_ascii=False, indent=2), encoding="utf-8")
(ART / "image_prompts_v2.json").write_text(json.dumps(prompts, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"pacing: {len(clips)} clips em {len({c['scene_id'] for c in clips})} cenas", flush=True)
print(f"imagens de referencia: {len(list(IMG.glob('sc_*_p1.jpg')))}", flush=True)

print("=== GERANDO VEOS (ate 25, 5 por conta) ===", flush=True)
t0 = time.time()
generated = generate_veo_videos_for_episode(script, clips, IMG, VID, target_count=25, force=False, proj_dir=PROJ)
print(f"=== CONCLUIDO: {len(generated)} videos em {(time.time()-t0)/60:.1f} min ===", flush=True)
for sid, p in sorted(generated.items()):
    print(f"  {sid}: {p.name} ({p.stat().st_size if p.exists() else 0} bytes)", flush=True)

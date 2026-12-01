# -*- coding: utf-8 -*-
"""Gera 20 Veos de 8s: 5 por conta de video (acc_1, acc_3, acc_4, acc_5)."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(r"E:\videos\videomaker_v2")
sys.path.insert(0, str(ROOT))
from core.media_studio import generate_single_veo_video

proj = ROOT / "projects/frida-luna-natal"
art = proj / "artifacts"
img = proj / "assets/images"
vid = proj / "assets/videos"
vid.mkdir(parents=True, exist_ok=True)
script = json.loads((art / "script_v2.json").read_text(encoding="utf-8"))
scenes = script["scenes"]
missing = [s["scene_id"] for s in scenes if not (img / f'{s["scene_id"]}_p1.jpg').exists()]
if missing:
    raise SystemExit(f"Keyframes ausentes: {missing}")

accounts = ["acc_1", "acc_3", "acc_4", "acc_5"]
assign = {s["scene_id"]: accounts[i // 5] for i, s in enumerate(scenes)}
print("=== 20 VEOS NATAL | 5 por conta ===", flush=True)
for account in accounts:
    print(account, [s["scene_id"] for s in scenes if assign[s["scene_id"]] == account], flush=True)

audio_directions = {
    "sc_01": (
        "AUDIO DIRECTION: Generate natural Brazilian Portuguese speech synchronized to the characters' mouths. "
        "Papai Noel says 'Olá! Bem-vindos ao Trenó do Coração!' in a warm deep voice; "
        "Luna says 'Vamos entregar presentes?' in an excited child voice; "
        "Frida says 'Eu tô pronta!' in a happy child voice. No external narrator."
    ),
    "sc_20": (
        "AUDIO DIRECTION: Generate natural Brazilian Portuguese speech synchronized to the characters' mouths. "
        "Frida says 'Tchau, tchau, pessoal!'; Luna says 'Feliz Natal!'; "
        "Papai Noel says 'Curtam e se inscrevam para mais aventuras da Frida e da Luna! Ho, ho, ho!' "
        "in a warm deep voice. No external narrator."
    ),
}
silent_direction = (
    "AUDIO DIRECTION: This clip must be completely free of spoken words. "
    "No dialogue, no voice-over, no narration, no singing and no vocal sounds. "
    "Only non-vocal ambience, instrumental music and sound effects. Keep every character silent."
)

t0 = time.time()
results = []
for i, scene in enumerate(scenes, 1):
    sid = scene["scene_id"]
    account = assign[sid]
    print(f"[VEO] {i}/20 {sid} -> {account}", flush=True)
    row = {"scene_id": sid, "preferred_account_id": account, "ok": False}
    try:
        res = generate_single_veo_video(
            scene,
            images_dir=img,
            videos_dir=vid,
            script_data=script,
            proj_dir=proj,
            force=False,
            preferred_account_id=account,
            fix_hint=audio_directions.get(sid, silent_direction),
        )
        path = vid / f"{sid}.mp4"
        if not path.exists() or path.stat().st_size < 50_000:
            raise RuntimeError(f"Vídeo ausente ou inválido: {path}")
        row.update({
            "ok": True,
            "account_id": res.get("account_id"),
            "reused": bool(res.get("reused")),
            "elapsed_s": res.get("elapsed_s"),
            "bytes": path.stat().st_size,
            "path": str(path),
        })
        print(
            f"[VEO] {sid}: OK via {res.get('account_id')} "
            f"({res.get('elapsed_s')}s) {path.stat().st_size} bytes",
            flush=True,
        )
    except Exception as exc:
        row["error"] = str(exc)[:500]
        print(f"[VEO] {sid}: ERRO {exc}", flush=True)
    results.append(row)
    (art / "veo_natal_results.json").write_text(
        json.dumps({
            "planned_accounts": assign,
            "results": results,
            "completed": sum(1 for item in results if item["ok"]),
            "total": len(scenes),
        }, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

ok_count = sum(1 for item in results if item["ok"])
print(f"=== CONCLUIDO: {ok_count}/20 em {(time.time() - t0) / 60:.1f} min ===", flush=True)
if ok_count != len(scenes):
    raise SystemExit(1)

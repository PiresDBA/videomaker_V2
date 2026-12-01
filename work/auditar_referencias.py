# -*- coding: utf-8 -*-
"""Audita as 20 referencias corrigidas com o Vision QA do motor (raça/idade/canone)."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core.scene_auditor import audit_scene_visual_with_vision

root = Path("projects/frida-luna-astronautas-v2")
imgdir = root / "assets/images"
script = json.loads((root / "artifacts/script_v2.json").read_text(encoding="utf-8"))
cenas = {s["scene_id"]: s for s in script["scenes"]}
ok, bad = [], []
for p in sorted(imgdir.glob("sc_*.jpg")):
    sid = p.stem.split("_p")[0]
    sc = cenas.get(sid, {})
    prompt = f"Cena: {sc.get('visual_action','')} | Personagens: Frida (buldogue inglesa filhote caramelo-dourada, colar de perolas) e Luna (dachshund/salsicha filhote marrom-chocolate, correntinha dourada), ambas com ate 1 ano, estilo 3D Disney-Pixar infantil"
    try:
        r = audit_scene_visual_with_vision([p], sc, strict_vision=True)
        aprovado = bool(r.get("ok", False)) if isinstance(r, dict) else bool(r)
        (ok if aprovado else bad).append((p.name, str(r)[:180]))
        print(f"{p.name}: {'OK' if aprovado else 'REPROVADO'}", flush=True)
    except Exception as e:
        bad.append((p.name, str(e)[:180]))
        print(f"{p.name}: ERRO {str(e)[:120]}", flush=True)
print(f"\nRESUMO: {len(ok)} aprovadas / {len(bad)} reprovadas")
for n, m in bad: print("  REPROVADA", n, m)
(root / "artifacts/auditoria_referencias.json").write_text(
    json.dumps({"aprovadas": [n for n,_ in ok], "reprovadas": bad}, ensure_ascii=False, indent=2), encoding="utf-8")

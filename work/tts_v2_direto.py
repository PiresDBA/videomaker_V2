# -*- coding: utf-8 -*-
"""TTS das falas curtas do videoclipe V2 (sem o validador de 450 palavras — videoclipe e curto por design)."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core.voice_studio import synthesize_all_scenes

root = Path("projects/frida-luna-astronautas-v2")
script = json.loads((root / "artifacts/script_v2.json").read_text(encoding="utf-8"))
print("cenas:", len(script["scenes"]), "| speakers:", {s["speaker"] for s in script["scenes"]}, flush=True)
t = synthesize_all_scenes(script, root / "assets/audio", provider="chirp3_hd",
                          enable_whisper_qa=True, enable_prosody_gate=True, force=True)
(root / "artifacts/tts_timings_v2.json").write_text(json.dumps(t, ensure_ascii=False, indent=2), encoding="utf-8")
print("OK timings:", len(t), "| dur total:", round(sum(x["duration"] for x in t), 2), "s", flush=True)

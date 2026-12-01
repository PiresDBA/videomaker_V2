# -*- coding: utf-8 -*-
"""Wrapper: le o prompt do arquivo e chama gemini_fetch.py --kind audio com 1 unico argumento."""
import subprocess, sys
from pathlib import Path
root = Path(__file__).resolve().parent.parent
prompt = (root / "work/prompt_musica_espaco.txt").read_text(encoding="utf-8")
ref = root / "projects/frida-luna-astronautas-v2/assets/images/gemini/scenes/referencia_musica.jpg"
cmd = [sys.executable, str(root / "vendor/gemini_fetch.py"),
       "--kind", "audio",
       "--project", "frida-luna-astronautas-v2",
       "--name", "musica_clube_estrelas",
       "--prompt", prompt,
       "--ref-image", str(ref),
       "--wait", "900"]
print("comando:", " ".join(cmd[:6]), "... (--prompt com", len(prompt), "chars)", flush=True)
r = subprocess.run(cmd, cwd=str(root))
sys.exit(r.returncode)

# -*- coding: utf-8 -*-
"""Gera a música original de Natal no Gemini via CDP (áudio, sem upload externo)."""
import os, subprocess, sys
from pathlib import Path
root=Path(r"E:\videos\videomaker_v2")
os.environ["GEMINI_CDP_URL"]="http://127.0.0.1:18810"
prompt=(root/"work/prompt_musica_natal.txt").read_text(encoding="utf-8")
ref=root/"projects/frida-luna-natal/assets/images/hero_natal.jpg"
if not ref.exists():
    raise SystemExit(f"Referência ainda não gerada: {ref}")
cmd=[sys.executable,str(root/"vendor/gemini_fetch.py"),
     "--kind","audio","--project","frida-luna-natal","--name","musica_treno_do_coracao",
     "--prompt",prompt,"--ref-image",str(ref),"--wait","1200"]
print("Gemini áudio:",ref.name,"| prompt",len(prompt),"chars",flush=True)
r=subprocess.run(cmd,cwd=str(root))
sys.exit(r.returncode)

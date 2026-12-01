# -*- coding: utf-8 -*-
"""Le o SRT da musica e lista cada bloco com timestamp e texto limpo."""
from pathlib import Path
import re
p = Path("projects/frida-luna-astronautas-v2/public/assets/music/letra_musica.srt")
raw = p.read_bytes()
txt = raw.decode("utf-16", "ignore") if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else raw.decode("utf-8", "ignore")
# remove marcas de som do Gemini (♫,♪, etc) e normaliza
txt = re.sub(r"[♫♪🎵🎶]", "", txt)
blocks = re.split(r"\n\s*\n", txt.strip())
for b in blocks[:70]:
    lines = [l.strip() for l in b.splitlines() if l.strip()]
    if len(lines) >= 2 and "-->" in lines[1]:
        print(f"{lines[1]} | {' / '.join(lines[2:])[:100]}")

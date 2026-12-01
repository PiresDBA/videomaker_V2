# -*- coding: utf-8 -*-
"""Reordena as regras da Secao 2 do contrato em ordem numerica crescente."""
import re
from pathlib import Path
p = Path("CONTRATO_MOTOR_V2.md")
lines = p.read_text(encoding="utf-8").splitlines()
# localiza bloco de regras: da linha 1. ate a ultima regra numerada antes de '---'
start = next(i for i,l in enumerate(lines) if re.match(r"^1\. \*\*", l))
end = start
for i in range(start, len(lines)):
    if re.match(r"^\d+\. \*\*", lines[i]):
        end = i
    elif lines[i].strip() == "---":
        break
bloco = lines[start:end+1]
rules = [(int(re.match(r"^(\d+)\.", l).group(1)), l) for l in bloco if re.match(r"^\d+\. \*\*", l)]
rules.sort(key=lambda x: x[0])
novo = [l for _, l in rules]
p.write_text("\n".join(lines[:start] + novo + lines[end+1:]), encoding="utf-8")
print("reordenadas:", len(novo), "regras ->", [n for n,_ in rules])

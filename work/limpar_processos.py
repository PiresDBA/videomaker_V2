# -*- coding: utf-8 -*-
"""Mata processos pendentes de diagnostico e Chromes duplicados (mantem 5 contas Flow + Gemini)."""
import subprocess, sys
# mata os 2 python do scenes.json
for pid in ("28736", "18020"):
    try:
        subprocess.run(["taskkill", "/PID", pid, "/F"], capture_output=True)
        print("python morto", pid)
    except Exception as e:
        print("erro", pid, str(e)[:80])
# lista Chromes com user-data-dir e portas; mata os que nao sao das 5 contas nem Gemini
out = subprocess.run(["wmic", "process", "where", "name='chrome.exe'", "get", "ProcessId,CommandLine"],
                     capture_output=True, text=True, errors="ignore").stdout
keep_markers = [".chrome-flow-accounts\\acc_1", ".chrome-flow-accounts\\acc_2",
                ".chrome-flow-accounts\\acc_3", ".chrome-flow-accounts\\acc_4",
                ".chrome-flow-accounts\\acc_5", ".chrome-gemini-profile"]
killed = 0
for line in out.splitlines():
    line = line.strip()
    if not line or "CommandLine" in line or "wmic" in line.lower():
        continue
    parts = line.rsplit(None, 1)
    if len(parts) != 2 or not parts[1].isdigit():
        continue
    cmd, pid = parts
    if any(m in cmd for m in keep_markers):
        continue
    try:
        subprocess.run(["taskkill", "/PID", pid, "/F", "/T"], capture_output=True)
        killed += 1
    except Exception:
        pass
print("Chromes extras mortos:", killed)

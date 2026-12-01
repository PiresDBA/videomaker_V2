# -*- coding: utf-8 -*-
"""Religa as contas CDP uma por vez usando ensure_account_cdp (que ja funcionou antes)."""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core.flow_accounts import load_accounts_config, cdp_is_alive, ensure_account_cdp

cfg = load_accounts_config()
for a in cfg["accounts"]:
    port = int(a["cdp_port"])
    if cdp_is_alive(port):
        print(f"{a['id']}: ja UP", flush=True); continue
    print(f"{a['id']}: abrindo {port}...", flush=True)
    try:
        r = ensure_account_cdp(a)
        print(f"{a['id']}: -> {r} | alive={cdp_is_alive(port)}", flush=True)
    except Exception as e:
        print(f"{a['id']}: ERRO {str(e)[:150]}", flush=True)
    time.sleep(1)
print("FINAL:", [(a['id'], cdp_is_alive(int(a['cdp_port']))) for a in cfg['accounts']], flush=True)

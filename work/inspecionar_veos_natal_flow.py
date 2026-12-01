# -*- coding: utf-8 -*-
"""Inspeciona somente os projetos de Natal e lista tiles de video sem gerar nada."""
import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from playwright.async_api import async_playwright
from core.flow_accounts import (
    FlowAccountLock,
    cdp_is_alive,
    check_needs_google_login,
    ensure_account_cdp,
    load_accounts_config,
    release_account_chrome,
)

PROJ = ROOT / "projects/frida-luna-natal"
OUT = PROJ / "work/flow_recovered/natal_candidates.json"
ACCOUNTS = ("acc_1", "acc_3", "acc_4", "acc_5")


async def click_videos(page):
    for label in ("Vídeos", "Videos"):
        for selector in (
            f'button[role="tab"]:has-text("{label}")',
            f'[role="tab"]:has-text("{label}")',
            f'button:has-text("{label}")',
            f'mat-chip-option:has-text("{label}")',
        ):
            loc = page.locator(selector)
            for index in range(min(await loc.count(), 8)):
                item = loc.nth(index)
                try:
                    box = await item.bounding_box()
                    if box and box["y"] < 500 and await item.is_visible():
                        await item.click(timeout=3000)
                        await page.wait_for_timeout(1200)
                        return True
                except Exception:
                    pass
    return False


async def collect_tiles(page):
    previous = -1
    stable = 0
    for _ in range(30):
        await page.mouse.wheel(0, 1600)
        await page.wait_for_timeout(500)
        count = await page.locator("flow-grid-tile-container").count()
        if count == previous:
            stable += 1
            if stable >= 2:
                break
        else:
            stable = 0
            previous = count
    await page.evaluate("() => window.scrollTo(0, 0)")
    await page.wait_for_timeout(700)
    return await page.evaluate(
        """() => Array.from(document.querySelectorAll('flow-grid-tile-container')).map((t, idx) => ({
            idx,
            aria: t.getAttribute('aria-label') || '',
            txt: (t.innerText || '').trim(),
            imgs: Array.from(t.querySelectorAll('img')).map(i => i.src || '').filter(Boolean),
            vids: Array.from(t.querySelectorAll('video')).map(v => v.currentSrc || v.src || '').filter(Boolean)
        }))"""
    )


async def main():
    cfg = load_accounts_config()
    registry = json.loads((ROOT / "flow_projects.json").read_text(encoding="utf-8"))
    rows = []
    for account_id in ACCOUNTS:
        account = next(row for row in cfg["accounts"] if row["id"] == account_id)
        project_url = registry.get(account_id, {}).get("Frida e Luna no Natal", "")
        if not project_url:
            print(f"[INSPECT] {account_id}: projeto de Natal nao registrado", flush=True)
            continue
        port = int(account["cdp_port"])
        try:
            with FlowAccountLock(port, slug=PROJ.name, kind="recover", wait=False):
                if not cdp_is_alive(port):
                    ensure_account_cdp(account, purpose="recover", project_name="Frida e Luna no Natal")
                async with async_playwright() as pw:
                    browser = await pw.chromium.connect_over_cdp(f"http://127.0.0.1:{port}", timeout=10000)
                    try:
                        context = browser.contexts[0]
                        page = next((p for p in context.pages if "flow.google.com" in p.url), None) or await context.new_page()
                        await page.set_viewport_size({"width": 1600, "height": 920})
                        await page.goto(project_url, wait_until="domcontentloaded", timeout=30000)
                        await page.wait_for_timeout(2500)
                        if await check_needs_google_login(page):
                            print(f"[INSPECT] {account_id}: deslogada", flush=True)
                            continue
                        filtered = await click_videos(page)
                        tiles = await collect_tiles(page)
                        for tile in tiles:
                            rows.append({
                                "account_id": account_id,
                                "project_url": project_url,
                                "filtered": filtered,
                                **tile,
                            })
                        print(f"[INSPECT] {account_id}: {len(tiles)} tiles", flush=True)
                    finally:
                        await browser.close()
        except Exception as exc:
            print(f"[INSPECT] {account_id}: erro {exc}", flush=True)
        finally:
            release_account_chrome(account, reason="natal_inspection_finished")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    for row in rows:
        if row.get("vids") or "play_circle" in row.get("txt", ""):
            print(f"{row['account_id']} #{row['idx']:02d} | {row['aria'][:180]}", flush=True)
    print(f"[INSPECT] salvo: {OUT}", flush=True)


if __name__ == "__main__":
    asyncio.run(main())

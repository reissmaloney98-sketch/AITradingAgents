"""Sends closed MT5 trades from the local dashboard to the public Trading Results page.

Reads http://localhost:8765/api/state (the dashboard must be running), and posts each closed trade
to https://aitradingagents.dev/api/results-sync. The site skips trades it already has, and stores
new ones as drafts for you to review in admin, unless you switched on auto-publish there.

Setup, once: in admin -> Trading results -> Automatic sync, copy the token, then add this line to
~/trading-system/.env:   TSYS_RESULTS_TOKEN=the-token

Run:   .venv/bin/python scripts/results_sync.py          (checks every 10 minutes, Ctrl+C to stop)
       .venv/bin/python scripts/results_sync.py --once   (one check)
Sends only: symbol, side, lots, open and close price, profit, close time, position number and the
software's source tag. Never your account number, login, balance or passwords.
"""
from __future__ import annotations

import json
import os
import ssl
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://aitradingagents.dev/api/results-sync"
DASH = "http://localhost:8765/api/state"
EVERY = 600


def _ctx() -> ssl.SSLContext:
    """Python from python.org on a Mac ships without certificates; use certifi or the macOS store."""
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        pass
    for f in ("/etc/ssl/cert.pem", "/usr/local/etc/openssl/cert.pem", "/opt/homebrew/etc/openssl@3/cert.pem"):
        if os.path.exists(f):
            return ssl.create_default_context(cafile=f)
    return ssl.create_default_context()


CTX = _ctx()


def token() -> str:
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            if line.strip().startswith("TSYS_RESULTS_TOKEN="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def once(tok: str) -> None:
    with urllib.request.urlopen(DASH, timeout=15) as r:
        st = json.load(r)
    deals = (st.get("deals") or {}).get("closed") or []
    acct = st.get("account") or {}
    account = "demo" if str(acct.get("demo", "1")) == "1" else "live"
    keep = ("position", "symbol", "side", "lots", "open", "close", "profit", "closed_at", "source")
    trades = [{k: d.get(k) for k in keep} for d in deals if d.get("position") and d.get("profit") is not None]
    if not trades:
        print(time.strftime("%H:%M:%S"), "no closed trades to send")
        return
    req = urllib.request.Request(SITE, data=json.dumps({"account": account, "trades": trades}).encode(),
                                 headers={"content-type": "application/json", "authorization": "Bearer " + tok}, method="POST")
    with urllib.request.urlopen(req, timeout=30, context=CTX) as r:
        res = json.load(r)
    state = "published" if res.get("published") else "saved as drafts"
    print(time.strftime("%H:%M:%S"), f"{account}: {res.get('added', 0)} new trade(s) {state}, {res.get('skipped', 0)} already there")


def main() -> None:
    tok = token()
    if not tok:
        sys.exit("No TSYS_RESULTS_TOKEN in ~/trading-system/.env. Copy it from admin -> Trading results -> Automatic sync.")
    while True:
        try:
            once(tok)
        except urllib.error.HTTPError as e:
            print(time.strftime("%H:%M:%S"), "site said", e.code, "(401 = wrong token)" if e.code == 401 else "")
        except Exception as e:  # dashboard not running, offline, etc.
            print(time.strftime("%H:%M:%S"), "skipped:", e)
        if "--once" in sys.argv:
            return
        time.sleep(EVERY)


if __name__ == "__main__":
    main()

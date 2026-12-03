"""AUTONOMOUS MARKET INTELLIGENCE agent: reads Telegram news 24/7, consults the team, trades on demo
(or live, once you activate it), manages its own positions and learns from measured outcomes. Manual section 18.

  python3 scripts/news_agent.py                 run (Ctrl+C to stop)
  python3 scripts/news_agent.py --check         test the feed, AI key and MT5 connection, then exit
  python3 scripts/news_agent.py --status        what it's doing, its record, and why it might not trade
  python3 scripts/news_agent.py --stop          EMERGENCY STOP: no new news trades (open trades keep their stops)
  python3 scripts/news_agent.py --close-all     EMERGENCY: stop AND close every open news-agent position (TSYS_Exec 1.40+)
  python3 scripts/news_agent.py --resume        clear the emergency stop
  python3 scripts/news_agent.py --reset-drawdown   after the total-drawdown suspension, once you have reviewed why
"""
import asyncio
import json
import statistics
import sys
import time
from collections import defaultdict, deque
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tsys.news.settings import LIVE_PHRASE, NewsSettings  # noqa: E402

from tsys import trading_mode as _tm  # noqa: E402
DATA = _tm.data_dir()                       # data/live/ for the live set (BOTH mode)
KILL_FILE = ROOT / "data" / "KILL"          # one kill switch for both sets


def files_dir(s: NewsSettings) -> Path:
    from tsys import trading_mode
    if s.mt5_files_dir.strip():
        return trading_mode.agents_files(Path(s.mt5_files_dir.strip()).expanduser())
    try:
        from tsys.config import mt5_files          # the product reads TSYS_MT5_FILES_DIR
        return trading_mode.agents_files(mt5_files())
    except (ImportError, SystemExit):
        return trading_mode.agents_files(Path.home() / "Library/Application Support/net.metaquotes.wine.metatrader5/drive_c/MT5Demo/MQL5/Files")


def read_account(D: Path):
    from tsys.exec.demo import read_kv
    p = D / "account.txt"
    if not p.exists() or time.time() - p.stat().st_mtime > 30:
        return {}, []
    return read_kv(p)


def live_check(s: NewsSettings):
    from tsys.exec.demo import account_ok

    def ok(kv: dict):
        if kv.get("demo") == "1":
            return True, ""
        from tsys import trading_mode
        if (s.mode != "live" or s.live_confirm != LIVE_PHRASE) and not trading_mode.dashboard_live_unlocked():
            return False, ("LIVE account but the news agent is in demo mode. To activate Live Autonomous set "
                           f"TSYS_NEWS_MODE=live and TSYS_NEWS_LIVE_CONFIRM={LIVE_PHRASE} in .env (manual section 27.6)")
        return account_ok(kv)
    return ok


def mode_label(s: NewsSettings, kv: dict) -> str:
    if not kv:
        return "OFFLINE (MT5 not connected)"
    if kv.get("demo") == "1":
        return "DEMO AUTONOMOUS"
    return "LIVE AUTONOMOUS" if live_check(s)(kv)[0] else "LIVE ACCOUNT · LOCKED (demo mode)"


# ---------------- one-off commands ----------------
def cmd_status(s):
    st = json.loads((DATA / "news_status.json").read_text()) if (DATA / "news_status.json").exists() else {}
    perf = json.loads((DATA / "news_performance.json").read_text()) if (DATA / "news_performance.json").exists() else {}
    age = time.time() - st.get("t", 0)
    print("Agent:", "ONLINE" if age < 90 else f"OFFLINE (last seen {age / 60:.0f} min ago)" if st else "never started")
    for k in ("mode", "stopped", "feed", "latest_news", "latest_decision", "learning"):
        if st.get(k):
            print(f"{k:16}", json.dumps(st[k], default=str)[:300])
    if perf.get("available"):
        print("record          ", json.dumps(perf["all"]))
    for l in (DATA / "news_events.jsonl").read_text().splitlines()[-15:] if (DATA / "news_events.jsonl").exists() else []:
        e = json.loads(l)
        print(time.strftime("[%H:%M:%S]", time.localtime(e["t"])), e["text"])


def cmd_close_all(s):
    (DATA / "NEWS_STOP").write_text(time.strftime("%Y-%m-%d %H:%M:%S emergency close-all"))
    D = files_dir(s) / "tsys"
    kv, _ = read_account(D)
    if float(kv.get("ea_version", "1.30") or 1.3) < 1.4:
        print("Emergency stop is ON (no new news trades). Closing needs TSYS_Exec 1.40+: close the positions in MT5 by hand.")
        return
    import csv
    import uuid
    n = 0
    with open(D / "positions.csv", newline="") as f:
        for r in csv.DictReader(f):
            if r.get("comment", "").lower().startswith("tsys news"):
                oid = f"mng-{int(time.time())}-{uuid.uuid4().hex[:4]}"
                (D / "orders").mkdir(exist_ok=True)
                (D / "orders" / f"{oid}.part").write_text(f"id={oid}\naction=close\nticket={r['ticket']}\ncreated={int(time.time())}\n")
                (D / "orders" / f"{oid}.part").replace(D / "orders" / f"ord_{oid}.txt")
                n += 1
    print(f"Emergency stop is ON and {n} close order(s) sent to MT5. Check the MT5 Trade tab.")


# ---------------- the 24/7 runner ----------------
async def main(s: NewsSettings):
    from tsys.agents.portfolio import Portfolio
    from tsys.ai.llm import ClaudeLLM, Spend
    from tsys.audit import AuditLog
    from tsys.bus import MemoryBus
    from tsys.data.mt5_files import Mt5FileFeed, read_specs
    from tsys.exec.own import sync_portfolio
    from tsys.news.feed import SeenStore, fetch
    from tsys.news.guard import NewsGuard
    from tsys.news.intel import NEWS_REPLY_STREAMS, NEWS_STREAMS, AIDesk, Market, MarketIntelligence, RiskDesk, SizerDesk, TechnicalDesk
    from tsys.news.learning import Learning, performance
    from tsys.news.research import Desks
    from tsys.pipeline import BarStore
    from tsys.risk.engine import Account, RiskEngine, RiskLimits
    from tsys.services.audit_logger import AuditLogger

    key = ""
    try:
        from tsys.config import get_settings
        key = get_settings().anthropic_api_key
    except Exception:
        pass
    if not key:
        sys.exit("No TSYS_ANTHROPIC_API_KEY in .env: the agent can't read news without it. Stopping.")
    FILES = files_dir(s)
    D = FILES / "tsys"
    bus, store = MemoryBus(), BarStore()
    specs = read_specs(D) if (D / "specs.csv").exists() else {}
    feed = Mt5FileFeed(bus, store, D)
    llm = ClaudeLLM(key, Spend(DATA / "ai_spend_news.json", s.ai_cap_usd))
    desks, learn, guard = Desks(llm), Learning(DATA), NewsGuard(s, DATA)
    market = Market(store, lambda: feed.quotes, specs)
    engine = RiskEngine(RiskLimits(max_risk_pct=s.risk_pct, max_spread_mult=s.max_spread_mult), DATA / "news_risk_state.json", KILL_FILE)
    pf = Portfolio(1.0)
    hist = defaultdict(lambda: deque(maxlen=1500))
    normal = {}

    def account_fn():
        from tsys.agents.portfolio import legs  # noqa: F401
        if not sync_portfolio(pf, FILES, specs):
            return None
        pos = list(pf.positions.values())
        return Account(pf.balance, len(pos), pf.open_risk(),
                       sum(x.lots * x.spec.contract_size * x.entry * x.spec.quote_to_account for x in pos), pf.currency_exposure())

    intel = MarketIntelligence(bus, s, desks, market, guard, learn, FILES, DATA, lambda: read_account(D), live_check(s))
    agents = [intel, TechnicalDesk(bus, store), SizerDesk(bus, specs, s.risk_pct),
              RiskDesk(bus, engine, specs, account_fn, lambda sym: normal.get(sym))]
    agents += [AIDesk(bus, n, desks) for n in ("fx_research", "crypto_research", "fundamental", "chief")]
    agents.append(AuditLogger(bus, AuditLog(f"sqlite:///{DATA / 'tsys.db'}"), NEWS_STREAMS + NEWS_REPLY_STREAMS, batch=1))
    tasks = [asyncio.create_task(a.run_forever()) for a in agents + [feed]]
    seen = SeenStore(DATA / "news_seen.json")
    kv, _ = read_account(D)
    intel.event(f"Agent online · {mode_label(s, kv)} · watching @{', @'.join(s.channel_list)} · risk {s.risk_pct}% per trade", "online")
    if kv.get("demo") == "0" and live_check(s)(kv)[0]:
        print("*" * 72 + "\n  LIVE AUTONOMOUS - REAL MONEY. Emergency stop: python3 scripts/news_agent.py --stop\n" + "*" * 72, flush=True)
    feed_state = {"ok": None, "last": 0, "error": ""}
    last_poll = last_perf = last_lessons = 0.0

    async def poll_feed():
        nonlocal last_poll
        last_poll = time.time()
        for ch in s.channel_list:
            try:
                items = await asyncio.to_thread(fetch, ch)
                feed_state.update(ok=True, last=time.time(), error="")
            except Exception as e:                     # network down, Telegram busy: try again next round
                feed_state.update(ok=False, error=str(e)[:120])
                continue
            for it in sorted(items, key=lambda x: x.posted):
                if it.id in seen.ids:
                    continue
                seen.add(it.id)
                if seen.fresh:
                    continue                           # first start: existing posts are history, not new news
                if guard.stopped() and "KILL" in (guard.stopped() or ""):
                    intel.event(f"New post ignored: {guard.stopped()}", "block")
                    continue
                await intel.on_news(it)
        seen.fresh = False

    while True:
        try:
            if time.time() - last_poll >= s.poll_seconds:
                await poll_feed()
            if not specs and (D / "specs.csv").exists():
                specs.update(read_specs(D))
            for sym, q in feed.quotes.items():
                if q.age_s < 30 and q.ask > q.bid:
                    hist[sym].append(q.ask - q.bid)
                    if len(hist[sym]) >= 60:
                        normal[sym] = statistics.median(hist[sym])
            await intel.check_watchlist()
            await intel.manage()
            learn.update(market.mid)
            kv, _ = read_account(D)
            if time.time() - last_perf > 60:
                last_perf = time.time()
                perf = performance(D / "deals.csv", DATA / "news_decisions.jsonl")
                (DATA / "news_performance.json").write_text(json.dumps(perf, indent=1, default=str))
                import csv
                if (D / "deals.csv").exists():                   # book closed news trades into the protections
                    by = defaultdict(list)
                    with open(D / "deals.csv", newline="") as f:
                        for r in csv.DictReader(f):
                            by[r["position"]].append(r)
                    for pos_id, ds in by.items():
                        ins = [d for d in ds if d["entry"] == "IN"]
                        outs = [d for d in ds if d["entry"] == "OUT"]
                        if ins and outs and ins[0]["comment"].lower().startswith("tsys news"):
                            k = f"{pos_id}"
                            if k not in guard.st["counted_deals"]:
                                pl = round(sum(float(d["profit"]) for d in ds), 2)
                                guard.book_closed(k, pl, float(kv.get("equity") or 0))
                                intel.event(f"Closed {ins[0]['type']} {ins[0]['symbol']}: {'+' if pl >= 0 else ''}{pl}", "closed")
            if time.time() - last_lessons > 6 * 3600:
                last_lessons = time.time()
                v = learn.publish_lessons()
                if v:
                    intel.event(f"Lessons updated to version {v} from {learn.progress()['measured_1h']} measured outcomes", "learn")
            open_pos = intel.news_positions()
            status = {"t": time.time(), "mode": mode_label(s, kv), "account": "LIVE" if kv.get("demo") == "0" else "DEMO" if kv else None,
                      "stopped": guard.stopped(), "channels": s.channel_list,
                      "feed": {"ok": feed_state["ok"], "last": feed_state["last"], "error": feed_state["error"]},
                      "latest_news": intel.latest_news, "latest_decision": intel.latest_decision, "sentiment": intel.sentiment(),
                      "monitoring": sorted({i["symbol"] for r in intel.recent[:10] for i in r["tri"]["instruments"]}) or sorted(specs)[:19],
                      "watchlist": [{"symbol": w["idea"].symbol, "side": w["idea"].direction, "until": w["until"]} for w in intel.watch],
                      "open_positions": open_pos, "open_pl": round(sum(float(p.get("profit") or 0) for p in open_pos), 2),
                      "today": {"trades": guard.st["trades_today"], "pl": round(guard.st["pl_today"], 2)},
                      "learning": learn.progress(), "ai_spend": round(llm.spend.used(), 3), "ai_cap": s.ai_cap_usd,
                      "ea_manage": intel.ea_supports_manage(),
                      "limits": {"risk_pct": s.risk_pct, "max_trades_per_day": s.max_trades_per_day, "max_open": s.max_open,
                                 "daily_loss_pct": s.daily_loss_pct, "max_drawdown_pct": s.max_drawdown_pct}}
            tmp = DATA / "news_status.tmp"
            tmp.write_text(json.dumps(status, default=str))
            tmp.replace(DATA / "news_status.json")
        except Exception as e:                         # one bad round never stops the agent
            intel.event(f"Error in main loop (continuing): {e!r}"[:200], "warn")
        await asyncio.sleep(5)


def check(s):
    from tsys.news.feed import fetch
    print("Channels:", ", ".join(s.channel_list))
    for ch in s.channel_list:
        try:
            items = fetch(ch)
            print(f"  @{ch}: OK, {len(items)} recent posts. Newest: {items[-1].text[:90]!r}" if items else f"  @{ch}: page read but no text posts")
        except Exception as e:
            print(f"  @{ch}: FAILED ({e}). Is it a PUBLIC channel? Is the internet up?")
    try:
        from tsys.config import get_settings
        print("AI key:", "present" if get_settings().anthropic_api_key else "MISSING (TSYS_ANTHROPIC_API_KEY)")
    except Exception as e:
        print("AI key: could not read settings:", e)
    D = files_dir(s) / "tsys"
    kv, pos = read_account(D)
    print("MT5 folder:", D, "\nMT5:", mode_label(s, kv), f"· EA {kv.get('ea_version', '1.30 or older')}" if kv else "")
    print("Instruments with prices:", (D / "quotes.csv").exists())
    print("Mode:", s.mode, "· risk", s.risk_pct, "% · max", s.max_trades_per_day, "trades/day")


if __name__ == "__main__":
    s = NewsSettings()
    a = sys.argv[1:]
    if "--check" in a:
        check(s)
    elif "--status" in a:
        cmd_status(s)
    elif "--stop" in a:
        (DATA / "NEWS_STOP").write_text(time.strftime("%Y-%m-%d %H:%M:%S"))
        print("EMERGENCY STOP ON: the news agent places no new trades. Open trades keep their stops. --close-all to close them.")
    elif "--close-all" in a:
        cmd_close_all(s)
    elif "--resume" in a:
        (DATA / "NEWS_STOP").unlink(missing_ok=True)
        print("Emergency stop cleared. The news agent can trade again (within all limits).")
    elif "--reset-drawdown" in a:
        from tsys.news.guard import NewsGuard
        NewsGuard(s, DATA).reset_drawdown()
        print("Drawdown suspension reset.")
    else:
        try:
            asyncio.run(main(s))
        except KeyboardInterrupt:
            print("stopped")

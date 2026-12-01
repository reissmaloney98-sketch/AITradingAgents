"""Market Intelligence agent: feed parsing, the full news -> trade flow, every protection, learning and management."""
import asyncio
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from tsys.agents.sizing import SymbolSpec
from tsys.ai.llm import FakeLLM
from tsys.bus import MemoryBus
from tsys.news.feed import NewsItem, SeenStore, parse_page
from tsys.news.guard import NewsGuard
from tsys.news.intel import AIDesk, Market, MarketIntelligence, RiskDesk, SizerDesk, TechnicalDesk
from tsys.news.learning import Learning, performance
from tsys.news.research import Desks
from tsys.news.settings import LIVE_PHRASE, NewsSettings
from tsys.pipeline import BarStore
from tsys.risk.engine import Account, RiskEngine, RiskLimits

PAGE = '''<div class="tgme_widget_message_wrap js-widget_message_wrap"><div class="tgme_widget_message text_not_supported_wrap js-widget_message" data-post="daytradingIG/2329">
<div class="tgme_widget_message_text js-message_text" dir="auto"><b>JUST IN: </b>The Bitcoin Fear &amp; Greed Index falls to 10, “Extreme Fear.”<br><br>Oh, we’re cooked.</div>
<a class="tgme_widget_message_date" href="https://t.me/daytradingIG/2329"><time datetime="2026-11-28T17:08:18+00:00" class="time">17:08</time></a></div></div>
<div class="tgme_widget_message_wrap js-widget_message_wrap"><div class="tgme_widget_message js-widget_message" data-post="daytradingIG/2330">
<a class="tgme_widget_message_photo_wrap"></a><a class="tgme_widget_message_date"><time datetime="2026-11-28T18:00:00+00:00">18:00</time></a></div></div>'''


def test_parse_real_page_layout():
    items = parse_page(PAGE)
    assert len(items) == 1                                   # the photo-only post has no text and is skipped
    assert items[0].id == "daytradingIG/2329" and items[0].channel == "daytradingIG"
    assert items[0].text.startswith("JUST IN: The Bitcoin Fear & Greed Index falls to 10")
    assert "\n" in items[0].text


def test_seen_store_survives_restart(tmp_path):
    s = SeenStore(tmp_path / "seen.json")
    assert s.fresh
    s.add("c/1")
    s2 = SeenStore(tmp_path / "seen.json")
    assert "c/1" in s2.ids and not s2.fresh


# ---------------- a full fake world ----------------
class Q:
    def __init__(self, bid, ask):
        self.bid, self.ask, self.age_s = bid, ask, 1.0


def bars(n=300, start=4100.0, step=0.5):
    t = pd.date_range("2026-11-20", periods=n, freq="15min", tz="UTC")
    c = start + np.arange(n) * step + np.sin(np.arange(n) / 5) * 2
    return pd.DataFrame({"time": t, "open": c - 0.3, "high": c + 2, "low": c - 2, "close": c, "volume": 100, "spread": 20})


def answers(**over):
    a = {"Triage": {"market_moving": True, "category": "interest_rates", "confirmed": True, "credibility": 0.9,
                    "reports_past_move": False, "event_key": "fed-cut-2026-12", "summary": "Fed signals a rate cut",
                    "instruments": [{"symbol": "XAUUSD", "direction": "BUY", "strength": 3, "reason": "weaker USD"}]},
         "Views": {"views": [{"symbol": "XAUUSD", "agrees": True, "confidence": 0.8, "notes": "gold likes cuts"}]},
         "Fundamentals": {"verdict": "supports", "priced_in": "unlikely", "expectation_vs_actual": "surprise", "volatility": "medium",
                          "conflicting": [], "upcoming_risk": "none given", "notes": "dovish"},
         "ChiefCall": {"decision": "go", "confidence": 0.8, "reasons": ["desks agree"]},
         "Plan": {"action": "BUY", "symbol": "XAUUSD", "sl_atr": 1.5, "rr": 2.0, "max_hold_hours": 4, "confidence": 0.8,
                  "rationale": "dovish surprise, trend up"}}
    a.update(over)
    return a


class World:
    def __init__(self, tmp: Path, llm_answers=None, demo="1", mode="demo", confirm=""):
        self.tmp = tmp
        self.files = tmp / "Files"
        (self.files / "tsys" / "orders").mkdir(parents=True)
        (self.files / "tsys" / "results").mkdir(parents=True)
        self.data = tmp / "data"
        self.data.mkdir()
        self.kv = {"demo": demo, "live_allowed": "0", "equity": "10000", "balance": "10000", "ea_version": "1.40"}
        self.s = NewsSettings(_env_file=None, mode=mode, live_confirm=confirm)
        self.bus, self.store = MemoryBus(), BarStore()
        self.store.put("XAUUSD", "M15", bars())
        self.store.put("XAUUSD", "H1", bars(start=4000, step=2))
        self.quotes = {"XAUUSD": Q(4250.0, 4250.3)}
        self.specs = {"XAUUSD": SymbolSpec("XAUUSD", 100, 0.01, 0.01, 50)}
        self.llm = FakeLLM(llm_answers or answers())
        desks = Desks(self.llm)
        self.market = Market(self.store, lambda: self.quotes, self.specs)
        self.guard, self.learn = NewsGuard(self.s, self.data), Learning(self.data)
        engine = RiskEngine(RiskLimits(max_risk_pct=0.5), self.data / "risk.json", self.data / "KILL")
        acct = lambda: Account(10000, 0, 0.0, 0.0, {})
        from tsys.exec.demo import account_ok

        def live_ok(kv):
            if kv.get("demo") == "1":
                return True, ""
            if self.s.mode != "live" or self.s.live_confirm != LIVE_PHRASE:
                return False, "LIVE account but the news agent is in demo mode"
            return account_ok(kv)
        self.intel = MarketIntelligence(self.bus, self.s, desks, self.market, self.guard, self.learn, self.files, self.data,
                                        lambda: (self.kv, []), live_ok)
        self.agents = [self.intel, TechnicalDesk(self.bus, self.store), SizerDesk(self.bus, self.specs, 0.5),
                       RiskDesk(self.bus, engine, self.specs, acct, lambda s: 0.3)]
        self.agents += [AIDesk(self.bus, n, desks) for n in ("fx_research", "crypto_research", "fundamental", "chief")]

    async def run_many(self, items):
        tasks = [asyncio.create_task(a.run()) for a in self.agents]
        ea = asyncio.create_task(self.fake_ea())
        try:
            for it in items:
                await asyncio.wait_for(self.intel.on_news(it), 30)
        finally:
            for t in tasks + [ea]:
                t.cancel()

    async def run(self, item):
        tasks = [asyncio.create_task(a.run()) for a in self.agents]
        ea = asyncio.create_task(self.fake_ea())
        try:
            await asyncio.wait_for(self.intel.on_news(item), 30)
        finally:
            for t in tasks + [ea]:
                t.cancel()

    async def fake_ea(self):
        d = self.files / "tsys"
        while True:
            for f in (d / "orders").glob("ord_*.txt"):
                kv = dict(l.split("=", 1) for l in f.read_text().splitlines() if "=" in l)
                (d / "results" / f"res_{kv['id']}.txt").write_text(f"id={kv['id']}\nstatus=OK\nticket=77\nprice=4250.3\n")
                self.last_order = kv
                f.unlink()
            await asyncio.sleep(0.05)

    def events(self):
        return [json.loads(l)["text"] for l in (self.data / "news_events.jsonl").read_text().splitlines()]

    def decisions(self):
        return [json.loads(l) for l in (self.data / "news_decisions.jsonl").read_text().splitlines()]


def item(n=1, age_s=30, text="JUST IN: Fed's Powell signals a surprise rate cut in December."):
    return NewsItem(f"daytradingIG/{n}", "daytradingIG", time.time() - age_s, text)


def test_full_flow_places_a_protected_demo_trade(tmp_path):
    w = World(tmp_path)
    asyncio.run(w.run(item()))
    o = w.last_order
    assert o["side"] == "BUY" and o["symbol"] == "XAUUSD" and o["id"].startswith("news-")
    sl, tp = float(o["sl"]), float(o["tp2"])
    assert sl < 4250.3 < tp and abs((tp - 4250.3) / (4250.3 - sl) - 2.0) < 0.05
    assert 0 < float(o["lots"]) <= 50
    d = w.decisions()[-1]
    assert d["outcome"] == "PLACED" and d["account"] == "DEMO" and d["rr"] == 2.0
    ev = " | ".join(w.events())
    for step in ("New post received", "Market-moving interest rates", "Technical analysis completed on XAUUSD",
                 "Forex Research agent requested", "Fundamental view", "Chief Trading: go", "Risk assessment completed: approved",
                 "DEMO BUY XAUUSD executed"):
        assert step in ev, step
    assert "fed-cut-2026-12" in w.guard.st["events_traded"]
    names = [c[1] for c in w.llm.calls]
    assert names[:2] == ["Triage", "Views"] and "Plan" in names and "ChiefCall" in names
    assert w.learn.preds and w.learn.preds[0]["traded"] is True


def test_same_story_is_never_traded_twice(tmp_path):
    w = World(tmp_path)
    asyncio.run(w.run_many([item(1), item(2, text="UPDATE: Powell confirms the December cut.")]))
    placed = [d for d in w.decisions() if d["outcome"] == "PLACED"]
    assert len(placed) == 1
    assert "already traded this story" in w.decisions()[-1]["why"]
    assert [c[1] for c in w.llm.calls].count("Plan") == 1            # the follow-up cost one quick read only


def test_kill_switch_and_news_stop_block_trades(tmp_path):
    for f in ("KILL", "NEWS_STOP"):
        w = World(tmp_path / f)
        (w.data / f).write_text("on")
        asyncio.run(w.run(item()))
        assert not hasattr(w, "last_order")
        assert w.decisions()[-1]["outcome"] == "BLOCKED"


def test_live_account_refused_unless_activated(tmp_path):
    w = World(tmp_path / "a", demo="0")
    asyncio.run(w.run(item()))
    assert not hasattr(w, "last_order") and w.decisions()[-1]["outcome"] == "REFUSED"
    w2 = World(tmp_path / "b", demo="0", mode="live", confirm="wrong")
    asyncio.run(w2.run(item()))
    assert not hasattr(w2, "last_order")


def test_unconfirmed_old_or_past_news_is_not_traded(tmp_path):
    t = answers()["Triage"]
    for name, tri, it in (("rumour", t | {"confirmed": False}, item()), ("past", t | {"reports_past_move": True}, item()),
                          ("old", t, item(age_s=3600)), ("noise", t | {"market_moving": False}, item())):
        w = World(tmp_path / name, answers(Triage=tri))
        asyncio.run(w.run(it))
        assert not hasattr(w, "last_order"), name
        assert [c[1] for c in w.llm.calls] == ["Triage"], name          # nothing else spent on it


def test_each_desk_can_veto(tmp_path):
    vetoes = {"chief": {"ChiefCall": {"decision": "no", "confidence": 0.9, "reasons": ["priced in"]}},
              "desk": {"Views": {"views": [{"symbol": "XAUUSD", "agrees": False, "confidence": 0.7, "notes": "no"}]}},
              "fund": {"Fundamentals": answers()["Fundamentals"] | {"priced_in": "likely"}},
              "plan": {"Plan": answers()["Plan"] | {"action": "NO_TRADE"}},
              "lowconf": {"Plan": answers()["Plan"] | {"confidence": 0.4}},
              "ai_down": {"Plan": None}}
    for name, over in vetoes.items():
        w = World(tmp_path / name, answers(**over))
        asyncio.run(w.run(item()))
        assert not hasattr(w, "last_order"), name
        assert w.decisions()[-1]["outcome"] == "NO TRADE", name


def test_wait_for_confirmation_goes_to_watchlist(tmp_path):
    w = World(tmp_path, answers(Plan=answers()["Plan"] | {"action": "WAIT_FOR_CONFIRMATION"}))
    asyncio.run(w.run(item()))
    assert not hasattr(w, "last_order") and len(w.intel.watch) == 1


def test_risk_engine_has_final_say(tmp_path):
    w = World(tmp_path)
    w.quotes["XAUUSD"] = Q(4250.0, 4255.0)               # spread far above normal (0.3)
    asyncio.run(w.run(item()))
    assert not hasattr(w, "last_order")
    assert "risk engine" in w.decisions()[-1]["why"] and "spread" in w.decisions()[-1]["why"]


def test_guard_limits_and_suspensions(tmp_path):
    s = NewsSettings(_env_file=None)
    g = NewsGuard(s, tmp_path)
    assert g.check("e1", "XAUUSD", []) == []
    g.booked_open("e1", "XAUUSD")
    assert any("cooldown" in x for x in g.check("e2", "XAUUSD", []))
    assert any("news positions already open" in x for x in g.check("e3", "EURUSD", [{"symbol": "A"}, {"symbol": "B"}]))
    g.book_closed("p1", -250.0, 10000)                    # -2.5% today
    assert g.stopped() and "daily loss" in g.stopped()
    g.book_closed("p1", -250.0, 10000)                    # counted once only
    assert g.st["pl_today"] == -250.0
    g.book_closed("p2", -400.0, 10000)                    # total -6.5%
    assert "total drawdown" in g.stopped()
    g.reset_drawdown()
    assert g.stopped() is None or "daily" in g.stopped()


def test_learning_is_measured_versioned_and_only_tightens(tmp_path):
    L = Learning(tmp_path)
    for i in range(20):
        L.predict(event_key=f"e{i}", news_id=f"c/{i}", category="tariffs_trade", symbol="SPX500", direction="BUY",
                  price=100.0, atr=1.0, condition="normal-vol/up", traded=False)
    for p in L.preds:
        p["t"] -= 3700
    L.update(lambda s: 99.0)                              # all went the wrong way
    assert L.preds[0]["outcomes"]["1h"]["hit"] is False and L.preds[0]["outcomes"]["1h"]["move_atr"] == -1.0
    v = L.publish_lessons()
    assert v == 1 and (tmp_path / "news_lessons" / "v0001.json").exists()
    assert L.publish_lessons() is None                    # nothing changed: no new version
    assert L.extra_confidence("tariffs_trade") == 1.0     # poor record: effectively blocked
    assert L.extra_confidence("unknown_category") == 0.0  # no evidence: unchanged, never loosened


def test_position_management_breakeven_and_never_widens(tmp_path):
    w = World(tmp_path)
    d = w.files / "tsys"
    (w.data / "news_decisions.jsonl").write_text(json.dumps({"order_id": "news-1-abcd", "outcome": "PLACED", "symbol": "XAUUSD",
                                                              "side": "BUY", "entry": 4200.0, "sl": 4190.0, "tp": 4220.0,
                                                              "max_hold_hours": 4}) + "\n")
    (d / "positions.csv").write_text("ticket,symbol,side,lots,open,sl,tp,profit,comment,time\n"
                                     f"77,XAUUSD,BUY,0.1,4200.0,4190.0,4220.0,50,tsys news-1-abcd,{int(time.time())}\n")
    (d / "account.txt").write_text("demo=1\nea_version=1.40\n")
    w.quotes["XAUUSD"] = Q(4212.0, 4212.3)               # +1.2R
    asyncio.run(w.intel.manage())
    orders = [dict(l.split("=", 1) for l in f.read_text().splitlines()) for f in (d / "orders").glob("ord_*.txt")]
    assert len(orders) == 1 and orders[0]["action"] == "modify" and float(orders[0]["sl"]) == 4200.0
    asyncio.run(w.intel.manage())                         # same step never sent twice
    assert len(list((d / "orders").glob("ord_*.txt"))) == 1


def test_management_needs_ea_140(tmp_path):
    w = World(tmp_path)
    (w.files / "tsys" / "account.txt").write_text("demo=1\nea_version=1.30\n")
    assert w.intel.manage_order({"ticket": "1", "symbol": "XAUUSD", "side": "BUY", "tp": "1"}, "close") is False


def test_performance_record(tmp_path):
    deals = tmp_path / "deals.csv"
    deals.write_text("time,ticket,position,symbol,type,entry,volume,price,profit,comment\n"
                     "1000,1,10,XAUUSD,BUY,IN,0.1,4200,0,tsys news-1-a\n2000,2,10,XAUUSD,SELL,OUT,0.1,4220,200,\n"
                     "3000,3,11,EURUSD,SELL,IN,0.2,1.08,0,tsys news-2-b\n4000,4,11,EURUSD,BUY,OUT,0.2,1.085,-100,\n"
                     "5000,5,12,EURUSD,BUY,IN,0.2,1.08,0,tsys 12345\n6000,6,12,EURUSD,SELL,OUT,0.2,1.09,500,\n")
    (tmp_path / "news_decisions.jsonl").write_text(json.dumps({"order_id": "news-1-a", "category": "interest_rates", "rr": 2.0}) + "\n")
    p = performance(deals, tmp_path / "news_decisions.jsonl")
    a = p["all"]
    assert a["trades"] == 2 and a["wins"] == 1 and a["win_rate"] == 0.5 and a["profit_factor"] == 2.0 and a["pl"] == 100
    assert p["by_category"]["interest_rates"]["pl"] == 200
    p2 = performance(deals, tmp_path / "news_decisions.jsonl")   # history file isn't double-counted
    assert p2["all"]["trades"] == 2

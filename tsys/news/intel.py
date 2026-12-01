"""AUTONOMOUS MARKET INTELLIGENCE agent and its desks, as real agents on the message bus.

Flow for every new post (each step is a real message, logged to the audit database and the dashboard console):
  intel        reads the post, decides if it can move markets and which instruments (triage)
  technical    price action and indicators for each instrument (same TechnicalAgent the team uses)
  fx_research / crypto_research   desk view per instrument
  fundamental  economic implications, priced in or not, conflicting news
  chief        senior second opinion
  intel        FINAL decision (independent: may overrule any desk)
  sizer        lot size from the fixed risk %
  risk         the central Risk Engine (never bypassed) + news protections
  news_exec    order file for TSYS_Exec, then waits for the EA's answer
"""
import asyncio
import json
import time
import uuid
from pathlib import Path

from ..agent import Agent
from .. import trading_mode
from ..agents.portfolio import legs
from ..agents.sizing import PositionSizer
from ..agents.technical import TechnicalAgent
from ..bus import Bus
from ..risk.engine import Account, RiskEngine, TradeRequest
from .guard import NewsGuard
from .learning import Learning
from .research import Desks
from .settings import CRYPTO, NewsSettings, asset_class

S_NEWS = "news.items"
S_INTEL = "news.intel"
REQ = {"technical": "news.technical.requests", "fx_research": "research.fx.requests", "crypto_research": "research.crypto.requests",
       "fundamental": "research.fundamental.requests", "chief": "chief.requests", "sizer": "news.size.requests",
       "risk": "news.risk.requests"}
NEWS_STREAMS = [S_NEWS, S_INTEL] + list(REQ.values())
NEWS_REPLY_STREAMS = ["reply.intel"]
ASK_TIMEOUT = 120.0
NAMES = {"technical": "Technical Analysis", "fx_research": "Forex Research", "crypto_research": "Crypto Research",
         "fundamental": "Fundamental Analysis", "chief": "Chief Trading", "sizer": "Position Sizer", "risk": "Risk Management"}


# ---------------- market data helpers (shared by the desks) ----------------
class Market:
    def __init__(self, store, quotes, specs):
        self.store, self.quotes, self.specs = store, quotes, specs      # quotes(): dict[symbol, Quote]

    def quote(self, sym):
        q = (self.quotes() or {}).get(sym)
        return q if q is not None and q.age_s < 60 else None

    def mid(self, sym):
        q = self.quote(sym)
        return None if q is None else (q.bid + q.ask) / 2

    def atr(self, sym) -> float | None:
        from ..agents import indicators as ind
        b = self.store.bars.get((sym, "M15"))
        if b is None or len(b) < 30:
            return None
        return float(ind.atr(b).iloc[-1])

    def condition(self, sym) -> str:
        from ..agents import indicators as ind
        b = self.store.bars.get((sym, "M15"))
        if b is None or len(b) < 120:
            return "unknown"
        a = ind.atr(b).dropna()
        pct = (a < a.iloc[-1]).mean()
        vol = "high-vol" if pct > 0.8 else "low-vol" if pct < 0.2 else "normal-vol"
        c = b["close"]
        trend = "up" if c.iloc[-1] > ind.ema(c, 50).iloc[-1] else "down"
        return f"{vol}/{trend}"

    def snapshot(self, sym, posted: float | None = None) -> dict:
        q, b = self.quote(sym), self.store.bars.get((sym, "M15"))
        out = {"symbol": sym, "price": None if q is None else round((q.bid + q.ask) / 2, 6),
               "spread": None if q is None else round(q.ask - q.bid, 6), "atr_m15": self.atr(sym), "condition": self.condition(sym)}
        if b is not None and len(b) > 20 and q is not None:
            c, t = b["close"], b["time"]
            m = (q.bid + q.ask) / 2
            for name, n in (("change_1h_pct", 4), ("change_4h_pct", 16), ("change_24h_pct", 96)):
                if len(c) > n:
                    out[name] = round((m / float(c.iloc[-n]) - 1) * 100, 3)
            if posted:
                before = b[t.map(lambda x: x.timestamp()) <= posted]
                if len(before):
                    out["moved_since_post_pct"] = round((m / float(before["close"].iloc[-1]) - 1) * 100, 3)
                    if out["atr_m15"]:
                        out["moved_since_post_atr"] = round((m - float(before["close"].iloc[-1])) / out["atr_m15"], 2)
        return out


# ---------------- desks as bus agents ----------------
class TechnicalDesk(Agent):
    name = "technical"
    listens = [REQ["technical"]]

    def __init__(self, bus, store):
        super().__init__(bus)
        self.store, self.ta = store, TechnicalAgent()

    async def handle(self, stream, env):
        sym = env.payload["symbol"]
        bars = {tf: self.store.bars.get((sym, tf)) for tf in ("M15", "H1")}
        bars = {k: v for k, v in bars.items() if v is not None and len(v) >= self.ta.min_bars}
        if not bars:
            return await self.reply(env, "technical.report", {"symbol": sym, "available": False, "bias": "unknown"})
        rep = self.ta.analyze(sym, bars).to_payload()
        await self.reply(env, "technical.report", rep | {"available": True})


class AIDesk(Agent):
    """fx_research, crypto_research, fundamental and chief: each answers its own request stream with Claude."""

    def __init__(self, bus, name: str, desks: Desks):
        self.name = name
        super().__init__(bus)
        self.listens = [REQ[name]]
        self.desks = desks

    async def handle(self, stream, env):
        p = env.payload
        if self.name in ("fx_research", "crypto_research"):
            r = await self.desks.desk("crypto" if self.name == "crypto_research" else "fx", p["text"], p["ideas"], p["market"])
            out = {"views": None if r is None else [v.model_dump() for v in r]}
        elif self.name == "fundamental":
            r = await self.desks.fundamentals(p["text"], p["idea"], p["market"])
            out = {"view": None if r is None else r.model_dump()}
        elif p.get("kind") == "still_valid":
            r = await self.desks.still_valid(p["text"], p["position"])
            out = {"call": None if r is None else r.model_dump()}
        else:
            r = await self.desks.chief(p["dossier"])
            out = {"call": None if r is None else r.model_dump()}
        await self.reply(env, f"{self.name}.view", out)


class SizerDesk(Agent):
    name = "sizer"
    listens = [REQ["sizer"]]

    def __init__(self, bus, specs, risk_pct: float, leverage: float = 100.0):
        super().__init__(bus)
        self.specs, self.risk_pct, self.lev, self.ps = specs, risk_pct, leverage, PositionSizer()

    async def handle(self, stream, env):
        p = env.payload
        spec = self.specs.get(p["symbol"])
        if spec is None:
            return await self.reply(env, "trade.sized", {"ok": False, "why": f"no contract specs for {p['symbol']} (TSYS_Data)"})
        r = self.ps.size(spec, p["equity"], self.risk_pct, p["entry"], p["sl"], p["tp"], self.lev)
        await self.reply(env, "trade.sized", {"ok": True, "lots": r.lots, "risk_amount": r.risk_amount, "risk_pct": r.risk_pct,
                                              "rr": r.rr, "at_min_lot": r.at_min_lot, "note": r.note})


class RiskDesk(Agent):
    """The central Risk Engine, asked about every news trade. Its answer is final."""
    name = "risk"
    listens = [REQ["risk"]]

    def __init__(self, bus, engine: RiskEngine, specs, account_fn, normal_spread):
        super().__init__(bus)
        self.engine, self.specs, self.account_fn, self.normal = engine, specs, account_fn, normal_spread

    async def handle(self, stream, env):
        p = env.payload
        spec = self.specs[p["symbol"]]
        acct = self.account_fn()
        if acct is None:
            return await self.reply(env, "risk.decision", {"approved": False, "reasons": ["account unknown (EA offline)"]})
        req = TradeRequest(p["symbol"], p["side"], p["entry"], p["sl"], p["tp"], p["lots"], p["risk_amount"],
                           p["lots"] * spec.contract_size * p["entry"] * spec.quote_to_account, legs(p["symbol"]))
        self.engine.update_equity(acct.equity)
        d = self.engine.check(req, acct, p.get("spread"), self.normal(p["symbol"]))
        await self.reply(env, "risk.decision", {"approved": d.approved, "reasons": d.reasons or ["all rules passed"], "checks": d.checks})


# ---------------- the agent itself ----------------
class MarketIntelligence(Agent):
    name = "intel"
    listens: list[str] = []

    def __init__(self, bus: Bus, s: NewsSettings, desks: Desks, market: Market, guard: NewsGuard, learning: Learning,
                 files_dir: Path, data: Path, account_kv, live_allowed):
        super().__init__(bus)
        self.s, self.desks, self.mk, self.guard, self.learn = s, desks, market, guard, learning
        self.dir, self.data = Path(files_dir) / "tsys", data
        self.account_kv = account_kv                 # () -> (kv dict, positions list) from account.txt
        self.live_allowed = live_allowed             # (kv) -> (ok, why): all live locks + news live activation
        self.events_path = data / "news_events.jsonl"
        self.decisions_path = data / "news_decisions.jsonl"
        self.watch: list[dict] = []                  # WAIT_FOR_CONFIRMATION ideas
        self.recent: list[dict] = []                 # recent triaged items (sentiment + invalidation)
        self.latest_news, self.latest_decision = None, None

    # ----- console + logs (genuine events only) -----
    def event(self, text: str, kind: str = "info") -> None:
        rec = {"t": time.time(), "text": text, "kind": kind}
        with open(self.events_path, "a") as f:
            f.write(json.dumps(rec) + "\n")
        print(time.strftime("[%H:%M:%S]"), text, flush=True)

    def decision(self, rec: dict) -> None:
        rec = {"time": time.strftime("%Y-%m-%d %H:%M:%S")} | rec
        self.latest_decision = rec
        with open(self.decisions_path, "a") as f:
            f.write(json.dumps(rec, default=str) + "\n")

    async def consult(self, desk: str, payload: dict, trade_id: str):
        self.event(f"{NAMES.get(desk, desk)} agent requested", "ask")
        r = await self.ask(REQ[desk], f"{desk}.request", payload, trade_id=trade_id, timeout=ASK_TIMEOUT)
        return None if r is None else r.payload

    # ----- main entry: one new post -----
    async def on_news(self, item) -> None:
        tid = "news_" + item.id.replace("/", "_")
        self.event(f"New post received from @{item.channel}: {item.text[:110]}", "news")
        await self.publish(S_NEWS, "news.item", {"id": item.id, "channel": item.channel, "posted": item.posted,
                                                 "text": item.text[:1500]}, trade_id=tid)
        lessons = self.learn.current_lessons().get("categories", {})
        tri = await self.desks.triage(item.text, item.age_min, lessons)
        if tri is None:
            self.event("Triage unavailable (AI down or monthly cap reached); post skipped", "warn")
            return
        self.latest_news = {"t": item.posted, "text": item.text[:280], "category": tri.category, "market_moving": tri.market_moving,
                            "summary": tri.summary, "instruments": [i.model_dump() for i in tri.instruments]}
        await self.publish(S_INTEL, "news.triage", tri.model_dump(), trade_id=tid)
        self.recent = ([{"t": time.time(), "tri": tri.model_dump(), "text": item.text[:500]}] + self.recent)[:40]
        ideas = [i for i in tri.instruments if i.symbol in self.mk.specs]
        if not tri.market_moving or not ideas:
            self.event(f"Not market moving ({tri.category}): {tri.summary[:90]}", "skip")
            return
        self.event(f"Market-moving {tri.category.replace('_', ' ')}: " + ", ".join(f"{i.direction} {i.symbol}" for i in ideas), "intel")
        await self.check_open_positions_against(tri, item.text)
        # learning: every flagged instrument is a measured prediction, traded or not
        for i in ideas:
            px = self.mk.mid(i.symbol)
            if px:
                self.learn.predict(event_key=tri.event_key, news_id=item.id, category=tri.category, symbol=i.symbol,
                                   direction=i.direction, price=px, atr=self.mk.atr(i.symbol), condition=self.mk.condition(i.symbol),
                                   traded=False)
        early = [w for w in self.guard.check(tri.event_key, "", []) if "story" in w or "KILL" in w or "stop" in w or "suspend" in w.lower() or "limit hit" in w]
        if early:
            self.event(f"Not trading this post: {early[0]}", "block")
            self.decision({"symbol": ideas[0].symbol, "side": ideas[0].direction, "outcome": "BLOCKED", "why": "; ".join(early),
                           "category": tri.category, "event_key": tri.event_key})
            return
        if item.age_min > self.s.max_news_age_min:
            self.event(f"Post is {item.age_min:.0f} min old: studied for learning, not traded", "skip")
            return
        if not tri.confirmed or tri.credibility < 0.6:
            self.event(f"Unconfirmed or low credibility ({tri.credibility:.2f}): no trade", "skip")
            return
        if tri.reports_past_move:
            self.event("Post reports a move that already happened: no trade", "skip")
            return
        best = sorted(ideas, key=lambda i: -i.strength)[:2]
        for idea in best:
            await self.evaluate(tri, idea, item, tid + "_" + idea.symbol)

    async def evaluate(self, tri, idea, item, tid: str, from_watch: bool = False) -> None:
        sym = idea.symbol
        snap = self.mk.snapshot(sym, item.posted)
        if snap["price"] is None:
            self.event(f"{sym}: no live price from MT5, skipped", "warn")
            return
        self.event(f"Analysing {sym} for a {idea.direction} ({snap['condition']})", "intel")
        tech = await self.consult("technical", {"symbol": sym}, tid)
        if tech:
            self.event(f"Technical analysis completed on {sym}: bias {tech.get('bias')}", "done")
        deskname = "crypto_research" if sym in CRYPTO else "fx_research"
        desk = await self.consult(deskname, {"text": item.text, "ideas": [idea.model_dump()], "market": {sym: snap, "technical": tech}}, tid)
        view = next((v for v in (desk or {}).get("views") or [] if v["symbol"] == sym), None)
        if view:
            self.event(f"{NAMES[deskname]}: {'agrees' if view['agrees'] else 'disagrees'} "
                       f"({view['confidence']:.2f}) {view['notes'][:80]}", "done")
        fund = (await self.consult("fundamental", {"text": item.text, "idea": idea.model_dump(), "market": {sym: snap}}, tid) or {}).get("view")
        if fund:
            self.event(f"Fundamental view: {fund['verdict']}, priced in: {fund['priced_in']}, volatility {fund['volatility']}", "done")
        history = {"category": self.learn.current_lessons().get("categories", {}).get(tri.category, {"n": 0}),
                   "instrument": self.learn.current_lessons().get("instruments", {}).get(sym, {"n": 0})}
        dossier = {"news": item.text, "triage": tri.model_dump(), "idea": idea.model_dump(), "market": snap, "technical": tech,
                   "desk_view": view, "fundamentals": fund, "measured_history": history,
                   "limits": {"risk_pct": self.s.risk_pct, "rr_range": [self.s.min_rr, self.s.max_rr],
                              "sl_atr_range": [self.s.min_sl_atr, self.s.max_sl_atr], "max_hold_hours": self.s.max_hold_hours}}
        chief = (await self.consult("chief", {"dossier": dossier}, tid) or {}).get("call")
        if chief:
            self.event(f"Chief Trading: {chief['decision']} ({chief['confidence']:.2f})", "done")
        dossier["chief"] = chief
        plan = await self.desks.plan(dossier)
        await self.publish(S_INTEL, "intel.plan", {"symbol": sym, "plan": plan.model_dump() if plan else None}, trade_id=tid)

        # ---- gates: missing answers count as "no" ----
        need = self.s.min_confidence + self.learn.extra_confidence(tri.category)
        why = []
        if plan is None:
            why.append("final decision unavailable (AI)")
        elif plan.action == "NO_TRADE":
            why.append("decided no trade: " + plan.rationale[:120])
        elif plan.symbol != sym:
            why.append("plan was for a different instrument")
        if view is None or not view["agrees"]:
            why.append(f"{deskname} did not agree")
        if fund is None or fund["verdict"] == "against" or fund["priced_in"] == "likely":
            why.append("fundamentals against or already priced in")
        if chief is None or chief["decision"] == "no":
            why.append("chief trading said no")
        if plan and plan.action in ("BUY", "SELL") and plan.action != idea.direction:
            why.append("final decision contradicts the news direction")
        if plan and plan.confidence < need:
            why.append(f"confidence {plan.confidence:.2f} below required {need:.2f}" + (" (raised by measured history)" if need > self.s.min_confidence else ""))
        if tech and tech.get("available") and tech.get("bias") == ("bear" if idea.direction == "BUY" else "bull") and idea.strength < 3:
            why.append("technical trend is against it on every timeframe")
        if why:
            self.event(f"No trade on {sym}: {why[0]}", "skip")
            self.decision({"symbol": sym, "side": idea.direction, "outcome": "NO TRADE", "why": "; ".join(why), "category": tri.category,
                           "event_key": tri.event_key, "news": item.text[:200]})
            return
        if (plan.action == "WAIT_FOR_CONFIRMATION" or (chief and chief["decision"] == "wait")) and not from_watch:
            self.watch.append({"until": time.time() + 3600, "tri": tri, "idea": idea, "item": item, "tid": tid,
                               "price": snap["price"], "atr": snap["atr_m15"]})
            self.event(f"Waiting for price confirmation on {sym} (up to 60 min)", "wait")
            self.decision({"symbol": sym, "side": idea.direction, "outcome": "WAITING", "why": plan.rationale[:200],
                           "category": tri.category, "event_key": tri.event_key})
            return
        self.event(f"Trading opportunity identified: {idea.direction} {sym}", "go")
        await self.execute(tri, idea, plan, snap, tid, item)

    async def execute(self, tri, idea, plan, snap, tid, item) -> None:
        sym, side = idea.symbol, idea.direction
        kv, pos = self.account_kv()
        if not kv:
            return self.event("MT5 account unknown (TSYS_Exec offline): no trade", "warn")
        ok, why = self.live_allowed(kv)
        if not ok:
            self.decision({"symbol": sym, "side": side, "outcome": "REFUSED", "why": why, "category": tri.category, "event_key": tri.event_key})
            return self.event(f"Refused: {why}", "block")
        blocked = self.guard.check(tri.event_key, sym, self.news_positions())
        q = self.mk.quote(sym)
        atr = snap["atr_m15"]
        if q is None or not atr:
            blocked.append("no fresh price or ATR")
        if blocked:
            self.decision({"symbol": sym, "side": side, "outcome": "BLOCKED", "why": "; ".join(blocked), "category": tri.category,
                           "event_key": tri.event_key})
            return self.event(f"Blocked by news protections: {blocked[0]}", "block")
        entry = q.ask if side == "BUY" else q.bid
        sl_d = min(max(plan.sl_atr, self.s.min_sl_atr), self.s.max_sl_atr) * atr
        rr = min(max(plan.rr, self.s.min_rr), self.s.max_rr)
        sl = entry - sl_d if side == "BUY" else entry + sl_d
        tp = entry + rr * sl_d if side == "BUY" else entry - rr * sl_d
        equity = float(kv.get("equity") or 0)
        size = await self.consult("sizer", {"symbol": sym, "equity": equity, "entry": entry, "sl": sl, "tp": tp}, tid)
        if not size or not size.get("ok"):
            return self.event(f"Sizing failed: {(size or {}).get('why', 'no answer')}", "block")
        if size["at_min_lot"] and size["risk_pct"] > self.s.risk_pct * 1.5:
            self.decision({"symbol": sym, "side": side, "outcome": "BLOCKED", "why": size["note"], "category": tri.category, "event_key": tri.event_key})
            return self.event(f"Blocked: {size['note']}", "block")
        self.event(f"Position sized: {size['lots']} lots, risk {size['risk_pct']}%, R:R {rr:.1f}", "done")
        risk = await self.consult("risk", {"symbol": sym, "side": side, "entry": entry, "sl": sl, "tp": tp, "lots": size["lots"],
                                           "risk_amount": size["risk_amount"], "spread": q.ask - q.bid}, tid)
        if not risk or not risk.get("approved"):
            reasons = (risk or {}).get("reasons", ["no answer from the Risk Engine"])
            self.decision({"symbol": sym, "side": side, "outcome": "BLOCKED", "why": "risk engine: " + "; ".join(reasons),
                           "category": tri.category, "event_key": tri.event_key})
            return self.event(f"Risk assessment: BLOCKED ({reasons[0]})", "block")
        self.event("Risk assessment completed: approved", "done")
        if not trading_mode.is_on("agents"):
            self.decision({"symbol": sym, "side": side, "outcome": "BLOCKED", "why": trading_mode.OFF_REASON.format("agents"),
                           "category": tri.category, "event_key": tri.event_key})
            return self.event("Trading switch: agents are off, no new trade", "block")
        oid = f"news-{int(time.time())}-{uuid.uuid4().hex[:4]}"
        dg = 2 if entry > 50 else 5
        (self.dir / "orders").mkdir(parents=True, exist_ok=True)
        tmp = self.dir / "orders" / f"{oid}.part"
        tmp.write_text(f"id={oid}\nsymbol={sym}\nside={side}\nlots={size['lots']}\nsl={sl:.{dg}f}\ntp1=0\ntp2={tp:.{dg}f}\n"
                       f"created={int(time.time())}\n")
        tmp.replace(self.dir / "orders" / f"ord_{oid}.txt")
        self.guard.booked_open(tri.event_key, sym)
        res = await self.wait_result(oid)
        acct = "LIVE" if kv.get("demo") == "0" else "DEMO"
        status = res.get("status", "NO RESULT")
        rec = {"symbol": sym, "side": side, "outcome": "PLACED" if status == "OK" else "EA " + status, "why": plan.rationale[:200],
               "order_id": oid, "entry": entry, "sl": sl, "tp": tp, "lots": size["lots"], "rr": round(rr, 2),
               "max_hold_hours": min(plan.max_hold_hours, self.s.max_hold_hours), "category": tri.category,
               "event_key": tri.event_key, "condition": snap["condition"], "account": acct, "news": item.text[:200]}
        self.decision(rec)
        await self.publish(S_INTEL, "order.placed" if status == "OK" else "order.rejected", rec, trade_id=tid)
        if status == "OK":
            self.event(f"{acct} {side} {sym} executed: {size['lots']} lots @ {res.get('price')}, SL {sl:.{dg}f}, TP {tp:.{dg}f}", "trade")
            for p in self.learn.preds:
                if p["news_id"] == item.id and p["symbol"] == sym:
                    p["traded"] = True
            self.learn._save()
        else:
            self.event(f"EA did not place it: {res.get('reason', status)}", "block")

    async def wait_result(self, oid: str, seconds: float = 20.0) -> dict:
        from ..exec.demo import read_kv
        rp = self.dir / "results" / f"res_{oid}.txt"
        for _ in range(int(seconds * 2)):
            if rp.exists():
                return read_kv(rp)[0]
            await asyncio.sleep(0.5)
        return {}

    # ----- open news positions -----
    def news_positions(self) -> list[dict]:
        """Our open positions. EA 1.40+ exports comments (positions.csv); older EAs: matched from our own log."""
        p = self.dir / "positions.csv"
        out = []
        if p.exists() and time.time() - p.stat().st_mtime < 60:
            import csv
            with open(p, newline="") as f:
                for r in csv.DictReader(f):
                    if r.get("comment", "").lower().startswith("tsys news"):
                        out.append(r | {"order_id": r["comment"].split(" ", 1)[1]})
            return out
        kv, pos = self.account_kv()
        placed = []
        try:
            placed = [json.loads(l) for l in self.decisions_path.read_text().splitlines()[-50:]]
        except (OSError, ValueError):
            pass
        placed = [d for d in placed if d.get("outcome") == "PLACED"]
        for r in pos or []:
            tk, sym, side, lots, op, sl, tp, pl = r.split(",")[:8]
            if any(d["symbol"] == sym and d["side"] == side for d in placed):
                out.append({"ticket": tk, "symbol": sym, "side": side, "lots": lots, "open": op, "sl": sl, "tp": tp, "profit": pl})
        return out

    async def check_open_positions_against(self, tri, text: str) -> None:
        """A new post argues against an open news trade -> ask the chief whether to close it."""
        for p in self.news_positions():
            against = [i for i in tri.instruments if i.symbol == p["symbol"] and i.direction != p["side"] and i.strength >= 2]
            if not against:
                continue
            self.event(f"New post argues against open {p['side']} {p['symbol']}: asking Chief Trading", "ask")
            r = await self.ask(REQ["chief"], "chief.request", {"kind": "still_valid", "text": text, "position": p}, timeout=ASK_TIMEOUT)
            call = (r.payload if r else {}).get("call")
            if call and call["decision"] == "no":
                self.manage_order(p, "close", why="news reversed: " + "; ".join(call["reasons"])[:120])

    def ea_supports_manage(self) -> bool:
        from ..exec.demo import read_kv
        try:
            v = read_kv(self.dir / "account.txt")[0].get("ea_version", "1.30")
            return float(v) >= 1.4
        except (OSError, ValueError):
            return False

    def manage_order(self, p: dict, action: str, sl: float | None = None, why: str = "") -> bool:
        if not self.ea_supports_manage():
            self.event(f"Wanted to {action} {p['symbol']} ({why}) but TSYS_Exec is older than 1.40: update the EA", "warn")
            return False
        oid = f"mng-{int(time.time())}-{uuid.uuid4().hex[:4]}"
        body = f"id={oid}\naction={action}\nticket={p['ticket']}\ncreated={int(time.time())}\n"
        if action == "modify":
            body += f"sl={sl}\ntp={p['tp']}\n"
        tmp = self.dir / "orders" / f"{oid}.part"
        tmp.write_text(body)
        tmp.replace(self.dir / "orders" / f"ord_{oid}.txt")
        self.event(f"Position management: {action} {p['side']} {p['symbol']} ticket {p['ticket']}" + (f" SL→{sl}" if sl else "") + f" ({why})", "manage")
        return True

    async def manage(self) -> None:
        """Every few seconds: breakeven at +1R, lock +1R at +2R, time stop. Never widens a stop."""
        try:
            dec = [json.loads(l) for l in self.decisions_path.read_text().splitlines()[-200:]]
        except (OSError, ValueError):
            dec = []
        plans = {d["order_id"]: d for d in dec if d.get("order_id") and d.get("outcome") == "PLACED"}
        done = getattr(self, "_managed", set())
        for p in self.news_positions():
            d = plans.get(p.get("order_id", ""))
            if not d or p.get("order_id") is None:
                continue
            q = self.mk.quote(p["symbol"])
            if q is None:
                continue
            entry, risk = float(p["open"]), abs(d["entry"] - d["sl"])
            px = q.bid if p["side"] == "BUY" else q.ask
            r_now = ((px - entry) if p["side"] == "BUY" else (entry - px)) / risk if risk else 0
            cur_sl = float(p["sl"] or 0)
            opened = float(p.get("time") or 0) or time.time()
            k = (p["ticket"], "time")
            if d.get("max_hold_hours") and time.time() - opened > d["max_hold_hours"] * 3600 and k not in done:
                if self.manage_order(p, "close", why=f"time stop {d['max_hold_hours']}h"):
                    done.add(k)
                continue
            for trigger, lock in ((2.0, 1.0), (1.0, 0.0)):
                new_sl = entry + lock * risk if p["side"] == "BUY" else entry - lock * risk
                better = new_sl > cur_sl if p["side"] == "BUY" else (cur_sl == 0 or new_sl < cur_sl)
                k = (p["ticket"], trigger)
                if r_now >= trigger and better and k not in done:
                    if self.manage_order(p, "modify", sl=round(new_sl, 5), why=f"+{trigger:.0f}R reached, stop to {'breakeven' if lock == 0 else '+1R'}"):
                        done.add(k)
                    break
        self._managed = done

    async def check_watchlist(self) -> None:
        keep = []
        for w in self.watch:
            sym, idea = w["idea"].symbol, w["idea"]
            px = self.mk.mid(sym)
            if time.time() > w["until"]:
                self.event(f"Confirmation window ended on {sym}: no trade", "skip")
                continue
            if px is None or not w["atr"]:
                keep.append(w)
                continue
            moved = ((px - w["price"]) if idea.direction == "BUY" else (w["price"] - px)) / w["atr"]
            if 0.3 <= moved <= 1.5:
                self.event(f"Price confirmed on {sym} (+{moved:.2f} ATR): re-checking", "intel")
                await self.evaluate(w["tri"], idea, w["item"], w["tid"] + "_c", from_watch=True)
            elif moved < -0.8:
                self.event(f"Price went the other way on {sym}: idea dropped", "skip")
            else:
                keep.append(w)
        self.watch = keep

    def sentiment(self) -> dict:
        score: dict[str, float] = {}
        for r in self.recent:
            if time.time() - r["t"] > 6 * 3600 or not r["tri"]["market_moving"]:
                continue
            for i in r["tri"]["instruments"]:
                score[i["symbol"]] = score.get(i["symbol"], 0) + (i["strength"] if i["direction"] == "BUY" else -i["strength"])
        idx = sum(v for k, v in score.items() if asset_class(k) == "index")
        overall = "risk-on" if idx > 1 else "risk-off" if idx < -1 else "mixed" if score else "no signal yet"
        return {"overall": overall, "instruments": dict(sorted(score.items(), key=lambda x: -abs(x[1]))[:8])}

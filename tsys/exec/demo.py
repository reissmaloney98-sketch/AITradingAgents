"""Phase 7: demo execution. Trading Central signals -> sizing -> AI review -> RiskEngine -> order file for TSYS_Exec (DEMO only).

Signals come from the copy trader's own log (read-only: the live bot is never touched). Order of checks:
price/SL/TP sanity -> size on DEMO equity -> RiskEngine (no AI, final) -> Claude review (no answer = reject) -> order file.
Strategy: one position per signal, target = last TP, stop moves to breakeven when the first TP is reached.
"""
import json
import re
import statistics
import time
import uuid
from collections import defaultdict, deque
from pathlib import Path

from pydantic import BaseModel, Field
from typing import Literal

from .. import trading_mode
from ..agents.portfolio import legs
from ..agents.sizing import PositionSizer, SymbolSpec
from ..risk.engine import Account, RiskEngine, TradeRequest

SOURCE_CHS = (1, 2, 3)             # 1 Fredtrading VIP, 2 Trading Central FX, 3 Gold Diggers Free (uid = channel * 1e10 + message id)
OPEN_RE = re.compile(r"SENT TO MT5: OPEN\|(\d+)\|(BUY|SELL)\|([^|]*)\|([^|]*)\|([^|]*)\|([^|]*)")
MAX_SIGNAL_AGE = 90                # seconds
MIN_SPREAD_SAMPLES = 60
MAX_DRIFT_PCT = 0.5               # signals are posted a minute or two late: allow the price to be this far from the stated entry (backtested 0.25-0.5%; matches the live EA)


def parse_open_line(line: str):
    m = OPEN_RE.search(line)
    if not m:
        return None
    mid = int(m.group(1))
    if mid // 10_000_000_000 not in SOURCE_CHS:
        return None
    f = lambda s: [float(x) for x in s.split(";") if x.strip()]
    return {"mid": mid, "side": m.group(2), "syms": [s for s in m.group(3).split(";") if s],
            "sl": float(m.group(4)), "tps": f(m.group(5)), "entry": f(m.group(6))}


def read_kv(path: Path) -> tuple[dict, list[str]]:
    kv, pos = {}, []
    for ln in Path(path).read_text().splitlines():
        if "=" in ln:
            k, v = ln.split("=", 1)
            (pos.append(v) if k == "pos" else kv.__setitem__(k, v))
    return kv, pos


LIVE_CONFIRM_PHRASE = "I-UNDERSTAND-REAL-MONEY"


def account_ok(kv: dict, settings=None) -> tuple[bool, str]:
    """Demo accounts are always allowed. A live (real-money) account is allowed only when EVERY lock is open:
    TSYS_MODE=live, TSYS_LIVE_TRADING=true, TSYS_LIVE_CONFIRM=<phrase> in .env, and AllowLive=true on the TSYS_Exec EA."""
    d = kv.get("demo")
    if d == "1":
        return True, ""
    if d != "0":
        return False, "account type unknown (account.txt has no demo flag)"
    if settings is None:
        from ..config import get_settings
        settings = get_settings()
    env_lock = settings.mode == "live" and settings.live_trading and settings.live_confirm == LIVE_CONFIRM_PHRASE
    if not (env_lock or trading_mode.dashboard_live_unlocked()):
        return False, ("this is a LIVE account. Choose LIVE under Agents account in the Command Centre (or set TSYS_MODE=live, "
                       f"TSYS_LIVE_TRADING=true and TSYS_LIVE_CONFIRM={LIVE_CONFIRM_PHRASE} in .env)")
    if kv.get("live_allowed") != "1":
        return False, "this is a LIVE account. Set AllowLive=true on the TSYS_Exec EA to allow it"
    return True, ""


class Verdict(BaseModel):
    decision: Literal["approve", "reject"]
    reasons: list[str]
    concerns: list[str] = Field(default_factory=list)


SYSTEM = """You review one forex/gold trade signal before it is placed on a DEMO account. The signal comes from a
signal channel whose follow-the-signal results were backtested as slightly profitable. Veto only for a clear problem:
stop or target that makes no sense for the instrument, direction obviously contradicting the stated price, a stale or
garbled signal, or a major scheduled news event about to hit that instrument. Otherwise approve. You cannot change
entry, stop or target."""


class DemoRunner:
    def __init__(self, files_dir: Path, engine: RiskEngine, llm, data_dir: Path, risk_pct: float = 1.0, leverage: float = 100.0):
        self.dir = Path(files_dir) / "tsys"
        self.engine, self.llm, self.risk_pct, self.leverage = engine, llm, risk_pct, leverage
        self.seen_path = Path(data_dir) / "demo_seen.json"
        self.decisions = Path(data_dir) / "demo_decisions.jsonl"
        self.seen = set(json.loads(self.seen_path.read_text())) if self.seen_path.exists() else set()
        self.spreads: dict[str, deque] = defaultdict(lambda: deque(maxlen=1500))

    # ---------- market data ----------
    def specs(self) -> dict[str, SymbolSpec]:
        from ..data.mt5_files import read_specs
        return read_specs(self.dir)

    def quotes(self):
        from ..data.mt5_files import read_quotes
        return read_quotes(self.dir)[0]

    def sample_spreads(self) -> None:
        try:
            for s, q in self.quotes().items():
                if q.ask > q.bid > 0 and q.age_s < 30:
                    self.spreads[s].append(q.ask - q.bid)
        except Exception:
            pass

    def normal_spread(self, s: str):
        d = self.spreads.get(s)
        return statistics.median(d) if d and len(d) >= MIN_SPREAD_SAMPLES else None

    def account(self, specs):
        p = self.dir / "account.txt"
        if not p.exists() or time.time() - p.stat().st_mtime > 30:
            return None, "demo EA not running (account.txt stale)"
        kv, pos = read_kv(p)
        ok, why = account_ok(kv)
        if not ok:
            return None, why
        eq = float(kv["equity"])
        n, risk, notional, counts = 0, 0.0, 0.0, defaultdict(int)
        for r in pos:
            tk, sym, side, lots, op, sl, tp, pl = r.split(",")
            sp = specs.get(sym)
            if not sp:
                continue
            n += 1
            lots, op, sl = float(lots), float(op), float(sl)
            notional += lots * sp.contract_size * op * sp.quote_to_account
            risk += lots * abs(op - sl) * sp.contract_size * sp.quote_to_account if sl else 0
            for leg in legs(sym):
                counts[leg] += 1
        return Account(eq, n, risk, notional, dict(counts)), None

    # ---------- one signal ----------
    def log(self, sig, outcome, **extra):
        rec = {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "mid": sig.get("mid"), "signal": sig, "outcome": outcome} | extra
        with open(self.decisions, "a") as f:
            f.write(json.dumps(rec, default=str) + "\n")
        print(rec["time"], outcome, extra.get("why", ""), flush=True)
        return outcome

    async def process(self, sig: dict, text: str = "") -> str:
        mid = sig["mid"]
        if mid in self.seen:
            return "duplicate"
        self.seen.add(mid)
        self.seen_path.write_text(json.dumps(sorted(self.seen)[-500:]))
        try:
            specs, quotes = self.specs(), self.quotes()
        except Exception as e:
            return self.log(sig, "REJECT", why=f"no market data: {e!r}")
        sym = next((s for s in sig["syms"] if s in specs and s in quotes), None)
        if not sym:
            return self.log(sig, "REJECT", why=f"{sig['syms']} not available on the demo feed")
        q, spec, side = quotes[sym], specs[sym], sig["side"]
        if q.age_s > 30:
            return self.log(sig, "REJECT", why="quotes are stale (data EA not running?)")
        px = q.ask if side == "BUY" else q.bid
        sl, tps = sig["sl"], sorted(sig["tps"], reverse=(side == "SELL"))
        if not tps:
            return self.log(sig, "REJECT", why="no take profit in signal")
        if not (sl < px if side == "BUY" else sl > px):
            return self.log(sig, "REJECT", why=f"stop {sl} on wrong side of price {px}")
        if not all((t > px if side == "BUY" else t < px) for t in tps):
            return self.log(sig, "REJECT", why=f"a target is on the wrong side of price {px} (already hit or bad signal)")
        ents = [e for e in sig["entry"] if abs(e - sl) / sl < 0.2]            # drop junk like "risk 1-2%" read as prices
        sig_entry = sum(ents) / len(ents) if ents else px
        if abs(px - sig_entry) / sig_entry > MAX_DRIFT_PCT / 100:
            return self.log(sig, "REJECT", why=f"price {px} has run away from signal entry {sig_entry:.5g}")
        tp2, tp1 = tps[-1], (tps[0] if len(tps) > 1 else 0.0)
        acct, why = self.account(specs)
        if acct is None:
            return self.log(sig, "REJECT", why=why)
        self.engine.update_equity(acct.equity)
        size = PositionSizer().size(spec, acct.equity, self.risk_pct, px, sl, tp2, self.leverage)
        req = TradeRequest(sym, side, px, sl, tp2, size.lots, size.risk_amount,
                           size.lots * spec.contract_size * px * spec.quote_to_account, legs(sym))
        d = self.engine.check(req, acct, q.ask - q.bid, self.normal_spread(sym))
        if not d.approved:
            return self.log(sig, "RISK REJECT", why="; ".join(d.reasons), checks=d.checks)
        proposal = {"symbol": sym, "side": side, "entry": px, "sl": sl, "tp1": tp1, "tp2": tp2, "lots": size.lots,
                    "risk_pct": size.risk_pct, "spread": q.ask - q.bid, "signal_text": text[:400]}
        v = await self.llm.ask_json("sonnet", SYSTEM, json.dumps(proposal, indent=1), Verdict, 800) if self.llm else None
        if v is None:
            return self.log(sig, "AI REJECT", why="no AI answer (down or over budget)")
        if v.decision != "approve":
            return self.log(sig, "AI REJECT", why="; ".join(v.reasons))
        if not trading_mode.is_on("agents"):
            return self.log(sig, "SWITCHED OFF", why=trading_mode.OFF_REASON.format("agents"))
        oid = f"{mid}"
        order = (f"id={oid}\nsymbol={sym}\nside={side}\nlots={size.lots}\nsl={sl}\ntp1={tp1}\ntp2={tp2}\n"
                 f"created={int(time.time())}\n")
        (self.dir / "orders").mkdir(parents=True, exist_ok=True)
        tmp = self.dir / "orders" / f"{oid}.part"
        tmp.write_text(order)
        tmp.replace(self.dir / "orders" / f"ord_{oid}.txt")
        res = await self.wait_result(oid)
        return self.log(sig, "PLACED" if res.get("status") == "OK" else "EA " + res.get("status", "NO RESULT"),
                        why=res.get("reason", ""), lots=size.lots, risk=size.risk_amount, ai="; ".join(v.reasons), result=res)

    async def wait_result(self, oid: str, timeout: float = 20.0) -> dict:
        import asyncio
        p = self.dir / "results" / f"res_{oid}.txt"
        end = time.time() + timeout
        while time.time() < end:
            if p.exists():
                return read_kv(p)[0]
            await asyncio.sleep(0.5)
        return {}

"""Phase 7b: the agents' OWN trades on the demo. Pipeline output (risk.decision, approved) -> order file for TSYS_Exec.

Safety: demo only (the EA refuses real accounts); entry must still be near the live price; one order per trade_id;
the portfolio the risk engine sees is rebuilt from the demo account every few seconds, so signal trades and own trades
share the same position/risk limits.
"""
import asyncio
import json
import time
from pathlib import Path

from .. import trading_mode
from ..agent import Agent
from ..agents.portfolio import Position
from ..pipeline import S_RISK
from .demo import account_ok, read_kv


def sync_portfolio(pf, files_dir: Path, specs) -> bool:
    p = Path(files_dir) / "tsys" / "account.txt"
    if not p.exists() or time.time() - p.stat().st_mtime > 30:
        return False
    kv, pos = read_kv(p)
    if not account_ok(kv)[0]:
        return False
    pf.balance = float(kv["equity"])
    pf.positions.clear()
    for r in pos:
        tk, sym, side, lots, op, sl, tp, pl = r.split(",")
        if sym in specs:
            pf.positions[tk] = Position(tk, specs[sym], side, float(lots), float(op), float(sl))
    return True


class OwnExecutor(Agent):
    name = "own_exec"
    listens = [S_RISK]

    def __init__(self, bus, files_dir: Path, quotes, data_dir: Path, wait_result=True):
        super().__init__(bus)
        self.dir, self.quotes = Path(files_dir) / "tsys", quotes            # quotes(): dict[symbol, Quote]
        self.log_path = Path(data_dir) / "own_decisions.jsonl"
        self.done: set[str] = set()
        self.wait = wait_result

    def note(self, env, outcome, why=""):
        p = env.payload.get("trade", {})
        rec = {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "trade_id": env.trade_id, "symbol": p.get("symbol"),
               "side": p.get("decision"), "entry": p.get("entry"), "sl": p.get("sl"), "tp": p.get("tp"),
               "size": p.get("size"), "outcome": outcome, "why": why, "review": p.get("review")}
        with open(self.log_path, "a") as f:
            f.write(json.dumps(rec, default=str) + "\n")
        print(rec["time"], "OWN", outcome, p.get("symbol"), p.get("decision"), why, flush=True)

    async def handle(self, stream, env):
        d, t = env.payload, env.payload.get("trade", {})
        if not d.get("approved"):
            self.note(env, "NOT APPROVED", "; ".join(d.get("reasons", [])))
            return
        tid = env.trade_id or ""
        if not tid or tid in self.done:
            return
        self.done.add(tid)
        q = (self.quotes() or {}).get(t["symbol"])
        side, sl, tp = t["decision"], t.get("sl"), t.get("tp")
        if q is None or q.age_s > 30:
            return self.note(env, "REFUSED", "no fresh price")
        px = q.ask if side == "BUY" else q.bid
        if not sl or not tp or abs(px - t["entry"]) > 0.3 * abs(t["entry"] - sl):
            return self.note(env, "REFUSED", f"price {px} moved away from proposal entry {t['entry']}")
        if not (sl < px < tp if side == "BUY" else tp < px < sl):
            return self.note(env, "REFUSED", "stop/target on wrong side of live price")
        if not trading_mode.is_on("agents"):
            return self.note(env, "SWITCHED OFF", trading_mode.OFF_REASON.format("agents"))
        oid = tid.replace("_", "")[:40]
        (self.dir / "orders").mkdir(parents=True, exist_ok=True)
        tmp = self.dir / "orders" / f"{oid}.part"
        tmp.write_text(f"id={oid}\nsymbol={t['symbol']}\nside={side}\nlots={t['size']['lots']}\nsl={sl}\ntp1=0\ntp2={tp}\n"
                       f"created={int(time.time())}\n")
        tmp.replace(self.dir / "orders" / f"ord_{oid}.txt")
        res = {}
        rp = self.dir / "results" / f"res_{oid}.txt"
        for _ in range(40 if self.wait else 0):
            if rp.exists():
                res = read_kv(rp)[0]
                break
            await asyncio.sleep(0.5)
        self.note(env, "PLACED" if res.get("status") == "OK" else "EA " + res.get("status", "NO RESULT"), res.get("reason", ""))

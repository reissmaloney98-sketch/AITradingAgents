"""Phase 3 pass test, on your real Redis and audit database.

  1. One fake breakout idea travels scanner -> technical -> volume -> strategy -> reviewer challenge -> sizer -> risk,
     and the whole chain can be traced by its trade_id.
  2. With the technical agent switched off, the idea is rejected ("no answer"), never approved.
  3. The risk placeholder rejects everything, so nothing can trade until Phase 6.

Run:  cd ~/trading-system && source .venv/bin/activate && python scripts/phase3_check.py
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tsys.agents.portfolio import Portfolio
from tsys.agents.sizing import SymbolSpec
from tsys.audit import AuditLog
from tsys.bus import RedisBus
from tsys.config import get_settings
from tsys.logging_setup import setup_logging
from tsys.messages import Envelope
from tsys.pipeline import ALL_STREAMS, REPLY_STREAMS, S_BARS, S_PROPOSALS, S_REJECTED, S_RISK, BarStore, build_agents
from tsys.services.audit_logger import AuditLogger
from tests.test_phase3 import CHAIN, breakout_bars


async def scenario(cfg, skip=()):
    bus = RedisBus(cfg.redis_url)
    await bus.r.delete(*(ALL_STREAMS + REPLY_STREAMS))          # start clean (only test messages live here so far)
    store = BarStore()
    store.put("XAUUSD", "M15", breakout_bars())
    store.put("XAUUSD", "H1", breakout_bars())
    audit = AuditLog(cfg.db_url)
    agents = build_agents(bus, store, {"XAUUSD": SymbolSpec("XAUUSD", 100)}, Portfolio(10_000), 2.0, skip)
    logger = AuditLogger(bus, audit, ALL_STREAMS + REPLY_STREAMS, batch=1)
    tasks = [asyncio.create_task(a.run()) for a in agents + [logger]]
    await bus.publish(S_BARS, Envelope(type="bar.closed", source="phase3.check", payload={"symbol": "XAUUSD", "tf": "M15"}))
    for _ in range(100):                                            # up to 10s
        await asyncio.sleep(0.1)
        if await bus.r.xlen(S_RISK) or await bus.r.xlen(S_REJECTED):
            break
    await asyncio.sleep(1.0)                                        # let the audit logger catch up
    for t in tasks:
        t.cancel()
    out = {}
    for s in (S_PROPOSALS, S_REJECTED, S_RISK):
        out[s] = [Envelope.from_json(f["data"]) for _, f in await bus.r.xrange(s)]
    await bus.r.delete(*(ALL_STREAMS + REPLY_STREAMS))
    await bus.close()
    return out, audit


async def main() -> int:
    cfg = get_settings()
    setup_logging(cfg.log_dir, "ERROR")

    out, audit = await scenario(cfg)
    chain = audit.trace(out[S_PROPOSALS][0].trade_id) if out[S_PROPOSALS] else []
    got = [e.type for e in chain]
    linked = all(b.causation_id and b.trade_id == chain[0].trade_id for b in chain[1:]) if chain else False
    risk = out[S_RISK][0].payload if out[S_RISK] else {}

    out2, _ = await scenario(cfg, skip=("technical",))
    rej = out2[S_REJECTED][0].payload["reasons"][0] if out2[S_REJECTED] else ""

    checks = {
        "idea traced through all 11 steps": got == CHAIN,
        "every step linked to the step that caused it": linked,
        "silent agent counts as NO": not out2[S_PROPOSALS] and "no answer from technical" in rej,
        "risk placeholder blocks all trades": risk.get("approved") is False,
    }
    print("\nTrace of one idea:")
    for e in chain:
        print(f"  {e.ts:%H:%M:%S.%f}"[:-3], f"{e.source:<10} {e.type}")
    print()
    for name, ok in checks.items():
        print(f"  {'PASS' if ok else 'FAIL'}  {name}")
    passed = all(checks.values())
    print("\nPHASE 3 PASS TEST:", "PASSED" if passed else "FAILED")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))

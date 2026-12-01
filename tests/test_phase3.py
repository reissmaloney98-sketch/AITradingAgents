"""Phase 3: agents talking over the bus. Uses the in-memory bus, fake bars, and a temporary audit database."""
import asyncio

from tsys.agents.portfolio import Portfolio
from tsys.agents.sizing import SymbolSpec
from tsys.audit import AuditLog
from tsys.bus import MemoryBus
from tsys.messages import Envelope
from tsys.pipeline import (ALL_STREAMS, REPLY_STREAMS, S_BARS, S_PROPOSALS, S_REJECTED, S_REVIEWED, BarStore,
                           build_agents)
from tsys.services.audit_logger import AuditLogger
from tests.test_agents import bars_from, trend

CHAIN = ["scan.candidate", "technical.request", "technical.report", "volume.request", "volume.report",
         "trade.proposal", "trade.challenge", "challenge.answer", "trade.reviewed", "trade.sized", "risk.decision"]


def breakout_bars():
    closes = trend(n=250, step=0.3)                                  # steady uptrend, RSI ~70 (not overbought)
    prior_high = max(c + 0.5 for c in closes[-21:-1]) + 0.5        # close just above the recent high
    return bars_from(closes[:-1] + [prior_high])


async def run_pipeline(tmp_path, skip=(), wait=3.0, timeout=0.5, llm=None, news=None, risk=None):
    bus = MemoryBus()
    store = BarStore()
    b = breakout_bars()
    store.put("XAUUSD", "M15", b)
    store.put("XAUUSD", "H1", b)
    audit = AuditLog(f"sqlite:///{tmp_path / 'p3.db'}")
    agents = build_agents(bus, store, {"XAUUSD": SymbolSpec("XAUUSD", 100)}, Portfolio(10_000), timeout, skip,
                          llm=llm, news_source=news, risk_engine=risk)
    logger = AuditLogger(bus, audit, ALL_STREAMS + REPLY_STREAMS, batch=1)
    tasks = [asyncio.create_task(a.run()) for a in agents + [logger]]
    await bus.publish(S_BARS, Envelope(type="bar.closed", source="test", payload={"symbol": "XAUUSD", "tf": "M15"}))
    await asyncio.sleep(wait)
    for t in tasks:
        t.cancel()
    return bus, audit


def types_on(bus, stream):
    return [Envelope.from_json(raw).type for _, raw in bus.streams[stream]]


def test_one_idea_traced_end_to_end(tmp_path):
    bus, audit = asyncio.run(run_pipeline(tmp_path))
    assert types_on(bus, S_PROPOSALS) == ["trade.proposal"], types_on(bus, S_REJECTED)
    trade_id = Envelope.from_json(bus.streams[S_PROPOSALS][0][1]).trade_id
    chain = audit.trace(trade_id)
    assert [e.type for e in chain] == CHAIN
    for prev, nxt in zip(chain, chain[1:]):                      # every step names the step that caused it
        assert nxt.causation_id is not None and nxt.trade_id == trade_id
    final = chain[-1].payload
    assert final["approved"] is False and "Phase 6" in final["reasons"][0]   # nothing can trade yet
    sized = chain[-2].payload["size"]
    assert sized["lots"] > 0 and sized["risk_pct"] <= 1.0


def test_silent_agent_counts_as_no(tmp_path):
    bus, _ = asyncio.run(run_pipeline(tmp_path, skip=("technical",)))
    rejected = [Envelope.from_json(raw).payload for _, raw in bus.streams[S_REJECTED]]
    assert types_on(bus, S_PROPOSALS) == []
    assert rejected and "no answer from technical" in rejected[0]["reasons"][0]


def test_reviewer_rejects_when_strategy_cannot_answer(tmp_path):
    bus, _ = asyncio.run(run_pipeline(tmp_path, skip=("strategy",), wait=0.5))

    async def go():
        from tsys.pipeline import ReviewerService
        rv = ReviewerService(bus, timeout=0.3)
        t = asyncio.create_task(rv.run())
        await bus.publish(S_PROPOSALS, Envelope(type="trade.proposal", source="test", trade_id="tr_x",
                                                payload={"symbol": "XAUUSD"}))
        await asyncio.sleep(1.0)
        t.cancel()
    asyncio.run(go())
    reviewed = [Envelope.from_json(raw).payload for _, raw in bus.streams[S_REVIEWED]]
    assert reviewed and reviewed[-1]["approved"] is False and reviewed[-1]["review"] == "no answer to challenge"

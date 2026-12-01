"""Phase 2 batch 2: AI agents, tested with a fake Claude (no API calls, no cost)."""
import asyncio
import json

from tsys.ai.agents import ChiefReviewer, NewsResearcher, SignalReader
from tsys.ai.llm import FakeLLM, Spend, extract_json
from tsys.messages import Envelope
from tsys.pipeline import S_REVIEWED
from tests.test_phase3 import run_pipeline


def run(coro):
    return asyncio.run(coro)


# ---------- signal reader ----------
def test_signal_reader_accepts_real_numbers():
    llm = FakeLLM({"SignalRead": {"action": "open", "direction": "SELL", "symbol": "XAUUSD", "sl": 3552,
                                  "tps": [3526, 3519], "entry": 3532}})
    r = run(SignalReader(llm).read("XAUUSD Sell now\nEnter 3532\nSL 3552\nTP1 3526\nTP2 3519", False))
    assert r.action == "open" and r.sl == 3552 and llm.calls[0][0] == "haiku"


def test_signal_reader_rejects_invented_number():
    llm = FakeLLM({"SignalRead": {"action": "open", "direction": "SELL", "sl": 3560, "tps": [3526]}})
    assert run(SignalReader(llm).read("XAUUSD Sell now SL 3552 TP 3526", False)) is None


def test_signal_reader_none_when_ai_unavailable():
    assert run(SignalReader(FakeLLM({})).read("GOLD BUY SL 1 TP 2", False)) is None


# ---------- news ----------
def test_news_without_headlines_makes_no_ai_call():
    llm = FakeLLM({})
    v = run(NewsResearcher(llm).assess("XAUUSD", "BUY", []))
    assert not v.veto and llm.calls == []


def test_news_veto_passes_through():
    llm = FakeLLM({"NewsView": {"impact": "high", "bias": "bearish", "veto": True, "reasons": ["CPI in 10 min"]}})
    v = run(NewsResearcher(llm).assess("XAUUSD", "BUY", [{"title": "US CPI", "time": "13:30"}]))
    assert v.veto and llm.calls[0][0] == "sonnet"


# ---------- chief ----------
def test_chief_verdict():
    llm = FakeLLM({"ChiefVerdict": {"decision": "reject", "reasons": ["stop too tight"]}})
    v = run(ChiefReviewer(llm).review({"symbol": "XAUUSD"}, {}))
    assert v.decision == "reject"


# ---------- spend cap + json ----------
def test_spend_cap(tmp_path):
    s = Spend(tmp_path / "spend.json", cap_usd=0.01)
    assert s.allowed()
    s.add(0.02)
    assert not s.allowed() and s.used() == 0.02


def test_extract_json_from_wrapped_reply():
    assert extract_json('Sure:\n```json\n{"a": 1}\n```') == {"a": 1}


# ---------- the AI reviewer inside the pipeline ----------
def _reviewed(bus):
    return [Envelope.from_json(raw).payload for _, raw in bus.streams[S_REVIEWED]]


def test_pipeline_ai_approves(tmp_path):
    llm = FakeLLM({"ChiefVerdict": {"decision": "approve", "reasons": ["breakout with trend"]}})
    bus, _ = run(run_pipeline(tmp_path, llm=llm))
    r = _reviewed(bus)
    assert r and r[0]["approved"] is True and any(c[1] == "ChiefVerdict" for c in llm.calls)


def test_pipeline_ai_down_means_rejected(tmp_path):
    bus, _ = run(run_pipeline(tmp_path, llm=FakeLLM({})))      # chief returns nothing
    r = _reviewed(bus)
    assert r and r[0]["approved"] is False and "unavailable" in r[0]["review"]


def test_pipeline_news_veto_blocks(tmp_path):
    llm = FakeLLM({"ChiefVerdict": {"decision": "approve", "reasons": ["ok"]},
                   "NewsView": {"impact": "high", "bias": "neutral", "veto": True, "reasons": ["NFP in 5 min"]}})
    bus, _ = run(run_pipeline(tmp_path, llm=llm, news=lambda s: [{"title": "NFP", "time": "13:30"}]))
    r = _reviewed(bus)
    assert r and r[0]["approved"] is False and "NFP" in r[0]["review"]

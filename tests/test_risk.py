"""Phase 6 pass test: try to break every risk rule. None may get through."""
import asyncio
from datetime import datetime, timedelta, timezone

import pytest

from tsys.agents.portfolio import Portfolio, Position
from tsys.agents.sizing import SymbolSpec
from tsys.messages import Envelope
from tsys.pipeline import S_RISK
from tsys.risk.engine import Account, RiskEngine, RiskLimits, TradeRequest
from tests.test_phase3 import run_pipeline

GOOD = TradeRequest("EURUSD", "BUY", 1.0850, 1.0830, 1.0890, 0.5, 100.0, 54_250.0, ("EUR", "USD"))
EMPTY = Account(10_000, 0, 0, 0, {})


@pytest.fixture
def eng(tmp_path):
    return RiskEngine(RiskLimits(), tmp_path / "state.json", tmp_path / "KILL")


def failed(d):
    return {k for k, v in d.checks.items() if not v}


def test_good_trade_passes(eng):
    d = eng.check(GOOD, EMPTY, 0.00012, 0.00010)
    assert d.approved and d.reasons == []


@pytest.mark.parametrize("change,rule", [
    (dict(sl=None), "stop_loss_set"),
    (dict(sl=1.0870), "stop_loss_side"),
    (dict(risk_amount=150.0), "risk_per_trade"),
    (dict(lots=0), "lots_positive"),
    (dict(notional=150_000.0), "leverage"),
])
def test_each_trade_rule_blocks(eng, change, rule):
    t = TradeRequest(**(vars(GOOD) | change))
    d = eng.check(t, EMPTY, 0.0001, 0.0001)
    assert not d.approved and rule in failed(d)


def test_account_rules_block(eng):
    assert "open_positions" in failed(eng.check(GOOD, Account(10_000, 3, 0, 0, {}), 1e-4, 1e-4))
    assert "total_risk" in failed(eng.check(GOOD, Account(10_000, 1, 450, 0, {}), 1e-4, 1e-4))
    assert "correlation" in failed(eng.check(GOOD, Account(10_000, 2, 0, 0, {"USD": 2}), 1e-4, 1e-4))
    assert "equity_positive" in failed(eng.check(GOOD, Account(0, 0, 0, 0, {}), 1e-4, 1e-4))


def test_spread_rules_block(eng):
    assert "spread" in failed(eng.check(GOOD, EMPTY, 0.0003, 0.0001))
    assert "spread_known" in failed(eng.check(GOOD, EMPTY, None, 0.0001))


def test_symbol_allow_list(tmp_path):
    e = RiskEngine(RiskLimits(allowed_symbols=("XAUUSD",)), tmp_path / "s.json", tmp_path / "KILL")
    assert "symbol_allowed" in failed(e.check(GOOD, EMPTY, 1e-4, 1e-4))


def test_kill_switch(eng, tmp_path):
    (tmp_path / "KILL").write_text("on")
    d = eng.check(GOOD, EMPTY, 1e-4, 1e-4)
    assert not d.approved and "kill_switch" in failed(d)


def test_daily_loss_halts_until_next_day(eng):
    t0 = datetime(2026, 11, 26, 8, tzinfo=timezone.utc)
    eng.update_equity(10_000, t0)
    eng.update_equity(9_690, t0 + timedelta(hours=3))           # -3.1% on the day
    assert "not_halted" in failed(eng.check(GOOD, EMPTY, 1e-4, 1e-4))
    eng.update_equity(9_690, t0 + timedelta(days=1))            # next day
    smaller = TradeRequest(**(vars(GOOD) | dict(risk_amount=90.0)))   # 1% of the lower equity
    assert eng.check(smaller, Account(9_690, 0, 0, 0, {}), 1e-4, 1e-4).approved


def test_drawdown_halt_needs_a_person(eng):
    t0 = datetime(2026, 11, 2, tzinfo=timezone.utc)
    eng.update_equity(10_000, t0)
    for d in range(1, 6):                                       # -2.5% a day, never 3% in one day
        eng.update_equity(10_000 - 250 * d, t0 + timedelta(days=d))
    assert eng.state["halted"] == "drawdown"
    eng.update_equity(8_750, t0 + timedelta(days=9))            # new days don't clear it
    assert eng.state["halted"] == "drawdown"
    eng.reset_drawdown_halt(8_750)
    assert eng.state["halted"] is None


def test_halt_survives_restart(eng, tmp_path):
    eng.update_equity(10_000)
    eng.update_equity(9_000)
    again = RiskEngine(RiskLimits(), tmp_path / "state.json", tmp_path / "KILL")
    assert again.state["halted"] is not None


def test_your_small_account_gold_trade_is_blocked(eng):
    # ~£64 account, 0.01 lot gold with a 20-point stop = ~£15 risk (~23%) -> far over 1%
    t = TradeRequest("XAUUSD", "SELL", 3532, 3552, 3512, 0.01, 15.26, 2_695.0, ("XAU", "USD"))
    d = eng.check(t, Account(64, 0, 0, 0, {}), 0.22, 0.20)
    assert not d.approved and "risk_per_trade" in failed(d)


def test_pipeline_with_engine_reports_every_check(tmp_path):
    e = RiskEngine(RiskLimits(), tmp_path / "state.json", tmp_path / "KILL")
    bus, _ = asyncio.run(run_pipeline(tmp_path, risk=e))
    d = [Envelope.from_json(raw).payload for _, raw in bus.streams[S_RISK]]
    assert d and "checks" in d[0] and set(d[0]["checks"]) >= {"kill_switch", "stop_loss_set", "risk_per_trade"}

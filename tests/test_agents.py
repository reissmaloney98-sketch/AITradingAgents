"""Phase 2 batch 1: every code agent tested on made-up (fake) bars with known answers."""
import numpy as np
import pandas as pd
import pytest

from tsys.agents import indicators as ind
from tsys.agents.portfolio import Portfolio, Position
from tsys.agents.scanner import Candidate, ScannerAgent
from tsys.agents.sizing import PositionSizer, SymbolSpec
from tsys.agents.strategy import StrategyAgent
from tsys.agents.technical import TechnicalAgent
from tsys.agents.volume import VolumeAgent


def bars_from(close, spread=1.0, volume=100.0) -> pd.DataFrame:
    c = pd.Series(close, dtype=float)
    o = c.shift().fillna(c.iloc[0])
    return pd.DataFrame({"open": o, "high": np.maximum(o, c) + spread / 2, "low": np.minimum(o, c) - spread / 2,
                         "close": c, "volume": volume})


def trend(n=250, start=3000.0, step=1.0, wiggle=12.0):
    """Rising (step>0) or falling series with regular zig-zags so swings exist."""
    return [start + i * step + wiggle * np.sin(i / 3) for i in range(n)]


GOLD = SymbolSpec("XAUUSD", contract_size=100)
EURUSD = SymbolSpec("EURUSD", contract_size=100_000)


# ---------- indicators ----------
def test_sma_ema():
    s = pd.Series([1, 2, 3, 4, 5], dtype=float)
    assert ind.sma(s, 5).iloc[-1] == 3
    assert ind.ema(pd.Series([10.0] * 30), 10).iloc[-1] == pytest.approx(10)


def test_rsi_extremes():
    assert ind.rsi(pd.Series(range(1, 60), dtype=float)).iloc[-1] == 100
    assert ind.rsi(pd.Series(range(60, 1, -1), dtype=float)).iloc[-1] == pytest.approx(0)
    assert ind.rsi(pd.Series([5.0] * 60)).iloc[-1] == 50


def test_macd_positive_in_uptrend():
    m = ind.macd(pd.Series(trend(wiggle=0)))
    assert m["macd"].iloc[-1] > 0


def test_atr_constant_range():
    b = bars_from([100.0] * 50, spread=2.0)
    assert ind.atr(b).iloc[-1] == pytest.approx(2.0)


def test_structure_and_levels():
    assert ind.structure(bars_from(trend(step=1.0))) == "up"
    assert ind.structure(bars_from(trend(step=-1.0))) == "down"
    assert len(ind.levels(bars_from(trend()))) > 0


def test_fibonacci():
    f = ind.fibonacci(100, 200)
    assert f["0.500"] == 150 and f["0.618"] == pytest.approx(138.2)


# ---------- technical ----------
def test_technical_bias_multi_timeframe():
    up = bars_from(trend(step=1.0))
    rep = TechnicalAgent().analyze("XAUUSD", {"M15": up, "H1": up})
    assert rep.bias == "bull" and rep.views["H1"].structure == "up"
    dn = bars_from(trend(step=-1.0))
    assert TechnicalAgent().analyze("XAUUSD", {"M15": up, "H1": dn}).bias == "neutral"


def test_technical_refuses_too_little_data():
    with pytest.raises(ValueError):
        TechnicalAgent().analyze("XAUUSD", {"M15": bars_from([1.0] * 10)})


# ---------- volume ----------
def test_volume_flags_spike_and_labels_kind():
    b = bars_from(trend(n=60))
    b.loc[b.index[-1], "volume"] = 500.0
    r = VolumeAgent().analyze("EURUSD", b, "tick")
    assert r.unusual and r.rel_volume == 5.0 and r.volume_kind == "tick" and "tick volume" in r.note
    with pytest.raises(ValueError):
        VolumeAgent().analyze("EURUSD", b, "made-up")


# ---------- scanner ----------
def test_scanner_finds_breakout_and_nothing_in_flat_market():
    flat = [100.0] * 80
    assert ScannerAgent().scan("X", bars_from(flat)) == []
    brk = bars_from(flat + [110.0])
    kinds = {c.kind for c in ScannerAgent().scan("X", brk)}
    assert "breakout_up" in kinds and "unusual_move" in kinds


# ---------- strategy ----------
def test_strategy_buy_proposal_has_sane_levels():
    up = bars_from(trend(step=1.0))
    tech = TechnicalAgent().analyze("XAUUSD", {"M15": up, "H1": up})
    tech.views["M15"].rsi = 60
    cand = Candidate("XAUUSD", "breakout_up", "BUY", 3250.0, "test")
    p = StrategyAgent().evaluate(cand, tech)
    assert p.decision == "BUY" and p.sl < p.entry < p.tp
    assert (p.tp - p.entry) == pytest.approx(2 * (p.entry - p.sl))


def test_strategy_says_no_trade_against_bias_or_overbought():
    dn = bars_from(trend(step=-1.0))
    tech = TechnicalAgent().analyze("XAUUSD", {"M15": dn, "H1": dn})
    p = StrategyAgent().evaluate(Candidate("XAUUSD", "breakout_up", "BUY", 2800.0, "t"), tech)
    assert p.decision == "NO_TRADE" and any("bias" in r for r in p.reasons)
    up = bars_from(trend(step=1.0))
    tech = TechnicalAgent().analyze("XAUUSD", {"M15": up, "H1": up})
    tech.views["M15"].rsi = 80
    assert StrategyAgent().evaluate(Candidate("XAUUSD", "breakout_up", "BUY", 3250.0, "t"), tech).decision == "NO_TRADE"


# ---------- sizing ----------
def test_sizing_gold_small_account_hits_min_lot():
    # your real case: ~$85 equity, gold SL 20 away -> even 0.01 lot risks $20 (~23.5%)
    r = PositionSizer().size(GOLD, equity=85, risk_pct=1, entry=3532, sl=3552, tp=3512, leverage=100)
    assert r.lots == 0.01 and r.at_min_lot and r.risk_amount == 20.0 and r.risk_pct == pytest.approx(23.53)
    assert r.margin == pytest.approx(35.32) and r.rr == 1.0


def test_sizing_normal_case_rounds_down():
    r = PositionSizer().size(EURUSD, equity=10_000, risk_pct=1, entry=1.0850, sl=1.0830, tp=1.0890, leverage=100)
    assert r.lots == 0.5 and r.risk_amount == pytest.approx(100.0) and not r.at_min_lot and r.rr == 2.0


def test_sizing_rejects_bad_input():
    with pytest.raises(ValueError):
        PositionSizer().size(GOLD, 100, 1, 3500, 3500, None, 100)


# ---------- portfolio ----------
def test_portfolio_pnl_drawdown_exposure():
    pf = Portfolio(balance=1000)
    pf.open(Position("p1", GOLD, "BUY", 0.01, 3500, 3480))
    pf.open(Position("p2", EURUSD, "SELL", 0.1, 1.0850, 1.0870))
    prices = {"XAUUSD": 3490.0, "EURUSD": 1.0860}
    assert pf.equity(prices) == pytest.approx(1000 - 10 - 10)
    assert pf.drawdown_pct(prices) == pytest.approx(2.0)
    assert pf.currency_exposure()["USD"] == 2
    assert pf.open_risk() == pytest.approx(20 + 20)
    assert pf.close("p1", 3520) == pytest.approx(20)
    with pytest.raises(ValueError):
        pf.open(Position("p2", EURUSD, "SELL", 0.1, 1.0850, 1.0870))

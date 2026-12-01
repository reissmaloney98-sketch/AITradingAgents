"""Phase 5 backtester: runs the REAL strategy code (scanner rule + TechnicalAgent + StrategyAgent) bar by bar over
history, with the broker's spread, and no look-ahead:
  - decisions use only bars that had closed at that moment (M15 window, and H1 bars closed before it),
  - buys fill at the ask (bid close + spread), sells at the bid; exits use the right side of the spread,
  - if one bar touches both the stop and the target, the STOP is assumed first (pessimistic),
  - one open trade per symbol at a time.
Results are in R (1R = the amount risked on the trade), so they don't depend on account size.
"""
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .agents.scanner import Candidate
from .agents.strategy import StrategyAgent
from .agents.technical import TechnicalAgent

WINDOW = 300


@dataclass
class Trade:
    symbol: str
    side: str
    entry_time: pd.Timestamp
    entry: float
    sl: float
    tp: float
    exit_time: pd.Timestamp | None = None
    exit: float | None = None
    outcome: str = ""               # tp, sl, open_at_end
    r: float = 0.0


@dataclass
class Stats:
    trades: int
    win_rate: float
    profit_factor: float
    expectancy_r: float
    total_r: float
    max_dd_r: float

    @classmethod
    def of(cls, trades: list[Trade]) -> "Stats":
        rs = np.array([t.r for t in trades]) if trades else np.array([])
        if len(rs) == 0:
            return cls(0, 0, 0, 0, 0, 0)
        wins, losses = rs[rs > 0].sum(), -rs[rs < 0].sum()
        eq = np.cumsum(rs)
        dd = float(np.max(np.maximum.accumulate(np.concatenate([[0], eq]))[1:] - eq)) if len(eq) else 0.0
        return cls(len(rs), round(float((rs > 0).mean()) * 100, 1), round(float(wins / losses), 2) if losses else float("inf"),
                   round(float(rs.mean()), 3), round(float(rs.sum()), 2), round(dd, 2))


@dataclass
class Result:
    symbol: str
    trades: list[Trade] = field(default_factory=list)
    split_time: pd.Timestamp | None = None

    def stats(self, part: str = "all") -> Stats:
        if part == "all" or self.split_time is None:
            return Stats.of(self.trades)
        pick = (lambda t: t.entry_time < self.split_time) if part == "in" else (lambda t: t.entry_time >= self.split_time)
        return Stats.of([t for t in self.trades if pick(t)])


def run(symbol: str, m15: pd.DataFrame, h1: pd.DataFrame, point: float, strategy: StrategyAgent | None = None,
        in_sample: float = 0.7) -> Result:
    """m15/h1: DataFrames with time (bar open, UTC), open, high, low, close, volume, spread (points)."""
    strategy = strategy or StrategyAgent()
    tech = TechnicalAgent()
    m15 = m15.reset_index(drop=True)
    h1 = h1.reset_index(drop=True)
    h1_closed = (h1["time"] + pd.Timedelta(hours=1)).to_numpy()
    m15_end = (m15["time"] + pd.Timedelta(minutes=15)).to_numpy()

    hi, lo, cl = m15["high"].to_numpy(), m15["low"].to_numpy(), m15["close"].to_numpy()
    spr = (m15["spread"].to_numpy() * point) if "spread" in m15 else np.zeros(len(m15))
    lookback = strategy_lookback = 20
    prior_high = m15["high"].shift(1).rolling(lookback).max().to_numpy()
    prior_low = m15["low"].shift(1).rolling(lookback).min().to_numpy()

    res = Result(symbol, split_time=m15["time"].iloc[int(len(m15) * in_sample)] if len(m15) else None)
    open_t: Trade | None = None
    for i in range(WINDOW, len(m15)):
        # 1. manage the open trade on this bar
        if open_t is not None:
            buy = open_t.side == "BUY"
            s = spr[i]
            hit_sl = lo[i] <= open_t.sl if buy else hi[i] + s >= open_t.sl
            hit_tp = hi[i] >= open_t.tp if buy else lo[i] + s <= open_t.tp
            if hit_sl or hit_tp:
                open_t.exit = open_t.sl if hit_sl else open_t.tp
                open_t.outcome = "sl" if hit_sl else "tp"
                open_t.exit_time = m15["time"].iloc[i]
                risk = abs(open_t.entry - open_t.sl)
                open_t.r = ((open_t.exit - open_t.entry) if buy else (open_t.entry - open_t.exit)) / risk
                res.trades.append(open_t)
                open_t = None
            continue
        # 2. look for a breakout on the bar that just closed (same rule as ScannerAgent)
        if np.isnan(prior_high[i]):
            continue
        kind = "breakout_up" if cl[i] > prior_high[i] else "breakout_down" if cl[i] < prior_low[i] else None
        if kind is None:
            continue
        j = int(np.searchsorted(h1_closed, m15_end[i], side="right"))     # H1 bars closed by now
        if j < 200:
            continue
        rep = tech.analyze(symbol, {"M15": m15.iloc[i - WINDOW + 1:i + 1], "H1": h1.iloc[max(0, j - WINDOW):j]})
        cand = Candidate(symbol, kind, "BUY" if kind == "breakout_up" else "SELL", float(cl[i]), "backtest")
        p = strategy.evaluate(cand, rep)
        if p.decision == "NO_TRADE":
            continue
        entry = p.entry + spr[i] if p.decision == "BUY" else p.entry          # buys pay the spread
        if (p.decision == "BUY" and p.sl >= entry) or (p.decision == "SELL" and p.sl <= entry):
            continue
        open_t = Trade(symbol, p.decision, m15["time"].iloc[i], entry, p.sl, p.tp)
    if open_t is not None:                                                  # mark the last one to market
        buy = open_t.side == "BUY"
        last = cl[-1] if buy else cl[-1] + spr[-1]
        open_t.exit, open_t.outcome, open_t.exit_time = float(last), "open_at_end", m15["time"].iloc[-1]
        risk = abs(open_t.entry - open_t.sl)
        open_t.r = ((last - open_t.entry) if buy else (open_t.entry - last)) / risk
        res.trades.append(open_t)
    return res

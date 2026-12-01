"""Trading Strategy Agent: turns a candidate into BUY / SELL / NO TRADE with entry, SL, TP and its reasons.

breakout_v1 rules (fixed, to be backtested in Phase 5 before any real use):
  - only breakout candidates
  - higher-timeframe bias must agree (bull for BUY, bear for SELL)
  - RSI not already stretched (BUY needs RSI < 75, SELL needs RSI > 25)
  - SL = 1.5 x ATR beyond entry, TP = 2R
"""
from dataclasses import dataclass, field

from .scanner import Candidate
from .technical import TechnicalReport


@dataclass
class Proposal:
    symbol: str
    decision: str                   # BUY, SELL or NO_TRADE
    strategy: str
    entry: float | None = None
    sl: float | None = None
    tp: float | None = None
    rr: float | None = None
    reasons: list[str] = field(default_factory=list)


class StrategyAgent:
    name = "breakout_v1"

    def __init__(self, sl_atr: float = 1.5, rr: float = 2.0, entry_tf: str = "M15", bias_tf: str = "H1"):
        self.sl_atr, self.rr, self.entry_tf, self.bias_tf = sl_atr, rr, entry_tf, bias_tf

    def evaluate(self, cand: Candidate, tech: TechnicalReport) -> Proposal:
        p = Proposal(cand.symbol, "NO_TRADE", self.name)
        if cand.kind not in ("breakout_up", "breakout_down"):
            p.reasons.append(f"{cand.kind} is not a breakout")
            return p
        entry_view, bias_view = tech.views.get(self.entry_tf), tech.views.get(self.bias_tf)
        if entry_view is None or bias_view is None:
            p.reasons.append(f"need {self.entry_tf} and {self.bias_tf} analysis")
            return p
        buy = cand.direction == "BUY"
        want = "bull" if buy else "bear"
        if bias_view.bias != want:
            p.reasons.append(f"{self.bias_tf} bias is {bias_view.bias}, needs {want}")
        if buy and entry_view.rsi >= 75:
            p.reasons.append(f"RSI {entry_view.rsi} too high to buy")
        if not buy and entry_view.rsi <= 25:
            p.reasons.append(f"RSI {entry_view.rsi} too low to sell")
        if entry_view.atr <= 0:
            p.reasons.append("ATR is zero")
        if p.reasons:
            return p
        risk = self.sl_atr * entry_view.atr
        entry = cand.price
        p.decision = cand.direction
        p.entry = entry
        p.sl = round(entry - risk if buy else entry + risk, 5)
        p.tp = round(entry + self.rr * risk if buy else entry - self.rr * risk, 5)
        p.rr = self.rr
        p.reasons.append(f"{cand.detail}; {self.bias_tf} bias {bias_view.bias}; RSI {entry_view.rsi}; "
                         f"SL {self.sl_atr}xATR, TP {self.rr}R")
        return p

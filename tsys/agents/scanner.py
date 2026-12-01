"""Market Scanner Agent: flags breakouts, unusual moves and trend changes on the latest closed bar."""
from dataclasses import dataclass

import pandas as pd

from . import indicators as ind


@dataclass
class Candidate:
    symbol: str
    kind: str                       # breakout_up, breakout_down, unusual_move, trend_up, trend_down
    direction: str                  # BUY or SELL
    price: float
    detail: str


class ScannerAgent:
    def __init__(self, breakout_lookback: int = 20, move_atr: float = 2.0):
        self.lookback = breakout_lookback
        self.move_atr = move_atr

    def scan(self, symbol: str, bars: pd.DataFrame) -> list[Candidate]:
        if len(bars) < max(self.lookback + 2, 60):
            return []
        c, h, l = bars["close"], bars["high"], bars["low"]
        last = float(c.iloc[-1])
        prior_high = float(h.iloc[-self.lookback - 1:-1].max())
        prior_low = float(l.iloc[-self.lookback - 1:-1].min())
        a = float(ind.atr(bars).iloc[-2])
        out: list[Candidate] = []
        if last > prior_high:
            out.append(Candidate(symbol, "breakout_up", "BUY", last, f"close {last} above {self.lookback}-bar high {prior_high}"))
        if last < prior_low:
            out.append(Candidate(symbol, "breakout_down", "SELL", last, f"close {last} below {self.lookback}-bar low {prior_low}"))
        move = last - float(c.iloc[-2])
        if a > 0 and abs(move) >= self.move_atr * a:
            out.append(Candidate(symbol, "unusual_move", "BUY" if move > 0 else "SELL", last,
                                 f"bar moved {move:+.5f} = {abs(move) / a:.1f}x ATR"))
        e20, e50 = ind.ema(c, 20), ind.ema(c, 50)
        if e20.iloc[-2] <= e50.iloc[-2] and e20.iloc[-1] > e50.iloc[-1]:
            out.append(Candidate(symbol, "trend_up", "BUY", last, "EMA20 crossed above EMA50"))
        if e20.iloc[-2] >= e50.iloc[-2] and e20.iloc[-1] < e50.iloc[-1]:
            out.append(Candidate(symbol, "trend_down", "SELL", last, "EMA20 crossed below EMA50"))
        return out

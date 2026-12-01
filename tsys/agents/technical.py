"""Technical Analysis Agent: indicators, structure, levels and a bias per timeframe, plus an overall bias."""
from dataclasses import dataclass, field

import pandas as pd

from . import indicators as ind


@dataclass
class TFView:
    tf: str
    close: float
    rsi: float
    macd_hist: float
    ema50: float
    ema200: float | None
    atr: float
    structure: str
    levels: list[float]
    fib: dict[str, float]
    bias: str                       # "bull", "bear" or "neutral"


@dataclass
class TechnicalReport:
    symbol: str
    views: dict[str, TFView] = field(default_factory=dict)
    bias: str = "neutral"           # all timeframes agree -> that bias, else neutral

    def to_payload(self) -> dict:
        return {"symbol": self.symbol, "bias": self.bias, "views": {k: vars(v) for k, v in self.views.items()}}


class TechnicalAgent:
    min_bars = 60

    def analyze_tf(self, tf: str, bars: pd.DataFrame) -> TFView:
        if len(bars) < self.min_bars:
            raise ValueError(f"{tf}: need at least {self.min_bars} bars, got {len(bars)}")
        c = bars["close"]
        e50 = ind.ema(c, 50).iloc[-1]
        e200 = ind.ema(c, 200).iloc[-1] if len(bars) >= 200 else None
        r = ind.rsi(c).iloc[-1]
        h = ind.macd(c)["hist"].iloc[-1]
        st = ind.structure(bars)
        last = bars.tail(100)
        fib = ind.fibonacci(float(last["low"].min()), float(last["high"].max()))
        trend_up = bool(c.iloc[-1] > e50 and (e200 is None or e50 > e200))
        trend_dn = bool(c.iloc[-1] < e50 and (e200 is None or e50 < e200))
        votes = int(trend_up) - int(trend_dn) + int(h > 0) - int(h < 0) + int(st == "up") - int(st == "down")
        bias = "bull" if votes >= 2 else "bear" if votes <= -2 else "neutral"
        return TFView(tf, float(c.iloc[-1]), round(float(r), 2), round(float(h), 6), round(float(e50), 5),
                      None if e200 is None else round(float(e200), 5), round(float(ind.atr(bars).iloc[-1]), 6),
                      st, ind.levels(bars), fib, bias)

    def analyze(self, symbol: str, bars_by_tf: dict[str, pd.DataFrame]) -> TechnicalReport:
        rep = TechnicalReport(symbol)
        for tf, bars in bars_by_tf.items():
            rep.views[tf] = self.analyze_tf(tf, bars)
        biases = {v.bias for v in rep.views.values()}
        rep.bias = biases.pop() if len(biases) == 1 else "neutral"
        return rep

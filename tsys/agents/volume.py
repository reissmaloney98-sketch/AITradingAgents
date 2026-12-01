"""Volume Intelligence Agent: relative volume, buying/selling pressure, unusual activity.

volume_kind says what the volume column is: "real" (crypto exchanges) or "tick" (MT5 forex/CFDs = number of
price changes, not traded size). Reports always carry it, so nobody mistakes tick volume for real volume.
"""
from dataclasses import dataclass

import pandas as pd


@dataclass
class VolumeReport:
    symbol: str
    volume_kind: str
    rel_volume: float               # last bar volume / average of the previous `lookback` bars
    pressure: float                 # -1 (all selling) .. +1 (all buying), volume-weighted close location
    unusual: bool
    note: str


class VolumeAgent:
    def __init__(self, lookback: int = 20, unusual_ratio: float = 2.0):
        self.lookback = lookback
        self.unusual_ratio = unusual_ratio

    def analyze(self, symbol: str, bars: pd.DataFrame, volume_kind: str) -> VolumeReport:
        if volume_kind not in ("real", "tick"):
            raise ValueError("volume_kind must be 'real' or 'tick'")
        if len(bars) < self.lookback + 1:
            raise ValueError(f"need {self.lookback + 1} bars")
        v = bars["volume"].astype(float)
        avg = v.iloc[-self.lookback - 1:-1].mean()
        rvol = float(v.iloc[-1] / avg) if avg > 0 else 0.0
        rng = (bars["high"] - bars["low"]).replace(0, float("nan"))
        clv = (((bars["close"] - bars["low"]) - (bars["high"] - bars["close"])) / rng).fillna(0)   # -1..+1 per bar
        recent = slice(-self.lookback, None)
        w = v.iloc[recent]
        pressure = float((clv.iloc[recent] * w).sum() / w.sum()) if w.sum() > 0 else 0.0
        unusual = rvol >= self.unusual_ratio
        side = "buying" if pressure > 0.2 else "selling" if pressure < -0.2 else "balanced"
        note = f"{volume_kind} volume {rvol:.1f}x average, {side} pressure" + (" - UNUSUAL" if unusual else "")
        return VolumeReport(symbol, volume_kind, round(rvol, 2), round(pressure, 3), unusual, note)

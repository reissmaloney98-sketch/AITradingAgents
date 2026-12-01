"""Indicator maths used by the agents. Plain pandas, every function unit-tested.

Bars are a DataFrame with columns: open, high, low, close, volume (oldest first).
"""
import numpy as np
import pandas as pd


def sma(s: pd.Series, n: int) -> pd.Series:
    return s.rolling(n, min_periods=n).mean()


def ema(s: pd.Series, n: int) -> pd.Series:
    return s.ewm(span=n, adjust=False, min_periods=n).mean()


def rsi(close: pd.Series, n: int = 14) -> pd.Series:
    """Wilder's RSI."""
    d = close.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    rs = up / dn
    out = 100 - 100 / (1 + rs)
    out[(dn == 0) & (up > 0)] = 100.0
    out[(dn == 0) & (up == 0)] = 50.0
    return out


def macd(close: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> pd.DataFrame:
    line = ema(close, fast) - ema(close, slow)
    sig = line.ewm(span=signal, adjust=False, min_periods=signal).mean()
    return pd.DataFrame({"macd": line, "signal": sig, "hist": line - sig})


def atr(bars: pd.DataFrame, n: int = 14) -> pd.Series:
    prev = bars["close"].shift()
    tr = pd.concat([bars["high"] - bars["low"], (bars["high"] - prev).abs(), (bars["low"] - prev).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()


def swings(bars: pd.DataFrame, k: int = 3) -> tuple[list[tuple[int, float]], list[tuple[int, float]]]:
    """Swing highs/lows: higher (lower) than the k bars before it and not exceeded by the k bars after it.
    Equal highs right after count as the same swing (the first one is kept). Returns (highs, lows) as (index, price)."""
    h, l = bars["high"].to_numpy(), bars["low"].to_numpy()
    highs, lows = [], []
    for i in range(k, len(bars) - k):
        if h[i] > h[i - k:i].max() and h[i] >= h[i + 1:i + k + 1].max():
            highs.append((i, float(h[i])))
        if l[i] < l[i - k:i].min() and l[i] <= l[i + 1:i + k + 1].min():
            lows.append((i, float(l[i])))
    return highs, lows


def structure(bars: pd.DataFrame, k: int = 3) -> str:
    """'up' = higher highs and higher lows, 'down' = lower highs and lower lows, else 'range'."""
    highs, lows = swings(bars, k)
    if len(highs) < 2 or len(lows) < 2:
        return "range"
    hh, hl = highs[-1][1] > highs[-2][1], lows[-1][1] > lows[-2][1]
    lh, ll = highs[-1][1] < highs[-2][1], lows[-1][1] < lows[-2][1]
    return "up" if hh and hl else "down" if lh and ll else "range"


def levels(bars: pd.DataFrame, k: int = 3, tol: float = 0.002, max_levels: int = 6) -> list[float]:
    """Support/resistance: swing prices clustered within tol (fraction of price), strongest (most touches) first."""
    highs, lows = swings(bars, k)
    pts = sorted(p for _, p in highs + lows)
    clusters: list[list[float]] = []
    for p in pts:
        if clusters and abs(p - np.mean(clusters[-1])) / p <= tol:
            clusters[-1].append(p)
        else:
            clusters.append([p])
    clusters.sort(key=len, reverse=True)
    return [round(float(np.mean(c)), 5) for c in clusters[:max_levels]]


def fibonacci(swing_low: float, swing_high: float) -> dict[str, float]:
    """Retracement levels measured down from the swing high."""
    d = swing_high - swing_low
    return {f"{r:.3f}": round(swing_high - d * r, 5) for r in (0.236, 0.382, 0.5, 0.618, 0.786)}

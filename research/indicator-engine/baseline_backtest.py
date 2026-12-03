#!/usr/bin/env python3
"""Research backtest for the indicator-engine proposal. Fixed textbook parameters (no optimisation),
signals on closed bars only, entry at the NEXT bar's open, real per-bar broker spread on entry and exit
plus extra slippage (0.5 x spread per side), stop checked before target when one bar touches both.
Results in R (1R = initial risk). First 70% of each symbol's history = in-sample, last 30% = out-of-sample."""
import glob, os, sys
import numpy as np, pandas as pd

D = "/mnt/user-data/uploads/trading-system/data/mt5_export"
SLIP = 0.5
CLS = {"XAUUSD": "metals", "XAGUSD": "metals", "USOIL": "energy", "BTCUSD": "crypto", "ETHUSD": "crypto",
       "US30": "indices", "NAS100": "indices", "SPX500": "indices", "GER40": "indices", "UK100": "indices"}
spec = pd.read_csv(f"{D}/specs.csv").set_index("symbol")

def load(sym):
    df = pd.read_csv(f"{D}/history/{sym}_H1.csv")
    df["time"] = pd.to_datetime(df["time"], unit="s", utc=True)
    df = df.set_index("time")[["open", "high", "low", "close", "tick_volume", "spread"]]
    df["spr"] = df["spread"] * float(spec.loc[sym, "point"])
    return df

def resample(df, rule):
    o = df.resample(rule, label="left", closed="left").agg({"open": "first", "high": "max", "low": "min", "close": "last",
                                                          "tick_volume": "sum", "spr": "median"}).dropna()
    return o

def ema(s, n): return s.ewm(span=n, adjust=False, min_periods=n).mean()
def sma(s, n): return s.rolling(n, min_periods=n).mean()
def atr(b, n=14):
    pc = b["close"].shift()
    tr = pd.concat([b.high - b.low, (b.high - pc).abs(), (b.low - pc).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
def rsi(c, n):
    d = c.diff(); up = d.clip(lower=0).ewm(alpha=1/n, adjust=False, min_periods=n).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1/n, adjust=False, min_periods=n).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))
def adx(b, n=14):
    up, dn = b.high.diff(), -b.low.diff()
    pdm = np.where((up > dn) & (up > 0), up, 0.0); mdm = np.where((dn > up) & (dn > 0), dn, 0.0)
    a = atr(b, n)
    pdi = 100 * pd.Series(pdm, b.index).ewm(alpha=1/n, adjust=False).mean() / a
    mdi = 100 * pd.Series(mdm, b.index).ewm(alpha=1/n, adjust=False).mean() / a
    dx = 100 * (pdi - mdi).abs() / (pdi + mdi)
    return dx.ewm(alpha=1/n, adjust=False).mean(), pdi, mdi

def simulate(b, sig, sl_dist, tp_r=None, trail_exit=None, max_bars=None):
    """sig: +1/-1/0 per bar (decided at bar close). Entry next open. One position at a time.
    trail_exit(i, side) -> True to exit at next open. Returns list of (entry_time, side, R)."""
    o, h, l, c, sp = (b[x].to_numpy() for x in ("open", "high", "low", "close", "spr"))
    sigv, sld = sig.to_numpy(), sl_dist.to_numpy()
    out, i, n = [], 0, len(b)
    while i < n - 2:
        s = sigv[i]
        if s == 0 or not np.isfinite(sld[i]) or sld[i] <= 0:
            i += 1; continue
        j = i + 1
        cost = sp[j] * (1 + SLIP)                       # paid on entry (spread + slippage)
        e = o[j] + (cost if s > 0 else 0) - (0 if s > 0 else sp[j] * SLIP)
        risk = sld[i]
        stop = e - s * risk
        tgt = e + s * tp_r * risk if tp_r else None
        k, exitp = j, None
        while k < n:
            ex_cost = sp[k] * (1 + SLIP)
            lo_eff, hi_eff = (l[k], h[k]) if s > 0 else (l[k] + ex_cost, h[k] + ex_cost)
            if s > 0 and lo_eff <= stop: exitp = min(stop, o[k]) if k > j else stop; exitp -= sp[k] * SLIP; break
            if s < 0 and hi_eff >= stop: exitp = max(stop, o[k] + ex_cost) if k > j else stop; exitp += sp[k] * SLIP; break
            if tgt is not None and ((s > 0 and h[k] >= tgt) or (s < 0 and l[k] + ex_cost <= tgt)): exitp = tgt; break
            if (trail_exit and trail_exit(k, s)) or (max_bars and k - j >= max_bars) or k == n - 1:
                kk = min(k + 1, n - 1); exitp = o[kk] - (sp[kk] * SLIP if s > 0 else -sp[kk] * (1 + SLIP)); k = kk; break
            k += 1
        r = s * (exitp - e) / risk
        out.append((b.index[j], s, float(r)))
        i = k + 1
    return out

# ---------------- strategies (textbook parameters) ----------------
def s_donchian_trend(h1):
    """Turtle-style trend following on H4: 55-bar breakout entry, 20-bar opposite breakout exit, 2 ATR stop."""
    b = resample(h1, "4h"); a = atr(b, 20)
    hi55, lo55 = b.high.rolling(55).max().shift(), b.low.rolling(55).min().shift()
    sig = pd.Series(np.where(b.close > hi55, 1, np.where(b.close < lo55, -1, 0)), b.index)
    lo20, hi20 = b.low.rolling(20).min().shift().to_numpy(), b.high.rolling(20).max().shift().to_numpy()
    c = b.close.to_numpy()
    te = lambda k, s: (s > 0 and c[k] < lo20[k]) or (s < 0 and c[k] > hi20[k])
    return simulate(b, sig, 2 * a, trail_exit=te)

def s_donchian_mtf(h1):
    """Same, but only in the direction of the daily EMA200 (multi-timeframe filter)."""
    b = resample(h1, "4h"); d = resample(h1, "1D")
    d_tr = np.sign(d.close - ema(d.close, 100)).shift().reindex(b.index, method="ffill")   # yesterday's daily state
    a = atr(b, 20)
    hi55, lo55 = b.high.rolling(55).max().shift(), b.low.rolling(55).min().shift()
    raw = np.where(b.close > hi55, 1, np.where(b.close < lo55, -1, 0))
    sig = pd.Series(np.where(raw == d_tr, raw, 0), b.index)
    lo20, hi20 = b.low.rolling(20).min().shift().to_numpy(), b.high.rolling(20).max().shift().to_numpy()
    c = b.close.to_numpy()
    te = lambda k, s: (s > 0 and c[k] < lo20[k]) or (s < 0 and c[k] > hi20[k])
    return simulate(b, sig, 2 * a, trail_exit=te)

def s_trend_pullback(h1, confluence=False):
    """H1 pullback in an H4 uptrend: H4 EMA50>EMA200, H1 RSI(14) crosses back up through 40 (down through 60 for sells).
    SL 1.5 ATR, TP 2R. confluence=True also needs ADX>20, MACD hist turning with the trade, tick volume > 20-bar mean."""
    b = h1; h4 = resample(h1, "4h")
    t4 = np.sign(ema(h4.close, 50) - ema(h4.close, 200)).shift().reindex(b.index, method="ffill")
    r = rsi(b.close, 14); a = atr(b, 14)
    long_ = (t4 > 0) & (r.shift() < 40) & (r >= 40) & (b.close > ema(b.close, 200))
    short = (t4 < 0) & (r.shift() > 60) & (r <= 60) & (b.close < ema(b.close, 200))
    if confluence:
        ad, _, _ = adx(b)
        m = ema(b.close, 12) - ema(b.close, 26); hist = m - ema(m, 9)
        vol_ok = b.tick_volume > sma(b.tick_volume, 20)
        long_ &= (ad > 20) & (hist > hist.shift()) & vol_ok
        short &= (ad > 20) & (hist < hist.shift()) & vol_ok
    sig = pd.Series(np.where(long_, 1, np.where(short, -1, 0)), b.index)
    return simulate(b, sig, 1.5 * a, tp_r=2.0)

def s_rsi2_meanrev(h1):
    """Connors-style RSI(2) on H4, only with the daily trend: buy RSI2<10 above daily EMA200, exit when close>SMA5,
    10-bar time stop, 2.5 ATR protective stop (sells mirrored)."""
    b = resample(h1, "4h"); d = resample(h1, "1D")
    dtr = np.sign(d.close - ema(d.close, 100)).shift().reindex(b.index, method="ffill")
    r2 = rsi(b.close, 2); a = atr(b, 14); s5 = sma(b.close, 5).to_numpy(); c = b.close.to_numpy()
    sig = pd.Series(np.where((r2 < 10) & (dtr > 0), 1, np.where((r2 > 90) & (dtr < 0), -1, 0)), b.index)
    te = lambda k, s: (s > 0 and c[k] > s5[k]) or (s < 0 and c[k] < s5[k])
    return simulate(b, sig, 2.5 * a, trail_exit=te, max_bars=10)

def s_squeeze(h1):
    """Volatility squeeze breakout on H1: Bollinger width in its lowest 20% of the last 120 bars within the last 5 bars,
    then a close outside the band in the direction of EMA50 slope. SL 1.5 ATR, TP 2R, 24-bar time stop."""
    b = h1; m = sma(b.close, 20); sd = b.close.rolling(20).std()
    up, dn = m + 2 * sd, m - 2 * sd; w = (up - dn) / m
    sq = (w.rolling(120).rank(pct=True) < 0.2).rolling(5).max() > 0
    e50 = ema(b.close, 50); a = atr(b, 14)
    sig = pd.Series(np.where(sq.shift().fillna(False) & (b.close > up) & (e50 > e50.shift(5)), 1,
                    np.where(sq.shift().fillna(False) & (b.close < dn) & (e50 < e50.shift(5)), -1, 0)), b.index)
    return simulate(b, sig, 1.5 * a, tp_r=2.0, max_bars=24)

def s_ema_cross(h1):
    """Baseline the user said NOT to rely on: H1 EMA20/50 cross, SL 1.5 ATR, TP 2R."""
    b = h1; e20, e50 = ema(b.close, 20), ema(b.close, 50); a = atr(b, 14)
    sig = pd.Series(np.where((e20 > e50) & (e20.shift() <= e50.shift()), 1, np.where((e20 < e50) & (e20.shift() >= e50.shift()), -1, 0)), b.index)
    return simulate(b, sig, 1.5 * a, tp_r=2.0)

STRATS = {"A_trend_donchian_H4": s_donchian_trend, "A2_trend_donchian_H4+D1filter": s_donchian_mtf,
          "B_pullback_H1(H4 trend)": s_trend_pullback, "B2_pullback+confluence": lambda h: s_trend_pullback(h, True),
          "C_RSI2_meanrev_H4(D1 trend)": s_rsi2_meanrev, "D_squeeze_breakout_H1": s_squeeze, "Z_baseline_EMA_cross_H1": s_ema_cross}

def stats(rs):
    rs = np.asarray(rs)
    if len(rs) == 0: return dict(n=0, win=np.nan, avgR=np.nan, pf=np.nan, dd=np.nan, tot=0.0)
    gp, gl = rs[rs > 0].sum(), -rs[rs < 0].sum()
    eq = np.cumsum(rs); dd = (np.maximum.accumulate(np.r_[0, eq])[1:] - eq).max()
    return dict(n=len(rs), win=round(100 * (rs > 0).mean(), 1), avgR=round(rs.mean(), 3),
                pf=round(gp / gl, 2) if gl > 0 else np.inf, dd=round(dd, 1), tot=round(rs.sum(), 1))

if __name__ == "__main__":
    syms = [os.path.basename(p).split("_")[0] for p in sorted(glob.glob(f"{D}/history/*_H1.csv"))]
    rows = []
    for sym in syms:
        h1 = load(sym); cut = h1.index[int(len(h1) * 0.7)]
        for name, fn in STRATS.items():
            for t, s, r in fn(h1):
                rows.append(dict(sym=sym, cls=CLS.get(sym, "forex"), strat=name, time=t, side=s, r=r, part="IS" if t < cut else "OOS"))
    df = pd.DataFrame(rows); df.to_csv("trades.csv", index=False)
    span = load("XAUUSD").index
    print(f"data: {len(syms)} symbols, H1 from {span[0].date()} to {span[-1].date()}")
    print("\n=== ALL SYMBOLS: in-sample vs out-of-sample (net of spread + slippage, in R) ===")
    for name in STRATS:
        d = df[df.strat == name]
        print(f"{name:34s} IS {stats(d[d.part=='IS'].r)}\n{'':34s} OOS {stats(d[d.part=='OOS'].r)}")
    print("\n=== OOS by asset class: avgR / PF / n ===")
    piv = df[df.part == "OOS"].groupby(["strat", "cls"]).r.agg(lambda x: f"{x.mean():+.2f}/{stats(x)['pf']}/{len(x)}").unstack()
    print(piv.to_string())

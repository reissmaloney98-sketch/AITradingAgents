import numpy as np, pandas as pd, glob, os
import bt
from bt import *
def s_daily(h1):
    b = resample(h1, "1D"); a = atr(b, 20)
    hi, lo = b.high.rolling(50).max().shift(), b.low.rolling(50).min().shift()
    sig = pd.Series(np.where(b.close > hi, 1, np.where(b.close < lo, -1, 0)), b.index)
    lo20, hi20 = b.low.rolling(20).min().shift().to_numpy(), b.high.rolling(20).max().shift().to_numpy(); c = b.close.to_numpy()
    return simulate(b, sig, 2 * a, trail_exit=lambda k, s: (s > 0 and c[k] < lo20[k]) or (s < 0 and c[k] > hi20[k]))
syms = [os.path.basename(p).split("_")[0] for p in sorted(glob.glob(f"{D}/history/*_H1.csv"))]
def run(fn, slip, zero_spread=False):
    bt.SLIP = slip; out = []
    for s in syms:
        h1 = load(s)
        if zero_spread: h1["spr"] = 0.0
        out += [(s, r) for _, _, r in fn(h1)]
    return out
for nm, fn in [("D1 50-day breakout trend", s_daily), ("A2 H4 trend + D1 filter", s_donchian_mtf), ("B pullback H1", s_trend_pullback), ("D squeeze H1", s_squeeze)]:
    net = run(fn, 0.5); gross = run(fn, 0.0, True)
    rn = np.array([r for _, r in net]); rg = np.array([r for _, r in gross])
    t = rn.mean() / (rn.std(ddof=1) / np.sqrt(len(rn)))
    print(f"{nm:26s} gross {stats(rg)}  | net {stats(rn)} t={t:.2f}")
# per-symbol for A2 OOS
df = pd.read_csv("trades.csv")
d = df[(df.strat == "A2_trend_donchian_H4+D1filter")]
print(d.groupby("sym").r.agg(['count', 'mean', 'sum']).round(2).sort_values('sum').to_string())

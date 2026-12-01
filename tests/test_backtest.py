"""Phase 5: the backtester itself must be honest - spread charged, stop assumed first, no look-ahead."""
import numpy as np
import pandas as pd

from tsys.backtest import Stats, Trade, run


def series(n, start="2026-01-05", freq="15min", step=0.3, wiggle=12.0, spread=20):
    t = pd.date_range(start, periods=n, freq=freq, tz="UTC")
    c = 3000 + np.arange(n) * step + wiggle * np.sin(np.arange(n) / 3)
    o = np.concatenate([[c[0]], c[:-1]])
    return pd.DataFrame({"time": t, "open": o, "high": np.maximum(o, c) + 0.5, "low": np.minimum(o, c) - 0.5,
                         "close": c, "volume": 100, "spread": spread})


def test_runs_and_every_trade_is_consistent():
    m15 = series(3000)
    h1 = series(800, freq="1h")
    r = run("XAUUSD", m15, h1, point=0.01)
    assert r.trades, "expected some breakout trades on a zig-zag uptrend"
    for t in r.trades:
        assert t.exit_time >= t.entry_time
        if t.outcome == "sl":
            assert t.r < 0
        if t.outcome == "tp":
            assert t.r > 0


def test_buys_pay_the_spread():
    m15, h1 = series(3000), series(800, freq="1h")
    cheap = {t.entry_time: t for t in run("X", m15.assign(spread=0), h1, 0.01).trades if t.side == "BUY"}
    dear = {t.entry_time: t for t in run("X", m15.assign(spread=200), h1, 0.01).trades if t.side == "BUY"}
    common = set(cheap) & set(dear)
    assert common
    for k in common:
        assert dear[k].entry == cheap[k].entry + 2.0          # 200 points x 0.01 = 2.0 worse fill


def test_no_lookahead_future_bars_dont_change_past_decisions():
    m15, h1 = series(3000), series(800, freq="1h")
    full = run("X", m15, h1, 0.01)
    cut = run("X", m15.iloc[:2000], h1, 0.01)
    first_full = [(t.entry_time, t.side) for t in full.trades if t.entry_time < m15["time"].iloc[1900]]
    first_cut = [(t.entry_time, t.side) for t in cut.trades if t.entry_time < m15["time"].iloc[1900]]
    assert first_full == first_cut


def test_stats_maths():
    mk = lambda r: Trade("X", "BUY", pd.Timestamp("2026-01-01", tz="UTC"), 1, 0, 2, r=r)
    s = Stats.of([mk(2), mk(-1), mk(-1), mk(2)])
    assert s.trades == 4 and s.win_rate == 50 and s.profit_factor == 2 and s.total_r == 2 and s.max_dd_r == 2

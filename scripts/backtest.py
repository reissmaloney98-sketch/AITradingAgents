"""Phase 5: backtest breakout_v1 on the history exported by the TSYS_History script.

  python scripts/backtest.py                    all exported symbols
  python scripts/backtest.py XAUUSD EURUSD      just these

The first 70% of the history is "in-sample", the last 30% "out-of-sample" (data the rules were never adjusted on).
PASS = out-of-sample makes money after spread (expectancy > 0, profit factor > 1) over at least 30 trades,
with a drawdown that the risk limits can live with (max 10R at 1% risk = 10% drawdown).
"""
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tsys.backtest import Stats, run
from tsys.config import ROOT
from tsys.data.mt5_files import DEFAULT_DIR, read_bars

HIST = DEFAULT_DIR / "history"


def points(folder: Path) -> dict[str, float]:
    with open(folder / "specs.csv", newline="") as f:
        return {r["symbol"]: float(r["point"]) for r in csv.DictReader(f)}


def fmt(s: Stats) -> str:
    return (f"{s.trades:>6} {s.win_rate:>6}% {s.profit_factor:>6} {s.expectancy_r:>+8.3f} {s.total_r:>+8.1f} "
            f"{s.max_dd_r:>7.1f}")


def main() -> int:
    if not HIST.exists():
        print(f"No history yet in {HIST}\nRun the TSYS_History script in MT5 first.")
        return 1
    pts = points(DEFAULT_DIR)
    wanted = sys.argv[1:] or sorted({p.stem.rpartition("_")[0] for p in HIST.glob("*_M15.csv")})
    head = f"{'trades':>6} {'win':>7} {'PF':>6} {'avg R':>8} {'total R':>8} {'maxDD R':>7}"
    print(f"{'symbol':<8} {'part':<4} {head}")
    all_in, all_out, rows = [], [], []
    for sym in wanted:
        m, h = HIST / f"{sym}_M15.csv", HIST / f"{sym}_H1.csv"
        if not (m.exists() and h.exists() and sym in pts):
            print(f"{sym:<8} missing history or spec")
            continue
        r = run(sym, read_bars(m, 0), read_bars(h, 0), pts[sym])
        tin = [t for t in r.trades if t.entry_time < r.split_time]
        tout = [t for t in r.trades if t.entry_time >= r.split_time]
        all_in += tin
        all_out += tout
        print(f"{sym:<8} {'in':<4} {fmt(Stats.of(tin))}")
        print(f"{'':<8} {'out':<4} {fmt(Stats.of(tout))}")
        rows += [(sym, t.side, t.entry_time, t.entry, t.sl, t.tp, t.exit_time, t.exit, t.outcome, round(t.r, 3),
                  "in" if t.entry_time < r.split_time else "out") for t in r.trades]
    si, so = Stats.of(all_in), Stats.of(all_out)
    print("-" * 60)
    print(f"{'ALL':<8} {'in':<4} {fmt(si)}\n{'':<8} {'out':<4} {fmt(so)}")
    out = ROOT / "data" / "backtest_trades.csv"
    out.parent.mkdir(exist_ok=True)
    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["symbol", "side", "entry_time", "entry", "sl", "tp", "exit_time", "exit", "outcome", "r", "part"])
        w.writerows(rows)
    print(f"\nEvery trade: {out}")
    ok = so.trades >= 30 and so.expectancy_r > 0 and so.profit_factor > 1 and so.max_dd_r <= 10
    print("\nPHASE 5 PASS TEST (out-of-sample):", "PASSED" if ok else "FAILED - the strategy needs work before paper trading")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

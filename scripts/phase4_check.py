"""Phase 4 checks on the live MT5 export.

  python scripts/phase4_check.py            quick check: files there, EA alive, every symbol has bars and specs
  python scripts/phase4_check.py --record 24   pass test: record for 24 hours, then report gaps and EA dropouts
"""
import argparse
import asyncio
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tsys.bus import MemoryBus
from tsys.config import ROOT
from tsys.data.mt5_files import DEFAULT_DIR, Mt5FileFeed, find_gaps, read_bars, read_quotes, read_specs
from tsys.pipeline import BarStore


def quick(folder: Path) -> bool:
    ok = True
    if not (folder / "quotes.csv").exists():
        print(f"FAIL: no export files in {folder}\n      Is TSYS_Data attached to a chart in MT5?")
        return False
    quotes, offset = read_quotes(folder)
    specs = read_specs(folder)
    age = min(q.age_s for q in quotes.values()) if quotes else 1e9
    print(f"EA last wrote quotes {age:.0f}s ago (broker server = UTC{offset / 3600:+.0f}h)")
    if age > 30:
        print("FAIL: quotes are stale - is MT5 open and TSYS_Data running?")
        ok = False
    gap_lines: list[str] = []
    print(f"\n{'symbol':<8} {'bid':>12} {'spread':>7} {'M15 bars':>9} {'last M15 bar (UTC)':>20} {'H1 bars':>8}  gaps  spec")
    for sym, q in sorted(quotes.items()):
        row, gaps = [], 0
        for tf in ("M15", "H1"):
            p = folder / f"{sym}_{tf}.csv"
            if p.exists():
                b = read_bars(p, offset)
                gaps += len(find_gaps(b, tf))
                row.append(b)
            else:
                row.append(None)
        m15, h1 = row
        for tf, b in (("M15", m15), ("H1", h1)):
            if b is not None:
                for a, z in find_gaps(b, tf):
                    gap_lines.append(f"  {sym} {tf}: no bars from {a:%a %d %b %Y %H:%M} to {z:%a %d %b %Y %H:%M} UTC")
        good = m15 is not None and h1 is not None and len(m15) >= 250 and sym in specs
        ok &= good
        last = m15["time"].iloc[-1].strftime("%d %b %H:%M") if m15 is not None else "-"
        print(f"{sym:<8} {q.bid:>12} {q.spread_points:>7.0f} {len(m15) if m15 is not None else 0:>9} {last:>20} "
              f"{len(h1) if h1 is not None else 0:>8}  {gaps:>4}  {'yes' if sym in specs else 'NO'}"
              + ("" if good else "   <- missing data"))
    if gap_lines:
        print("\nGaps (not weekends or a daily closing time):\n" + "\n".join(gap_lines[:20]))
    g = specs.get("XAUUSD")
    if g:
        print(f"\nGold spec: contract {g.contract_size:g}, min lot {g.volume_min}, "
              f"value of a 1.0 price move at 0.01 lot = {g.contract_size * 0.01 * g.quote_to_account:.2f} (account currency)")
    print("\nPHASE 4 QUICK CHECK:", "PASSED" if ok else "FAILED")
    return ok


async def record(folder: Path, hours: float) -> bool:
    out = ROOT / "data" / "phase4_record.csv"
    out.parent.mkdir(exist_ok=True)
    store, feed = BarStore(), Mt5FileFeed(MemoryBus(), BarStore(), folder)
    feed.store = store
    end = time.time() + hours * 3600
    worst_ea_gap, events = 0.0, 0
    print(f"Recording for {hours}h - leave MT5 and this window open. Progress every 30 min. Log: {out}")
    with open(out, "a") as f:
        while time.time() < end:
            new = await feed.poll_once()
            events += len(new)
            for sym, tf in new:
                f.write(f"{datetime.now(timezone.utc).isoformat()},{sym},{tf},{feed.last_bar[(sym, tf)].isoformat()}\n")
            f.flush()
            if feed.quotes:
                worst_ea_gap = max(worst_ea_gap, min(q.age_s for q in feed.quotes.values()))
            if int(time.time()) % 1800 < 2:
                print(f"{datetime.now():%H:%M} {events} new bars so far, worst EA silence {worst_ea_gap:.0f}s")
            await asyncio.sleep(2)
    started = datetime.fromtimestamp(end - hours * 3600, timezone.utc)
    # only gaps that happened while we were recording count (old holes in the broker's history are reported by the
    # quick check instead)
    gaps = {f"{s}_{tf}": [g for g in find_gaps(b, tf) if g[1] >= started] for (s, tf), b in store.bars.items()}
    bad = {k: v for k, v in gaps.items() if v}
    print(f"\nRecorded {events} new bars across {len(store.bars)} symbol/timeframes.")
    print(f"Longest time the EA went silent: {worst_ea_gap:.0f}s")
    for k, v in bad.items():
        print(f"  gap in {k}: " + ", ".join(f"{a:%d %b %H:%M}->{b:%H:%M}" for a, b in v[:3]))
    ok = not bad and worst_ea_gap < 60 and events > 0
    print("\nPHASE 4 PASS TEST (24h recording):", "PASSED" if ok else "FAILED")
    return ok


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--record", type=float, metavar="HOURS")
    ap.add_argument("--dir", type=Path, default=DEFAULT_DIR)
    a = ap.parse_args()
    ok = asyncio.run(record(a.dir, a.record)) if a.record else quick(a.dir)
    sys.exit(0 if ok else 1)

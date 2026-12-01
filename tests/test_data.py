"""Phase 4: the MT5 export reader, tested on files shaped exactly like the TSYS_Data EA writes them."""
import asyncio
import time
from datetime import datetime, timezone

import pandas as pd

from tsys.bus import MemoryBus
from tsys.data.mt5_files import Mt5FileFeed, find_gaps, read_bars, read_quotes, read_specs
from tsys.messages import Envelope
from tsys.pipeline import BarStore

OFFSET = 7200   # broker server at UTC+2


def write_export(folder, n=300, start="2026-11-23 00:00", gap_at=None):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "specs.csv").write_text(
        "symbol,broker_symbol,contract_size,volume_min,volume_step,volume_max,digits,point,tick_value,tick_size,currency_profit,currency_base\n"
        "XAUUSD,XAUUSD,100.0000,0.0100,0.0100,100.0000,2,0.0100000000,0.7500000000,0.0100000000,USD,XAU\n")
    now = int(time.time())
    (folder / "quotes.csv").write_text("symbol,bid,ask,spread_points,server_time,gmt_offset,written_gmt\n"
                                       f"XAUUSD,3532.10,3532.35,25.0,{now + OFFSET},{OFFSET},{now}\n")
    for tf, sec in (("M15", 900), ("H1", 3600)):
        t0 = int(pd.Timestamp(start, tz="UTC").timestamp()) + OFFSET
        times = [t0 + i * sec for i in range(n)]
        if gap_at is not None and tf == "M15":
            times = times[:gap_at] + [t + 4 * sec for t in times[gap_at:]]
        lines = ["time,open,high,low,close,tick_volume,spread,real_volume"]
        for i, t in enumerate(times):
            c = 3500 + i * 0.1
            lines.append(f"{t},{c - 0.2:.2f},{c + 1:.2f},{c - 1:.2f},{c:.2f},{100 + i},25,0")
        (folder / f"XAUUSD_{tf}.csv").write_text("\n".join(lines) + "\n")


def test_specs_tick_value_conversion(tmp_path):
    write_export(tmp_path)
    g = read_specs(tmp_path)["XAUUSD"]
    # 0.75 account currency per 0.01 move per lot -> per 1.0 move per unit = 0.75/0.01/100
    assert g.contract_size == 100 and g.volume_min == 0.01 and abs(g.quote_to_account - 0.75) < 1e-9


def test_quotes_and_bars_converted_to_utc(tmp_path):
    write_export(tmp_path)
    q, off = read_quotes(tmp_path)
    assert off == OFFSET and q["XAUUSD"].ask == 3532.35 and q["XAUUSD"].age_s < 5
    b = read_bars(tmp_path / "XAUUSD_M15.csv", off)
    assert b["time"].iloc[0] == pd.Timestamp("2026-11-23 00:00", tz="UTC")
    assert list(b.columns) == ["time", "open", "high", "low", "close", "volume", "spread"]


def test_gap_detection_ignores_weekend_reports_midweek(tmp_path):
    write_export(tmp_path, n=200, start="2026-11-24 00:00", gap_at=100)       # Tuesday, gap mid-week
    b = read_bars(tmp_path / "XAUUSD_M15.csv", OFFSET)
    assert len(find_gaps(b, "M15")) == 1
    t = pd.to_datetime(["2026-11-27 21:45", "2026-11-29 23:00", "2026-11-29 23:15"], utc=True)   # Fri -> Sun
    assert find_gaps(pd.DataFrame({"time": t}), "M15") == []


def test_feed_publishes_once_per_new_bar(tmp_path):
    write_export(tmp_path)

    async def go():
        bus, store = MemoryBus(), BarStore()
        feed = Mt5FileFeed(bus, store, tmp_path)
        first = await feed.poll_once()
        again = await feed.poll_once()                     # nothing changed
        write_export(tmp_path, n=301)                      # one more closed bar
        time.sleep(0.01)
        third = await feed.poll_once()
        return bus, store, first, again, third
    bus, store, first, again, third = asyncio.run(go())
    assert sorted(first) == [("XAUUSD", "H1"), ("XAUUSD", "M15")] and again == [] and len(third) == 2
    evs = [Envelope.from_json(raw) for _, raw in bus.streams["market.bars"]]
    assert len(evs) == 4 and evs[0].type == "bar.closed" and store.volume_kind["XAUUSD"] == "tick"
    assert len(store.get("XAUUSD", "M15")) == 301


def test_daily_closing_time_is_not_a_gap():
    import pandas as pd
    times = []
    for day in ("2026-11-24", "2026-11-25"):                 # index shut 22:00-00:00 two nights running
        times += list(pd.date_range(f"{day} 00:00", f"{day} 22:00", freq="15min", tz="UTC"))
    times.append(pd.Timestamp("2026-11-26 00:00", tz="UTC"))
    assert find_gaps(pd.DataFrame({"time": times}), "M15") == []

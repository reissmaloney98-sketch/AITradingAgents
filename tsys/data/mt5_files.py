"""Reads what the TSYS_Data EA exports from MT5 (MQL5/Files/tsys/) and turns it into bars, quotes and specs.

All times are converted to UTC. Volume from MT5 is tick volume (number of price changes), and is labelled so.
"""
import asyncio
import csv
import os
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from ..agents.sizing import SymbolSpec
from ..bus import Bus
from ..messages import Envelope
from ..services.base import Service

DEFAULT_DIR = Path.home() / ("Library/Application Support/net.metaquotes.wine.metatrader5/"
                             "drive_c/Program Files/MetaTrader 5/MQL5/Files/tsys")
TF_SECONDS = {"M15": 900, "H1": 3600}


@dataclass
class Quote:
    symbol: str
    bid: float
    ask: float
    spread_points: float
    tick_time_utc: datetime
    written_utc: datetime

    @property
    def age_s(self) -> float:
        """Seconds since the EA last wrote quotes (EA alive check)."""
        return time.time() - self.written_utc.timestamp()


def _rows(path: Path) -> list[dict]:
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def read_specs(folder: Path) -> dict[str, SymbolSpec]:
    out = {}
    for r in _rows(folder / "specs.csv"):
        cs, tv, ts = float(r["contract_size"]), float(r["tick_value"]), float(r["tick_size"])
        if cs <= 0 or ts <= 0:
            continue
        # account currency per 1.0 price move per unit = (tick_value / tick_size) / contract_size
        out[r["symbol"]] = SymbolSpec(r["symbol"], cs, float(r["volume_min"]), float(r["volume_step"]),
                                      float(r["volume_max"]), quote_to_account=tv / ts / cs)
    return out


def read_quotes(folder: Path) -> tuple[dict[str, Quote], int]:
    """Returns (quotes, gmt_offset_seconds of the broker server)."""
    quotes, offset = {}, 0
    for r in _rows(folder / "quotes.csv"):
        offset = int(r["gmt_offset"])
        quotes[r["symbol"]] = Quote(
            r["symbol"], float(r["bid"]), float(r["ask"]), float(r["spread_points"]),
            datetime.fromtimestamp(int(r["server_time"]) - offset, timezone.utc),
            datetime.fromtimestamp(int(r["written_gmt"]), timezone.utc))
    return quotes, offset


def read_bars(path: Path, gmt_offset: int) -> pd.DataFrame:
    df = pd.read_csv(path)
    df["time"] = pd.to_datetime(df["time"] - gmt_offset, unit="s", utc=True)
    df = df.rename(columns={"tick_volume": "volume"})
    return df[["time", "open", "high", "low", "close", "volume", "spread"]].reset_index(drop=True)


def find_gaps(bars: pd.DataFrame, tf: str) -> list[tuple[datetime, datetime]]:
    """Gaps between consecutive bars longer than one bar, ignoring weekends and the daily broker break
    (gaps that start Fri 20:00 UTC onwards, or are 2 hours or less around the 21:00-23:00 UTC rollover)."""
    step = pd.Timedelta(seconds=TF_SECONDS[tf])
    t = bars["time"]
    gaps = []
    for a, b in zip(t.iloc[:-1], t.iloc[1:]):
        if b - a <= step:
            continue
        weekend = a.weekday() >= 4 and (a.weekday() > 4 or a.hour >= 20)
        rollover = (b - a) <= pd.Timedelta(hours=2) and a.hour in (20, 21, 22, 23)
        if not (weekend or rollover):
            gaps.append((a.to_pydatetime(), b.to_pydatetime()))
    # a gap that starts at the same time of day on 2+ different days is the market's normal closing time
    # (e.g. an index shut overnight), not lost data
    slot = lambda g: (g[0].hour, g[0].minute)
    days: dict[tuple[int, int], set] = {}
    for g in gaps:
        days.setdefault(slot(g), set()).add(g[0].date())
    return [g for g in gaps if len(days[slot(g)]) < 2]


class Mt5FileFeed(Service):
    """Watches the export folder. When a symbol's bar file changes and holds a newer bar, it loads the bars into
    the BarStore and publishes a `bar.closed` event on market.bars."""
    name = "mt5_feed"

    def __init__(self, bus: Bus, store, folder: Path = DEFAULT_DIR, poll: float = 2.0):
        super().__init__(bus)
        self.store, self.folder, self.poll = store, Path(folder), poll
        self.mtimes: dict[Path, float] = {}
        self.last_bar: dict[tuple[str, str], pd.Timestamp] = {}
        self.quotes: dict[str, Quote] = {}
        self.offset = 0

    async def poll_once(self) -> list[tuple[str, str]]:
        new = []
        if (self.folder / "quotes.csv").exists():
            self.quotes, self.offset = await asyncio.to_thread(read_quotes, self.folder)
        for p in sorted(self.folder.glob("*_*.csv")):
            sym, _, tf = p.stem.rpartition("_")
            if tf not in TF_SECONDS:
                continue
            m = os.path.getmtime(p)
            if self.mtimes.get(p) == m:
                continue
            self.mtimes[p] = m
            bars = await asyncio.to_thread(read_bars, p, self.offset)
            if bars.empty:
                continue
            last = bars["time"].iloc[-1]
            if self.last_bar.get((sym, tf)) == last:
                continue
            self.last_bar[(sym, tf)] = last
            self.store.put(sym, tf, bars, volume_kind="tick")
            await self.bus.publish("market.bars", Envelope(
                type="bar.closed", source=self.name,
                payload={"symbol": sym, "tf": tf, "time": last.isoformat(), "close": float(bars["close"].iloc[-1])}))
            new.append((sym, tf))
        return new

    async def run(self) -> None:
        while not self.stopping:
            await self.poll_once()
            await asyncio.sleep(self.poll)

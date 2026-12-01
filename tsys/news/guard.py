"""News-specific protections, checked BEFORE the central Risk Engine (which still has the final say).

- one trade per news story (event_key), ever
- per-instrument cooldown and max positions per instrument
- max news trades per day and max open news positions
- automatic suspension: daily loss (until next UTC day) and total drawdown (until a person resets it)
- emergency stops: data/KILL (everything) and data/NEWS_STOP (this agent only)
"""
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from .settings import NewsSettings


def utc_day() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


class NewsGuard:
    def __init__(self, s: NewsSettings, data: Path):
        self.s, self.data = s, data
        self.path = data / "news_guard_state.json"
        try:
            self.st = json.loads(self.path.read_text())
        except (OSError, ValueError):
            self.st = {}
        self.st.setdefault("events_traded", [])
        self.st.setdefault("last_trade_at", {})
        self.st.setdefault("day", utc_day())
        self.st.setdefault("trades_today", 0)
        self.st.setdefault("pl_today", 0.0)
        self.st.setdefault("pl_total", 0.0)
        self.st.setdefault("peak_equity", None)
        self.st.setdefault("suspended", None)
        self.st.setdefault("counted_deals", [])

    def save(self) -> None:
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.st, indent=1))
        tmp.replace(self.path)

    def roll_day(self) -> None:
        if self.st["day"] != utc_day():
            self.st.update(day=utc_day(), trades_today=0, pl_today=0.0)
            if (self.st["suspended"] or "").startswith("daily"):
                self.st["suspended"] = None
            self.save()

    def stopped(self) -> str | None:
        if (self.data / "KILL").exists():
            return "KILL switch is on (scripts/kill.py)"
        if (self.data / "NEWS_STOP").exists():
            return "news agent emergency stop is on (python scripts/news_agent.py --resume to clear)"
        return self.st["suspended"]

    def book_closed(self, deal_key: str, profit: float, equity: float) -> None:
        """Count a closed news trade once, then apply the automatic suspensions."""
        if deal_key in self.st["counted_deals"]:
            return
        self.st["counted_deals"] = (self.st["counted_deals"] + [deal_key])[-500:]
        self.roll_day()
        self.st["pl_today"] += profit
        self.st["pl_total"] += profit
        if equity > 0 and -self.st["pl_today"] / equity * 100 >= self.s.daily_loss_pct and not self.st["suspended"]:
            self.st["suspended"] = f"daily loss limit hit ({self.s.daily_loss_pct}% of equity), resumes next UTC day"
        if equity > 0 and -self.st["pl_total"] / equity * 100 >= self.s.max_drawdown_pct:
            self.st["suspended"] = (f"total drawdown limit hit ({self.s.max_drawdown_pct}% of equity), stays off until you run "
                                    "python scripts/news_agent.py --reset-drawdown")
        self.save()

    def check(self, event_key: str, symbol: str, open_news_positions: list[dict]) -> list[str]:
        self.roll_day()
        why = []
        if (s := self.stopped()):
            why.append(s)
        if event_key in self.st["events_traded"]:
            why.append(f"already traded this story ({event_key})")
        last = self.st["last_trade_at"].get(symbol)
        if last and time.time() - last < self.s.instrument_cooldown_min * 60:
            why.append(f"{symbol} cooldown ({self.s.instrument_cooldown_min} min between news trades)")
        if self.st["trades_today"] >= self.s.max_trades_per_day:
            why.append(f"max {self.s.max_trades_per_day} news trades today reached")
        if len(open_news_positions) >= self.s.max_open:
            why.append(f"max {self.s.max_open} news positions already open")
        if sum(1 for p in open_news_positions if p["symbol"] == symbol) >= self.s.max_per_instrument:
            why.append(f"already holding a news position on {symbol}")
        return why

    def booked_open(self, event_key: str, symbol: str) -> None:
        self.st["events_traded"] = (self.st["events_traded"] + [event_key])[-1000:]
        self.st["last_trade_at"][symbol] = time.time()
        self.st["trades_today"] += 1
        self.save()

    def reset_drawdown(self) -> None:
        self.st["pl_total"] = 0.0
        if (self.st["suspended"] or "").startswith("total"):
            self.st["suspended"] = None
        self.save()

"""Settings for the Market Intelligence agent, from .env (prefix TSYS_NEWS_). Read once at start; the agent can't
change them. Learning never touches these numbers."""
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parent.parent.parent
LIVE_PHRASE = "I-ACTIVATE-NEWS-AGENT-LIVE"

# Instruments the TSYS_Data add-on exports by default (manual section 17.3 to add more)
UNIVERSE = ["XAUUSD", "XAGUSD", "EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCAD", "USDCHF", "NZDUSD", "GBPJPY", "EURJPY",
            "US30", "NAS100", "SPX500", "GER40", "UK100", "USOIL", "BTCUSD", "ETHUSD"]
CRYPTO = {"BTCUSD", "ETHUSD"}
INDICES = {"US30", "NAS100", "SPX500", "GER40", "UK100"}


def asset_class(sym: str) -> str:
    return "crypto" if sym in CRYPTO else "index" if sym in INDICES else "commodity" if sym in ("XAUUSD", "XAGUSD", "USOIL") else "fx"


class NewsSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", env_prefix="TSYS_NEWS_", extra="ignore")

    enabled: bool = False                    # start.sh only starts the agent when true
    channels: str = "daytradingIG"           # public Telegram channels to read, comma separated (usernames)
    mode: Literal["demo", "live"] = "demo"   # demo = Demo Autonomous; live = Live Autonomous (needs live_confirm + all live locks)
    live_confirm: str = ""                   # must equal I-ACTIVATE-NEWS-AGENT-LIVE for live mode
    mt5_files_dir: str = ""                  # optional: MQL5/Files of the terminal this agent trades (defaults to the demo agents' one)
    poll_seconds: int = 20
    max_news_age_min: int = 15               # older posts are studied for learning but never traded

    # risk (fixed while running; the agent never changes these)
    risk_pct: float = 0.5                    # per trade, % of equity
    max_trades_per_day: int = 3
    max_open: int = 2                        # news-agent positions open at once
    max_per_instrument: int = 1
    instrument_cooldown_min: int = 60
    daily_loss_pct: float = 2.0              # news-agent losses today >= this % of equity -> suspended until tomorrow (UTC)
    max_drawdown_pct: float = 6.0            # news-agent total loss >= this % of equity -> suspended until you reset it
    max_spread_mult: float = 2.0
    ai_cap_usd: float = 5.0                  # monthly AI budget for this agent (separate from the others)

    # trade shape limits (the AI chooses inside these)
    min_rr: float = 1.5
    max_rr: float = 3.0
    min_sl_atr: float = 1.0
    max_sl_atr: float = 3.0
    max_hold_hours: float = 8.0
    min_confidence: float = 0.6

    @property
    def channel_list(self) -> list[str]:
        return [c.strip().lstrip("@").replace("https://t.me/", "").replace("t.me/", "").strip("/")
                for c in self.channels.split(",") if c.strip()]

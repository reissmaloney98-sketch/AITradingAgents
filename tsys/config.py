"""All settings in one place. Values come from environment variables or the .env file (never from code)."""
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", env_prefix="TSYS_", extra="ignore")

    redis_url: str = "redis://localhost:6379/0"
    db_url: str = f"sqlite:///{ROOT / 'data' / 'tsys.db'}"
    log_dir: Path = ROOT / "logs"
    log_level: str = "INFO"

    # Trading mode. Paper is the default. Live needs LIVE_TRADING=true AND a typed confirmation at start-up (Phase 7+).
    mode: Literal["paper", "live"] = "paper"
    live_trading: bool = False
    live_confirm: str = ""              # must equal I-UNDERSTAND-REAL-MONEY before any live account is traded

    stream_maxlen: int = Field(200_000, description="Approximate max messages kept per Redis stream")
    anthropic_api_key: str = ""
    ai_monthly_cap_usd: float = 5.0          # hard stop for AI spend per calendar month (also set a limit in the console)
    ai_review_required: bool = True          # True: no AI answer (cap/error) = trade rejected


def get_settings() -> Settings:
    return Settings()

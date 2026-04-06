"""Application settings loaded from environment variables."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings for the bot."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: Literal["dev", "prod"] = "dev"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    poll_interval_seconds: int = 300
    candidate_limit: int = 10

    openai_api_key: str | None = None
    openai_model: str = "gpt-5-mini"
    openai_timeout_seconds: float = 30.0

    kalshi_base_url: str = "https://api.elections.kalshi.com"
    kalshi_api_key_id: str | None = None
    kalshi_private_key_path: str | None = None
    kalshi_request_timeout_seconds: float = 15.0

    trading_mode: Literal["paper", "live"] = "paper"
    enable_live_trading: bool = False
    sqlite_path: str = "data/kalshi_bot.db"

    bankroll_cents: int = 100_000
    max_position_notional_pct: float = 0.02
    max_open_positions: int = 5
    min_edge_bps: int = 500
    daily_loss_limit_cents: int = 20_000
    min_confidence: float = 0.55
    stop_loss_bps: int = 2_500
    take_profit_bps: int = 4_000
    max_hold_minutes: int = 240

    market_min_volume: int = 100
    market_max_price_cents: int = 95

    @computed_field
    @property
    def is_live_trading_enabled(self) -> bool:
        """Return whether the bot is allowed to place live trades."""

        return self.trading_mode == "live" and self.enable_live_trading

    @computed_field
    @property
    def sqlite_file(self) -> Path:
        """Return the SQLite file path."""

        return Path(self.sqlite_path)

    @computed_field
    @property
    def kalshi_private_key_file(self) -> Path | None:
        """Return the Kalshi private key path if configured."""

        if not self.kalshi_private_key_path:
            return None
        return Path(self.kalshi_private_key_path)

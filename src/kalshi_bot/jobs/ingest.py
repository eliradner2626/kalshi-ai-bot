"""Market ingest job."""

from __future__ import annotations

from datetime import UTC, datetime

from kalshi_bot.clients.kalshi_client import KalshiClient
from kalshi_bot.config.settings import Settings
from kalshi_bot.data.market_store import MarketStore
from kalshi_bot.models.schemas import MarketSnapshot


class IngestJob:
    """Fetch markets from Kalshi, normalize them, and persist them."""

    def __init__(self, *, settings: Settings, kalshi_client: KalshiClient, market_store: MarketStore) -> None:
        self._settings = settings
        self._kalshi_client = kalshi_client
        self._market_store = market_store

    def run(self) -> list[MarketSnapshot]:
        """Fetch, normalize, and store current market snapshots."""

        raw_markets = self._kalshi_client.get_markets(limit=max(self._settings.candidate_limit * 50, 500))
        markets = [market for market in (self._normalize_market(item) for item in raw_markets) if market is not None]
        self._market_store.upsert_markets(markets)
        return markets

    def _normalize_market(self, payload: dict[str, object]) -> MarketSnapshot | None:
        ticker = str(payload.get("ticker") or payload.get("event_ticker") or "")
        title = str(payload.get("title") or "")
        if not ticker or not title:
            return None

        yes_price = self._coerce_price_cents(
            payload.get("yes_bid")
            or payload.get("yes_ask")
            or payload.get("yes_price")
            or payload.get("yes_bid_dollars")
            or payload.get("yes_ask_dollars")
            or payload.get("yes_price_dollars")
        )
        no_price = self._coerce_price_cents(
            payload.get("no_bid")
            or payload.get("no_ask")
            or payload.get("no_price")
            or payload.get("no_bid_dollars")
            or payload.get("no_ask_dollars")
            or payload.get("no_price_dollars")
        )
        if yes_price in {None, 0, 100} and no_price is not None and 1 <= no_price <= 99:
            yes_price = 100 - no_price
        if no_price in {None, 0, 100} and yes_price is not None and 1 <= yes_price <= 99:
            no_price = 100 - yes_price
        if yes_price is None or no_price is None:
            return None

        close_time = self._coerce_datetime(payload.get("expiration_time") or payload.get("close_time"))
        if close_time is None:
            return None

        volume = self._coerce_volume(payload.get("volume_fp") or payload.get("volume_24h_fp") or payload.get("volume"))
        status = self._normalize_status(payload.get("status"))
        can_trade = (
            volume >= self._settings.market_min_volume
            and (yes_price <= self._settings.market_max_price_cents or no_price <= self._settings.market_max_price_cents)
            and close_time >= datetime.now(UTC)
        )

        return MarketSnapshot(
            ticker=ticker,
            title=title,
            subtitle=self._string_or_none(payload.get("subtitle")),
            rules=self._string_or_none(payload.get("rules_primary") or payload.get("rules")),
            status=status,
            yes_price_cents=yes_price,
            no_price_cents=no_price,
            last_price_cents=self._coerce_price_cents(payload.get("last_price") or payload.get("last_price_dollars")),
            volume=volume,
            open_interest=int(payload.get("open_interest") or 0),
            close_time=close_time,
            result=self._normalize_result(payload.get("result")),
            can_trade=can_trade,
            raw=dict(payload),
        )

    @staticmethod
    def _coerce_price_cents(value: object) -> int | None:
        if value is None:
            return None
        numeric_value = float(value)
        numeric = int(round(numeric_value * 100)) if 0 <= numeric_value <= 1 else int(round(numeric_value))
        if 1 <= numeric <= 99:
            return numeric
        return None

    @staticmethod
    def _coerce_volume(value: object) -> int:
        if value is None:
            return 0
        return max(0, int(float(value)))

    @staticmethod
    def _coerce_datetime(value: object) -> datetime | None:
        if value is None:
            return None
        if isinstance(value, datetime):
            return value.astimezone(UTC)
        try:
            return datetime.fromisoformat(str(value).replace("Z", "+00:00")).astimezone(UTC)
        except ValueError:
            return None

    @staticmethod
    def _string_or_none(value: object) -> str | None:
        if value is None:
            return None
        text = str(value).strip()
        return text or None

    @staticmethod
    def _normalize_status(value: object) -> str:
        status = str(value or "open").lower()
        return "open" if status == "active" else status

    @classmethod
    def _normalize_result(cls, value: object) -> str | None:
        text = cls._string_or_none(value)
        if text is None:
            return None
        normalized = text.upper()
        return normalized if normalized in {"YES", "NO"} else None

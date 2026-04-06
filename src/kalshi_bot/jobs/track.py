"""Position tracking job."""

from __future__ import annotations

from kalshi_bot.clients.kalshi_client import KalshiClient
from kalshi_bot.config.settings import Settings
from kalshi_bot.data.market_store import MarketStore
from kalshi_bot.models.schemas import OrderRecord, PositionRecord, TradeLogRecord
from kalshi_bot.risk.exits import evaluate_exit
from kalshi_bot.utils.ids import new_id
from kalshi_bot.utils.time import utc_now


class TrackJob:
    """Track open positions and close them on deterministic exit rules."""

    def __init__(self, *, settings: Settings, kalshi_client: KalshiClient, market_store: MarketStore) -> None:
        self._settings = settings
        self._kalshi_client = kalshi_client
        self._market_store = market_store

    def run(self) -> list[PositionRecord]:
        """Review and update all open positions."""

        updated_positions: list[PositionRecord] = []
        for position in self._market_store.list_open_positions():
            market = self._market_store.get_market(position.ticker)
            if market is None:
                try:
                    live_market = self._kalshi_client.get_market(position.ticker)
                except Exception:
                    continue
                if position.side == "YES":
                    current_price = int(live_market.get("yes_bid") or live_market.get("yes_ask") or position.current_price_cents)
                else:
                    current_price = int(live_market.get("no_bid") or live_market.get("no_ask") or position.current_price_cents)
                result = live_market.get("result")
            else:
                current_price = market.yes_price_cents if position.side == "YES" else market.no_price_cents
                result = market.result

            position.current_price_cents = current_price
            exit_decision = evaluate_exit(position=position, current_price_cents=current_price, market_result=result)
            if exit_decision.should_exit:
                self._close_position(position, exit_price_cents=exit_decision.exit_price_cents or current_price, reason=exit_decision.reason)
            else:
                self._market_store.update_position(position)
            updated_positions.append(position)
        return updated_positions

    def _close_position(self, position: PositionRecord, *, exit_price_cents: int, reason: str) -> None:
        position.current_price_cents = exit_price_cents
        position.status = "CLOSED"
        position.closed_at = utc_now()
        position.realized_pnl_cents = (exit_price_cents - position.average_entry_price_cents) * position.contracts
        self._market_store.update_position(position)
        self._market_store.log_event(
            TradeLogRecord(
                log_id=new_id("log"),
                created_at=utc_now(),
                event_type="position_closed",
                ticker=position.ticker,
                details={"reason": reason, "realized_pnl_cents": position.realized_pnl_cents},
            )
        )
        if self._settings.is_live_trading_enabled:
            client_order_id = new_id("ord")
            payload = {
                "client_order_id": client_order_id,
                "ticker": position.ticker,
                "action": "sell",
                "side": position.side.lower(),
                "count": position.contracts,
                "type": "limit",
                "yes_price": exit_price_cents if position.side == "YES" else None,
                "no_price": exit_price_cents if position.side == "NO" else None,
            }
            raw_order = self._kalshi_client.place_order({k: v for k, v in payload.items() if v is not None})
            self._market_store.save_order(
                OrderRecord(
                    order_id=str(raw_order.get("order_id") or raw_order.get("id") or client_order_id),
                    client_order_id=client_order_id,
                    ticker=position.ticker,
                    action="SELL",
                    side=position.side,
                    count=position.contracts,
                    limit_price_cents=exit_price_cents,
                    status=str(raw_order.get("status") or "submitted"),
                    fill_price_cents=raw_order.get("price") or exit_price_cents,
                    mode="live",
                    created_at=utc_now(),
                    raw=raw_order | {"reason": reason},
                )
            )

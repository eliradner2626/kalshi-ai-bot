"""Execution job for paper and live order placement."""

from __future__ import annotations

from kalshi_bot.clients.kalshi_client import KalshiClient
from kalshi_bot.config.settings import Settings
from kalshi_bot.data.market_store import MarketStore
from kalshi_bot.models.schemas import OrderRecord, OrderRequest, PipelineDecision, PositionRecord, TradeLogRecord
from kalshi_bot.risk.exits import build_position_risk_levels
from kalshi_bot.utils.ids import new_id
from kalshi_bot.utils.time import utc_now


class ExecuteJob:
    """Execute approved BUY decisions."""

    def __init__(self, *, settings: Settings, kalshi_client: KalshiClient, market_store: MarketStore) -> None:
        self._settings = settings
        self._kalshi_client = kalshi_client
        self._market_store = market_store

    def run(self, decisions: list[PipelineDecision]) -> list[OrderRecord]:
        """Execute all approved decisions and open positions for filled orders."""

        orders: list[OrderRecord] = []
        for decision in decisions:
            if decision.final_action != "BUY":
                self._market_store.log_event(
                    TradeLogRecord(
                        log_id=new_id("log"),
                        created_at=utc_now(),
                        event_type="decision_skip",
                        ticker=decision.market.ticker,
                        details={"reasons": decision.deterministic_check.reasons},
                    )
                )
                continue

            order_request = OrderRequest(
                client_order_id=new_id("ord"),
                ticker=decision.market.ticker,
                action="BUY",
                side=decision.trader_decision.side,
                count=decision.deterministic_check.target_contracts,
                limit_price_cents=decision.trader_decision.limit_price_cents,
                is_live=self._settings.is_live_trading_enabled,
            )
            order = self._place_order(order_request)
            self._market_store.save_order(order)
            orders.append(order)

            if order.status in {"filled", "simulated_filled"}:
                stop_loss, take_profit, max_hold_at = build_position_risk_levels(
                    entry_price_cents=order.fill_price_cents or order.limit_price_cents,
                    opened_at=order.created_at,
                    settings=self._settings,
                )
                self._market_store.create_position(
                    PositionRecord(
                        position_id=new_id("pos"),
                        ticker=order.ticker,
                        side=order.side,
                        contracts=order.count,
                        average_entry_price_cents=order.fill_price_cents or order.limit_price_cents,
                        current_price_cents=order.fill_price_cents or order.limit_price_cents,
                        status="OPEN",
                        opened_at=order.created_at,
                        stop_loss_price_cents=stop_loss,
                        take_profit_price_cents=take_profit,
                        max_hold_at=max_hold_at,
                        metadata={"mode": order.mode},
                    )
                )
        return orders

    def _place_order(self, request: OrderRequest) -> OrderRecord:
        created_at = utc_now()
        if request.is_live:
            payload = {
                "client_order_id": request.client_order_id,
                "ticker": request.ticker,
                "action": request.action.lower(),
                "side": request.side.lower(),
                "count": request.count,
                "type": "limit",
                "yes_price": request.limit_price_cents if request.side == "YES" else None,
                "no_price": request.limit_price_cents if request.side == "NO" else None,
            }
            raw_order = self._kalshi_client.place_order({k: v for k, v in payload.items() if v is not None})
            return OrderRecord(
                order_id=str(raw_order.get("order_id") or raw_order.get("id") or request.client_order_id),
                client_order_id=request.client_order_id,
                ticker=request.ticker,
                action=request.action,
                side=request.side,
                count=request.count,
                limit_price_cents=request.limit_price_cents,
                status=str(raw_order.get("status") or "submitted"),
                fill_price_cents=raw_order.get("price"),
                mode="live",
                created_at=created_at,
                raw=raw_order,
            )

        return OrderRecord(
            order_id=f"paper-{request.client_order_id}",
            client_order_id=request.client_order_id,
            ticker=request.ticker,
            action=request.action,
            side=request.side,
            count=request.count,
            limit_price_cents=request.limit_price_cents,
            status="simulated_filled",
            fill_price_cents=request.limit_price_cents,
            mode="paper",
            created_at=created_at,
            raw={"simulated": True},
        )

"""Deterministic exit rules."""

from __future__ import annotations

from datetime import datetime, timedelta

from kalshi_bot.config.settings import Settings
from kalshi_bot.models.schemas import ExitDecision, PositionRecord
from kalshi_bot.utils.time import utc_now


def build_position_risk_levels(*, entry_price_cents: int, opened_at: datetime, settings: Settings) -> tuple[int, int, datetime]:
    """Create stop-loss, take-profit, and max-hold values for a new position."""

    stop_loss_delta = max(1, int(round(entry_price_cents * settings.stop_loss_bps / 10_000)))
    take_profit_delta = max(1, int(round(entry_price_cents * settings.take_profit_bps / 10_000)))
    stop_loss = max(1, entry_price_cents - stop_loss_delta)
    take_profit = min(99, entry_price_cents + take_profit_delta)
    max_hold_at = opened_at + timedelta(minutes=settings.max_hold_minutes)
    return stop_loss, take_profit, max_hold_at


def evaluate_exit(*, position: PositionRecord, current_price_cents: int, market_result: str | None) -> ExitDecision:
    """Evaluate stop-loss, take-profit, max-hold, and resolution exits."""

    if market_result == position.side:
        return ExitDecision(should_exit=True, reason="market_resolved_in_favor", exit_price_cents=99)
    if market_result is not None and market_result != position.side:
        return ExitDecision(should_exit=True, reason="market_resolved_against_position", exit_price_cents=1)
    if position.stop_loss_price_cents is not None and current_price_cents <= position.stop_loss_price_cents:
        return ExitDecision(should_exit=True, reason="stop_loss", exit_price_cents=current_price_cents)
    if position.take_profit_price_cents is not None and current_price_cents >= position.take_profit_price_cents:
        return ExitDecision(should_exit=True, reason="take_profit", exit_price_cents=current_price_cents)
    if position.max_hold_at is not None and utc_now() >= position.max_hold_at:
        return ExitDecision(should_exit=True, reason="max_hold_time", exit_price_cents=current_price_cents)
    return ExitDecision(should_exit=False, reason="hold")

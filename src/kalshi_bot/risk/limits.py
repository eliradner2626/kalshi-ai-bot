"""Deterministic entry checks applied after model outputs."""

from __future__ import annotations

from kalshi_bot.config.settings import Settings
from kalshi_bot.models.schemas import (
    AccountSnapshot,
    DeterministicRiskCheck,
    ForecastResult,
    MarketSnapshot,
    RiskAssessment,
    TraderDecision,
)
from kalshi_bot.risk.sizing import compute_contracts, implied_edge_bps, target_notional_cents


def evaluate_entry_limits(
    *,
    settings: Settings,
    market: MarketSnapshot,
    forecast: ForecastResult,
    risk: RiskAssessment,
    trader: TraderDecision,
    account: AccountSnapshot,
    open_positions: int,
    has_open_position: bool,
    daily_realized_pnl_cents: int,
) -> DeterministicRiskCheck:
    """Apply hard risk constraints before any order is placed."""

    reasons: list[str] = []
    entry_price = market.yes_price_cents if trader.side == "YES" else market.no_price_cents
    edge_bps = implied_edge_bps(
        forecast_probability_yes=forecast.probability_yes,
        side=trader.side,
        entry_price_cents=entry_price,
    )
    notional_cents = target_notional_cents(
        account.available_cash_cents,
        settings.max_position_notional_pct,
        risk.recommended_size_pct,
    )
    contracts = compute_contracts(notional_cents=notional_cents, price_cents=trader.limit_price_cents)

    if trader.action != "BUY":
        reasons.append("Trader agent did not recommend BUY.")
    if not risk.should_trade:
        reasons.append("Risk manager marked trade as unsafe.")
    if forecast.confidence < settings.min_confidence or trader.confidence < settings.min_confidence:
        reasons.append("Model confidence below threshold.")
    if edge_bps < settings.min_edge_bps:
        reasons.append("Implied edge below threshold.")
    if open_positions >= settings.max_open_positions:
        reasons.append("Maximum open positions reached.")
    if has_open_position:
        reasons.append("Open position already exists for market.")
    if daily_realized_pnl_cents <= -settings.daily_loss_limit_cents:
        reasons.append("Daily loss limit reached.")
    if contracts < 1:
        reasons.append("Position size rounded to zero contracts.")

    return DeterministicRiskCheck(
        approved=not reasons,
        reasons=reasons,
        edge_bps=edge_bps,
        target_contracts=max(contracts, 0),
        target_notional_cents=max(notional_cents, 0),
    )

"""Sizing helpers for binary market positions."""

from __future__ import annotations


def implied_edge_bps(*, forecast_probability_yes: float, side: str, entry_price_cents: int) -> int:
    """Return edge in basis points between forecast and market-implied price."""

    market_probability = entry_price_cents / 100.0
    forecast_probability = forecast_probability_yes if side == "YES" else 1.0 - forecast_probability_yes
    return int(round((forecast_probability - market_probability) * 10_000))


def target_notional_cents(available_cash_cents: int, max_position_pct: float, recommended_size_pct: float) -> int:
    """Return notional exposure for the proposed trade."""

    capped_pct = min(max_position_pct, recommended_size_pct, 1.0)
    return int(available_cash_cents * max(capped_pct, 0.0))


def compute_contracts(*, notional_cents: int, price_cents: int) -> int:
    """Return how many contracts fit within a notional budget."""

    if price_cents <= 0:
        return 0
    return notional_cents // price_cents

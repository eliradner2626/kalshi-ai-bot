"""Probability forecasting agent."""

from __future__ import annotations

from kalshi_bot.agents.base import BaseAgent
from kalshi_bot.models.schemas import ForecastResult, MarketSnapshot


class ForecasterAgent(BaseAgent[MarketSnapshot, ForecastResult]):
    """Estimate the true YES probability for a market."""

    @property
    def output_model(self) -> type[ForecastResult]:
        return ForecastResult

    @property
    def system_prompt(self) -> str:
        return (
            "You are a careful probability forecaster for binary prediction markets. "
            "Return only valid JSON. Be concise, concrete, and calibrated."
        )

    def build_user_prompt(self, market: MarketSnapshot) -> str:
        return f"""
Estimate the true probability that this market resolves YES.

Rules:
- probability_yes must be between 0 and 1
- confidence must be between 0 and 1
- reasoning should stay concise

Market:
- ticker: {market.ticker}
- title: {market.title}
- subtitle: {market.subtitle or ""}
- rules: {market.rules or ""}
- yes_price: {market.yes_price_cents}
- no_price: {market.no_price_cents}
- volume: {market.volume}
- close_time: {market.close_time.isoformat()}
        """.strip()

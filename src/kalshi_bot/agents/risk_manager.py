"""Risk review agent."""

from __future__ import annotations

from pydantic import BaseModel

from kalshi_bot.agents.base import BaseAgent
from kalshi_bot.models.schemas import ForecastResult, MarketSnapshot, RiskAssessment


class RiskInput(BaseModel):
    """Input payload for the risk manager."""

    market: MarketSnapshot
    forecast: ForecastResult
    max_position_pct: float
    account_mode: str


class RiskManagerAgent(BaseAgent[RiskInput, RiskAssessment]):
    """Translate the forecast into a conservative risk view."""

    @property
    def output_model(self) -> type[RiskAssessment]:
        return RiskAssessment

    @property
    def system_prompt(self) -> str:
        return (
            "You are a conservative quantitative risk manager for a binary trading bot. "
            "Return only valid JSON. Prefer should_trade=false when uncertain."
        )

    def build_user_prompt(self, payload: RiskInput) -> str:
        market = payload.market
        forecast = payload.forecast
        return f"""
Review this possible binary market trade.

Rules:
- risk_score is 0 to 1 where 1 is highest risk
- recommended_size_pct is 0 to 1
- be conservative
- if the edge is weak or uncertainty is high, should_trade should be false

Inputs:
- forecast_probability_yes: {forecast.probability_yes}
- forecast_confidence: {forecast.confidence}
- market_yes_price: {market.yes_price_cents}
- market_no_price: {market.no_price_cents}
- max_position_pct: {payload.max_position_pct}
- account_mode: {payload.account_mode}
        """.strip()

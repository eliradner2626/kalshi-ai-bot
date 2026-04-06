"""Final trade-decision agent."""

from __future__ import annotations

from pydantic import BaseModel

from kalshi_bot.agents.base import BaseAgent
from kalshi_bot.models.schemas import ForecastResult, MarketSnapshot, RiskAssessment, TraderDecision


class TraderInput(BaseModel):
    """Input payload for the trader agent."""

    market: MarketSnapshot
    forecast: ForecastResult
    risk: RiskAssessment


class TraderAgent(BaseAgent[TraderInput, TraderDecision]):
    """Produce a BUY or SKIP recommendation with side and limit price."""

    @property
    def output_model(self) -> type[TraderDecision]:
        return TraderDecision

    @property
    def system_prompt(self) -> str:
        return (
            "You are the final decision layer for a binary trading bot. "
            "Return only valid JSON. Choose BUY only with a clear edge."
        )

    def build_user_prompt(self, payload: TraderInput) -> str:
        market = payload.market
        forecast = payload.forecast
        risk = payload.risk
        return f"""
Decide whether to BUY or SKIP this market.

Rules:
- choose BUY only if there is a clear edge
- choose SKIP when uncertain
- limit_price_cents must be between 1 and 99
- confidence must be between 0 and 1

Inputs:
- forecast_probability_yes: {forecast.probability_yes}
- forecast_confidence: {forecast.confidence}
- risk_should_trade: {risk.should_trade}
- risk_score: {risk.risk_score}
- risk_recommended_size_pct: {risk.recommended_size_pct}
- market_yes_price: {market.yes_price_cents}
- market_no_price: {market.no_price_cents}
        """.strip()

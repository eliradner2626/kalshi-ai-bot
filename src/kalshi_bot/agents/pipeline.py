"""Agent pipeline orchestration."""

from __future__ import annotations

from datetime import UTC, datetime

from kalshi_bot.agents.forecaster import ForecasterAgent
from kalshi_bot.agents.risk_manager import RiskInput, RiskManagerAgent
from kalshi_bot.agents.trader import TraderAgent, TraderInput
from kalshi_bot.config.settings import Settings
from kalshi_bot.models.schemas import AccountSnapshot, MarketSnapshot, PipelineDecision
from kalshi_bot.risk.limits import evaluate_entry_limits


class AgentPipeline:
    """Run the full forecast -> risk -> trader -> deterministic-check pipeline."""

    def __init__(
        self,
        *,
        settings: Settings,
        forecaster: ForecasterAgent,
        risk_manager: RiskManagerAgent,
        trader: TraderAgent,
    ) -> None:
        self._settings = settings
        self._forecaster = forecaster
        self._risk_manager = risk_manager
        self._trader = trader

    def run(
        self,
        market: MarketSnapshot,
        account: AccountSnapshot,
        *,
        open_positions: int,
        has_position: bool,
        daily_realized_pnl_cents: int,
    ) -> PipelineDecision:
        """Run the full agent stack and apply deterministic controls."""

        forecast = self._forecaster.run(market)
        risk = self._risk_manager.run(
            RiskInput(
                market=market,
                forecast=forecast,
                max_position_pct=self._settings.max_position_notional_pct,
                account_mode=account.mode,
            )
        )
        trader = self._trader.run(TraderInput(market=market, forecast=forecast, risk=risk))
        deterministic = evaluate_entry_limits(
            settings=self._settings,
            market=market,
            forecast=forecast,
            risk=risk,
            trader=trader,
            account=account,
            open_positions=open_positions,
            has_open_position=has_position,
            daily_realized_pnl_cents=daily_realized_pnl_cents,
        )
        return PipelineDecision(
            market=market,
            forecast=forecast,
            risk_assessment=risk,
            trader_decision=trader,
            deterministic_check=deterministic,
            final_action="BUY" if trader.action == "BUY" and deterministic.approved else "SKIP",
            generated_at=datetime.now(UTC),
        )

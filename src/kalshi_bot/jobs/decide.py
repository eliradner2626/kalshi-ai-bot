"""Decision job."""

from __future__ import annotations

from kalshi_bot.agents.pipeline import AgentPipeline
from kalshi_bot.config.settings import Settings
from kalshi_bot.data.market_store import MarketStore
from kalshi_bot.models.schemas import AccountSnapshot, AnalysisRecord, PipelineDecision
from kalshi_bot.utils.ids import new_id
from kalshi_bot.utils.time import utc_now


class DecideJob:
    """Run the agent pipeline over candidate markets."""

    def __init__(self, *, settings: Settings, market_store: MarketStore, pipeline: AgentPipeline) -> None:
        self._settings = settings
        self._market_store = market_store
        self._pipeline = pipeline

    def run(self, account: AccountSnapshot) -> list[PipelineDecision]:
        """Run decisions for the current candidate set and persist all analyses."""

        markets = self._market_store.list_candidate_markets(limit=self._settings.candidate_limit)
        open_positions = self._market_store.count_open_positions()
        daily_realized_pnl_cents = self._market_store.daily_realized_pnl_cents()

        decisions: list[PipelineDecision] = []
        for market in markets:
            decision = self._pipeline.run(
                market,
                account,
                open_positions=open_positions,
                has_position=self._market_store.has_open_position(market.ticker),
                daily_realized_pnl_cents=daily_realized_pnl_cents,
            )
            decisions.append(decision)
            self._market_store.save_analysis(
                AnalysisRecord(
                    analysis_id=new_id("analysis"),
                    ticker=market.ticker,
                    created_at=utc_now(),
                    final_action=decision.final_action,
                    payload=decision.model_dump(mode="json"),
                )
            )
        return decisions

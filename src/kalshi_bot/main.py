"""Main entry point for the Kalshi bot."""

from __future__ import annotations

import argparse
import logging
import time

from kalshi_bot.agents.forecaster import ForecasterAgent
from kalshi_bot.agents.pipeline import AgentPipeline
from kalshi_bot.agents.risk_manager import RiskManagerAgent
from kalshi_bot.agents.trader import TraderAgent
from kalshi_bot.clients.kalshi_client import KalshiClient
from kalshi_bot.clients.openai_client import OpenAIClient
from kalshi_bot.config.settings import Settings
from kalshi_bot.data.market_store import MarketStore
from kalshi_bot.jobs.decide import DecideJob
from kalshi_bot.jobs.execute import ExecuteJob
from kalshi_bot.jobs.ingest import IngestJob
from kalshi_bot.jobs.track import TrackJob
from kalshi_bot.models.schemas import AccountSnapshot, BalanceResponse
from kalshi_bot.utils.logging import configure_logging

logger = logging.getLogger(__name__)


def build_runtime(settings: Settings) -> tuple[KalshiClient, IngestJob, DecideJob, ExecuteJob, TrackJob]:
    """Construct the application runtime graph."""

    kalshi_client = KalshiClient(settings)
    openai_client = OpenAIClient(settings)
    market_store = MarketStore(settings.sqlite_file)

    pipeline = AgentPipeline(
        settings=settings,
        forecaster=ForecasterAgent(openai_client),
        risk_manager=RiskManagerAgent(openai_client),
        trader=TraderAgent(openai_client),
    )

    ingest_job = IngestJob(settings=settings, kalshi_client=kalshi_client, market_store=market_store)
    decide_job = DecideJob(settings=settings, market_store=market_store, pipeline=pipeline)
    execute_job = ExecuteJob(settings=settings, kalshi_client=kalshi_client, market_store=market_store)
    track_job = TrackJob(settings=settings, kalshi_client=kalshi_client, market_store=market_store)
    return kalshi_client, ingest_job, decide_job, execute_job, track_job


def account_snapshot(settings: Settings, kalshi_client: KalshiClient) -> AccountSnapshot:
    """Build an account snapshot for decision and sizing logic."""

    if settings.is_live_trading_enabled:
        raw_balance = kalshi_client.get_balance()
        balance = BalanceResponse(balance_cents=raw_balance.get("balance") or raw_balance.get("cash_balance") or 0)
        return AccountSnapshot(available_cash_cents=balance.balance_cents, mode="live")
    return AccountSnapshot(available_cash_cents=settings.bankroll_cents, mode="paper")


def run_cycle(settings: Settings) -> None:
    """Run a single ingest-decide-execute-track cycle."""

    kalshi_client, ingest_job, decide_job, execute_job, track_job = build_runtime(settings)
    try:
        ingested = ingest_job.run()
        logger.info("Ingested %s markets", len(ingested))
        account = account_snapshot(settings, kalshi_client)
        decisions = decide_job.run(account)
        logger.info("Produced %s decisions", len(decisions))
        executed = execute_job.run(decisions)
        logger.info("Executed %s orders", len(executed))
        tracked = track_job.run()
        logger.info("Tracked %s positions", len(tracked))
    finally:
        kalshi_client.close()


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""

    parser = argparse.ArgumentParser(description="Minimal production-minded Kalshi trading bot")
    parser.add_argument("--once", action="store_true", help="Run a single cycle and exit")
    return parser.parse_args()


def main() -> None:
    """CLI entrypoint."""

    settings = Settings()
    configure_logging(settings.log_level)
    args = parse_args()

    if args.once:
        run_cycle(settings)
        return

    while True:
        run_cycle(settings)
        time.sleep(settings.poll_interval_seconds)


if __name__ == "__main__":
    main()

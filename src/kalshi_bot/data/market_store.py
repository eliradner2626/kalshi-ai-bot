"""SQLite-backed persistence for markets, analyses, orders, and positions."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Iterator

from kalshi_bot.models.schemas import AnalysisRecord, MarketSnapshot, OrderRecord, PositionRecord, TradeLogRecord


class MarketStore:
    """Simple SQLite repository with schema bootstrap on startup."""

    def __init__(self, db_path: Path) -> None:
        self._db_path = db_path
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS markets (
                    ticker TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    subtitle TEXT,
                    rules TEXT,
                    status TEXT NOT NULL,
                    yes_price_cents INTEGER NOT NULL,
                    no_price_cents INTEGER NOT NULL,
                    last_price_cents INTEGER,
                    volume INTEGER NOT NULL,
                    open_interest INTEGER NOT NULL,
                    close_time TEXT NOT NULL,
                    result TEXT,
                    can_trade INTEGER NOT NULL,
                    raw_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS analyses (
                    analysis_id TEXT PRIMARY KEY,
                    ticker TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    final_action TEXT NOT NULL,
                    payload_json TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS positions (
                    position_id TEXT PRIMARY KEY,
                    ticker TEXT NOT NULL,
                    side TEXT NOT NULL,
                    contracts INTEGER NOT NULL,
                    average_entry_price_cents INTEGER NOT NULL,
                    current_price_cents INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    opened_at TEXT NOT NULL,
                    closed_at TEXT,
                    realized_pnl_cents INTEGER NOT NULL,
                    stop_loss_price_cents INTEGER,
                    take_profit_price_cents INTEGER,
                    max_hold_at TEXT,
                    metadata_json TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS orders (
                    order_id TEXT PRIMARY KEY,
                    client_order_id TEXT NOT NULL UNIQUE,
                    ticker TEXT NOT NULL,
                    action TEXT NOT NULL,
                    side TEXT NOT NULL,
                    count INTEGER NOT NULL,
                    limit_price_cents INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    fill_price_cents INTEGER,
                    mode TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    raw_json TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS trade_logs (
                    log_id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    ticker TEXT,
                    details_json TEXT NOT NULL
                );
                """
            )

    def upsert_markets(self, markets: list[MarketSnapshot]) -> None:
        """Insert or update normalized market snapshots."""

        updated_at = datetime.now(UTC).isoformat()
        with self._connect() as conn:
            conn.executemany(
                """
                INSERT INTO markets (
                    ticker, title, subtitle, rules, status, yes_price_cents, no_price_cents,
                    last_price_cents, volume, open_interest, close_time, result, can_trade,
                    raw_json, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(ticker) DO UPDATE SET
                    title=excluded.title,
                    subtitle=excluded.subtitle,
                    rules=excluded.rules,
                    status=excluded.status,
                    yes_price_cents=excluded.yes_price_cents,
                    no_price_cents=excluded.no_price_cents,
                    last_price_cents=excluded.last_price_cents,
                    volume=excluded.volume,
                    open_interest=excluded.open_interest,
                    close_time=excluded.close_time,
                    result=excluded.result,
                    can_trade=excluded.can_trade,
                    raw_json=excluded.raw_json,
                    updated_at=excluded.updated_at
                """,
                [
                    (
                        market.ticker,
                        market.title,
                        market.subtitle,
                        market.rules,
                        market.status,
                        market.yes_price_cents,
                        market.no_price_cents,
                        market.last_price_cents,
                        market.volume,
                        market.open_interest,
                        market.close_time.isoformat(),
                        market.result,
                        int(market.can_trade),
                        json.dumps(market.raw),
                        updated_at,
                    )
                    for market in markets
                ],
            )

    def list_candidate_markets(self, *, limit: int) -> list[MarketSnapshot]:
        """Return open, tradeable markets sorted by liquidity then urgency."""

        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT *
                FROM markets
                WHERE can_trade = 1 AND status = 'open'
                ORDER BY volume DESC, close_time ASC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [self._row_to_market(row) for row in rows]

    def get_market(self, ticker: str) -> MarketSnapshot | None:
        """Fetch a market from local storage."""

        with self._connect() as conn:
            row = conn.execute("SELECT * FROM markets WHERE ticker = ?", (ticker,)).fetchone()
        return self._row_to_market(row) if row else None

    def save_analysis(self, record: AnalysisRecord) -> None:
        """Persist a pipeline analysis result."""

        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO analyses (analysis_id, ticker, created_at, final_action, payload_json)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    record.analysis_id,
                    record.ticker,
                    record.created_at.isoformat(),
                    record.final_action,
                    json.dumps(record.payload),
                ),
            )

    def save_order(self, order: OrderRecord) -> None:
        """Persist an order record."""

        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO orders (
                    order_id, client_order_id, ticker, action, side, count, limit_price_cents,
                    status, fill_price_cents, mode, created_at, raw_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    order.order_id,
                    order.client_order_id,
                    order.ticker,
                    order.action,
                    order.side,
                    order.count,
                    order.limit_price_cents,
                    order.status,
                    order.fill_price_cents,
                    order.mode,
                    order.created_at.isoformat(),
                    json.dumps(order.raw),
                ),
            )

    def create_position(self, position: PositionRecord) -> None:
        """Persist a new position."""

        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO positions (
                    position_id, ticker, side, contracts, average_entry_price_cents,
                    current_price_cents, status, opened_at, closed_at, realized_pnl_cents,
                    stop_loss_price_cents, take_profit_price_cents, max_hold_at, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    position.position_id,
                    position.ticker,
                    position.side,
                    position.contracts,
                    position.average_entry_price_cents,
                    position.current_price_cents,
                    position.status,
                    position.opened_at.isoformat(),
                    position.closed_at.isoformat() if position.closed_at else None,
                    position.realized_pnl_cents,
                    position.stop_loss_price_cents,
                    position.take_profit_price_cents,
                    position.max_hold_at.isoformat() if position.max_hold_at else None,
                    json.dumps(position.metadata),
                ),
            )

    def update_position(self, position: PositionRecord) -> None:
        """Update an existing position."""

        with self._connect() as conn:
            conn.execute(
                """
                UPDATE positions
                SET current_price_cents = ?,
                    status = ?,
                    closed_at = ?,
                    realized_pnl_cents = ?,
                    stop_loss_price_cents = ?,
                    take_profit_price_cents = ?,
                    max_hold_at = ?,
                    metadata_json = ?
                WHERE position_id = ?
                """,
                (
                    position.current_price_cents,
                    position.status,
                    position.closed_at.isoformat() if position.closed_at else None,
                    position.realized_pnl_cents,
                    position.stop_loss_price_cents,
                    position.take_profit_price_cents,
                    position.max_hold_at.isoformat() if position.max_hold_at else None,
                    json.dumps(position.metadata),
                    position.position_id,
                ),
            )

    def list_open_positions(self) -> list[PositionRecord]:
        """Return all open positions."""

        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM positions WHERE status = 'OPEN' ORDER BY opened_at ASC").fetchall()
        return [self._row_to_position(row) for row in rows]

    def has_open_position(self, ticker: str) -> bool:
        """Return whether an open position already exists for a market."""

        with self._connect() as conn:
            row = conn.execute(
                "SELECT 1 FROM positions WHERE ticker = ? AND status = 'OPEN' LIMIT 1",
                (ticker,),
            ).fetchone()
        return row is not None

    def count_open_positions(self) -> int:
        """Return the number of open positions."""

        with self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS count FROM positions WHERE status = 'OPEN'").fetchone()
        return int(row["count"])

    def daily_realized_pnl_cents(self) -> int:
        """Return today's realized pnl in cents."""

        start_of_day = datetime.now(UTC).date().isoformat()
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT COALESCE(SUM(realized_pnl_cents), 0) AS pnl
                FROM positions
                WHERE status = 'CLOSED' AND substr(closed_at, 1, 10) = ?
                """,
                (start_of_day,),
            ).fetchone()
        return int(row["pnl"])

    def log_event(self, record: TradeLogRecord) -> None:
        """Persist an audit event."""

        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO trade_logs (log_id, created_at, event_type, ticker, details_json)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    record.log_id,
                    record.created_at.isoformat(),
                    record.event_type,
                    record.ticker,
                    json.dumps(record.details),
                ),
            )

    @staticmethod
    def _row_to_market(row: sqlite3.Row) -> MarketSnapshot:
        return MarketSnapshot.model_validate(
            {
                "ticker": row["ticker"],
                "title": row["title"],
                "subtitle": row["subtitle"],
                "rules": row["rules"],
                "status": row["status"],
                "yes_price_cents": row["yes_price_cents"],
                "no_price_cents": row["no_price_cents"],
                "last_price_cents": row["last_price_cents"],
                "volume": row["volume"],
                "open_interest": row["open_interest"],
                "close_time": row["close_time"],
                "result": row["result"],
                "can_trade": bool(row["can_trade"]),
                "raw": json.loads(row["raw_json"]),
            }
        )

    @staticmethod
    def _row_to_position(row: sqlite3.Row) -> PositionRecord:
        return PositionRecord.model_validate(
            {
                "position_id": row["position_id"],
                "ticker": row["ticker"],
                "side": row["side"],
                "contracts": row["contracts"],
                "average_entry_price_cents": row["average_entry_price_cents"],
                "current_price_cents": row["current_price_cents"],
                "status": row["status"],
                "opened_at": row["opened_at"],
                "closed_at": row["closed_at"],
                "realized_pnl_cents": row["realized_pnl_cents"],
                "stop_loss_price_cents": row["stop_loss_price_cents"],
                "take_profit_price_cents": row["take_profit_price_cents"],
                "max_hold_at": row["max_hold_at"],
                "metadata": json.loads(row["metadata_json"]),
            }
        )

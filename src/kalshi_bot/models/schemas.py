"""Pydantic models used throughout the trading bot."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


class MarketSnapshot(BaseModel):
    """Normalized representation of a Kalshi market."""

    ticker: str
    title: str
    subtitle: str | None = None
    rules: str | None = None
    status: str
    yes_price_cents: int = Field(ge=1, le=99)
    no_price_cents: int = Field(ge=1, le=99)
    last_price_cents: int | None = Field(default=None, ge=1, le=99)
    volume: int = Field(ge=0, default=0)
    open_interest: int = Field(ge=0, default=0)
    close_time: datetime
    result: Literal["YES", "NO"] | None = None
    can_trade: bool = True
    raw: dict[str, Any] = Field(default_factory=dict)


class ForecastResult(BaseModel):
    """Model output for probability forecasting."""

    probability_yes: float = Field(ge=0.0, le=1.0)
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: str = Field(min_length=1, max_length=1_000)
    key_factors: list[str] = Field(default_factory=list)


class RiskAssessment(BaseModel):
    """Model output for risk review."""

    should_trade: bool
    risk_score: float = Field(ge=0.0, le=1.0)
    recommended_size_pct: float = Field(ge=0.0, le=1.0)
    max_loss_fraction: float = Field(ge=0.0, le=1.0)
    reasoning: str = Field(min_length=1, max_length=1_000)


class TraderDecision(BaseModel):
    """Model output for final trade recommendation."""

    action: Literal["BUY", "SKIP"]
    side: Literal["YES", "NO"]
    limit_price_cents: int = Field(ge=1, le=99)
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: str = Field(min_length=1, max_length=1_000)


class DeterministicRiskCheck(BaseModel):
    """Deterministic post-model risk evaluation."""

    approved: bool
    reasons: list[str] = Field(default_factory=list)
    edge_bps: int
    target_contracts: int = Field(ge=0)
    target_notional_cents: int = Field(ge=0)


class PipelineDecision(BaseModel):
    """Aggregated decision from the full AI and risk pipeline."""

    market: MarketSnapshot
    forecast: ForecastResult
    risk_assessment: RiskAssessment
    trader_decision: TraderDecision
    deterministic_check: DeterministicRiskCheck
    final_action: Literal["BUY", "SKIP"]
    generated_at: datetime


class OrderRequest(BaseModel):
    """Internal order request."""

    client_order_id: str
    ticker: str
    action: Literal["BUY", "SELL"]
    side: Literal["YES", "NO"]
    count: int = Field(ge=1)
    limit_price_cents: int = Field(ge=1, le=99)
    is_live: bool = False


class OrderRecord(BaseModel):
    """Persisted order record."""

    order_id: str
    client_order_id: str
    ticker: str
    action: Literal["BUY", "SELL"]
    side: Literal["YES", "NO"]
    count: int = Field(ge=1)
    limit_price_cents: int = Field(ge=1, le=99)
    status: str
    fill_price_cents: int | None = Field(default=None, ge=1, le=99)
    mode: Literal["paper", "live"]
    created_at: datetime
    raw: dict[str, Any] = Field(default_factory=dict)


class PositionRecord(BaseModel):
    """Persisted position record."""

    position_id: str
    ticker: str
    side: Literal["YES", "NO"]
    contracts: int = Field(ge=1)
    average_entry_price_cents: int = Field(ge=1, le=99)
    current_price_cents: int = Field(ge=1, le=99)
    status: Literal["OPEN", "CLOSED"]
    opened_at: datetime
    closed_at: datetime | None = None
    realized_pnl_cents: int = 0
    stop_loss_price_cents: int | None = Field(default=None, ge=1, le=99)
    take_profit_price_cents: int | None = Field(default=None, ge=1, le=99)
    max_hold_at: datetime | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class AnalysisRecord(BaseModel):
    """Persisted analysis record."""

    analysis_id: str
    ticker: str
    created_at: datetime
    final_action: Literal["BUY", "SKIP"]
    payload: dict[str, Any]


class ExitDecision(BaseModel):
    """Deterministic exit evaluation."""

    should_exit: bool
    reason: str
    exit_price_cents: int | None = Field(default=None, ge=1, le=99)


class AccountSnapshot(BaseModel):
    """Simple account state used for sizing and risk checks."""

    available_cash_cents: int = Field(ge=0)
    mode: Literal["paper", "live"]


class TradeLogRecord(BaseModel):
    """Audit log entry."""

    log_id: str
    created_at: datetime
    event_type: str
    ticker: str | None = None
    details: dict[str, Any] = Field(default_factory=dict)


class BalanceResponse(BaseModel):
    """Normalized balance response."""

    balance_cents: int = Field(ge=0)

    @field_validator("balance_cents", mode="before")
    @classmethod
    def _coerce_int(cls, value: Any) -> int:
        if isinstance(value, str):
            return int(float(value))
        return int(value)

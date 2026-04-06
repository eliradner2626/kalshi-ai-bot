# Architecture

## Overview

This bot is a minimal production-style Kalshi trading system using only:

- Kalshi REST API
- OpenAI Responses API
- local persistence
- deterministic post-model risk controls

The runtime loop is:

1. ingest markets
2. select candidates
3. analyze candidate with AI
4. apply risk checks
5. execute paper/live order
6. track open positions
7. repeat

## Folder responsibilities

### src/kalshi_bot/config
Environment loading and application settings.

### src/kalshi_bot/clients
External API clients:
- Kalshi
- OpenAI

### src/kalshi_bot/models
Pydantic or dataclass schemas for:
- market snapshots
- decisions
- positions
- order requests
- tracked exits

### src/kalshi_bot/data
Persistence and repository layer.

### src/kalshi_bot/agents
Small AI reasoning components built around OpenAI.

### src/kalshi_bot/jobs
Top-level workflow stages:
- ingest
- decide
- execute
- track

### src/kalshi_bot/risk
Deterministic constraints:
- max position size
- daily loss cap
- max open positions
- entry edge threshold
- stop loss / take profit logic

### src/kalshi_bot/utils
Logging, ids, timestamps, small helpers.

## Decision philosophy

The model is advisory, not sovereign.

The LLM can:
- estimate probability
- summarize reasoning
- suggest trade side and price

The deterministic system must still decide:
- whether edge is sufficient
- whether risk limits allow the trade
- whether size is acceptable
- whether live trading is enabled

## Minimal agent pipeline

We keep three lightweight agents:

### Forecaster
Input:
- market title
- rules
- prices
- volume
- expiry

Output:
- estimated YES probability
- confidence
- reasoning

### Risk Manager
Input:
- forecaster output
- current market price
- account/risk settings

Output:
- risk_score
- recommended_size_pct
- should_trade
- rationale

### Trader
Input:
- forecaster output
- risk output
- current market prices

Output:
- BUY or SKIP
- YES or NO
- limit_price_cents
- final confidence
- final reasoning

## Persistence tables

Recommended initial tables:

- markets
- analyses
- positions
- orders
- trade_logs

## Execution modes

Two modes:

### paper
- default
- simulates fills conservatively
- records all positions

### live
- only enabled with explicit env flag
- uses signed Kalshi authenticated requests

## Exit logic

Start simple:
- stop loss
- take profit
- max hold duration
- market resolution

## Scope control

v1 should remain intentionally small.
If a feature does not directly support:
- better safety
- clearer code
- ability to place and track trades

it probably should not be added yet.
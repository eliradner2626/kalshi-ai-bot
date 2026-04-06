# AGENTS.md

This repository contains a minimal but production-minded Kalshi trading bot.

## Primary design goals

- Keep the architecture small and understandable.
- Use only:
  - Kalshi API
  - OpenAI API
  - local persistence (SQLite or lightweight file-backed storage)
- Prefer clarity over cleverness.
- Prefer strongly typed Python and explicit data models.
- Make all trade execution paths safe by default.
- Default to paper trading unless explicitly configured for live trading.

## Core architecture

The system follows a four-stage pipeline:

1. ingest
   - fetch market data from Kalshi
   - normalize into internal market models
   - filter obviously invalid/non-tradeable markets

2. decide
   - run a small multi-step AI workflow using only OpenAI
   - produce a structured trade decision
   - apply deterministic risk checks after the model output

3. execute
   - place paper or live orders
   - log all attempts and outcomes
   - ensure idempotency where possible

4. track
   - monitor open positions
   - apply stop-loss / take-profit / expiry logic
   - close and record completed trades

## Agent design

We still use "agents", but keep them minimal:

- ForecasterAgent
  - estimates true YES probability
- RiskManagerAgent
  - converts model output into position/risk constraints
- TraderAgent
  - produces final BUY / SKIP recommendation and limit price

These are not separate providers or separate orchestration frameworks.
They are just small, focused prompt-driven components built on top of a shared OpenAI client.

## Required engineering standards

- Python 3.11+
- Type hints everywhere
- Dataclasses or Pydantic models for structured data
- No giant files
- No business logic in random scripts
- Avoid hidden globals
- Clear separation between:
  - clients
  - agents
  - jobs
  - risk
  - storage

## Safety defaults

- live trading must be OFF by default
- every order must pass deterministic risk checks
- all prices should be normalized carefully
- all Kalshi auth/signing logic should be isolated in the Kalshi client
- log every decision, even SKIP decisions
- fail closed, not open

## Persistence

Use a lightweight local database for:
- markets
- analyses
- positions
- orders
- fills/trade logs

SQLite is acceptable for v1.

## Prompting rules

- all model outputs must be structured JSON
- validate every model response against strict schemas
- never trust raw model text directly
- after parsing model output, always run deterministic risk logic

## Non-goals for v1

Do not build:
- websocket streaming
- event bus
- multiple LLM providers
- multi-model ensemble voting
- portfolio optimizer
- dashboard UI
- market making
- arbitrage

Those can be added later if needed.

## Development sequence

Build in this order:

1. config + schemas
2. Kalshi client
3. OpenAI client
4. persistence layer
5. ingest job
6. simple agent pipeline
7. decide job
8. execute job
9. track job
10. main orchestration loop

## Definition of done for v1

A good v1 can:

- fetch markets
- filter candidates
- ask OpenAI for a structured decision
- apply deterministic risk rules
- place paper trades
- record positions
- track exits
- be understandable by a single developer in one sitting
# Implementation Plan

## Phase 1: foundation

- create package layout
- create settings loader
- define core schemas
- create logging setup
- create .env.example

## Phase 2: clients

- implement Kalshi REST client
- implement Kalshi auth signing
- implement OpenAI client
- add retries/timeouts/error handling

## Phase 3: persistence

- implement SQLite-backed market/order/position store
- create repository helpers
- ensure simple migrations or bootstrap init

## Phase 4: jobs

- ingest job
- decide job
- execute job
- track job

## Phase 5: agent pipeline

- BaseAgent
- ForecasterAgent
- RiskManagerAgent
- TraderAgent
- Pipeline orchestrator

## Phase 6: risk controls

- max open positions
- max per-position size
- min edge threshold
- daily loss cap
- paper-trading default

## Phase 7: orchestration

- main loop
- polling interval
- candidate selection
- logging
- graceful shutdown

## Phase 8: hardening

- idempotency checks
- analysis deduplication
- order logging
- validation of all model outputs
- safe handling of malformed API responses
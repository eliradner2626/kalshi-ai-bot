# Kalshi Bot

Minimal Kalshi trading bot with:

- Kalshi market data and order support
- OpenAI-based market analysis
- SQLite persistence for analyses, orders, and positions

At a high level the bot:

1. ingests markets from Kalshi
2. picks candidate markets
3. runs the AI decision pipeline
4. applies deterministic risk checks
5. executes paper or live trades
6. tracks open positions and exits

## Setup

1. Create and activate a Python 3.11+ virtual environment.
2. Install dependencies:

```bash
pip install -e .
```

3. Copy `.env.example` to `.env`.
4. Fill in `OPENAI_API_KEY`.
5. For paper trading, Kalshi read access is enough.
6. For live trading, also set `KALSHI_API_KEY_ID` and `KALSHI_PRIVATE_KEY_PATH`.

## Usage

Run one cycle:

```bash
python -m kalshi_bot.main --once
```

Or, if installed as a script:

```bash
kalshi-bot --once
```

Run continuously:

```bash
python -m kalshi_bot.main
```

Without `--once`, the bot keeps looping and sleeps for `POLL_INTERVAL_SECONDS` between cycles.

## Notes

- Default mode is paper trading.
- Live trading is only enabled when both `TRADING_MODE=live` and `ENABLE_LIVE_TRADING=true`.
- Detailed AI analyses are saved to the SQLite database rather than printed to the terminal.

# Zenith v3 Strategy Engine

This project implements the trading specification described in `docs/prd.md`.

## Components

- `trader/config.py`: strategy and risk parameters, plus Upbit key loader
- `trader/models.py`: candles, states, positions, and pending order models
- `trader/indicators.py`: EMA, ATR, BBWidth, VWAP, and slope helpers
- `trader/engine.py`: state-machine strategy engine
- `trader/pipeline.py`: 1m input pipeline
- `trader/app.py`: synthetic data simulation runner
- `trader/tests/`: indicator and engine unit tests

## Run

```bash
python -m unittest discover -s trader/tests -t . -p "test_*.py"
python -m trader.app --source upbit --market KRW-XRP --initial-equity 500000
python -m trader.app --source synthetic --minutes 400 --initial-equity 500000
```

Install websocket client for Upbit realtime feed:

```bash
pip install websocket-client
```

## Environment Variables

Do not hardcode API credentials. Use environment variables:

- `UPBIT_ACCESS_KEY`
- `UPBIT_SECRET_KEY`
- `SUPABASE_URL`
- `SUPABASE_SECRET_KEY` (server-side)
- `SUPABASE_TRADING_TABLE` (optional, default: `trading_events`)

The runtime auto-loads `.env` in the project root if present.

## Supabase Setup

1. Run SQL in `docs/supabase.sql` to create the `trading_events` table.
2. Ensure service role key is injected via environment variables.
3. Run simulation or live pipeline. Every 1m decision is persisted via PostgREST.

## VS Code One-Click Run

Use `.vscode/launch.json` compound target:

- `Full Stack: Frontend + Backend`

This launches:

- `npm run dev` in `web/`
- `python -m trader.app --source upbit --market KRW-XRP --initial-equity 500000` in project root

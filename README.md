# Zenith v2

Zenith v2 contains:

- Python trading bot MVP based on `docs/prd.md`
- React + Antd monitoring dashboard with `lightweight-charts`

## 1) Trading Bot (Python)

### Setup

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -e .[dev]
copy .env.example .env
```

### Run

```bash
zenith-bot
```

Single cycle:

```bash
zenith-bot --once
```

### API Server (for frontend)

```bash
zenith-api
```

Default: `http://127.0.0.1:8000`

### Supabase Persistence (trade results/events)

1. Run SQL in [docs/supabase-schema.sql](./docs/supabase-schema.sql)
2. Set Supabase values in `.env` (or keep them in `docs/api-key.md` as fallback)
3. Start bot and check startup log includes `supabase=True`

Stored tables:
- `bot_events`: strategy state/event logs
- `bot_trade_results`: closed trade outcomes

### Test

```bash
pytest -q
```

## 2) Frontend Dashboard (React + Antd + lightweight-charts)

See details in [frontend/README.md](./frontend/README.md).

Quick start:

```bash
cd frontend
copy .env.example .env
npm.cmd install
npm.cmd run dev
```

## Notes

- API keys were previously stored in `docs/api-key.md`; rotate and reissue them immediately.
- Run with `DRY_RUN=1` first before any live trading usage.
- Frontend optimization rules are documented in `docs/react-optimization-guidelines.md`.

# Zenith v2 Frontend

React + Antd dashboard for Zenith trading bot.

## Stack

- React 18 + TypeScript + Vite
- Ant Design 5
- lightweight-charts (required chart engine)

## Run

```bash
cd frontend
copy .env.example .env
npm.cmd install
npm.cmd run dev
```

Backend API server must be running:

```bash
cd ..
zenith-api
```

## Environment

- `VITE_USE_MOCK=false`: do not use local mock data
- `VITE_API_BASE_URL=http://localhost:8000`: backend API root
- `VITE_USE_UPBIT_CANDLE=true`: fetch chart candles directly from Upbit public API
- `VITE_UPBIT_MARKET=KRW-XRP`: market used for direct candle mode

## Planned backend endpoints

- `GET /api/bot/status`
- `GET /api/bot/positions`
- `GET /api/bot/events?limit=200`
- `GET /api/bot/candles?tf=1m&count=300`
- `GET /api/bot/levels`
- `GET /api/bot/settings`
- `PATCH /api/bot/settings`
- `GET /api/bot/performance/summary`
- `GET /api/bot/performance/trades?limit=100`
- `GET /api/bot/performance/equity-curve?count=300`

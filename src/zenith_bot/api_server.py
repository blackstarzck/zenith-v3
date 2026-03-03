from __future__ import annotations

import uvicorn
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from .api_runtime import BotRuntime
from .config import Settings

settings = Settings.from_env()
runtime = BotRuntime(settings)

app = FastAPI(title="Zenith Bot API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup() -> None:
    runtime.start()


@app.on_event("shutdown")
def on_shutdown() -> None:
    runtime.stop()


@app.get("/api/bot/status")
def get_status() -> dict:
    return runtime.get_status()


@app.get("/api/bot/positions")
def get_positions() -> list[dict]:
    return runtime.get_positions()


@app.get("/api/bot/events")
def get_events(limit: int = Query(default=200, ge=1, le=2000)) -> list[dict]:
    return runtime.get_events(limit=limit)


@app.get("/api/bot/candles")
def get_candles(
    tf: str = Query(default="1m", pattern="^(1m|5m|15m)$"),
    count: int = Query(default=300, ge=10, le=2000),
) -> list[dict]:
    try:
        return runtime.get_candles(timeframe=tf, count=count)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/bot/levels")
def get_levels() -> dict:
    return runtime.get_levels()


@app.get("/api/bot/settings")
def get_settings() -> dict:
    return runtime.get_settings()


@app.patch("/api/bot/settings")
def patch_settings(payload: dict) -> dict:
    return runtime.patch_settings(payload)


@app.get("/api/bot/performance/summary")
def get_performance_summary() -> dict:
    return runtime.get_performance_summary()


@app.get("/api/bot/performance/trades")
def get_performance_trades(limit: int = Query(default=100, ge=1, le=1000)) -> list[dict]:
    return runtime.get_closed_trades(limit=limit)


@app.get("/api/bot/performance/equity-curve")
def get_performance_equity_curve(count: int = Query(default=300, ge=10, le=2000)) -> list[dict]:
    return runtime.get_equity_curve(count=count)


def main() -> None:
    uvicorn.run("zenith_bot.api_server:app", host="127.0.0.1", port=8000, reload=False)


if __name__ == "__main__":
    main()

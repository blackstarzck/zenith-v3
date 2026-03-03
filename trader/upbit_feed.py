from __future__ import annotations

from datetime import UTC, datetime
import importlib
import json
import time
from typing import Any

from .localization import to_kst
from .models import Candle

WS_ENDPOINT = "wss://api.upbit.com/websocket/v1"


class UpbitCandleStream:
    market: str
    candle_type: str

    def __init__(self, market: str = "KRW-XRP", candle_type: str = "candle.1m"):
        self.market = market
        self.candle_type = candle_type

    def connect(self):
        try:
            websocket = importlib.import_module("websocket")
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError("Missing websocket-client package. Install with: pip install websocket-client") from exc

        ws = websocket.create_connection(WS_ENDPOINT, timeout=10)
        payload = [
            {"ticket": "zenith-paper"},
            {"type": self.candle_type, "codes": [self.market]},
        ]
        ws.send(json.dumps(payload))
        return ws

    def iter_candles(self):
        last_candle_ts: datetime | None = None

        while True:
            ws = self.connect()
            try:
                while True:
                    raw = ws.recv()
                    if isinstance(raw, bytes):
                        text = raw.decode("utf-8")
                    else:
                        text = raw

                    data = json.loads(text)
                    candle = self._to_candle(data)
                    if candle is None:
                        continue

                    if last_candle_ts == candle.ts_end:
                        continue

                    last_candle_ts = candle.ts_end
                    yield candle
            except Exception as exc:  # pragma: no cover
                print(f"경고: 업비트 웹소켓 연결이 끊어졌습니다: {exc}")
                time.sleep(1.0)
            finally:
                ws.close()

    @staticmethod
    def _to_candle(payload: dict[str, Any]) -> Candle | None:
        if "opening_price" not in payload:
            return None

        candle_utc = payload.get("candle_date_time_utc")
        if isinstance(candle_utc, str):
            ts_end = datetime.fromisoformat(candle_utc)
            if ts_end.tzinfo is None:
                ts_end = ts_end.replace(tzinfo=UTC)
        else:
            ts_ms = payload.get("timestamp")
            if not isinstance(ts_ms, (int, float)):
                return None
            ts_end = datetime.fromtimestamp(float(ts_ms) / 1000.0, tz=UTC)

        ts_end = to_kst(ts_end)

        try:
            return Candle(
                open=float(payload["opening_price"]),
                high=float(payload["high_price"]),
                low=float(payload["low_price"]),
                close=float(payload["trade_price"]),
                volume=float(payload["candle_acc_trade_volume"]),
                ts_end=ts_end,
            )
        except (KeyError, TypeError, ValueError):
            return None

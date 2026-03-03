from __future__ import annotations

import hashlib
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any, Optional
from urllib.parse import urlencode

import jwt
import requests

from .models import Candle

UPBIT_API_BASE = "https://api.upbit.com"


class UpbitPublicClient:
    def __init__(self, timeout_sec: int = 10):
        self._session = requests.Session()
        self._timeout = timeout_sec

    def get_1m_candles(self, market: str, count: int = 200) -> list[Candle]:
        resp = self._session.get(
            f"{UPBIT_API_BASE}/v1/candles/minutes/1",
            params={"market": market, "count": count},
            timeout=self._timeout,
        )
        resp.raise_for_status()
        data = resp.json()
        out: list[Candle] = []
        for row in reversed(data):
            dt = datetime.fromisoformat(row["candle_date_time_utc"]).replace(tzinfo=UTC)
            ts_end = dt + timedelta(minutes=1)
            out.append(
                Candle(
                    ts_end=ts_end,
                    open=float(row["opening_price"]),
                    high=float(row["high_price"]),
                    low=float(row["low_price"]),
                    close=float(row["trade_price"]),
                    volume=float(row["candle_acc_trade_volume"]),
                )
            )
        return out

    def get_orderbook_imbalance(self, market: str) -> Optional[float]:
        resp = self._session.get(
            f"{UPBIT_API_BASE}/v1/orderbook",
            params={"markets": market},
            timeout=self._timeout,
        )
        resp.raise_for_status()
        payload = resp.json()
        if not payload:
            return None
        row = payload[0]
        bid = float(row.get("total_bid_size", 0.0))
        ask = float(row.get("total_ask_size", 0.0))
        denom = bid + ask
        return bid / denom if denom > 0 else None


class UpbitPrivateClient:
    def __init__(self, access_key: str, secret_key: str, timeout_sec: int = 10):
        if not access_key or not secret_key:
            raise ValueError("UPBIT_ACCESS_KEY / UPBIT_SECRET_KEY are required for live mode")
        self.access_key = access_key
        self.secret_key = secret_key
        self._session = requests.Session()
        self._timeout = timeout_sec

    def _auth_headers(self, params: Optional[dict[str, Any]] = None) -> dict[str, str]:
        payload: dict[str, Any] = {
            "access_key": self.access_key,
            "nonce": str(uuid.uuid4()),
        }
        if params:
            query_str = urlencode(params, doseq=True)
            payload["query_hash"] = hashlib.sha512(query_str.encode("utf-8")).hexdigest()
            payload["query_hash_alg"] = "SHA512"
        token = jwt.encode(payload, self.secret_key, algorithm="HS256")
        return {"Authorization": f"Bearer {token}"}

    def place_limit_order(self, market: str, side: str, volume: float, price: float) -> dict[str, Any]:
        params = {
            "market": market,
            "side": side,
            "ord_type": "limit",
            "volume": f"{volume:.8f}",
            "price": f"{price:.8f}",
        }
        resp = self._session.post(
            f"{UPBIT_API_BASE}/v1/orders",
            params=params,
            headers=self._auth_headers(params),
            timeout=self._timeout,
        )
        resp.raise_for_status()
        return resp.json()

    def place_market_sell(self, market: str, volume: float) -> dict[str, Any]:
        params = {
            "market": market,
            "side": "ask",
            "ord_type": "market",
            "volume": f"{volume:.8f}",
        }
        resp = self._session.post(
            f"{UPBIT_API_BASE}/v1/orders",
            params=params,
            headers=self._auth_headers(params),
            timeout=self._timeout,
        )
        resp.raise_for_status()
        return resp.json()

    def get_order(self, order_id: str) -> dict[str, Any]:
        params = {"uuid": order_id}
        resp = self._session.get(
            f"{UPBIT_API_BASE}/v1/order",
            params=params,
            headers=self._auth_headers(params),
            timeout=self._timeout,
        )
        resp.raise_for_status()
        return resp.json()

    def cancel_order(self, order_id: str) -> dict[str, Any]:
        params = {"uuid": order_id}
        resp = self._session.delete(
            f"{UPBIT_API_BASE}/v1/order",
            params=params,
            headers=self._auth_headers(params),
            timeout=self._timeout,
        )
        resp.raise_for_status()
        return resp.json()

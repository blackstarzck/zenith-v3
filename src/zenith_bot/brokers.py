from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Protocol

from .models import Candle, OrderStatus
from .upbit_client import UpbitPrivateClient


class Broker(Protocol):
    def on_new_candle(self, candle: Candle) -> None: ...

    def place_limit_buy(self, market: str, price: float, qty: float) -> str: ...

    def place_market_sell(self, market: str, qty: float) -> OrderStatus: ...

    def cancel_order(self, order_id: str) -> None: ...

    def get_order_status(self, order_id: str) -> OrderStatus: ...


@dataclass(slots=True)
class _PaperOrder:
    order_id: str
    market: str
    side: str
    price: float
    qty: float
    state: str = "wait"
    filled_qty: float = 0.0
    avg_price: float | None = None


class PaperBroker(Broker):
    def __init__(self):
        self._orders: dict[str, _PaperOrder] = {}
        self._last_price: float | None = None

    def on_new_candle(self, candle: Candle) -> None:
        self._last_price = candle.close
        for order in self._orders.values():
            if order.state != "wait":
                continue
            if order.side == "bid" and candle.low <= order.price <= candle.high:
                order.state = "done"
                order.filled_qty = order.qty
                order.avg_price = order.price

    def place_limit_buy(self, market: str, price: float, qty: float) -> str:
        order_id = str(uuid.uuid4())
        self._orders[order_id] = _PaperOrder(
            order_id=order_id,
            market=market,
            side="bid",
            price=price,
            qty=qty,
        )
        return order_id

    def place_market_sell(self, market: str, qty: float) -> OrderStatus:
        price = self._last_price
        order_id = str(uuid.uuid4())
        return OrderStatus(
            order_id=order_id,
            state="done",
            filled_qty=qty,
            avg_price=price,
            raw={"market": market, "side": "ask", "ord_type": "market"},
        )

    def cancel_order(self, order_id: str) -> None:
        order = self._orders.get(order_id)
        if order and order.state == "wait":
            order.state = "cancel"

    def get_order_status(self, order_id: str) -> OrderStatus:
        order = self._orders.get(order_id)
        if not order:
            return OrderStatus(order_id=order_id, state="cancel", filled_qty=0.0, avg_price=None, raw={})
        return OrderStatus(
            order_id=order.order_id,
            state=order.state,
            filled_qty=order.filled_qty,
            avg_price=order.avg_price,
            raw={},
        )


class LiveBroker(Broker):
    def __init__(self, client: UpbitPrivateClient):
        self._client = client
        self._last_price: float | None = None

    def on_new_candle(self, candle: Candle) -> None:
        self._last_price = candle.close

    def place_limit_buy(self, market: str, price: float, qty: float) -> str:
        response = self._client.place_limit_order(market=market, side="bid", volume=qty, price=price)
        return response["uuid"]

    def place_market_sell(self, market: str, qty: float) -> OrderStatus:
        response = self._client.place_market_sell(market=market, volume=qty)
        order_id = response["uuid"]
        status = self.get_order_status(order_id)
        if status.avg_price is None and self._last_price is not None:
            return OrderStatus(
                order_id=status.order_id,
                state=status.state,
                filled_qty=status.filled_qty,
                avg_price=self._last_price,
                raw=status.raw,
            )
        return status

    def cancel_order(self, order_id: str) -> None:
        self._client.cancel_order(order_id)

    def get_order_status(self, order_id: str) -> OrderStatus:
        raw = self._client.get_order(order_id)
        return OrderStatus(
            order_id=raw["uuid"],
            state=raw.get("state", "wait"),
            filled_qty=float(raw.get("executed_volume") or 0.0),
            avg_price=float(raw["avg_price"]) if raw.get("avg_price") else None,
            raw=raw,
        )

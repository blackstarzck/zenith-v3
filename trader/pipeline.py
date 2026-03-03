from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from .engine import Decision, StrategyEngine
from .models import Candle


class EventStore(Protocol):
    def persist_decision(self, candle: Candle, decision: Decision, engine: StrategyEngine) -> None:
        ...


@dataclass
class _Bucket:
    start: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float

    def update(self, candle: Candle) -> None:
        self.high = max(self.high, candle.high)
        self.low = min(self.low, candle.low)
        self.close = candle.close
        self.volume += candle.volume

    def to_candle(self, ts_end: datetime) -> Candle:
        return Candle(
            open=self.open,
            high=self.high,
            low=self.low,
            close=self.close,
            volume=self.volume,
            ts_end=ts_end,
        )


class TimeframeAggregator:
    def __init__(self, size_minutes: int):
        if size_minutes <= 0:
            raise ValueError("size_minutes must be positive")
        self.size_minutes = size_minutes
        self.bucket: _Bucket | None = None

    def push(self, candle_1m: Candle) -> Candle | None:
        minute_slot = candle_1m.ts_end.minute - (candle_1m.ts_end.minute % self.size_minutes)
        slot_start = candle_1m.ts_end.replace(minute=minute_slot, second=0, microsecond=0)

        if self.bucket is None:
            self.bucket = _Bucket(
                start=slot_start,
                open=candle_1m.open,
                high=candle_1m.high,
                low=candle_1m.low,
                close=candle_1m.close,
                volume=candle_1m.volume,
            )
            return None

        if self.bucket.start == slot_start:
            self.bucket.update(candle_1m)
            return None

        completed = self.bucket.to_candle(candle_1m.ts_end)
        self.bucket = _Bucket(
            start=slot_start,
            open=candle_1m.open,
            high=candle_1m.high,
            low=candle_1m.low,
            close=candle_1m.close,
            volume=candle_1m.volume,
        )
        return completed


class StrategyPipeline:
    def __init__(self, engine: StrategyEngine | None = None, event_store: EventStore | None = None):
        self.engine = engine or StrategyEngine()
        self.event_store = event_store
        self.persistence_errors = 0

    def on_candle_1m(self, candle_1m: Candle, orderbook_imbalance: float | None = None) -> Decision:
        decision = self.engine.on_new_1m_candle(
            candle_1m=candle_1m,
            orderbook_imbalance=orderbook_imbalance,
        )
        if self.event_store is not None:
            try:
                self.event_store.persist_decision(candle_1m, decision, self.engine)
            except Exception as exc:
                self.persistence_errors += 1
                print(f"경고: 이벤트 저장 실패 ({self.persistence_errors}회): {exc}")
        return decision

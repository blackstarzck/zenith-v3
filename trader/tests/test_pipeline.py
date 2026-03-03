from __future__ import annotations

from datetime import datetime
import unittest

from ..models import Candle
from ..pipeline import StrategyPipeline


class _CaptureStore:
    def __init__(self) -> None:
        self.calls = 0

    def persist_decision(self, candle: Candle, decision, engine) -> None:
        _ = (candle, decision, engine)
        self.calls += 1


class _FailStore:
    def persist_decision(self, candle: Candle, decision, engine) -> None:
        _ = (candle, decision, engine)
        raise RuntimeError("db unavailable")


def _candle() -> Candle:
    return Candle(
        open=1000.0,
        high=1001.0,
        low=999.0,
        close=1000.5,
        volume=1200.0,
        ts_end=datetime(2026, 1, 1, 9, 0, 0),
    )


class PipelineTests(unittest.TestCase):
    def test_calls_event_store(self) -> None:
        store = _CaptureStore()
        pipeline = StrategyPipeline(event_store=store)
        pipeline.on_candle_1m(_candle(), orderbook_imbalance=0.6)
        self.assertEqual(store.calls, 1)

    def test_persistence_failure_does_not_break_flow(self) -> None:
        pipeline = StrategyPipeline(event_store=_FailStore())
        decision = pipeline.on_candle_1m(_candle(), orderbook_imbalance=0.6)
        self.assertEqual(pipeline.persistence_errors, 1)
        self.assertIsNotNone(decision)


if __name__ == "__main__":
    _ = unittest.main()

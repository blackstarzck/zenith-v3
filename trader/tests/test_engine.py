from __future__ import annotations

from datetime import datetime, timedelta
import unittest

from ..config import StrategyConfig
from ..engine import StrategyEngine
from ..models import Candle, PendingOrder, State


def candle_at(minute: int, close: float = 1000.0) -> Candle:
    ts = datetime(2026, 1, 1, 0, 0, 0) + timedelta(minutes=minute)
    return Candle(
        open=close,
        high=close * 1.001,
        low=close * 0.999,
        close=close,
        volume=1000.0,
        ts_end=ts,
    )


class StrategyEngineTests(unittest.TestCase):
    def test_resample_5m_15m(self) -> None:
        cfg = StrategyConfig(use_orderbook_filter=False)
        engine = StrategyEngine(config=cfg)
        for i in range(15):
            _ = engine.on_new_1m_candle(candle_at(i, 1000.0 + i))

        self.assertEqual(len(engine.candles_5m), 3)
        self.assertEqual(len(engine.candles_15m), 1)

    def test_pending_order_fills(self) -> None:
        cfg = StrategyConfig(use_orderbook_filter=False)
        engine = StrategyEngine(config=cfg)

        for i in range(20):
            _ = engine.on_new_1m_candle(candle_at(i, 1000.0 + i * 0.1))

        base = candle_at(0, 1000.0).ts_end
        engine.state = State.ENTER_PENDING
        engine.pending_order = PendingOrder(side="BUY", price=1000.0, qty=1.0, created_at=base)

        for i in range(20):
            engine.candles_1m.append(candle_at(i, 1000.0))

        candle = Candle(
            open=1000.0,
            high=1001.0,
            low=999.0,
            close=1000.0,
            volume=1000.0,
            ts_end=base + timedelta(minutes=1),
        )
        decision = engine.on_new_1m_candle(candle)
        self.assertEqual(decision.action, "BUY_FILLED")
        self.assertEqual(engine.state, State.IN_POSITION)
        self.assertIsNotNone(engine.position)

    def test_pending_order_timeout(self) -> None:
        cfg = StrategyConfig(use_orderbook_filter=False)
        engine = StrategyEngine(config=cfg)

        for i in range(20):
            _ = engine.on_new_1m_candle(candle_at(i, 1000.0 + i * 0.1))

        base = candle_at(0, 1000.0).ts_end
        engine.state = State.ENTER_PENDING
        engine.pending_order = PendingOrder(side="BUY", price=1000.0, qty=1.0, created_at=base)

        candle = Candle(
            open=1010.0,
            high=1011.0,
            low=1009.0,
            close=1010.0,
            volume=1000.0,
            ts_end=base + timedelta(seconds=61),
        )
        decision = engine.on_new_1m_candle(candle)
        self.assertEqual(decision.action, "CANCEL_BUY")
        self.assertEqual(engine.state, State.WAIT_RETEST)


if __name__ == "__main__":
    _ = unittest.main()

from __future__ import annotations

from datetime import datetime, timedelta
import unittest

from ..indicators import atr, bb_width, ema, ema_series, vwap
from ..models import Candle


def make_candle(price: float, minute: int) -> Candle:
    ts = datetime(2026, 1, 1, 0, 0, 0) + timedelta(minutes=minute)
    return Candle(
        open=price,
        high=price * 1.001,
        low=price * 0.999,
        close=price,
        volume=1000.0 + minute,
        ts_end=ts,
    )


class IndicatorTests(unittest.TestCase):
    def test_ema_and_series(self) -> None:
        values = [float(v) for v in range(1, 41)]
        value = ema(values, 20)
        self.assertIsNotNone(value)
        series = ema_series(values, 20)
        self.assertTrue(len(series) > 5)
        self.assertAlmostEqual(value or 0.0, series[-1], places=8)

    def test_atr_bbw_vwap(self) -> None:
        candles = [make_candle(1000.0 + i, i) for i in range(60)]
        self.assertIsNotNone(atr(candles, 14))
        self.assertIsNotNone(bb_width(candles, 20, 2.0))
        self.assertIsNotNone(vwap(candles, 20))


if __name__ == "__main__":
    _ = unittest.main()

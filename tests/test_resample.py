from datetime import UTC, datetime, timedelta

from zenith_bot.models import Candle
from zenith_bot.resample import resample_candles


def test_resample_1m_to_5m():
    start = datetime(2026, 1, 1, tzinfo=UTC)
    candles: list[Candle] = []
    for i in range(10):
        base = 100 + i
        candles.append(
            Candle(
                ts_end=start + timedelta(minutes=i + 1),
                open=base,
                high=base + 2,
                low=base - 2,
                close=base + 1,
                volume=10,
            )
        )

    out = resample_candles(candles, timeframe_min=5)
    assert len(out) == 2
    assert out[0].open == candles[0].open
    assert out[0].close == candles[4].close
    assert out[0].high == max(c.high for c in candles[:5])
    assert out[0].low == min(c.low for c in candles[:5])
    assert out[0].volume == 50

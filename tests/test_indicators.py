from datetime import UTC, datetime, timedelta

from zenith_bot.indicators import atr, bb_width, ema, vwap
from zenith_bot.models import Candle


def _build_candles(n: int, start: datetime) -> list[Candle]:
    out: list[Candle] = []
    price = 100.0
    for i in range(n):
        ts = start + timedelta(minutes=i + 1)
        out.append(
            Candle(
                ts_end=ts,
                open=price,
                high=price + 1,
                low=price - 1,
                close=price + 0.5,
                volume=10 + i,
            )
        )
        price += 0.5
    return out


def test_ema_has_expected_seed_and_length():
    values = [1, 2, 3, 4, 5]
    out = ema(values, 3)
    assert len(out) == 5
    assert out[0] is None and out[1] is None
    assert out[2] == 2.0
    assert out[-1] is not None


def test_atr_bbw_vwap_return_series():
    candles = _build_candles(40, datetime(2026, 1, 1, tzinfo=UTC))
    atr_out = atr(candles, 14)
    bbw_out = bb_width([c.close for c in candles], period=20, k=2.0)
    vwap_out = vwap(candles, 20)

    assert len(atr_out) == len(candles)
    assert len(bbw_out) == len(candles)
    assert len(vwap_out) == len(candles)
    assert atr_out[-1] is not None
    assert bbw_out[-1] is not None
    assert vwap_out[-1] is not None

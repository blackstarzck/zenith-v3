from __future__ import annotations

from statistics import mean

from .models import Candle


def ema(values: list[float], period: int) -> float | None:
    if len(values) < period or period <= 0:
        return None
    k = 2.0 / (period + 1)
    result = mean(values[:period])
    for value in values[period:]:
        result = (value * k) + (result * (1.0 - k))
    return float(result)


def ema_series(values: list[float], period: int) -> list[float]:
    if period <= 0 or len(values) < period:
        return []
    k = 2.0 / (period + 1)
    out: list[float] = []
    current = mean(values[:period])
    out.append(float(current))
    for value in values[period:]:
        current = (value * k) + (current * (1.0 - k))
        out.append(float(current))
    return out


def true_ranges(candles: list[Candle]) -> list[float]:
    if len(candles) < 2:
        return []
    trs: list[float] = []
    prev_close = candles[0].close
    for candle in candles[1:]:
        tr = max(
            candle.high - candle.low,
            abs(candle.high - prev_close),
            abs(candle.low - prev_close),
        )
        trs.append(float(tr))
        prev_close = candle.close
    return trs


def atr(candles: list[Candle], period: int = 14) -> float | None:
    trs = true_ranges(candles)
    if len(trs) < period:
        return None
    return float(mean(trs[-period:]))


def bb_width(candles: list[Candle], period: int = 20, k: float = 2.0) -> float | None:
    if len(candles) < period:
        return None
    closes = [c.close for c in candles[-period:]]
    mid = mean(closes)
    if mid == 0:
        return None
    variance = mean((value - mid) ** 2 for value in closes)
    stdev = variance ** 0.5
    upper = mid + (k * stdev)
    lower = mid - (k * stdev)
    return float((upper - lower) / mid)


def vwap(candles: list[Candle], window: int) -> float | None:
    if len(candles) < window or window <= 0:
        return None
    segment = candles[-window:]
    numerator = 0.0
    denominator = 0.0
    for candle in segment:
        typical = (candle.high + candle.low + candle.close) / 3.0
        numerator += typical * candle.volume
        denominator += candle.volume
    if denominator == 0:
        return None
    return float(numerator / denominator)


def slope(values: list[float], lookback: int) -> float | None:
    if len(values) < lookback + 1:
        return None
    start = values[-(lookback + 1)]
    end = values[-1]
    return float((end - start) / lookback)

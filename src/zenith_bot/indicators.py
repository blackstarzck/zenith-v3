from __future__ import annotations

import math
from typing import Iterable, Optional

from .models import Candle


def ema(values: Iterable[float], period: int) -> list[Optional[float]]:
    values = list(values)
    if period <= 0:
        raise ValueError("period must be > 0")
    out: list[Optional[float]] = [None] * len(values)
    if len(values) < period:
        return out
    seed = sum(values[:period]) / period
    out[period - 1] = seed
    alpha = 2.0 / (period + 1.0)
    prev = seed
    for i in range(period, len(values)):
        prev = values[i] * alpha + prev * (1.0 - alpha)
        out[i] = prev
    return out


def true_range(candles: list[Candle]) -> list[float]:
    if not candles:
        return []
    tr: list[float] = [candles[0].high - candles[0].low]
    for i in range(1, len(candles)):
        c = candles[i]
        prev_close = candles[i - 1].close
        tr.append(max(c.high - c.low, abs(c.high - prev_close), abs(c.low - prev_close)))
    return tr


def atr(candles: list[Candle], period: int) -> list[Optional[float]]:
    tr = true_range(candles)
    return ema(tr, period)


def bb_width(closes: Iterable[float], period: int = 20, k: float = 2.0) -> list[Optional[float]]:
    closes = list(closes)
    out: list[Optional[float]] = [None] * len(closes)
    if period <= 1:
        raise ValueError("period must be > 1")
    for i in range(period - 1, len(closes)):
        window = closes[i - period + 1 : i + 1]
        mean = sum(window) / period
        if mean == 0:
            out[i] = None
            continue
        var = sum((x - mean) ** 2 for x in window) / period
        std = math.sqrt(var)
        upper = mean + k * std
        lower = mean - k * std
        out[i] = (upper - lower) / mean
    return out


def vwap(candles: list[Candle], window: int) -> list[Optional[float]]:
    out: list[Optional[float]] = [None] * len(candles)
    if window <= 0:
        raise ValueError("window must be > 0")
    for i in range(window - 1, len(candles)):
        segment = candles[i - window + 1 : i + 1]
        numerator = 0.0
        denominator = 0.0
        for c in segment:
            typical = (c.high + c.low + c.close) / 3.0
            numerator += typical * c.volume
            denominator += c.volume
        out[i] = numerator / denominator if denominator else None
    return out


def slope_last(series: list[Optional[float]], lookback: int) -> Optional[float]:
    if lookback <= 0 or len(series) <= lookback:
        return None
    end = series[-1]
    start = series[-1 - lookback]
    if end is None or start is None:
        return None
    return end - start


def mean_non_null(values: list[Optional[float]]) -> Optional[float]:
    valid = [v for v in values if v is not None]
    if not valid:
        return None
    return sum(valid) / len(valid)

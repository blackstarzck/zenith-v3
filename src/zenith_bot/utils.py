from __future__ import annotations

import math


def floor_to_step(value: float, step: float) -> float:
    if step <= 0:
        return value
    return math.floor(value / step) * step


def upbit_krw_tick_size(price: float) -> float:
    if price >= 2_000_000:
        return 1_000
    if price >= 1_000_000:
        return 500
    if price >= 500_000:
        return 100
    if price >= 100_000:
        return 50
    if price >= 10_000:
        return 10
    if price >= 1_000:
        return 1
    if price >= 100:
        return 0.1
    if price >= 10:
        return 0.01
    if price >= 1:
        return 0.001
    return 0.0001


def round_price_down_krw(price: float) -> float:
    tick = upbit_krw_tick_size(price)
    return floor_to_step(price, tick)

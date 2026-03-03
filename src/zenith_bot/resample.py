from __future__ import annotations

from collections import defaultdict

from .models import Candle


def resample_candles(candles_1m: list[Candle], timeframe_min: int) -> list[Candle]:
    if timeframe_min <= 1:
        return candles_1m[:]
    if not candles_1m:
        return []

    buckets: dict[int, list[Candle]] = defaultdict(list)
    for candle in sorted(candles_1m, key=lambda c: c.ts_end):
        # ts_end is end-of-minute; shift by 1 minute to align 1..5 => same 5m bucket.
        minute_id = int(candle.ts_end.timestamp() // 60) - 1
        bucket_id = minute_id // timeframe_min
        buckets[bucket_id].append(candle)

    out: list[Candle] = []
    for bucket_id in sorted(buckets):
        group = buckets[bucket_id]
        if len(group) < timeframe_min:
            continue
        group = group[-timeframe_min:]
        out.append(
            Candle(
                ts_end=group[-1].ts_end,
                open=group[0].open,
                high=max(c.high for c in group),
                low=min(c.low for c in group),
                close=group[-1].close,
                volume=sum(c.volume for c in group),
            )
        )
    return out

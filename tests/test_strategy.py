from datetime import UTC, datetime, timedelta

from zenith_bot.brokers import PaperBroker
from zenith_bot.config import Settings
from zenith_bot.models import StrategyState
from zenith_bot.resample import resample_candles
from zenith_bot.strategy import BreakoutRetestStrategy
from zenith_bot.models import Candle


def _build_trend_1m(n: int) -> list[Candle]:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    out: list[Candle] = []
    for i in range(n):
        p = 100 + i * 0.1
        out.append(
            Candle(
                ts_end=start + timedelta(minutes=i + 1),
                open=p,
                high=p + 0.2,
                low=p - 0.2,
                close=p + 0.1,
                volume=100,
            )
        )
    return out


def test_strategy_moves_to_wait_compression_in_trend_mode():
    settings = Settings(
        access_key="",
        secret_key="",
        use_orderbook_filter=False,
        comp_lookback=200,
        dry_run=True,
    )
    broker = PaperBroker()
    strategy = BreakoutRetestStrategy(settings=settings, broker=broker)

    candles_1m = _build_trend_1m(900)
    candles_5m = resample_candles(candles_1m, 5)
    candles_15m = resample_candles(candles_1m, 15)
    broker.on_new_candle(candles_1m[-1])
    strategy.on_new_candle(candles_1m, candles_5m, candles_15m, orderbook_imbalance=None)

    assert strategy.state in {StrategyState.WAIT_COMPRESSION, StrategyState.WAIT_BREAKOUT}

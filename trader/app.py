from __future__ import annotations

import argparse
from datetime import datetime, timedelta
import random
import time

from .config import StrategyConfig
from .engine import StrategyEngine
from .localization import KST, action_ko, reason_ko, state_ko
from .models import Candle
from .persistence import build_event_store_from_env
from .pipeline import StrategyPipeline
from .upbit_feed import UpbitCandleStream


def _synthetic_candle(prev_close: float, ts_end: datetime) -> Candle:
    drift = random.uniform(-0.002, 0.002)
    close = prev_close * (1 + drift)
    high = max(prev_close, close) * (1 + random.uniform(0.0, 0.0015))
    low = min(prev_close, close) * (1 - random.uniform(0.0, 0.0015))
    volume = random.uniform(1000.0, 5000.0)
    return Candle(open=prev_close, high=high, low=low, close=close, volume=volume, ts_end=ts_end)


def run_simulation(minutes: int = 400, interval_sec: float = 0.0, initial_equity: float = 500_000.0) -> None:
    pipeline = _build_pipeline(initial_equity=initial_equity)
    engine = pipeline.engine
    now = datetime.now(KST).replace(second=0, microsecond=0)
    price = 1000.0

    for i in range(minutes):
        ts = now + timedelta(minutes=i)
        candle = _synthetic_candle(price, ts)
        price = candle.close
        decision = pipeline.on_candle_1m(candle, orderbook_imbalance=0.60)
        if decision.action != "HOLD":
            print(
                f"{ts.isoformat()} 상태={state_ko(decision.state.value)} "
                f"행동={action_ko(decision.action)} 사유={reason_ko(decision.reason)}"
            )
        if interval_sec > 0:
            time.sleep(interval_sec)

    print(
        f"완료 상태={state_ko(engine.state.value)} 일손익R={engine.daily_realized_r:.2f} "
        + f"연속손실={engine.consec_losses} 저장오류={pipeline.persistence_errors}"
    )


def run_upbit_paper(market: str = "KRW-XRP", initial_equity: float = 500_000.0) -> None:
    pipeline = _build_pipeline(initial_equity=initial_equity)
    stream = UpbitCandleStream(market=market, candle_type="candle.1m")

    print(f"업비트 페이퍼 트레이딩 시작: 마켓={market} 초기자산={initial_equity:.0f}원")
    print("페이퍼 모드: 실제 주문/실제 자금 사용 없음")

    for candle in stream.iter_candles():
        decision = pipeline.on_candle_1m(candle)
        if decision.action != "HOLD":
            print(
                f"{candle.ts_end.isoformat()} 상태={state_ko(decision.state.value)} "
                + f"행동={action_ko(decision.action)} 사유={reason_ko(decision.reason)} 저장오류={pipeline.persistence_errors}"
            )


def _build_pipeline(initial_equity: float) -> StrategyPipeline:
    config = StrategyConfig(use_orderbook_filter=False)
    engine = StrategyEngine(config=config, initial_equity=initial_equity)
    try:
        store = build_event_store_from_env()
        print("슈파베이스 이벤트 저장: 활성화")
        return StrategyPipeline(engine=engine, event_store=store)
    except ValueError:
        print("슈파베이스 이벤트 저장: 비활성화 (SUPABASE_URL 또는 SUPABASE_SECRET_KEY 누락)")
        return StrategyPipeline(engine=engine)


def main() -> None:
    parser = argparse.ArgumentParser(description="제니스 자동매매 실행")
    _ = parser.add_argument("--source", choices=["synthetic", "upbit"], default="upbit")
    _ = parser.add_argument("--market", default="KRW-XRP")
    _ = parser.add_argument("--initial-equity", type=float, default=500_000.0)
    _ = parser.add_argument("--minutes", type=int, default=400)
    _ = parser.add_argument("--interval-sec", type=float, default=0.0)
    args = parser.parse_args()

    source = str(args.source)
    if source == "upbit":
        run_upbit_paper(market=str(args.market), initial_equity=float(args.initial_equity))
        return

    run_simulation(
        minutes=int(args.minutes),
        interval_sec=float(args.interval_sec),
        initial_equity=float(args.initial_equity),
    )


if __name__ == "__main__":
    main()

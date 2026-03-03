from __future__ import annotations

import time
from datetime import UTC, datetime
from typing import Optional

from .brokers import LiveBroker, PaperBroker
from .config import Settings
from .models import Candle, StrategyEvent
from .persistence import SupabasePersistence
from .resample import resample_candles
from .strategy import BreakoutRetestStrategy
from .upbit_client import UpbitPrivateClient, UpbitPublicClient


class TradingEngine:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.public = UpbitPublicClient()
        if settings.dry_run:
            self.broker = PaperBroker()
        else:
            private = UpbitPrivateClient(settings.access_key, settings.secret_key)
            self.broker = LiveBroker(private)
        self.strategy = BreakoutRetestStrategy(settings, self.broker)
        self.persistence = SupabasePersistence(settings)
        self.candles_1m: list[Candle] = []

    def _log_events(self, events: list[StrategyEvent]) -> None:
        for event in events:
            ts = event.ts.astimezone(UTC).strftime("%Y-%m-%d %H:%M:%S")
            print(f"[{ts}][{event.state.value}] {event.message}")

    def _persist_outputs(self, events: list[StrategyEvent]) -> None:
        closed_trades = self.strategy.pop_closed_trades()
        if not self.persistence.enabled:
            return
        try:
            if events:
                self.persistence.save_events(events)
            if closed_trades:
                self.persistence.save_trades(closed_trades)
        except Exception as exc:
            print(f"supabase persistence error: {exc}")

    def _refresh_candles(self) -> list[Candle]:
        latest = self.public.get_1m_candles(self.settings.market, count=200)
        if not latest:
            return []
        existing = {c.ts_end: c for c in self.candles_1m}
        for c in latest:
            existing[c.ts_end] = c
        self.candles_1m = sorted(existing.values(), key=lambda c: c.ts_end)[-self.settings.warmup_1m_count :]
        return self.candles_1m

    def _process_new(self, previous_last_ts: Optional[datetime]) -> Optional[datetime]:
        if not self.candles_1m:
            return previous_last_ts
        newest_ts = self.candles_1m[-1].ts_end
        if previous_last_ts is not None and newest_ts <= previous_last_ts:
            return previous_last_ts

        new_candles = [c for c in self.candles_1m if previous_last_ts is None or c.ts_end > previous_last_ts]
        for candle in new_candles:
            history = [c for c in self.candles_1m if c.ts_end <= candle.ts_end]
            candles_5m = resample_candles(history, 5)
            candles_15m = resample_candles(history, 15)
            if not candles_5m or not candles_15m:
                continue

            self.broker.on_new_candle(candle)

            imbalance = None
            if self.settings.use_orderbook_filter:
                try:
                    imbalance = self.public.get_orderbook_imbalance(self.settings.market)
                except Exception:
                    imbalance = None

            events = self.strategy.on_new_candle(
                candles_1m=history,
                candles_5m=candles_5m,
                candles_15m=candles_15m,
                orderbook_imbalance=imbalance,
            )
            self._log_events(events)
            self._persist_outputs(events)
        return newest_ts

    def run_once(self) -> None:
        self._refresh_candles()
        if not self.candles_1m:
            raise RuntimeError("No candles from Upbit")
        self._process_new(previous_last_ts=None)
        print(
            f"state={self.strategy.state.value} mode={self.strategy.mode.value} "
            f"equity={self.strategy.equity_krw:.0f}krw supabase={self.persistence.enabled}"
        )

    def run_forever(self) -> None:
        self._refresh_candles()
        if not self.candles_1m:
            raise RuntimeError("No initial candles from Upbit")
        last_ts = self.candles_1m[-1].ts_end
        print(
            f"started market={self.settings.market} dry_run={self.settings.dry_run} "
            f"warmup={len(self.candles_1m)} supabase={self.persistence.enabled}"
        )
        while True:
            try:
                self._refresh_candles()
                last_ts = self._process_new(last_ts)
            except KeyboardInterrupt:
                print("stopped by user")
                return
            except Exception as exc:
                print(f"loop error: {exc}")
            time.sleep(self.settings.poll_seconds)

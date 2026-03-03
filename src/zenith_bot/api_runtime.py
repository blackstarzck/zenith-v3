from __future__ import annotations

import threading
import time
from collections import deque
from datetime import UTC, datetime
from typing import Any, Optional

from .brokers import LiveBroker, PaperBroker
from .config import Settings
from .models import Candle, StrategyEvent, TradeResult
from .resample import resample_candles
from .strategy import BreakoutRetestStrategy
from .upbit_client import UpbitPrivateClient, UpbitPublicClient


class BotRuntime:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.public = UpbitPublicClient()
        if settings.dry_run:
            self.broker = PaperBroker()
        else:
            private = UpbitPrivateClient(settings.access_key, settings.secret_key)
            self.broker = LiveBroker(private)
        self.strategy = BreakoutRetestStrategy(settings, self.broker)

        self._lock = threading.RLock()
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None

        self.candles_1m: list[Candle] = []
        self.last_ts: Optional[datetime] = None
        self.last_updated: datetime = datetime.now(UTC)
        self.event_seq = 0
        self.trade_seq = 0
        self.events: deque[dict[str, Any]] = deque(maxlen=2000)
        self.closed_trades: deque[dict[str, Any]] = deque(maxlen=1000)
        self.equity_curve: deque[dict[str, Any]] = deque(maxlen=1000)

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._bootstrap()
        self._thread = threading.Thread(target=self._loop, daemon=True, name="zenith-runtime-loop")
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)

    def _bootstrap(self) -> None:
        try:
            self._refresh_candles()
            with self._lock:
                if not self.candles_1m:
                    return
                history = self.candles_1m[:]
                latest = history[-1]
            self._process_single(latest, history)
            with self._lock:
                self.last_ts = latest.ts_end
                self._append_equity_point(latest.ts_end)
        except Exception as exc:
            self._append_system_event(f"bootstrap error: {exc}")

    def _loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                self._refresh_candles()
                with self._lock:
                    if not self.candles_1m:
                        time.sleep(self.settings.poll_seconds)
                        continue
                    new_candles = [
                        c for c in self.candles_1m if self.last_ts is None or c.ts_end > self.last_ts
                    ]

                for candle in new_candles:
                    with self._lock:
                        history = [c for c in self.candles_1m if c.ts_end <= candle.ts_end]
                    self._process_single(candle, history)
                    with self._lock:
                        self.last_ts = candle.ts_end
                        self._append_equity_point(candle.ts_end)
            except Exception as exc:
                self._append_system_event(f"runtime loop error: {exc}")
            time.sleep(self.settings.poll_seconds)

    def _refresh_candles(self) -> None:
        latest = self.public.get_1m_candles(self.settings.market, count=200)
        if not latest:
            return
        with self._lock:
            existing = {c.ts_end: c for c in self.candles_1m}
            for candle in latest:
                existing[candle.ts_end] = candle
            self.candles_1m = sorted(existing.values(), key=lambda c: c.ts_end)[
                -self.settings.warmup_1m_count :
            ]

    def _process_single(self, candle: Candle, history: list[Candle]) -> None:
        candles_5m = resample_candles(history, 5)
        candles_15m = resample_candles(history, 15)
        if not candles_5m or not candles_15m:
            return

        imbalance = None
        if self.settings.use_orderbook_filter:
            try:
                imbalance = self.public.get_orderbook_imbalance(self.settings.market)
            except Exception:
                imbalance = None

        with self._lock:
            self.broker.on_new_candle(candle)
            events = self.strategy.on_new_candle(
                candles_1m=history,
                candles_5m=candles_5m,
                candles_15m=candles_15m,
                orderbook_imbalance=imbalance,
            )
            self.last_updated = candle.ts_end
            self._append_events(events)
            self._append_closed_trades(self.strategy.pop_closed_trades())


    def _append_system_event(self, message: str) -> None:
        with self._lock:
            self.event_seq += 1
            now = datetime.now(UTC)
            self.events.appendleft(
                {
                    "id": f"sys-{self.event_seq}",
                    "ts": now.isoformat(),
                    "state": "IDLE",
                    "message": message,
                }
            )
            self.last_updated = now

    def _append_events(self, events: list[StrategyEvent]) -> None:
        for event in events:
            self.event_seq += 1
            self.events.appendleft(
                {
                    "id": f"ev-{self.event_seq}",
                    "ts": event.ts.isoformat(),
                    "state": event.state.value,
                    "message": event.message,
                }
            )

    def _append_closed_trades(self, trades: list[TradeResult]) -> None:
        for trade in trades:
            self.trade_seq += 1
            exit_price = trade.entry_price
            if trade.qty_total > 0:
                exit_price = trade.entry_price + (trade.realized_pnl_krw / trade.qty_total)
            self.closed_trades.appendleft(
                {
                    "id": f"tr-{self.trade_seq}",
                    "openedAt": trade.opened_at.isoformat(),
                    "closedAt": trade.closed_at.isoformat(),
                    "entryPrice": trade.entry_price,
                    "exitPrice": exit_price,
                    "qty": trade.qty_total,
                    "pnlKrw": trade.realized_pnl_krw,
                    "pnlR": trade.trade_r,
                    "reason": trade.reason,
                }
            )

    def _append_equity_point(self, ts: datetime) -> None:
        self.equity_curve.append(
            {
                "ts": ts.isoformat(),
                "equityKrw": self.strategy.equity_krw,
            }
        )

    def get_status(self) -> dict[str, Any]:
        with self._lock:
            cooldown = self.strategy.risk.cooldown_until
            return {
                "market": self.settings.market,
                "state": self.strategy.state.value,
                "mode": self.strategy.mode.value,
                "equityKrw": self.strategy.equity_krw,
                "dailyRealizedR": self.strategy.risk.daily_realized_r,
                "consecutiveLosses": self.strategy.risk.consecutive_losses,
                "cooldownUntil": cooldown.isoformat() if cooldown else None,
                "lastUpdated": self.last_updated.isoformat(),
            }

    def get_positions(self) -> list[dict[str, Any]]:
        with self._lock:
            pos = self.strategy.position
            if not pos:
                return []
            last_close = self.candles_1m[-1].close if self.candles_1m else pos.entry_price
            pnl_r = 0.0
            if pos.r_per_unit > 0:
                pnl_r = (last_close - pos.entry_price) / pos.r_per_unit
            return [
                {
                    "id": "pos-current",
                    "openedAt": pos.opened_at.isoformat(),
                    "entryPrice": pos.entry_price,
                    "stopPrice": pos.stop_price,
                    "tp1Price": pos.tp1_price,
                    "tp2Price": pos.tp2_price,
                    "qtyOpen": pos.qty_open,
                    "pnlR": pnl_r,
                }
            ]

    def get_events(self, limit: int) -> list[dict[str, Any]]:
        with self._lock:
            return list(self.events)[:limit]

    def get_candles(self, timeframe: str, count: int) -> list[dict[str, Any]]:
        with self._lock:
            if timeframe == "1m":
                candles = self.candles_1m[:]
            elif timeframe == "5m":
                candles = resample_candles(self.candles_1m, 5)
            elif timeframe == "15m":
                candles = resample_candles(self.candles_1m, 15)
            else:
                raise ValueError("Unsupported timeframe")
        sliced = candles[-count:]
        return [
            {
                "time": int(candle.ts_end.timestamp()),
                "open": candle.open,
                "high": candle.high,
                "low": candle.low,
                "close": candle.close,
            }
            for candle in sliced
        ]

    def get_levels(self) -> dict[str, Any]:
        with self._lock:
            pos = self.strategy.position
            return {
                "boxHigh": self.strategy.box.high if self.strategy.box else None,
                "boxLow": self.strategy.box.low if self.strategy.box else None,
                "breakoutLevel": self.strategy.breakout_level,
                "entryPrice": pos.entry_price if pos else None,
                "stopPrice": pos.stop_price if pos else None,
                "tp1Price": pos.tp1_price if pos else None,
                "tp2Price": pos.tp2_price if pos else None,
            }

    def get_settings(self) -> dict[str, Any]:
        with self._lock:
            return {
                "riskPerTrade": self.settings.risk_per_trade,
                "dailyMaxLossR": self.settings.daily_max_loss_r,
                "maxConsecLosses": self.settings.max_consec_losses,
                "cooldownMinutes": self.settings.cooldown_minutes,
            }

    def patch_settings(self, patch: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            if "riskPerTrade" in patch:
                self.settings.risk_per_trade = float(patch["riskPerTrade"])
            if "dailyMaxLossR" in patch:
                self.settings.daily_max_loss_r = float(patch["dailyMaxLossR"])
            if "maxConsecLosses" in patch:
                self.settings.max_consec_losses = int(patch["maxConsecLosses"])
            if "cooldownMinutes" in patch:
                self.settings.cooldown_minutes = int(patch["cooldownMinutes"])
            return self.get_settings()

    def get_closed_trades(self, limit: int) -> list[dict[str, Any]]:
        with self._lock:
            return list(self.closed_trades)[:limit]

    def get_equity_curve(self, count: int) -> list[dict[str, Any]]:
        with self._lock:
            return list(self.equity_curve)[-count:]

    def get_performance_summary(self) -> dict[str, Any]:
        with self._lock:
            initial = self.settings.initial_equity_krw
            current = self.strategy.equity_krw
            trades = list(self.closed_trades)
            wins = sum(1 for t in trades if t["pnlKrw"] > 0)
            losses = len(trades) - wins
            win_rate = (wins / len(trades) * 100.0) if trades else 0.0
            avg_trade_r = (sum(float(t["pnlR"]) for t in trades) / len(trades)) if trades else 0.0
            net_pnl = current - initial
            net_ret = (net_pnl / initial * 100.0) if initial > 0 else 0.0

            curve = list(self.equity_curve)
            if not curve:
                max_dd = 0.0
            else:
                peak = curve[0]["equityKrw"]
                max_dd = 0.0
                for pt in curve:
                    value = pt["equityKrw"]
                    if value > peak:
                        peak = value
                    dd = ((peak - value) / peak * 100.0) if peak > 0 else 0.0
                    if dd > max_dd:
                        max_dd = dd

            return {
                "initialEquityKrw": initial,
                "currentEquityKrw": current,
                "netPnlKrw": net_pnl,
                "netReturnPct": net_ret,
                "totalTrades": len(trades),
                "wins": wins,
                "losses": losses,
                "winRatePct": win_rate,
                "avgTradeR": avg_trade_r,
                "maxDrawdownPct": max_dd,
            }

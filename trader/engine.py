from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from statistics import mean

from .config import StrategyConfig
from .indicators import atr, bb_width, ema, ema_series, slope
from .models import Candle, Mode, PendingOrder, Position, Setup, State


@dataclass
class Decision:
    state: State
    action: str
    reason: str


class StrategyEngine:
    def __init__(self, config: StrategyConfig | None = None, initial_equity: float = 1_000_000.0):
        self.cfg = config or StrategyConfig()
        self.state = State.IDLE
        self.mode = Mode.NO_TRADE

        self.candles_1m: list[Candle] = []
        self.candles_5m: list[Candle] = []
        self.candles_15m: list[Candle] = []
        self._bucket_5m: list[Candle] = []
        self._bucket_15m: list[Candle] = []

        self.setup = Setup()
        self.position: Position | None = None
        self.pending_order: PendingOrder | None = None

        self.equity = initial_equity
        self.daily_realized_r = 0.0
        self.consec_losses = 0
        self.cooldown_until: datetime | None = None
        self.current_day: date | None = None

    def on_new_1m_candle(self, candle_1m: Candle, orderbook_imbalance: float | None = None) -> Decision:
        self.candles_1m.append(candle_1m)
        self._push_resample(candle_1m)
        self._roll_day(candle_1m.ts_end)

        if self._risk_gated(candle_1m.ts_end):
            return Decision(self.state, "HOLD", "Risk gate active")

        if self.state == State.IN_POSITION:
            return self._manage_position(candle_1m)
        if self.state == State.ENTER_PENDING:
            return self._handle_enter_pending(candle_1m)

        self.mode = self._compute_mode()
        if self.mode != Mode.TREND:
            self.state = State.IDLE
            self.pending_order = None
            return Decision(self.state, "HOLD", f"Mode={self.mode}")

        if self.state == State.IDLE:
            self.setup = Setup()
            self.state = State.WAIT_COMPRESSION
            return Decision(self.state, "HOLD", "Start trend setup")

        if self.state == State.WAIT_COMPRESSION:
            if self._is_compression_5m():
                self.setup.box_high = max(c.high for c in self.candles_5m[-self.cfg.comp_lookback :])
                self.setup.box_low = min(c.low for c in self.candles_5m[-self.cfg.comp_lookback :])
                self.state = State.WAIT_BREAKOUT
                return Decision(self.state, "HOLD", "Compression found")
            return Decision(self.state, "HOLD", "Waiting compression")

        if self.state == State.WAIT_BREAKOUT:
            if self._is_breakout_up_5m(orderbook_imbalance):
                self.setup.breakout_level = self.setup.box_high
                self.setup.breakout_time = candle_1m.ts_end
                self.state = State.WAIT_RETEST
                return Decision(self.state, "HOLD", "Breakout detected")
            return Decision(self.state, "HOLD", "Waiting breakout")

        if self.state == State.WAIT_RETEST:
            if self.setup.breakout_time is None or self.setup.breakout_level is None:
                self.state = State.WAIT_COMPRESSION
                return Decision(self.state, "HOLD", "Invalid setup reset")

            if candle_1m.ts_end - self.setup.breakout_time > timedelta(minutes=self.cfg.retest_max_bars):
                self.state = State.WAIT_COMPRESSION
                return Decision(self.state, "HOLD", "Retest timeout")

            if not self._is_retest_entry_1m(self.setup.breakout_level):
                return Decision(self.state, "HOLD", "Waiting retest")

            entry = candle_1m.close
            stop = self._calc_stop_1m()
            if stop is None or entry <= stop:
                self.state = State.WAIT_COMPRESSION
                return Decision(self.state, "HOLD", "Bad stop")

            r = entry - stop
            if r / entry < self.cfg.min_r_percent:
                self.state = State.WAIT_COMPRESSION
                return Decision(self.state, "HOLD", "R too small")

            qty = self._calc_qty(entry, stop)
            if qty <= 0:
                self.state = State.WAIT_COMPRESSION
                return Decision(self.state, "HOLD", "Qty invalid")

            self.pending_order = PendingOrder(
                side="BUY",
                price=entry,
                qty=qty,
                created_at=candle_1m.ts_end,
                timeout_sec=60,
            )
            self.state = State.ENTER_PENDING
            return Decision(self.state, "PLACE_BUY_LIMIT", "Retest entry pending")

        return Decision(self.state, "HOLD", "No transition")

    def _roll_day(self, now: datetime) -> None:
        if self.current_day is None:
            self.current_day = now.date()
            return
        if now.date() != self.current_day:
            self.current_day = now.date()
            self.daily_realized_r = 0.0
            self.consec_losses = 0
            if self.state == State.HALT_DAILY:
                self.state = State.IDLE

    def _risk_gated(self, now: datetime) -> bool:
        if self.daily_realized_r <= -self.cfg.daily_max_loss_r:
            self.state = State.HALT_DAILY
            return True

        if self.state == State.COOLDOWN and self.cooldown_until is not None and now >= self.cooldown_until:
            self.state = State.IDLE

        if self.state in (State.COOLDOWN, State.HALT_DAILY):
            return True

        return False

    def _compute_mode(self) -> Mode:
        min_len = max(self.cfg.ema_slow + self.cfg.trend_slope_lookback + 2, 60)
        if len(self.candles_15m) < min_len:
            return Mode.NO_TRADE

        closes = [c.close for c in self.candles_15m]
        ema_fast = ema(closes, self.cfg.ema_fast)
        ema_slow = ema(closes, self.cfg.ema_slow)
        if ema_fast is None or ema_slow is None:
            return Mode.NO_TRADE

        ema_fast_values = ema_series(closes, self.cfg.ema_fast)
        ema_s = slope(ema_fast_values, self.cfg.trend_slope_lookback)
        if ema_s is None:
            return Mode.NO_TRADE

        atr15 = atr(self.candles_15m, 14)
        if atr15 is None or atr15 <= 0:
            return Mode.NO_TRADE

        if ema_fast > ema_slow and ema_s >= self.cfg.slope_min:
            return Mode.TREND
        return Mode.RANGE

    def _is_compression_5m(self) -> bool:
        n = self.cfg.comp_lookback
        if len(self.candles_5m) < (2 * n + 20):
            return False

        atr_values: list[float] = []
        for i in range(15, len(self.candles_5m) + 1):
            v = atr(self.candles_5m[:i], 14)
            if v is not None:
                atr_values.append(v)
        if len(atr_values) < 2 * n:
            return False

        bbw_values: list[float] = []
        for i in range(20, len(self.candles_5m) + 1):
            v = bb_width(self.candles_5m[:i], 20, 2.0)
            if v is not None:
                bbw_values.append(v)
        if len(bbw_values) < 2 * n:
            return False

        recent_atr = mean(atr_values[-n:])
        prev_atr = mean(atr_values[-(2 * n) : -n])
        recent_bbw = mean(bbw_values[-n:])
        prev_bbw = mean(bbw_values[-(2 * n) : -n])
        if prev_atr <= 0 or prev_bbw <= 0:
            return False

        recent = self.candles_5m[-n:]
        prev = self.candles_5m[-(2 * n) : -n]
        recent_vol = mean(c.volume for c in recent)
        prev_vol = mean(c.volume for c in prev)
        if prev_vol <= 0:
            return False

        return (
            recent_atr <= self.cfg.atr_shrink_ratio * prev_atr
            and recent_bbw <= self.cfg.bbw_shrink_ratio * prev_bbw
            and recent_vol <= self.cfg.vol_shrink_ratio * prev_vol
        )

    def _is_breakout_up_5m(self, orderbook_imbalance: float | None) -> bool:
        if self.setup.box_high is None or len(self.candles_5m) < 21:
            return False

        now = self.candles_5m[-1]
        atr5 = atr(self.candles_5m, 14)
        if atr5 is None:
            return False
        avg_vol20 = mean(c.volume for c in self.candles_5m[-20:])

        cond_price = now.close > self.setup.box_high + (self.cfg.breakout_buffer_atr * atr5)
        cond_vol = now.volume >= self.cfg.breakout_vol_spike * avg_vol20

        if self.cfg.use_orderbook_filter:
            if orderbook_imbalance is None:
                return False
            cond_book = orderbook_imbalance >= self.cfg.orderbook_imbalance_th
        else:
            cond_book = True

        return cond_price and cond_vol and cond_book

    def _is_retest_entry_1m(self, breakout_level: float) -> bool:
        if len(self.candles_1m) < 16:
            return False
        now = self.candles_1m[-1]
        prev = self.candles_1m[-2]
        atr1 = atr(self.candles_1m, 14)
        if atr1 is None:
            return False

        near_level = abs(now.close - breakout_level) <= (self.cfg.retest_tol_atr * atr1)
        reclaim = now.close > breakout_level
        if not (near_level and reclaim):
            return False

        if self.cfg.confirm_bos:
            return now.close > prev.high
        return True

    def _calc_stop_1m(self) -> float | None:
        if len(self.candles_1m) < 6:
            return None
        atr1 = atr(self.candles_1m, 14)
        if atr1 is None:
            return None
        low = min(c.low for c in self.candles_1m[-5:])
        return low - (self.cfg.stop_buffer_atr * atr1)

    def _calc_qty(self, entry: float, stop: float) -> float:
        r = entry - stop
        if r <= 0:
            return 0.0
        risk_amount = self.equity * self.cfg.risk_per_trade
        return risk_amount / r

    def _handle_enter_pending(self, candle_1m: Candle) -> Decision:
        if self.pending_order is None:
            self.state = State.WAIT_RETEST
            return Decision(self.state, "HOLD", "Missing pending order")

        elapsed = (candle_1m.ts_end - self.pending_order.created_at).total_seconds()
        if elapsed > self.pending_order.timeout_sec:
            self.pending_order = None
            self.state = State.WAIT_RETEST
            return Decision(self.state, "CANCEL_BUY", "Entry timeout")

        order = self.pending_order
        if candle_1m.low <= order.price <= candle_1m.high:
            stop = self._calc_stop_1m()
            if stop is None or order.price <= stop:
                self.pending_order = None
                self.state = State.WAIT_COMPRESSION
                return Decision(self.state, "CANCEL_BUY", "Stop invalid on fill")

            r = order.price - stop
            self.position = Position(
                entry=order.price,
                stop=stop,
                qty=order.qty,
                r=r,
                tp1_price=order.price + (self.cfg.tp1_r * r),
                tp2_price=order.price + (self.cfg.tp2_r * r),
            )
            self.pending_order = None
            self.state = State.IN_POSITION
            return Decision(self.state, "BUY_FILLED", "Entry filled")

        return Decision(self.state, "HOLD", "Waiting entry fill")

    def _manage_position(self, candle_1m: Candle) -> Decision:
        if self.position is None:
            self.state = State.IDLE
            return Decision(self.state, "HOLD", "Position missing")

        p = self.position
        if candle_1m.low <= p.stop:
            self._close_position(-1.0)
            return Decision(self.state, "SELL_ALL", "Stop loss")

        if (not p.tp1_done) and candle_1m.high >= p.tp1_price:
            p.tp1_done = True
            if not p.moved_to_be:
                p.stop = max(p.stop, p.entry)
                p.moved_to_be = True
            return Decision(self.state, "SELL_PARTIAL", "TP1 reached")

        if candle_1m.high >= p.tp2_price:
            self._close_position(2.0)
            return Decision(self.state, "SELL_ALL", "TP2 reached")

        if self.setup.box_high is not None and self.candles_5m:
            if self.candles_5m[-1].close < self.setup.box_high:
                self._close_position(0.0)
                return Decision(self.state, "SELL_ALL", "Failed breakout")

        if self.cfg.trail_ob and p.tp1_done and len(self.candles_1m) >= 6:
            trail_low = min(c.low for c in self.candles_1m[-5:])
            atr1 = atr(self.candles_1m, 14)
            if atr1 is not None:
                new_stop = max(p.entry, trail_low - self.cfg.stop_buffer_atr * atr1)
                p.stop = max(p.stop, new_stop)

        return Decision(self.state, "HOLD", "Position managed")

    def _close_position(self, realized_r: float) -> None:
        self.daily_realized_r += realized_r
        if realized_r < 0:
            self.consec_losses += 1
        else:
            self.consec_losses = 0

        self.position = None
        self.pending_order = None
        self.state = State.IDLE

        if self.daily_realized_r <= -self.cfg.daily_max_loss_r:
            self.state = State.HALT_DAILY
            return

        if self.consec_losses >= self.cfg.max_consec_losses:
            now = self.candles_1m[-1].ts_end if self.candles_1m else datetime.now()
            self.cooldown_until = now + timedelta(minutes=self.cfg.cooldown_minutes)
            self.state = State.COOLDOWN

    def _push_resample(self, candle_1m: Candle) -> None:
        self._bucket_5m.append(candle_1m)
        if len(self._bucket_5m) == 5:
            self.candles_5m.append(self._aggregate(self._bucket_5m))
            self._bucket_5m = []

        self._bucket_15m.append(candle_1m)
        if len(self._bucket_15m) == 15:
            self.candles_15m.append(self._aggregate(self._bucket_15m))
            self._bucket_15m = []

    def _aggregate(self, candles: list[Candle]) -> Candle:
        return Candle(
            open=candles[0].open,
            high=max(c.high for c in candles),
            low=min(c.low for c in candles),
            close=candles[-1].close,
            volume=sum(c.volume for c in candles),
            ts_end=candles[-1].ts_end,
        )

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Optional

from .brokers import Broker
from .config import Settings
from .indicators import atr, bb_width, ema, mean_non_null, slope_last
from .models import (
    Candle,
    CompressionBox,
    MarketMode,
    PendingEntry,
    Position,
    RiskStats,
    TradeResult,
    StrategyEvent,
    StrategyState,
)
from .utils import floor_to_step, round_price_down_krw


class BreakoutRetestStrategy:
    def __init__(self, settings: Settings, broker: Broker):
        self.settings = settings
        self.broker = broker

        self.state = StrategyState.IDLE
        self.mode = MarketMode.NO_TRADE
        self.equity_krw = settings.initial_equity_krw

        self.risk = RiskStats(current_day=datetime.now(UTC).date())
        self.box: Optional[CompressionBox] = None
        self.breakout_level: Optional[float] = None
        self.breakout_time: Optional[datetime] = None
        self.pending_entry: Optional[PendingEntry] = None
        self.position: Optional[Position] = None
        self.closed_trades: list[TradeResult] = []

    def on_new_candle(
        self,
        candles_1m: list[Candle],
        candles_5m: list[Candle],
        candles_15m: list[Candle],
        orderbook_imbalance: Optional[float] = None,
    ) -> list[StrategyEvent]:
        if not candles_1m:
            return []
        now = candles_1m[-1].ts_end
        events: list[StrategyEvent] = []
        self._roll_day(now)

        if self.state == StrategyState.HALT_DAILY and self.risk.halted_day == now.date():
            return events
        if self.state == StrategyState.HALT_DAILY and self.risk.halted_day != now.date():
            self._transition(StrategyState.IDLE, now, "new day reset", events)
        if self.state == StrategyState.COOLDOWN:
            if self.risk.cooldown_until and now < self.risk.cooldown_until:
                return events
            self._transition(StrategyState.IDLE, now, "cooldown finished", events)

        if self.state == StrategyState.ENTER_PENDING:
            self._handle_enter_pending(now, events)
            return events
        if self.state == StrategyState.IN_POSITION:
            self._handle_in_position(candles_1m, candles_5m, now, events)
            return events

        self.mode = self._get_mode(candles_15m)
        if self.state in {StrategyState.IDLE, StrategyState.WAIT_COMPRESSION, StrategyState.WAIT_BREAKOUT, StrategyState.WAIT_RETEST}:
            if self.mode != MarketMode.TREND:
                self._clear_setup_only()
                self._transition(StrategyState.IDLE, now, f"mode={self.mode.value}", events)
                return events

        if self.state == StrategyState.IDLE:
            self._clear_setup_only()
            self._transition(StrategyState.WAIT_COMPRESSION, now, "trend mode active", events)

        if self.state == StrategyState.WAIT_COMPRESSION:
            box = self._detect_compression_box(candles_5m)
            if box:
                self.box = box
                self._transition(
                    StrategyState.WAIT_BREAKOUT,
                    now,
                    f"compression box high={box.high:.4f} low={box.low:.4f}",
                    events,
                )
            return events

        if self.state == StrategyState.WAIT_BREAKOUT:
            if not self.box:
                self._transition(StrategyState.WAIT_COMPRESSION, now, "missing compression box", events)
                return events
            if self._is_breakout_up(candles_5m, orderbook_imbalance):
                self.breakout_level = self.box.high
                self.breakout_time = now
                self._transition(
                    StrategyState.WAIT_RETEST,
                    now,
                    f"breakout detected at {self.breakout_level:.4f}",
                    events,
                )
            elif self._compression_invalidated(candles_5m):
                self._transition(StrategyState.WAIT_COMPRESSION, now, "compression invalidated", events)
            return events

        if self.state == StrategyState.WAIT_RETEST:
            if not self.breakout_time or not self.breakout_level:
                self._transition(StrategyState.WAIT_COMPRESSION, now, "missing breakout context", events)
                return events
            if now > self.breakout_time + timedelta(minutes=self.settings.retest_max_bars):
                self._clear_setup_only()
                self._transition(StrategyState.WAIT_COMPRESSION, now, "retest timeout", events)
                return events
            self._handle_wait_retest(candles_1m, now, events)
            return events

        return events

    def pop_closed_trades(self) -> list[TradeResult]:
        trades = self.closed_trades[:]
        self.closed_trades.clear()
        return trades

    def _roll_day(self, now: datetime) -> None:
        if now.date() == self.risk.current_day:
            return
        self.risk.current_day = now.date()
        self.risk.daily_realized_r = 0.0
        self.risk.halted_day = None

    def _transition(
        self,
        next_state: StrategyState,
        now: datetime,
        message: str,
        events: list[StrategyEvent],
    ) -> None:
        if self.state == next_state and not message:
            return
        self.state = next_state
        events.append(StrategyEvent(ts=now, state=next_state, message=message))

    def _clear_setup_only(self) -> None:
        self.box = None
        self.breakout_level = None
        self.breakout_time = None
        self.pending_entry = None

    def _get_mode(self, candles_15m: list[Candle]) -> MarketMode:
        closes = [c.close for c in candles_15m]
        ema_fast = ema(closes, self.settings.ema_fast)
        ema_slow = ema(closes, self.settings.ema_slow)
        slope = slope_last(ema_fast, self.settings.trend_slope_lookback)
        if ema_fast and ema_slow and ema_fast[-1] and ema_slow[-1] and slope is not None:
            if ema_fast[-1] > ema_slow[-1] and slope >= self.settings.slope_min:
                return MarketMode.TREND
        atr15 = atr(candles_15m, 14)
        if atr15 and atr15[-1] and atr15[-1] > 0:
            return MarketMode.RANGE
        return MarketMode.NO_TRADE

    def _detect_compression_box(self, candles_5m: list[Candle]) -> Optional[CompressionBox]:
        lb = self.settings.comp_lookback
        if len(candles_5m) < lb * 2 + 30:
            return None

        atr5 = atr(candles_5m, 14)
        bbw5 = bb_width([c.close for c in candles_5m], period=20, k=2)
        vols = [c.volume for c in candles_5m]

        last_atr = mean_non_null(atr5[-lb:])
        prev_atr = mean_non_null(atr5[-lb * 2 : -lb])
        last_bbw = mean_non_null(bbw5[-lb:])
        prev_bbw = mean_non_null(bbw5[-lb * 2 : -lb])
        last_vol = sum(vols[-lb:]) / lb
        prev_vol = sum(vols[-lb * 2 : -lb]) / lb

        if None in (last_atr, prev_atr, last_bbw, prev_bbw):
            return None
        if prev_atr == 0 or prev_bbw == 0 or prev_vol == 0:
            return None

        is_compression = (
            last_atr <= self.settings.atr_shrink_ratio * prev_atr
            and last_bbw <= self.settings.bbw_shrink_ratio * prev_bbw
            and last_vol <= self.settings.vol_shrink_ratio * prev_vol
        )
        if not is_compression:
            return None

        segment = candles_5m[-lb:]
        return CompressionBox(
            high=max(c.high for c in segment),
            low=min(c.low for c in segment),
        )

    def _compression_invalidated(self, candles_5m: list[Candle]) -> bool:
        if not self.box or len(candles_5m) < self.settings.comp_lookback:
            return False
        segment = candles_5m[-self.settings.comp_lookback :]
        high = max(c.high for c in segment)
        low = min(c.low for c in segment)
        return high > self.box.high * 1.005 or low < self.box.low * 0.995

    def _is_breakout_up(self, candles_5m: list[Candle], orderbook_imbalance: Optional[float]) -> bool:
        if not self.box or len(candles_5m) < 21:
            return False
        atr5 = atr(candles_5m, 14)
        atr_now = atr5[-1]
        if atr_now is None:
            return False
        last = candles_5m[-1]
        vol_mean = sum(c.volume for c in candles_5m[-20:]) / 20

        cond_price = last.close > (self.box.high + self.settings.breakout_buffer_atr * atr_now)
        cond_vol = last.volume >= (self.settings.breakout_vol_spike * vol_mean)
        if self.settings.use_orderbook_filter:
            if orderbook_imbalance is None:
                return False
            cond_ob = orderbook_imbalance >= self.settings.orderbook_imbalance_th
        else:
            cond_ob = True
        return cond_price and cond_vol and cond_ob

    def _handle_wait_retest(self, candles_1m: list[Candle], now: datetime, events: list[StrategyEvent]) -> None:
        assert self.breakout_level is not None
        if len(candles_1m) < 20:
            return
        atr1 = atr(candles_1m, 14)
        atr_now = atr1[-1]
        if atr_now is None or atr_now <= 0:
            return
        cur = candles_1m[-1]
        prev = candles_1m[-2]
        tol = self.settings.retest_tol_atr * atr_now

        near_level = abs(cur.close - self.breakout_level) <= tol or abs(cur.low - self.breakout_level) <= tol
        reclaim = cur.close >= self.breakout_level
        bos_ok = (cur.close > prev.high) if self.settings.confirm_bos else True
        if not (near_level and reclaim and bos_ok):
            return

        stop = self._calc_stop(candles_1m, atr_now)
        entry = round_price_down_krw(self.breakout_level)
        if stop is None or entry <= stop:
            self._transition(StrategyState.WAIT_COMPRESSION, now, "invalid stop/entry", events)
            return

        r_per_unit = entry - stop
        if r_per_unit / entry < self.settings.min_risk_ratio:
            self._transition(StrategyState.WAIT_COMPRESSION, now, "R too small", events)
            return

        risk_amount = self.equity_krw * self.settings.risk_per_trade
        qty = floor_to_step(risk_amount / r_per_unit, self.settings.qty_step)
        if qty <= 0:
            self._transition(StrategyState.WAIT_COMPRESSION, now, "qty <= 0", events)
            return
        if qty * entry < self.settings.min_order_krw:
            self._transition(StrategyState.WAIT_COMPRESSION, now, "min order notional failed", events)
            return

        order_id = self.broker.place_limit_buy(self.settings.market, entry, qty)
        self.pending_entry = PendingEntry(
            order_id=order_id,
            price=entry,
            stop_price=stop,
            qty=qty,
            created_at=now,
            expires_at=now + timedelta(seconds=60),
        )
        self._transition(
            StrategyState.ENTER_PENDING,
            now,
            f"entry order placed id={order_id} qty={qty:.6f} price={entry:.4f}",
            events,
        )

    def _calc_stop(self, candles_1m: list[Candle], atr_now: float) -> Optional[float]:
        if not candles_1m:
            return None
        lookback = candles_1m[-5:]
        swing_low = min(c.low for c in lookback)
        stop = swing_low - 0.1 * atr_now
        return round_price_down_krw(stop)

    def _handle_enter_pending(self, now: datetime, events: list[StrategyEvent]) -> None:
        if not self.pending_entry:
            self._transition(StrategyState.WAIT_RETEST, now, "missing pending entry", events)
            return
        status = self.broker.get_order_status(self.pending_entry.order_id)
        if status.is_filled:
            fill_price = status.avg_price if status.avg_price else self.pending_entry.price
            if not self.breakout_level:
                self._transition(StrategyState.WAIT_COMPRESSION, now, "missing breakout level on fill", events)
                return

            stop_price = self.pending_entry.stop_price
            if stop_price >= fill_price:
                stop_price = round_price_down_krw(fill_price * (1 - self.settings.min_risk_ratio))

            r_per_unit = fill_price - stop_price
            position = Position(
                entry_price=fill_price,
                stop_price=stop_price,
                qty_total=self.pending_entry.qty,
                qty_open=self.pending_entry.qty,
                r_per_unit=r_per_unit,
                tp1_price=fill_price + self.settings.tp1_r * r_per_unit,
                tp2_price=fill_price + self.settings.tp2_r * r_per_unit,
                box_high=self.breakout_level,
                opened_at=now,
            )
            self.position = position
            self.pending_entry = None
            self._transition(
                StrategyState.IN_POSITION,
                now,
                f"entry filled qty={position.qty_total:.6f} at {fill_price:.4f}, stop={position.stop_price:.4f}",
                events,
            )
            return

        if now >= self.pending_entry.expires_at:
            self.broker.cancel_order(self.pending_entry.order_id)
            self.pending_entry = None
            if self.breakout_time and now <= self.breakout_time + timedelta(minutes=self.settings.retest_max_bars):
                self._transition(StrategyState.WAIT_RETEST, now, "entry timeout, retry retest", events)
            else:
                self._transition(StrategyState.WAIT_COMPRESSION, now, "entry timeout", events)

    def _handle_in_position(
        self,
        candles_1m: list[Candle],
        candles_5m: list[Candle],
        now: datetime,
        events: list[StrategyEvent],
    ) -> None:
        if not self.position:
            self._transition(StrategyState.IDLE, now, "position missing", events)
            return
        cur = candles_1m[-1]

        if cur.low <= self.position.stop_price:
            self._close_all(now, self.position.stop_price, "stop hit", events)
            return

        if not self.position.tp1_done and cur.high >= self.position.tp1_price:
            qty = self.position.qty_total * self.settings.tp1_partial
            self._sell_qty(qty=qty, price_hint=self.position.tp1_price)
            self.position.tp1_done = True
            if not self.position.moved_to_be:
                self.position.stop_price = max(self.position.stop_price, self.position.entry_price)
                self.position.moved_to_be = True
            events.append(
                StrategyEvent(
                    ts=now,
                    state=self.state,
                    message=f"TP1 filled qty={qty:.6f}, stop->BE {self.position.stop_price:.4f}",
                )
            )

        if self.position.qty_open <= 0:
            self._finalize_trade(now, events, "position closed after TP1")
            return

        if self.settings.trail_ob and self.position.tp1_done and len(candles_1m) >= 5:
            swing_low = min(c.low for c in candles_1m[-5:])
            atr1 = atr(candles_1m, 14)
            atr_now = atr1[-1] if atr1 else None
            if atr_now:
                new_stop = swing_low - 0.1 * atr_now
                new_stop = max(new_stop, self.position.entry_price)
                new_stop = round_price_down_krw(new_stop)
                if new_stop > self.position.stop_price:
                    self.position.stop_price = new_stop
                    events.append(
                        StrategyEvent(
                            ts=now,
                            state=self.state,
                            message=f"trail stop updated -> {new_stop:.4f}",
                        )
                    )

        if cur.high >= self.position.tp2_price:
            self._close_all(now, self.position.tp2_price, "TP2 reached", events)
            return

        if candles_5m and candles_5m[-1].close < self.position.box_high:
            self._close_all(now, cur.close, "box re-entry invalidation", events)

    def _sell_qty(self, qty: float, price_hint: float) -> None:
        if not self.position or qty <= 0:
            return
        qty = min(qty, self.position.qty_open)
        if qty <= 0:
            return
        status = self.broker.place_market_sell(self.settings.market, qty)
        filled_qty = status.filled_qty if status.filled_qty > 0 else qty
        fill_price = status.avg_price if status.avg_price is not None else price_hint
        pnl = (fill_price - self.position.entry_price) * filled_qty
        self.position.realized_pnl_krw += pnl
        self.position.qty_open -= filled_qty
        self.equity_krw += pnl

    def _close_all(self, now: datetime, price_hint: float, reason: str, events: list[StrategyEvent]) -> None:
        if not self.position:
            return
        self._sell_qty(self.position.qty_open, price_hint)
        self._transition(StrategyState.EXIT_PENDING, now, reason, events)
        self._finalize_trade(now, events, reason)

    def _finalize_trade(self, now: datetime, events: list[StrategyEvent], reason: str) -> None:
        if not self.position:
            self._transition(StrategyState.IDLE, now, "no position to finalize", events)
            return
        position = self.position
        risk_amount = position.risk_amount_krw
        trade_r = position.realized_pnl_krw / risk_amount if risk_amount > 0 else 0.0
        self.risk.daily_realized_r += trade_r
        if trade_r < 0:
            self.risk.consecutive_losses += 1
        else:
            self.risk.consecutive_losses = 0

        summary = (
            f"{reason} | tradeR={trade_r:.3f} dailyR={self.risk.daily_realized_r:.3f} "
            f"equity={self.equity_krw:.0f}krw"
        )

        self.closed_trades.append(
            TradeResult(
                opened_at=position.opened_at,
                closed_at=now,
                entry_price=position.entry_price,
                stop_price=position.stop_price,
                tp1_price=position.tp1_price,
                tp2_price=position.tp2_price,
                qty_total=position.qty_total,
                realized_pnl_krw=position.realized_pnl_krw,
                trade_r=trade_r,
                reason=reason,
                daily_realized_r_after=self.risk.daily_realized_r,
                consecutive_losses_after=self.risk.consecutive_losses,
                equity_after_krw=self.equity_krw,
            )
        )

        self.position = None
        self._clear_setup_only()

        if self.risk.daily_realized_r <= -self.settings.daily_max_loss_r:
            self.risk.halted_day = now.date()
            self._transition(StrategyState.HALT_DAILY, now, "daily max loss reached", events)
            events.append(StrategyEvent(ts=now, state=self.state, message=summary))
            return
        if self.risk.consecutive_losses >= self.settings.max_consec_losses:
            self.risk.cooldown_until = now + timedelta(minutes=self.settings.cooldown_minutes)
            self._transition(StrategyState.COOLDOWN, now, "max consecutive losses reached", events)
            events.append(StrategyEvent(ts=now, state=self.state, message=summary))
            return

        self._transition(StrategyState.IDLE, now, summary, events)

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum
from typing import Optional


class StrategyState(str, Enum):
    IDLE = "IDLE"
    WAIT_COMPRESSION = "WAIT_COMPRESSION"
    WAIT_BREAKOUT = "WAIT_BREAKOUT"
    WAIT_RETEST = "WAIT_RETEST"
    ENTER_PENDING = "ENTER_PENDING"
    IN_POSITION = "IN_POSITION"
    EXIT_PENDING = "EXIT_PENDING"
    COOLDOWN = "COOLDOWN"
    HALT_DAILY = "HALT_DAILY"


class MarketMode(str, Enum):
    TREND = "TREND_MODE"
    RANGE = "RANGE_MODE"
    NO_TRADE = "NO_TRADE"


@dataclass(frozen=True, slots=True)
class Candle:
    ts_end: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float


@dataclass(slots=True)
class CompressionBox:
    high: float
    low: float

    @property
    def mid(self) -> float:
        return (self.high + self.low) / 2.0


@dataclass(slots=True)
class PendingEntry:
    order_id: str
    price: float
    stop_price: float
    qty: float
    created_at: datetime
    expires_at: datetime


@dataclass(slots=True)
class Position:
    entry_price: float
    stop_price: float
    qty_total: float
    qty_open: float
    r_per_unit: float
    tp1_price: float
    tp2_price: float
    box_high: float
    opened_at: datetime
    tp1_done: bool = False
    moved_to_be: bool = False
    realized_pnl_krw: float = 0.0

    @property
    def risk_amount_krw(self) -> float:
        return self.r_per_unit * self.qty_total


@dataclass(slots=True)
class RiskStats:
    current_day: date
    daily_realized_r: float = 0.0
    consecutive_losses: int = 0
    cooldown_until: Optional[datetime] = None
    halted_day: Optional[date] = None


@dataclass(frozen=True, slots=True)
class OrderStatus:
    order_id: str
    state: str
    filled_qty: float
    avg_price: Optional[float]
    raw: dict = field(default_factory=dict)

    @property
    def is_filled(self) -> bool:
        return self.state == "done" and self.filled_qty > 0

    @property
    def is_open(self) -> bool:
        return self.state == "wait"


@dataclass(frozen=True, slots=True)
class StrategyEvent:
    ts: datetime
    state: StrategyState
    message: str


@dataclass(frozen=True, slots=True)
class TradeResult:
    opened_at: datetime
    closed_at: datetime
    entry_price: float
    stop_price: float
    tp1_price: float
    tp2_price: float
    qty_total: float
    realized_pnl_krw: float
    trade_r: float
    reason: str
    daily_realized_r_after: float
    consecutive_losses_after: int
    equity_after_krw: float

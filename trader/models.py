from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class Mode(str, Enum):
    TREND = "TREND"
    RANGE = "RANGE"
    NO_TRADE = "NO_TRADE"


class State(str, Enum):
    IDLE = "IDLE"
    WAIT_COMPRESSION = "WAIT_COMPRESSION"
    WAIT_BREAKOUT = "WAIT_BREAKOUT"
    WAIT_RETEST = "WAIT_RETEST"
    ENTER_PENDING = "ENTER_PENDING"
    IN_POSITION = "IN_POSITION"
    EXIT_PENDING = "EXIT_PENDING"
    COOLDOWN = "COOLDOWN"
    HALT_DAILY = "HALT_DAILY"


@dataclass(frozen=True)
class Candle:
    open: float
    high: float
    low: float
    close: float
    volume: float
    ts_end: datetime


@dataclass
class Setup:
    box_high: float | None = None
    box_low: float | None = None
    breakout_level: float | None = None
    breakout_time: datetime | None = None


@dataclass
class Position:
    entry: float
    stop: float
    qty: float
    r: float
    tp1_price: float
    tp2_price: float
    tp1_done: bool = False
    moved_to_be: bool = False


@dataclass
class PendingOrder:
    side: str
    price: float
    qty: float
    created_at: datetime
    timeout_sec: int = 60

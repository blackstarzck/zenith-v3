from __future__ import annotations

from dataclasses import dataclass
import os

from .env import ensure_env_loaded


@dataclass(frozen=True)
class StrategyConfig:
    risk_per_trade: float = 0.005
    daily_max_loss_r: float = 2.0
    max_consec_losses: int = 3
    cooldown_minutes: int = 60

    ema_fast: int = 20
    ema_slow: int = 50
    trend_slope_lookback: int = 6
    slope_min: float = 0.0

    comp_lookback: int = 12
    atr_shrink_ratio: float = 0.75
    bbw_shrink_ratio: float = 0.75
    vol_shrink_ratio: float = 0.80

    breakout_buffer_atr: float = 0.10
    breakout_vol_spike: float = 1.5

    retest_max_bars: int = 10
    retest_tol_atr: float = 0.20
    confirm_bos: bool = True

    tp1_r: float = 1.0
    tp1_partial: float = 0.5
    tp2_r: float = 2.0
    trail_ob: bool = True

    use_orderbook_filter: bool = True
    orderbook_imbalance_th: float = 0.58
    use_trade_filter: bool = False

    stop_buffer_atr: float = 0.10
    min_r_percent: float = 0.0015


@dataclass(frozen=True)
class UpbitCredentials:
    access_key: str
    secret_key: str


def load_upbit_credentials() -> UpbitCredentials:
    ensure_env_loaded()
    access_key = os.getenv("UPBIT_ACCESS_KEY", "").strip()
    secret_key = os.getenv("UPBIT_SECRET_KEY", "").strip()
    if not access_key or not secret_key:
        raise ValueError("Missing UPBIT_ACCESS_KEY or UPBIT_SECRET_KEY in environment")
    return UpbitCredentials(access_key=access_key, secret_key=secret_key)

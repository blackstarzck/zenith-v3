from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover
    load_dotenv = None


def _get_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "y", "on"}


def _get_int(name: str, default: int) -> int:
    value = os.getenv(name)
    return int(value) if value is not None else default


def _get_float(name: str, default: float) -> float:
    value = os.getenv(name)
    return float(value) if value is not None else default


def _load_api_keys_from_docs() -> dict[str, str]:
    # Fallback source when env values were saved into docs/api-key.md.
    path = Path("docs") / "api-key.md"
    if not path.exists():
        return {}
    out: dict[str, str] = {}
    try:
        content = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        content = path.read_text(encoding="cp949", errors="ignore")
    for line in content.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        out[key.strip()] = value.strip()
    return out


@dataclass(slots=True)
class Settings:
    access_key: str
    secret_key: str
    market: str = "KRW-XRP"
    poll_seconds: int = 5
    warmup_1m_count: int = 500
    initial_equity_krw: float = 1_000_000.0
    dry_run: bool = True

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

    min_order_krw: float = 5_000.0
    min_risk_ratio: float = 0.0015
    qty_step: float = 0.000001

    supabase_url: str = ""
    supabase_secret_key: str = ""
    supabase_publishable_key: str = ""
    supabase_events_table: str = "bot_events"
    supabase_trades_table: str = "bot_trade_results"
    supabase_timeout_sec: int = 10
    supabase_enabled: bool = True

    @classmethod
    def from_env(cls) -> "Settings":
        if load_dotenv is not None:
            load_dotenv()
        docs_kv = _load_api_keys_from_docs()

        def env_or_docs(name: str, default: str = "") -> str:
            val = os.getenv(name)
            if val is not None and val != "":
                return val
            return docs_kv.get(name, default)

        return cls(
            access_key=env_or_docs("UPBIT_ACCESS_KEY", ""),
            secret_key=env_or_docs("UPBIT_SECRET_KEY", ""),
            market=os.getenv("MARKET", "KRW-XRP"),
            poll_seconds=_get_int("POLL_SECONDS", 5),
            warmup_1m_count=_get_int("WARMUP_1M_COUNT", 500),
            initial_equity_krw=_get_float("INITIAL_EQUITY_KRW", 1_000_000.0),
            dry_run=_get_bool("DRY_RUN", True),
            use_orderbook_filter=_get_bool("USE_ORDERBOOK_FILTER", True),
            confirm_bos=_get_bool("CONFIRM_BOS", True),
            trail_ob=_get_bool("TRAIL_OB", True),
            supabase_url=env_or_docs("SUPABASE_URL", ""),
            supabase_secret_key=env_or_docs("SUPABASE_SECRET_KEY", ""),
            supabase_publishable_key=env_or_docs("SUPABASE_PUBLISHABLE_KEY", ""),
            supabase_events_table=os.getenv("SUPABASE_EVENTS_TABLE", "bot_events"),
            supabase_trades_table=os.getenv("SUPABASE_TRADES_TABLE", "bot_trade_results"),
            supabase_timeout_sec=_get_int("SUPABASE_TIMEOUT_SEC", 10),
            supabase_enabled=_get_bool("SUPABASE_ENABLED", True),
        )

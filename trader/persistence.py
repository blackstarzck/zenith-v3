from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
import json
import os
import time
from urllib import error, request
from uuid import uuid4

from .engine import Decision, StrategyEngine
from .localization import action_ko, mode_ko, reason_ko, state_ko, to_kst
from .env import ensure_env_loaded
from .models import Candle

JsonValue = None | bool | int | float | str | list["JsonValue"] | dict[str, "JsonValue"]


@dataclass(frozen=True)
class SupabaseCredentials:
    url: str
    service_role_key: str


def load_supabase_credentials() -> SupabaseCredentials:
    ensure_env_loaded()
    url = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
    key = (
        os.getenv("SUPABASE_SECRET_KEY", "").strip()
        or os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    )
    if not url or not key:
        raise ValueError("Missing SUPABASE_URL or SUPABASE_SECRET_KEY in environment")
    return SupabaseCredentials(url=url, service_role_key=key)


class SupabaseEventStore:
    credentials: SupabaseCredentials
    table: str
    timeout_sec: float
    run_id: str

    def __init__(self, credentials: SupabaseCredentials, table: str = "trading_events", timeout_sec: float = 8.0):
        self.credentials = credentials
        self.table = table
        self.timeout_sec = timeout_sec
        self.run_id = str(uuid4())

    def persist_decision(self, candle: Candle, decision: Decision, engine: StrategyEngine) -> None:
        row: dict[str, JsonValue] = {
            "run_id": self.run_id,
            "event_ts": to_kst(datetime.now(UTC)).isoformat(),
            "candle_ts": to_kst(candle.ts_end).isoformat(),
            "candle_open": candle.open,
            "candle_high": candle.high,
            "candle_low": candle.low,
            "candle_close": candle.close,
            "candle_volume": candle.volume,
            "state": state_ko(decision.state.value),
            "action": action_ko(decision.action),
            "reason": reason_ko(decision.reason),
            "mode": mode_ko(engine.mode.value),
            "equity": engine.equity,
            "daily_realized_r": engine.daily_realized_r,
            "consec_losses": engine.consec_losses,
            "has_position": engine.position is not None,
            "has_pending_order": engine.pending_order is not None,
            "position": self._position_payload(engine),
            "setup": self._setup_payload(engine),
        }
        self._insert_row(row)

    def _insert_row(self, row: dict[str, JsonValue]) -> None:
        endpoint = f"{self.credentials.url}/rest/v1/{self.table}"
        data = json.dumps([row]).encode("utf-8")
        headers = {
            "apikey": self.credentials.service_role_key,
            "Authorization": f"Bearer {self.credentials.service_role_key}",
            "Content-Type": "application/json",
            "Prefer": "return=minimal",
        }

        last_error: Exception | None = None
        for attempt in range(3):
            req = request.Request(endpoint, data=data, headers=headers, method="POST")
            try:
                with request.urlopen(req, timeout=self.timeout_sec):
                    return
            except error.HTTPError as exc:
                if exc.code in (429, 500, 502, 503, 504):
                    last_error = exc
                    time.sleep(0.2 * (2.0**attempt))
                    continue
                body = exc.read().decode("utf-8", errors="ignore")
                raise RuntimeError(f"Supabase HTTP {exc.code}: {body}") from exc
            except error.URLError as exc:
                last_error = exc
                time.sleep(0.2 * (2.0**attempt))

        if last_error is not None:
            raise RuntimeError(f"Supabase insert failed after retries: {last_error}")

    @staticmethod
    def _position_payload(engine: StrategyEngine) -> dict[str, JsonValue] | None:
        position = engine.position
        if position is None:
            return None
        return {
            "entry": position.entry,
            "stop": position.stop,
            "qty": position.qty,
            "r": position.r,
            "tp1_price": position.tp1_price,
            "tp2_price": position.tp2_price,
            "tp1_done": position.tp1_done,
            "moved_to_be": position.moved_to_be,
        }

    @staticmethod
    def _setup_payload(engine: StrategyEngine) -> dict[str, JsonValue]:
        return {
            "box_high": engine.setup.box_high,
            "box_low": engine.setup.box_low,
            "breakout_level": engine.setup.breakout_level,
            "breakout_time": engine.setup.breakout_time.isoformat() if engine.setup.breakout_time else None,
        }


def build_event_store_from_env() -> SupabaseEventStore:
    credentials = load_supabase_credentials()
    table = os.getenv("SUPABASE_TRADING_TABLE", "trading_events").strip() or "trading_events"
    return SupabaseEventStore(credentials=credentials, table=table)

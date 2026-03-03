from __future__ import annotations

from typing import Any

import requests

from .config import Settings
from .models import StrategyEvent, TradeResult


class SupabasePersistence:
    def __init__(self, settings: Settings):
        self.url = settings.supabase_url.rstrip("/")
        self.table_events = settings.supabase_events_table
        self.table_trades = settings.supabase_trades_table
        self.timeout = settings.supabase_timeout_sec
        self.market = settings.market
        self.dry_run = settings.dry_run

        self.key = settings.supabase_secret_key or settings.supabase_publishable_key
        self.enabled = bool(settings.supabase_enabled and self.url and self.key and self.table_events and self.table_trades)

        self._session = requests.Session()

    def _headers(self) -> dict[str, str]:
        assert self.key is not None
        return {
            "apikey": self.key,
            "Authorization": f"Bearer {self.key}",
            "Content-Type": "application/json",
            "Prefer": "return=minimal",
        }

    def _insert_rows(self, table: str, rows: list[dict[str, Any]]) -> None:
        if not self.enabled or not rows:
            return
        endpoint = f"{self.url}/rest/v1/{table}"
        response = self._session.post(endpoint, headers=self._headers(), json=rows, timeout=self.timeout)
        response.raise_for_status()

    def save_events(self, events: list[StrategyEvent]) -> None:
        if not events:
            return
        rows = [
            {
                "ts": event.ts.isoformat(),
                "state": event.state.value,
                "message": event.message,
                "market": self.market,
                "dry_run": self.dry_run,
            }
            for event in events
        ]
        self._insert_rows(self.table_events, rows)

    def save_trades(self, trades: list[TradeResult]) -> None:
        if not trades:
            return
        rows = [
            {
                "opened_at": trade.opened_at.isoformat(),
                "closed_at": trade.closed_at.isoformat(),
                "market": self.market,
                "dry_run": self.dry_run,
                "entry_price": trade.entry_price,
                "stop_price": trade.stop_price,
                "tp1_price": trade.tp1_price,
                "tp2_price": trade.tp2_price,
                "qty_total": trade.qty_total,
                "realized_pnl_krw": trade.realized_pnl_krw,
                "trade_r": trade.trade_r,
                "reason": trade.reason,
                "daily_realized_r_after": trade.daily_realized_r_after,
                "consecutive_losses_after": trade.consecutive_losses_after,
                "equity_after_krw": trade.equity_after_krw,
            }
            for trade in trades
        ]
        self._insert_rows(self.table_trades, rows)

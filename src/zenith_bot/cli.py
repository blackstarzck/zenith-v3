from __future__ import annotations

import argparse
import sys
from pathlib import Path

try:
    from .config import Settings
    from .engine import TradingEngine
except ImportError:
    # Allow direct script execution: python src/zenith_bot/cli.py
    src_root = Path(__file__).resolve().parents[1]
    if str(src_root) not in sys.path:
        sys.path.insert(0, str(src_root))
    from zenith_bot.config import Settings
    from zenith_bot.engine import TradingEngine


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Zenith v2 trading bot")
    p.add_argument("--once", action="store_true", help="run single evaluation and exit")
    p.add_argument("--market", type=str, default=None, help="market, e.g. KRW-XRP")
    p.add_argument("--poll-seconds", type=int, default=None, help="polling interval seconds")
    p.add_argument("--warmup", type=int, default=None, help="warmup 1m candles")
    p.add_argument("--equity", type=float, default=None, help="initial equity KRW")
    p.add_argument("--live", action="store_true", help="disable dry-run and use private order API")
    return p


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    settings = Settings.from_env()
    if args.market:
        settings.market = args.market
    if args.poll_seconds is not None:
        settings.poll_seconds = args.poll_seconds
    if args.warmup is not None:
        settings.warmup_1m_count = args.warmup
    if args.equity is not None:
        settings.initial_equity_krw = args.equity
    if args.live:
        settings.dry_run = False

    engine = TradingEngine(settings)
    if args.once:
        engine.run_once()
    else:
        engine.run_forever()


if __name__ == "__main__":
    main()

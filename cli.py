#!/usr/bin/env python3
"""
Binance Futures Testnet – Trading Bot CLI
=========================================

Usage examples
--------------
# Place a MARKET BUY
python cli.py order --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001

# Place a LIMIT SELL
python cli.py order --symbol ETHUSDT --side SELL --type LIMIT --quantity 0.01 --price 3000

# Place a STOP_MARKET BUY (bonus order type)
python cli.py order --symbol BTCUSDT --side BUY --type STOP_MARKET --quantity 0.001 --stop-price 65000

# Show account balances
python cli.py account

# List open orders
python cli.py open-orders --symbol BTCUSDT
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from decimal import Decimal
from typing import NoReturn

from bot import (
    BinanceFuturesClient,
    BinanceAPIError,
    BinanceNetworkError,
    place_order,
    validate_all,
    setup_logging,
    get_logger,
)

# ── Colour helpers ─────────────────────────────────────────────────────────────
_G = "\033[32m"
_R = "\033[31m"
_Y = "\033[33m"
_C = "\033[36m"
_W = "\033[1m"
_X = "\033[0m"

BANNER = f"""
{_C}╔══════════════════════════════════════════════╗
║   Binance Futures Testnet  •  Trading Bot    ║
╚══════════════════════════════════════════════╝{_X}
"""


def _die(message: str, code: int = 1) -> NoReturn:
    print(f"\n  {_R}Error:{_X} {message}\n", file=sys.stderr)
    sys.exit(code)


# ── Credential loading ─────────────────────────────────────────────────────────

def _load_credentials(args: argparse.Namespace) -> tuple[str, str]:
    """
    Priority: CLI flags → environment variables → .env file (simple key=value).
    """
    api_key = getattr(args, "api_key", None) or os.environ.get("BINANCE_API_KEY", "")
    api_secret = getattr(args, "api_secret", None) or os.environ.get("BINANCE_API_SECRET", "")

    # Fallback: read a minimal .env in the current directory
    if not (api_key and api_secret):
        env_path = os.path.join(os.path.dirname(__file__), ".env")
        if os.path.isfile(env_path):
            with open(env_path) as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith("#"):
                        continue
                    if "=" in line:
                        k, _, v = line.partition("=")
                        k, v = k.strip(), v.strip().strip('"').strip("'")
                        if k == "BINANCE_API_KEY" and not api_key:
                            api_key = v
                        elif k == "BINANCE_API_SECRET" and not api_secret:
                            api_secret = v

    if not api_key:
        _die(
            "Binance API key not found.\n"
            "  Set BINANCE_API_KEY env var, create a .env file, or pass --api-key."
        )
    if not api_secret:
        _die(
            "Binance API secret not found.\n"
            "  Set BINANCE_API_SECRET env var, create a .env file, or pass --api-secret."
        )
    return api_key, api_secret


# ── Sub-command handlers ───────────────────────────────────────────────────────

def cmd_order(args: argparse.Namespace, client: BinanceFuturesClient) -> None:
    logger = get_logger("cli.order")

    # Validate all inputs together (raises ValueError with clear messages)
    try:
        validated = validate_all(
            symbol=args.symbol,
            side=args.side,
            order_type=args.type,
            quantity=args.quantity,
            price=args.price,
            stop_price=args.stop_price,
        )
    except ValueError as exc:
        logger.error("Input validation failed: %s", exc)
        _die(str(exc))

    logger.info(
        "CLI order command: %s %s %s qty=%s",
        validated["side"], validated["order_type"], validated["symbol"], validated["quantity"],
    )

    try:
        place_order(
            client=client,
            symbol=validated["symbol"],
            side=validated["side"],
            order_type=validated["order_type"],
            quantity=validated["quantity"],
            price=validated["price"],
            stop_price=validated["stop_price"],
        )
    except (BinanceAPIError, BinanceNetworkError) as exc:
        _die(str(exc))


def cmd_account(args: argparse.Namespace, client: BinanceFuturesClient) -> None:
    logger = get_logger("cli.account")
    logger.info("Fetching account information")

    try:
        account = client.get_account()
    except (BinanceAPIError, BinanceNetworkError) as exc:
        logger.error("Failed to fetch account: %s", exc)
        _die(str(exc))

    print(f"\n{_W}{'─'*60}{_X}")
    print(f"  {_W}ACCOUNT OVERVIEW{_X}")
    print(f"{'─'*60}")
    print(f"  {'Can Trade':<20} {_G if account.get('canTrade') else _R}{account.get('canTrade')}{_X}")
    print(f"  {'Total Wallet Bal':<20} {account.get('totalWalletBalance', '—')} USDT")
    print(f"  {'Unrealised PnL':<20} {account.get('totalUnrealizedProfit', '—')} USDT")
    print(f"  {'Available Balance':<20} {account.get('availableBalance', '—')} USDT")

    assets = [a for a in account.get("assets", []) if float(a.get("walletBalance", 0)) > 0]
    if assets:
        print(f"\n  {_W}Non-zero assets:{_X}")
        for asset in assets:
            print(f"    {asset['asset']:<8} {asset['walletBalance']}")

    print(f"{_W}{'─'*60}{_X}\n")


def cmd_open_orders(args: argparse.Namespace, client: BinanceFuturesClient) -> None:
    logger = get_logger("cli.open_orders")
    symbol = args.symbol.upper() if args.symbol else None
    logger.info("Fetching open orders (symbol=%s)", symbol or "ALL")

    try:
        orders = client.get_open_orders(symbol=symbol)
    except (BinanceAPIError, BinanceNetworkError) as exc:
        logger.error("Failed to fetch open orders: %s", exc)
        _die(str(exc))

    if not orders:
        print(f"\n  {_Y}No open orders found.{_X}\n")
        return

    print(f"\n{_W}{'─'*60}{_X}")
    print(f"  {_W}OPEN ORDERS  ({len(orders)}){_X}")
    print(f"{'─'*60}")
    for o in orders:
        side_c = _G if o.get("side") == "BUY" else _R
        print(
            f"  [{o['orderId']}] {side_c}{o.get('side')}{_X} {o.get('type')}"
            f"  {o.get('symbol')}  qty={o.get('origQty')}  price={o.get('price')}"
            f"  status={_Y}{o.get('status')}{_X}"
        )
    print(f"{_W}{'─'*60}{_X}\n")


# ── Argument parser ────────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trading_bot",
        description="Binance Futures Testnet – simple trading bot",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )

    # Global options
    parser.add_argument("--api-key",    dest="api_key",    metavar="KEY",    help="Binance API key (overrides env)")
    parser.add_argument("--api-secret", dest="api_secret", metavar="SECRET", help="Binance API secret (overrides env)")
    parser.add_argument("--base-url",   dest="base_url",   default="https://testnet.binancefuture.com",
                        help="Testnet base URL (default: %(default)s)")
    parser.add_argument("--log-level",  dest="log_level",  default="INFO",
                        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
                        help="Console log verbosity (default: %(default)s)")
    parser.add_argument("-v", "--verbose", action="store_true",
                        help="Shorthand for --log-level DEBUG")

    subparsers = parser.add_subparsers(dest="command", metavar="COMMAND")
    subparsers.required = True

    # ── order sub-command ──────────────────────────────────────────────────────
    order_p = subparsers.add_parser("order", help="Place a new order")
    order_p.add_argument("--symbol",     required=True,  metavar="SYM",  help="Trading pair, e.g. BTCUSDT")
    order_p.add_argument("--side",       required=True,  choices=["BUY", "SELL"], help="Order direction")
    order_p.add_argument("--type",       required=True,  dest="type",
                         choices=["MARKET", "LIMIT", "STOP_MARKET"],
                         help="Order type")
    order_p.add_argument("--quantity",   required=True,  type=str, metavar="QTY",   help="Base asset quantity")
    order_p.add_argument("--price",      default=None,   type=str, metavar="PRICE", help="Limit price (LIMIT orders)")
    order_p.add_argument("--stop-price", default=None,   dest="stop_price", type=str,
                         metavar="STOP",  help="Stop trigger price (STOP_MARKET orders)")

    # ── account sub-command ────────────────────────────────────────────────────
    subparsers.add_parser("account", help="Show account balances")

    # ── open-orders sub-command ────────────────────────────────────────────────
    oo_p = subparsers.add_parser("open-orders", help="List open orders")
    oo_p.add_argument("--symbol", default=None, metavar="SYM", help="Filter by symbol")

    return parser


# ── Entry point ────────────────────────────────────────────────────────────────

def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    log_level = "DEBUG" if args.verbose else args.log_level
    setup_logging(log_level)
    logger = get_logger("cli")

    print(BANNER)

    api_key, api_secret = _load_credentials(args)

    try:
        client = BinanceFuturesClient(
            api_key=api_key,
            api_secret=api_secret,
            base_url=args.base_url,
        )
    except ValueError as exc:
        _die(str(exc))

    # Dispatch
    dispatch = {
        "order":       cmd_order,
        "account":     cmd_account,
        "open-orders": cmd_open_orders,
    }

    handler = dispatch.get(args.command)
    if handler is None:
        parser.print_help()
        sys.exit(1)

    handler(args, client)


if __name__ == "__main__":
    main()

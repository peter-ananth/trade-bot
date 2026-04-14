"""
Order placement orchestration.

Sits between the CLI layer (cli.py) and the raw API client (client.py).
Handles:
  * calling the client
  * pretty-printing the request summary and response
  * returning a structured result dict for programmatic use
"""

from __future__ import annotations

import json
from decimal import Decimal
from typing import Any, Dict, Optional

from .client import BinanceFuturesClient, BinanceAPIError, BinanceNetworkError
from .logging_config import get_logger


logger = get_logger("orders")

# ANSI colours
_G = "\033[32m"   # green
_R = "\033[31m"   # red
_Y = "\033[33m"   # yellow
_B = "\033[34m"   # blue
_C = "\033[36m"   # cyan
_W = "\033[1m"    # bold
_X = "\033[0m"    # reset


def _hr(char: str = "─", width: int = 60) -> str:
    return char * width


def _fmt_val(val: Any) -> str:
    if val is None:
        return "—"
    return str(val)


def print_order_summary(
    symbol: str,
    side: str,
    order_type: str,
    quantity: Decimal,
    price: Optional[Decimal],
    stop_price: Optional[Decimal],
) -> None:
    """Print a formatted summary of the order about to be placed."""
    side_colour = _G if side == "BUY" else _R
    print()
    print(f"{_W}{_hr()}{_X}")
    print(f"  {_W}ORDER REQUEST SUMMARY{_X}")
    print(_hr())
    print(f"  {'Symbol':<16} {_C}{symbol}{_X}")
    print(f"  {'Side':<16} {side_colour}{side}{_X}")
    print(f"  {'Type':<16} {_Y}{order_type}{_X}")
    print(f"  {'Quantity':<16} {_fmt_val(quantity)}")
    if price is not None:
        print(f"  {'Price':<16} {_fmt_val(price)}")
    if stop_price is not None:
        print(f"  {'Stop Price':<16} {_fmt_val(stop_price)}")
    print(f"{_W}{_hr()}{_X}")
    print()


def print_order_response(response: Dict[str, Any]) -> None:
    """Pretty-print relevant fields from the exchange's order response."""
    print(f"{_W}{_hr()}{_X}")
    print(f"  {_W}ORDER RESPONSE{_X}")
    print(_hr())

    fields = [
        ("Order ID",      response.get("orderId")),
        ("Client OID",    response.get("clientOrderId")),
        ("Symbol",        response.get("symbol")),
        ("Side",          response.get("side")),
        ("Type",          response.get("type")),
        ("Status",        response.get("status")),
        ("Orig Qty",      response.get("origQty")),
        ("Executed Qty",  response.get("executedQty")),
        ("Avg Price",     response.get("avgPrice") or response.get("price")),
        ("Stop Price",    response.get("stopPrice") or None),
        ("Time in Force", response.get("timeInForce")),
        ("Reduce Only",   response.get("reduceOnly")),
        ("Created",       response.get("updateTime")),
    ]

    for label, value in fields:
        if value is None or value == "" or value == "0" or value == "0.00000000":
            # Skip zero/empty optional fields for cleaner output
            if label in ("Stop Price", "Avg Price", "Client OID", "Reduce Only"):
                continue
        colour = ""
        if label == "Status":
            colour = _G if str(value) in ("FILLED", "NEW") else _Y
        elif label == "Side":
            colour = _G if str(value) == "BUY" else _R
        print(f"  {label:<16} {colour}{_fmt_val(value)}{_X}")

    print(f"{_W}{_hr()}{_X}")


def place_order(
    client: BinanceFuturesClient,
    symbol: str,
    side: str,
    order_type: str,
    quantity: Decimal,
    price: Optional[Decimal] = None,
    stop_price: Optional[Decimal] = None,
) -> Dict[str, Any]:
    """
    Orchestrate a single order placement.

    Returns the raw exchange response dict on success.
    Raises BinanceAPIError or BinanceNetworkError on failure (after logging).
    """
    print_order_summary(symbol, side, order_type, quantity, price, stop_price)

    logger.info(
        "Submitting %s %s order: symbol=%s qty=%s price=%s stop=%s",
        side, order_type, symbol, quantity, price, stop_price,
    )

    try:
        response = client.place_order(
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=price,
            stop_price=stop_price,
        )
    except BinanceAPIError as exc:
        logger.error("Order rejected by exchange: %s", exc)
        print(f"\n  {_R}✗ ORDER FAILED{_X}  –  {exc}\n")
        raise
    except BinanceNetworkError as exc:
        logger.error("Network error while placing order: %s", exc)
        print(f"\n  {_R}✗ NETWORK ERROR{_X}  –  {exc}\n")
        raise

    logger.info(
        "Order accepted: orderId=%s status=%s executedQty=%s avgPrice=%s",
        response.get("orderId"),
        response.get("status"),
        response.get("executedQty"),
        response.get("avgPrice"),
    )
    logger.debug("Full response: %s", json.dumps(response, indent=2))

    print_order_response(response)
    print(f"\n  {_G}✓ ORDER PLACED SUCCESSFULLY{_X}\n")

    return response

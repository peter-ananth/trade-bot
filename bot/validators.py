"""
Input validation for trading bot CLI parameters.
All public functions raise ValueError with a human-readable message on failure.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Optional


VALID_SIDES = {"BUY", "SELL"}
VALID_ORDER_TYPES = {"MARKET", "LIMIT", "STOP_MARKET"}

# Rough sanity caps – not exchange limits, just guard against typos
MAX_QUANTITY = Decimal("1_000_000")
MAX_PRICE = Decimal("10_000_000")


def validate_symbol(symbol: str) -> str:
    """Uppercase and verify the symbol looks like a futures pair."""
    symbol = symbol.strip().upper()
    if not symbol:
        raise ValueError("Symbol must not be empty.")
    if len(symbol) < 3:
        raise ValueError(f"Symbol '{symbol}' is too short to be valid.")
    # Futures symbols are purely alphanumeric (BTCUSDT, ETHUSDT, …)
    if not symbol.isalnum():
        raise ValueError(
            f"Symbol '{symbol}' contains invalid characters. "
            "Expected only letters and digits (e.g. BTCUSDT)."
        )
    return symbol


def validate_side(side: str) -> str:
    """Validate and normalise BUY / SELL."""
    side = side.strip().upper()
    if side not in VALID_SIDES:
        raise ValueError(
            f"Side '{side}' is invalid. Choose from: {', '.join(sorted(VALID_SIDES))}."
        )
    return side


def validate_order_type(order_type: str) -> str:
    """Validate and normalise MARKET / LIMIT / STOP_MARKET."""
    order_type = order_type.strip().upper()
    if order_type not in VALID_ORDER_TYPES:
        raise ValueError(
            f"Order type '{order_type}' is invalid. "
            f"Choose from: {', '.join(sorted(VALID_ORDER_TYPES))}."
        )
    return order_type


def validate_quantity(quantity: str | float) -> Decimal:
    """Parse and validate a positive numeric quantity."""
    try:
        qty = Decimal(str(quantity))
    except InvalidOperation:
        raise ValueError(f"Quantity '{quantity}' is not a valid number.")
    if qty <= 0:
        raise ValueError("Quantity must be greater than zero.")
    if qty > MAX_QUANTITY:
        raise ValueError(f"Quantity {qty} exceeds the sanity limit of {MAX_QUANTITY}.")
    return qty


def validate_price(price: str | float | None, order_type: str) -> Optional[Decimal]:
    """
    Parse and validate price.

    - MARKET orders: price must be None / omitted.
    - LIMIT / STOP_MARKET orders: price is required and must be positive.
    """
    order_type = order_type.strip().upper()

    if order_type in ("MARKET", "STOP_MARKET"):
        if price is not None and str(price).strip() not in ("", "0", "0.0"):
            raise ValueError(f"Price must not be supplied for {order_type} orders.")
        return None

    # LIMIT requires a price
    if price is None or str(price).strip() == "":
        raise ValueError(f"Price is required for {order_type} orders.")

    try:
        p = Decimal(str(price))
    except InvalidOperation:
        raise ValueError(f"Price '{price}' is not a valid number.")

    if p <= 0:
        raise ValueError("Price must be greater than zero.")
    if p > MAX_PRICE:
        raise ValueError(f"Price {p} exceeds the sanity limit of {MAX_PRICE}.")
    return p


def validate_stop_price(stop_price: str | float | None, order_type: str) -> Optional[Decimal]:
    """Validate stop price – only used for STOP_MARKET orders."""
    if order_type.upper() != "STOP_MARKET":
        return None
    if stop_price is None or str(stop_price).strip() == "":
        raise ValueError("Stop price is required for STOP_MARKET orders.")
    try:
        sp = Decimal(str(stop_price))
    except InvalidOperation:
        raise ValueError(f"Stop price '{stop_price}' is not a valid number.")
    if sp <= 0:
        raise ValueError("Stop price must be greater than zero.")
    return sp


def validate_all(
    *,
    symbol: str,
    side: str,
    order_type: str,
    quantity: str | float,
    price: str | float | None = None,
    stop_price: str | float | None = None,
) -> dict:
    """
    Run all validators and return a clean dict of typed values.
    Raises ValueError on the first failure encountered.
    """
    sym = validate_symbol(symbol)
    sd = validate_side(side)
    ot = validate_order_type(order_type)
    qty = validate_quantity(quantity)
    prc = validate_price(price, ot)
    stp = validate_stop_price(stop_price, ot)

    return {
        "symbol": sym,
        "side": sd,
        "order_type": ot,
        "quantity": qty,
        "price": prc,
        "stop_price": stp,
    }

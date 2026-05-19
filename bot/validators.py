"""
validators.py - Pure input validation for order parameters.

All functions raise ValueError with human-friendly messages on bad input.
No side effects, no I/O — safe to unit-test in isolation.
"""

import re
from decimal import Decimal, InvalidOperation

from bot.logging_config import get_logger

logger = get_logger(__name__)

# ------------------------------------------------------------------ #
#  Constants                                                           #
# ------------------------------------------------------------------ #

VALID_SIDES = frozenset({"BUY", "SELL"})

VALID_ORDER_TYPES = frozenset({
    "MARKET",
    "LIMIT",
    "STOP",
    "STOP_MARKET",
    "TAKE_PROFIT",
    "TAKE_PROFIT_MARKET",
    "TRAILING_STOP_MARKET",
})

# Order types that require a stopPrice
STOP_ORDER_TYPES = frozenset({
    "STOP",
    "STOP_MARKET",
    "TAKE_PROFIT",
    "TAKE_PROFIT_MARKET",
    "TRAILING_STOP_MARKET",
})

# Order types that require a limit price + timeInForce
LIMIT_ORDER_TYPES = frozenset({"LIMIT", "STOP", "TAKE_PROFIT"})

# Binance symbol: 1-20 uppercase alphanumeric characters
_SYMBOL_RE = re.compile(r"^[A-Z0-9]{1,20}$")


# ------------------------------------------------------------------ #
#  Individual field validators                                         #
# ------------------------------------------------------------------ #

def validate_symbol(symbol: str) -> str:
    """Return the normalised symbol or raise ValueError."""
    if not isinstance(symbol, str) or not symbol.strip():
        raise ValueError("Symbol must be a non-empty string.")
    s = symbol.strip().upper()
    if not _SYMBOL_RE.match(s):
        raise ValueError(
            f"Invalid symbol '{symbol}'. "
            "Use 1-20 uppercase alphanumeric characters (e.g. BTCUSDT)."
        )
    logger.debug("Symbol validated: %s", s)
    return s


def validate_side(side: str) -> str:
    """Return 'BUY' or 'SELL', or raise ValueError."""
    if not isinstance(side, str) or not side.strip():
        raise ValueError("Side must be a non-empty string.")
    s = side.strip().upper()
    if s not in VALID_SIDES:
        raise ValueError(
            f"Invalid side '{side}'. Must be one of: {', '.join(sorted(VALID_SIDES))}."
        )
    return s


def validate_order_type(order_type: str) -> str:
    """Return the normalised order type or raise ValueError."""
    if not isinstance(order_type, str) or not order_type.strip():
        raise ValueError("Order type must be a non-empty string.")
    t = order_type.strip().upper()
    if t not in VALID_ORDER_TYPES:
        raise ValueError(
            f"Invalid order type '{order_type}'. "
            f"Supported types: {', '.join(sorted(VALID_ORDER_TYPES))}."
        )
    return t


def validate_positive_decimal(value: str, field_name: str) -> str:
    """
    Parse *value* as a positive Decimal and return its canonical string.
    Raises ValueError with a message that includes *field_name*.
    """
    if value is None:
        raise ValueError(f"{field_name} is required.")
    try:
        d = Decimal(str(value).strip())
    except InvalidOperation:
        raise ValueError(
            f"Invalid {field_name} '{value}'. Must be a positive number."
        )
    if d <= 0:
        raise ValueError(f"{field_name} must be > 0. Got: {value}.")
    # Normalise: strip trailing zeros but keep at least one decimal place
    normalised = format(d.normalize(), "f")
    return normalised


def validate_quantity(quantity: str) -> str:
    return validate_positive_decimal(quantity, "quantity")


def validate_price(price: str) -> str:
    return validate_positive_decimal(price, "price")


def validate_stop_price(stop_price: str) -> str:
    return validate_positive_decimal(stop_price, "stop-price")


# ------------------------------------------------------------------ #
#  Cross-field validator                                               #
# ------------------------------------------------------------------ #

def validate_order_params(
    symbol: str,
    side: str,
    order_type: str,
    quantity: str,
    price: str | None = None,
    stop_price: str | None = None,
) -> dict:
    """
    Validate all order parameters together and return a clean params dict
    ready to be forwarded to BinanceClient.place_order().

    Raises ValueError with a descriptive message on any invalid input.
    """
    params: dict = {
        "symbol":   validate_symbol(symbol),
        "side":     validate_side(side),
        "type":     validate_order_type(order_type),
        "quantity": validate_quantity(quantity),
    }

    order_type_clean = params["type"]

    # --- LIMIT / STOP / TAKE_PROFIT: need price + timeInForce ---
    if order_type_clean in LIMIT_ORDER_TYPES:
        if price is None:
            raise ValueError(f"{order_type_clean} orders require --price.")
        params["price"] = validate_price(price)
        params["timeInForce"] = "GTC"

    # --- Stop-triggered orders: need stopPrice ---
    if order_type_clean in STOP_ORDER_TYPES:
        if stop_price is None:
            raise ValueError(f"{order_type_clean} orders require --stop-price.")
        params["stopPrice"] = validate_stop_price(stop_price)

    logger.debug("Validated order params: %s", params)
    return params

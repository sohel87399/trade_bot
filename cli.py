"""
cli.py - Command-line interface for the Binance Futures Testnet trading bot.

Usage examples:
  python cli.py place  --symbol BTCUSDT --side BUY  --type MARKET --quantity 0.01
  python cli.py place  --symbol BTCUSDT --side SELL --type LIMIT  --quantity 0.01 --price 70000
  python cli.py place  --symbol BTCUSDT --side SELL --type STOP_MARKET --quantity 0.01 --stop-price 58000
  python cli.py orders
  python cli.py orders --symbol BTCUSDT
  python cli.py cancel --symbol BTCUSDT --order-id 4611891
  python cli.py price  --symbol BTCUSDT
"""

import argparse
import os
import sys

from dotenv import load_dotenv

from bot.logging_config import setup_logging, get_logger
from bot.client import BinanceClient
from bot.orders import OrderManager

# Initialise environment and logging before anything else
load_dotenv()
setup_logging()
logger = get_logger(__name__)


# ------------------------------------------------------------------ #
#  Credential helper                                                   #
# ------------------------------------------------------------------ #

def _get_client() -> BinanceClient:
    """Load credentials from environment and return a BinanceClient."""
    api_key    = os.getenv("BINANCE_API_KEY",    "").strip()
    api_secret = os.getenv("BINANCE_API_SECRET", "").strip()

    if not api_key or not api_secret:
        print(
            "\n❌  Missing credentials.\n"
            "   Copy .env.example → .env and fill in your testnet API key/secret.\n"
            "   Get them at: https://testnet.binancefuture.com\n"
        )
        logger.error("Missing BINANCE_API_KEY or BINANCE_API_SECRET in environment.")
        sys.exit(1)

    try:
        return BinanceClient(api_key, api_secret)
    except ValueError as exc:
        print(f"\n❌  {exc}")
        sys.exit(1)


# ------------------------------------------------------------------ #
#  Sub-command handlers                                                #
# ------------------------------------------------------------------ #

def cmd_place(args: argparse.Namespace) -> None:
    """Handle the `place` sub-command."""
    client  = _get_client()
    manager = OrderManager(client)

    result = manager.place_order(
        symbol     = args.symbol,
        side       = args.side,
        order_type = args.type,
        quantity   = args.quantity,
        price      = args.price,
        stop_price = args.stop_price,
    )
    OrderManager.print_order_response(result)
    sys.exit(0 if result["success"] else 1)


def cmd_orders(args: argparse.Namespace) -> None:
    """Handle the `orders` sub-command."""
    client  = _get_client()
    manager = OrderManager(client)
    symbol  = args.symbol.upper() if args.symbol else None
    orders  = manager.get_open_orders(symbol)

    if not orders:
        label = f" for {symbol}" if symbol else ""
        print(f"\n  No open orders found{label}.")
        return

    sep = "─" * 80
    label = f" for {symbol}" if symbol else ""
    print(f"\n{sep}")
    print(f"  OPEN ORDERS{label}  ({len(orders)} found)")
    print(sep)
    for o in orders:
        price_str = o.get("price", "N/A")
        print(
            f"  id={o['orderId']:<12}  {o['symbol']:<12}  {o['side']:<5}  "
            f"{o['type']:<22}  qty={o['origQty']:<10}  "
            f"price={price_str:<12}  status={o['status']}"
        )
    print(sep)


def cmd_cancel(args: argparse.Namespace) -> None:
    """Handle the `cancel` sub-command."""
    client  = _get_client()
    manager = OrderManager(client)
    symbol  = args.symbol.upper()
    result  = manager.cancel_order(symbol, args.order_id)

    if result["success"]:
        print(f"\n✅  Order {args.order_id} on {symbol} cancelled successfully.")
    else:
        print(f"\n❌  Cancel failed: {result['error']}")
        sys.exit(1)


def cmd_price(args: argparse.Namespace) -> None:
    """Handle the `price` sub-command."""
    client = _get_client()
    symbol = args.symbol.upper()
    try:
        price = client.get_price(symbol)
        print(f"\n  {symbol} mark price: ${price:,.4f}")
    except Exception as exc:
        print(f"\n❌  {exc}")
        logger.error("Failed to fetch price for %s: %s", symbol, exc)
        sys.exit(1)


# ------------------------------------------------------------------ #
#  Argument parser                                                     #
# ------------------------------------------------------------------ #

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trading_bot",
        description="Binance Futures Testnet Trading Bot",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python cli.py place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01\n"
            "  python cli.py place --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.01 --price 70000\n"
            "  python cli.py orders --symbol BTCUSDT\n"
            "  python cli.py cancel --symbol BTCUSDT --order-id 4611891\n"
            "  python cli.py price  --symbol BTCUSDT\n"
        ),
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # ── place ──────────────────────────────────────────────────────── #
    p_place = sub.add_parser("place", help="Place a new order")
    p_place.add_argument(
        "--symbol", required=True,
        help="Trading pair symbol, e.g. BTCUSDT",
    )
    p_place.add_argument(
        "--side", required=True, choices=["BUY", "SELL"],
        help="Order direction",
    )
    p_place.add_argument(
        "--type", required=True, dest="type",
        choices=[
            "MARKET", "LIMIT", "STOP_MARKET", "STOP",
            "TAKE_PROFIT", "TAKE_PROFIT_MARKET", "TRAILING_STOP_MARKET",
        ],
        help="Order type",
    )
    p_place.add_argument(
        "--quantity", required=True,
        help="Order quantity (e.g. 0.01)",
    )
    p_place.add_argument(
        "--price", default=None,
        help="Limit price — required for LIMIT / STOP / TAKE_PROFIT",
    )
    p_place.add_argument(
        "--stop-price", default=None, dest="stop_price",
        help="Stop trigger price — required for STOP_MARKET / STOP / TAKE_PROFIT_MARKET",
    )
    p_place.set_defaults(func=cmd_place)

    # ── orders ─────────────────────────────────────────────────────── #
    p_orders = sub.add_parser("orders", help="List all open orders")
    p_orders.add_argument(
        "--symbol", default=None,
        help="Filter by symbol (optional)",
    )
    p_orders.set_defaults(func=cmd_orders)

    # ── cancel ─────────────────────────────────────────────────────── #
    p_cancel = sub.add_parser("cancel", help="Cancel an open order")
    p_cancel.add_argument("--symbol",   required=True, help="Trading pair symbol")
    p_cancel.add_argument(
        "--order-id", required=True, type=int, dest="order_id",
        help="Numeric order ID to cancel",
    )
    p_cancel.set_defaults(func=cmd_cancel)

    # ── price ──────────────────────────────────────────────────────── #
    p_price = sub.add_parser("price", help="Get current mark price for a symbol")
    p_price.add_argument("--symbol", required=True, help="Trading pair symbol")
    p_price.set_defaults(func=cmd_price)

    return parser


# ------------------------------------------------------------------ #
#  Entry point                                                         #
# ------------------------------------------------------------------ #

def main() -> None:
    parser = build_parser()
    args   = parser.parse_args()

    # Log the command (mask credentials — they are never in args)
    logger.info("CLI command: %s | args: %s", args.command, vars(args))

    args.func(args)


if __name__ == "__main__":
    main()

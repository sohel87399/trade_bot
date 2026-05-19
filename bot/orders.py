"""
orders.py - Order placement logic and response formatting.

Sits between the CLI layer (cli.py) and the HTTP layer (client.py).
Knows about order types and display; knows nothing about argparse or HTTP.
"""

from __future__ import annotations

from bot.client import BinanceClient, BinanceAPIError, NetworkError
from bot.validators import validate_order_params
from bot.logging_config import get_logger

logger = get_logger(__name__)

_SEP = "─" * 52


class OrderManager:
    """
    High-level order operations built on top of BinanceClient.

    All place_* methods return a result dict:
        {"success": True,  "raw": <API response dict>}
        {"success": False, "error": <str>, "stage": <str>}

    They never raise — errors are captured so the CLI can handle exit codes.
    """

    def __init__(self, client: BinanceClient):
        self.client = client

    # ------------------------------------------------------------------ #
    #  Core place_order                                                    #
    # ------------------------------------------------------------------ #

    def place_order(
        self,
        symbol: str,
        side: str,
        order_type: str,
        quantity: str,
        price: str | None = None,
        stop_price: str | None = None,
    ) -> dict:
        """
        Validate inputs, print a request summary, call the API, and return
        a normalised result dict.
        """
        # 1. Validate all inputs
        try:
            params = validate_order_params(
                symbol, side, order_type, quantity, price, stop_price
            )
        except ValueError as exc:
            logger.warning("Validation error: %s", exc)
            return {"success": False, "error": str(exc), "stage": "validation"}

        # 2. Show what we are about to send
        self._print_request_summary(params)

        # 3. Hit the API
        try:
            raw = self.client.place_order(**params)
            logger.info(
                "Order placed successfully | orderId=%s status=%s",
                raw.get("orderId"), raw.get("status"),
            )
            return {"success": True, "raw": raw, "params": params}

        except BinanceAPIError as exc:
            logger.error("Binance API error: %s", exc)
            return {
                "success": False,
                "error": str(exc),
                "stage": "api",
                "code": exc.code,
            }
        except NetworkError as exc:
            logger.error("Network error: %s", exc)
            return {"success": False, "error": str(exc), "stage": "network"}
        except Exception as exc:  # pragma: no cover
            logger.exception("Unexpected error placing order: %s", exc)
            return {
                "success": False,
                "error": f"Unexpected error: {exc}",
                "stage": "unknown",
            }

    # ------------------------------------------------------------------ #
    #  Convenience wrappers                                                #
    # ------------------------------------------------------------------ #

    def place_market_order(self, symbol: str, side: str, quantity: str) -> dict:
        """Place a MARKET order."""
        return self.place_order(symbol, side, "MARKET", quantity)

    def place_limit_order(
        self, symbol: str, side: str, quantity: str, price: str
    ) -> dict:
        """Place a LIMIT GTC order."""
        return self.place_order(symbol, side, "LIMIT", quantity, price=price)

    def place_stop_market_order(
        self, symbol: str, side: str, quantity: str, stop_price: str
    ) -> dict:
        """Place a STOP_MARKET order."""
        return self.place_order(
            symbol, side, "STOP_MARKET", quantity, stop_price=stop_price
        )

    # ------------------------------------------------------------------ #
    #  Order management                                                    #
    # ------------------------------------------------------------------ #

    def get_open_orders(self, symbol: str | None = None) -> list:
        """Return a list of open orders (empty list on error)."""
        try:
            orders = self.client.get_open_orders(symbol)
            logger.info("Fetched %d open order(s)%s",
                        len(orders), f" for {symbol}" if symbol else "")
            return orders
        except (BinanceAPIError, NetworkError) as exc:
            logger.error("Failed to fetch open orders: %s", exc)
            print(f"\n❌  Could not fetch orders: {exc}")
            return []

    def cancel_order(self, symbol: str, order_id: int) -> dict:
        """Cancel an open order by orderId."""
        try:
            result = self.client.cancel_order(symbol, order_id)
            logger.info("Cancelled order %s on %s", order_id, symbol)
            return {"success": True, "raw": result}
        except (BinanceAPIError, NetworkError) as exc:
            logger.error("Failed to cancel order %s: %s", order_id, exc)
            return {"success": False, "error": str(exc)}

    # ------------------------------------------------------------------ #
    #  Display helpers                                                     #
    # ------------------------------------------------------------------ #

    @staticmethod
    def _print_request_summary(params: dict) -> None:
        """Print a formatted table of the order parameters being sent."""
        print(f"\n{_SEP}")
        print("  ORDER REQUEST SUMMARY")
        print(_SEP)
        for key, value in params.items():
            print(f"  {key:<20}: {value}")
        print(_SEP)

    @staticmethod
    def print_order_response(result: dict) -> None:
        """Pretty-print the result returned by place_order()."""
        if not result["success"]:
            stage = result.get("stage", "unknown")
            error = result.get("error", "Unknown error")
            print(f"\n❌  ORDER FAILED  [{stage}]")
            print(f"   {error}")
            return

        raw = result["raw"]

        # Determine the best price to display
        avg_price = raw.get("avgPrice", "0")
        limit_price = raw.get("price", "0")
        display_price = (
            avg_price
            if avg_price and avg_price != "0"
            else limit_price if limit_price and limit_price != "0"
            else "N/A"
        )

        print(f"\n✅  ORDER PLACED SUCCESSFULLY")
        print(_SEP)
        fields = [
            ("orderId",      raw.get("orderId",      "N/A")),
            ("symbol",       raw.get("symbol",       "N/A")),
            ("side",         raw.get("side",         "N/A")),
            ("type",         raw.get("type",         "N/A")),
            ("status",       raw.get("status",       "N/A")),
            ("origQty",      raw.get("origQty",      "N/A")),
            ("executedQty",  raw.get("executedQty",  "N/A")),
            ("avgPrice",     display_price),
        ]
        stop = raw.get("stopPrice", "0")
        if stop and stop != "0":
            fields.append(("stopPrice", stop))
        fields.append(("updateTime", raw.get("updateTime", "N/A")))

        for label, value in fields:
            print(f"  {label:<20}: {value}")
        print(_SEP)

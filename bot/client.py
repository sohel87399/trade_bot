"""
client.py - Binance Futures Testnet REST API client.

Responsibilities:
  - HMAC-SHA256 request signing
  - HTTP session management with retries
  - Uniform error normalisation (BinanceAPIError / NetworkError)
  - Debug-level request/response logging

Nothing in this module knows about order types, CLI, or display logic.
"""

import hashlib
import hmac
import time
from urllib.parse import urlencode

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from bot.logging_config import get_logger

logger = get_logger(__name__)

BASE_URL = "https://testnet.binancefuture.com"

# Retry on transient server/network errors (not on 4xx client errors)
_RETRY_STRATEGY = Retry(
    total=3,
    backoff_factor=0.5,
    status_forcelist=[500, 502, 503, 504],
    allowed_methods=["GET", "POST", "DELETE"],
    raise_on_status=False,
)


class BinanceClient:
    """
    Low-level Binance Futures Testnet REST client.

    All public methods return parsed JSON dicts/lists.
    All errors are raised as BinanceAPIError or NetworkError.
    """

    def __init__(self, api_key: str, api_secret: str):
        if not api_key or not api_secret:
            raise ValueError("api_key and api_secret must not be empty.")
        self._api_key = api_key
        self._api_secret = api_secret.encode()

        adapter = HTTPAdapter(max_retries=_RETRY_STRATEGY)
        self.session = requests.Session()
        self.session.mount("https://", adapter)
        self.session.headers.update({
            "X-MBX-APIKEY": self._api_key,
            "Content-Type": "application/x-www-form-urlencoded",
        })
        logger.info("BinanceClient initialised → %s", BASE_URL)

    # ------------------------------------------------------------------ #
    #  Private helpers                                                     #
    # ------------------------------------------------------------------ #

    def _sign(self, params: dict) -> dict:
        """Stamp params with server timestamp and HMAC-SHA256 signature."""
        params["timestamp"] = int(time.time() * 1000)
        query_string = urlencode(params)
        params["signature"] = hmac.new(
            self._api_secret, query_string.encode(), hashlib.sha256
        ).hexdigest()
        return params

    def _request(
        self,
        method: str,
        path: str,
        params: dict | None = None,
        signed: bool = True,
    ) -> dict | list:
        """
        Execute an HTTP request and return parsed JSON.

        Raises:
            BinanceAPIError: on non-2xx API responses.
            NetworkError:    on connection / timeout failures.
        """
        params = dict(params or {})
        if signed:
            params = self._sign(params)

        url = BASE_URL + path
        # Log params without the signature to keep logs clean
        safe_params = {k: v for k, v in params.items() if k != "signature"}
        logger.debug("→ %s %s | params: %s", method.upper(), url, safe_params)

        try:
            if method.upper() == "GET":
                resp = self.session.get(url, params=params, timeout=10)
            elif method.upper() == "POST":
                resp = self.session.post(url, data=params, timeout=10)
            elif method.upper() == "DELETE":
                resp = self.session.delete(url, params=params, timeout=10)
            else:
                raise ValueError(f"Unsupported HTTP method: {method}")

        except requests.exceptions.ConnectionError as exc:
            logger.error("Network failure: %s", exc)
            raise NetworkError(f"Cannot reach Binance Testnet: {exc}") from exc
        except requests.exceptions.Timeout:
            logger.error("Request timed out: %s %s", method, path)
            raise NetworkError("Request timed out after 10 s.")

        logger.debug("← HTTP %s | body: %s", resp.status_code, resp.text[:600])

        try:
            data = resp.json()
        except ValueError:
            logger.error("Non-JSON response (HTTP %s): %s", resp.status_code, resp.text[:200])
            raise BinanceAPIError(resp.status_code, f"Non-JSON response: {resp.text[:200]}")

        if not resp.ok:
            code = data.get("code", resp.status_code)
            msg  = data.get("msg", resp.text)
            logger.error("API error [%s]: %s", code, msg)
            raise BinanceAPIError(code, msg)

        return data

    # ------------------------------------------------------------------ #
    #  Public API methods                                                  #
    # ------------------------------------------------------------------ #

    def get_exchange_info(self) -> dict:
        """Fetch symbol metadata (tick size, lot size, etc.)."""
        return self._request("GET", "/fapi/v1/exchangeInfo", signed=False)

    def get_account(self) -> dict:
        """Return current account / balance information."""
        return self._request("GET", "/fapi/v2/account")

    def place_order(self, **kwargs) -> dict:
        """
        POST /fapi/v1/order

        Required kwargs : symbol, side, type, quantity
        Optional kwargs : price, timeInForce, stopPrice, reduceOnly,
                          newClientOrderId, positionSide
        """
        logger.info(
            "Placing order: symbol=%s side=%s type=%s qty=%s",
            kwargs.get("symbol"), kwargs.get("side"),
            kwargs.get("type"),   kwargs.get("quantity"),
        )
        return self._request("POST", "/fapi/v1/order", params=kwargs)

    def get_order(self, symbol: str, order_id: int) -> dict:
        """Query a single order by orderId."""
        return self._request(
            "GET", "/fapi/v1/order",
            params={"symbol": symbol, "orderId": order_id},
        )

    def cancel_order(self, symbol: str, order_id: int) -> dict:
        """Cancel an open order."""
        return self._request(
            "DELETE", "/fapi/v1/order",
            params={"symbol": symbol, "orderId": order_id},
        )

    def get_open_orders(self, symbol: str | None = None) -> list:
        """List all open orders, optionally filtered by symbol."""
        params: dict = {}
        if symbol:
            params["symbol"] = symbol
        return self._request("GET", "/fapi/v1/openOrders", params=params)

    def get_price(self, symbol: str) -> float:
        """Return the latest mark price for a symbol."""
        data = self._request(
            "GET", "/fapi/v1/ticker/price",
            params={"symbol": symbol},
            signed=False,
        )
        return float(data["price"])

    def get_mark_price(self, symbol: str) -> dict:
        """Return full mark-price ticker (includes fundingRate, indexPrice)."""
        return self._request(
            "GET", "/fapi/v1/premiumIndex",
            params={"symbol": symbol},
            signed=False,
        )


# ------------------------------------------------------------------ #
#  Custom exceptions                                                   #
# ------------------------------------------------------------------ #

class BinanceAPIError(Exception):
    """Raised when the Binance API returns a non-2xx response."""

    def __init__(self, code: int | str, msg: str):
        self.code = code
        self.msg  = msg
        super().__init__(f"[{code}] {msg}")


class NetworkError(Exception):
    """Raised on connection failures or timeouts."""

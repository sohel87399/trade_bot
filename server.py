"""
server.py - Flask web server that exposes the trading bot as a JSON API
            and serves the Primetrade.ai frontend dashboard.

Endpoints:
  GET  /                          → serves index.html
  GET  /api/price?symbol=BTCUSDT  → mark price
  GET  /api/orders?symbol=BTCUSDT → open orders (symbol optional)
  POST /api/order                 → place an order
  DELETE /api/order               → cancel an order
  GET  /api/account               → account / balance info
"""

import os
import sys

from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
from dotenv import load_dotenv

from bot.logging_config import setup_logging, get_logger
from bot.client import BinanceClient, BinanceAPIError, NetworkError
from bot.orders import OrderManager

# ── Bootstrap ──────────────────────────────────────────────────────────────
load_dotenv()
setup_logging()
logger = get_logger(__name__)

app = Flask(__name__, static_folder="static", static_url_path="/static")
CORS(app)

# ── Client factory (lazy, cached) ──────────────────────────────────────────
_client: BinanceClient | None = None


def get_client() -> BinanceClient:
    global _client
    if _client is None:
        api_key    = os.getenv("BINANCE_API_KEY",    "").strip()
        api_secret = os.getenv("BINANCE_API_SECRET", "").strip()
        if not api_key or not api_secret:
            raise RuntimeError(
                "Missing BINANCE_API_KEY or BINANCE_API_SECRET in .env"
            )
        _client = BinanceClient(api_key, api_secret)
    return _client


def _err(msg: str, code: int = 400):
    return jsonify({"success": False, "error": msg}), code


# ── Routes ─────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    """Serve the dashboard HTML."""
    return send_from_directory(".", "index.html")


@app.route("/api/price")
def api_price():
    symbol = request.args.get("symbol", "BTCUSDT").upper()
    try:
        price = get_client().get_price(symbol)
        logger.info("Price fetched: %s = %s", symbol, price)
        return jsonify({"success": True, "symbol": symbol, "price": price})
    except (BinanceAPIError, NetworkError) as exc:
        return _err(str(exc))
    except RuntimeError as exc:
        return _err(str(exc), 500)


@app.route("/api/orders")
def api_orders():
    symbol = request.args.get("symbol", None)
    if symbol:
        symbol = symbol.upper()
    try:
        orders = get_client().get_open_orders(symbol)
        return jsonify({"success": True, "orders": orders, "count": len(orders)})
    except (BinanceAPIError, NetworkError) as exc:
        return _err(str(exc))
    except RuntimeError as exc:
        return _err(str(exc), 500)


@app.route("/api/order", methods=["POST"])
def api_place_order():
    data = request.get_json(force=True) or {}
    symbol     = data.get("symbol", "")
    side       = data.get("side", "")
    order_type = data.get("type", "")
    quantity   = data.get("quantity", "")
    price      = data.get("price", None)
    stop_price = data.get("stop_price", None)

    if not all([symbol, side, order_type, quantity]):
        return _err("symbol, side, type, and quantity are required.")

    try:
        manager = OrderManager(get_client())
        result  = manager.place_order(
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=str(quantity),
            price=str(price) if price else None,
            stop_price=str(stop_price) if stop_price else None,
        )
        status = 200 if result["success"] else 400
        return jsonify(result), status
    except RuntimeError as exc:
        return _err(str(exc), 500)


@app.route("/api/order", methods=["DELETE"])
def api_cancel_order():
    data     = request.get_json(force=True) or {}
    symbol   = data.get("symbol", "").upper()
    order_id = data.get("order_id")

    if not symbol or not order_id:
        return _err("symbol and order_id are required.")

    try:
        manager = OrderManager(get_client())
        result  = manager.cancel_order(symbol, int(order_id))
        status  = 200 if result["success"] else 400
        return jsonify(result), status
    except RuntimeError as exc:
        return _err(str(exc), 500)


@app.route("/api/account")
def api_account():
    try:
        account = get_client().get_account()
        # Pull out the most useful fields
        assets = [
            a for a in account.get("assets", [])
            if float(a.get("walletBalance", 0)) > 0
        ]
        positions = [
            p for p in account.get("positions", [])
            if float(p.get("positionAmt", 0)) != 0
        ]
        return jsonify({
            "success":        True,
            "totalWalletBalance":     account.get("totalWalletBalance"),
            "totalUnrealizedProfit":  account.get("totalUnrealizedProfit"),
            "totalMarginBalance":     account.get("totalMarginBalance"),
            "availableBalance":       account.get("availableBalance"),
            "assets":    assets,
            "positions": positions,
        })
    except (BinanceAPIError, NetworkError) as exc:
        return _err(str(exc))
    except RuntimeError as exc:
        return _err(str(exc), 500)


# ── Entry point ────────────────────────────────────────────────────────────
if __name__ == "__main__":
    port = int(os.getenv("PORT", 5000))
    logger.info("Starting Primetrade.ai dashboard on http://127.0.0.1:%d", port)
    app.run(host="127.0.0.1", port=port, debug=False)

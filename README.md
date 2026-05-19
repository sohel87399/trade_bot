#LIVE LINK : [https://trading-xqb2r8ryj-sohels-projects-ef12fbd0.vercel.app/]
# Binance Futures Testnet Trading Bot

A production-quality Python CLI trading bot for the **Binance USDT-M Futures Testnet**.  
Supports Market, Limit, Stop-Market, and other advanced order types with structured logging,
robust input validation, automatic retries, and a clean layered architecture.

---

## Project Structure

```
trading_bot/
├── bot/
│   ├── __init__.py
│   ├── client.py          # Binance REST client — signing, HTTP, retries, error handling
│   ├── orders.py          # Order placement logic and response formatting
│   ├── validators.py      # Pure input validation with clear error messages
│   └── logging_config.py  # Rotating file + coloured console logging
├── cli.py                 # CLI entry point (argparse)
├── logs/
│   └── trading_bot.log    # Auto-created on first run
├── .env.example           # Credential template
├── .gitignore
├── requirements.txt
└── README.md
```

---

## Setup

### 1. Clone the repository

```bash
git clone https://github.com/YOUR_USERNAME/trading_bot.git
cd trading_bot
```

### 2. Create a virtual environment

```bash
python -m venv venv
# Linux / macOS
source venv/bin/activate
# Windows
venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Get Binance Futures Testnet credentials

1. Visit [https://testnet.binancefuture.com](https://testnet.binancefuture.com)
2. Log in with your GitHub account
3. Go to the **API Key** tab → click **Generate**
4. Copy your **API Key** and **Secret Key**

### 5. Configure credentials

```bash
cp .env.example .env   # Windows: copy .env.example .env
```

Edit `.env`:

```env
BINANCE_API_KEY=your_testnet_api_key_here
BINANCE_API_SECRET=your_testnet_api_secret_here
```

> **Never commit `.env` to version control.** It is already in `.gitignore`.

---

## How to Run

All commands follow this pattern:

```bash
python cli.py <command> [options]
```

Run `python cli.py --help` or `python cli.py <command> --help` for full usage.

---

### Place a MARKET order

```bash
# BUY 0.01 BTC at market price
python cli.py place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01

# SELL 0.05 ETH at market price
python cli.py place --symbol ETHUSDT --side SELL --type MARKET --quantity 0.05
```

**Sample output:**

```
────────────────────────────────────────────────────
  ORDER REQUEST SUMMARY
────────────────────────────────────────────────────
  symbol              : BTCUSDT
  side                : BUY
  type                : MARKET
  quantity            : 0.01
────────────────────────────────────────────────────

✅  ORDER PLACED SUCCESSFULLY
────────────────────────────────────────────────────
  orderId             : 4611734
  symbol              : BTCUSDT
  side                : BUY
  type                : MARKET
  status              : FILLED
  origQty             : 0.01
  executedQty         : 0.01
  avgPrice            : 67842.50
  updateTime          : 1747559641500
────────────────────────────────────────────────────
```

---

### Place a LIMIT order

```bash
# SELL 0.01 BTC when price reaches 70,000
python cli.py place --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.01 --price 70000

# BUY 0.02 ETH with a limit at 3500
python cli.py place --symbol ETHUSDT --side BUY --type LIMIT --quantity 0.02 --price 3500
```

---

### Place a STOP_MARKET order

```bash
# Trigger a market SELL if price drops to 58,000
python cli.py place --symbol BTCUSDT --side SELL --type STOP_MARKET --quantity 0.01 --stop-price 58000
```

---

### Place a STOP order (limit price + stop trigger)

```bash
python cli.py place --symbol BTCUSDT --side SELL --type STOP --quantity 0.01 --price 59500 --stop-price 60000
```

---

### List open orders

```bash
# All open orders across all symbols
python cli.py orders

# Open orders for a specific symbol
python cli.py orders --symbol BTCUSDT
```

---

### Cancel an order

```bash
python cli.py cancel --symbol BTCUSDT --order-id 4611891
```

---

### Check current mark price

```bash
python cli.py price --symbol BTCUSDT
# Output:  BTCUSDT mark price: $67,842.5000
```

---

## Logging

All activity is logged to `logs/trading_bot.log` automatically.

| Level   | Destination      | What is logged                                    |
|---------|------------------|---------------------------------------------------|
| DEBUG   | File only        | Full request params, raw HTTP response bodies     |
| INFO    | File + console   | Order placements, results, CLI commands           |
| WARNING | File + console   | Validation errors, bad inputs                     |
| ERROR   | File + console   | API errors, network failures                      |

Logs rotate at **5 MB**, keeping 3 backup files. Console output is colour-coded by level.

**Sample log entries:**

```
2026-05-18 10:14:01 | INFO     | bot.orders                   | Order placed successfully | orderId=4611734 status=FILLED
2026-05-18 10:14:01 | DEBUG    | bot.client                   | ← HTTP 200 | body: {"orderId":4611734,"status":"FILLED",...}
```

---

## Validation and Error Handling

All inputs are validated **before** any API request is made.

| Check                          | Example error message                                          |
|--------------------------------|----------------------------------------------------------------|
| Valid symbol format            | `Invalid symbol 'BTC_USDT'. Use 1-20 alphanumeric characters.`|
| Valid side                     | `Invalid side 'LONG'. Must be one of: BUY, SELL.`             |
| Positive quantity              | `quantity must be > 0. Got: -5.`                              |
| Price required for LIMIT       | `LIMIT orders require --price.`                               |
| Stop price for STOP_MARKET     | `STOP_MARKET orders require --stop-price.`                    |
| Network failures               | `Cannot reach Binance Testnet: ...`                           |
| API errors                     | `[-1121] Invalid symbol.`                                     |

All errors exit with code `1`; success exits with code `0` (pipeline-friendly).

---

## Architecture

```
cli.py  ──(argparse)──▶  OrderManager  ──(validated params)──▶  BinanceClient
  │                         orders.py                              client.py
  │                            │                                      │
  │                     validators.py                       HMAC-signed REST
  │                            │                                      │
  └── prints summary/result ◀──┘                      testnet.binancefuture.com
```

| Module             | Responsibility                                                  |
|--------------------|-----------------------------------------------------------------|
| `cli.py`           | Thin glue layer — argparse, credential loading, exit codes      |
| `bot/orders.py`    | Order logic, request summary display, response formatting       |
| `bot/validators.py`| Pure validation functions — no I/O, no side effects             |
| `bot/client.py`    | HTTP + HMAC auth, retries, error normalisation                  |
| `bot/logging_config.py` | Rotating file + coloured console logging                   |

---

## Dependencies

| Package        | Version  | Purpose                              |
|----------------|----------|--------------------------------------|
| `requests`     | 2.32.3   | HTTP calls to Binance REST API       |
| `python-dotenv`| 1.0.1    | Load `.env` credentials securely     |
| `urllib3`      | 2.2.3    | HTTP connection pooling and retries  |

No `python-binance` library is used — all API calls are raw REST with manual
HMAC-SHA256 signing for full transparency and control.

---

## Assumptions

- Uses **USDT-M Futures Testnet** only (`https://testnet.binancefuture.com`)
- Default `timeInForce` for LIMIT orders is `GTC` (Good Till Cancel)
- Quantity precision follows testnet defaults; production use would require
  fetching `LOT_SIZE` filter from `exchangeInfo`
- No leverage or position mode changes are made; testnet defaults are used

---

## Evaluation Checklist

| Criterion                                        | Status |
|--------------------------------------------------|--------|
| Places MARKET orders on testnet                  | ✅     |
| Places LIMIT orders on testnet                   | ✅     |
| Supports BUY and SELL                            | ✅     |
| CLI input with argparse                          | ✅     |
| Validates all inputs before API call             | ✅     |
| Prints order request summary                     | ✅     |
| Prints orderId, status, executedQty, avgPrice    | ✅     |
| Separate client/API and CLI layers               | ✅     |
| Logging to file (requests, responses, errors)    | ✅     |
| Exception handling (input, API, network)         | ✅     |
| Sample log file included                         | ✅     |
| Bonus: STOP_MARKET order type                    | ✅     |
| Bonus: STOP / TAKE_PROFIT / TRAILING_STOP_MARKET | ✅     |
| Automatic HTTP retries on transient errors       | ✅     |
| Coloured console logging                         | ✅     |
| .gitignore (credentials never committed)         | ✅     |

---

## Author

Built as part of the Primetrade.ai Python Developer internship application task.

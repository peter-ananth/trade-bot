# Binance Futures Testnet – Trading Bot

A clean, production-grade Python application for placing orders on **Binance Futures Testnet (USDT-M)** — featuring both a powerful CLI and a modern real-time web dashboard.

---

## Project Structure

```
trading_bot/
├── bot/
│   ├── __init__.py          # Package exports
│   ├── client.py            # Binance Futures REST client (signing, HTTP, errors)
│   ├── orders.py            # Order placement logic + pretty output
│   ├── validators.py        # Input validation (raises ValueError with clear messages)
│   └── logging_config.py    # Structured logging – file (DEBUG) + console (INFO+)
├── dashboard/
│   ├── index.html           # Dashboard page structure
│   ├── style.css            # Premium dark theme with glassmorphism
│   └── app.js               # API calls, DOM updates, animations
├── cli.py                   # CLI entry point (argparse)
├── server.py                # FastAPI web server (dashboard + REST API)
├── logs/
│   ├── market_order_sample.log
│   └── limit_order_sample.log
├── .gitignore
├── README.md
└── requirements.txt
```

---

## Setup

### 1. Prerequisites

- Python 3.9 or newer
- pip

### 2. Clone the repository

```bash
git clone https://github.com/peter-ananth/trade-bot.git
cd trade-bot
```

### 3. Create a virtual environment (recommended)

```bash
python -m venv .venv
source .venv/bin/activate      # Linux / macOS
.venv\Scripts\activate         # Windows
```

### 4. Install dependencies

```bash
pip install -r requirements.txt
```

### 5. Register on Binance Futures Testnet

1. Go to <https://testnet.binancefuture.com>
2. Sign up / log in
3. Navigate to **API Management** and generate an API key pair
4. Note your **API Key** and **Secret Key**

### 6. Configure credentials

Create a file named `.env` in the project root:

```dotenv
BINANCE_API_KEY=your_api_key_here
BINANCE_API_SECRET=your_api_secret_here
```

> **Note:** The `.env` file is git-ignored and will never be committed to the repository.

---

## Web Dashboard

The dashboard provides a premium, real-time trading interface served by a FastAPI backend.

### Start the dashboard

```bash
python server.py
```

Open **http://localhost:8000** in your browser.

### Dashboard Features

| Feature             | Description                                                     |
|---------------------|-----------------------------------------------------------------|
| **Account Overview**| Wallet balance, available balance, unrealised PnL, total margin |
| **Trading Terminal**| Place Buy/Sell orders (Market, Limit, Stop Market) instantly     |
| **Assets Table**    | Non-zero asset balances (BTC, USDT, USDC, etc.)                 |
| **Open Positions**  | Active positions with entry price, mark price, and live PnL     |
| **Open Orders**     | All open orders with one-click cancel                           |
| **Auto-Refresh**    | Data refreshes every 5 seconds with value-change animations     |
| **Toast Alerts**    | Success / error notifications for every action                  |

### Dashboard Screenshots

The dashboard uses a dark glassmorphic theme with neon accents, ambient background glows, and smooth micro-animations.

### Server Options

```bash
python server.py --host 0.0.0.0 --port 3000    # Custom host/port
python server.py --reload                        # Auto-reload on code changes
```

### REST API Endpoints

All endpoints are also available for programmatic use:

| Method   | Endpoint           | Description                          |
|----------|--------------------|--------------------------------------|
| `GET`    | `/api/account`     | Account balance and margin info      |
| `GET`    | `/api/orders`      | Open orders (optional `?symbol=`)    |
| `GET`    | `/api/positions`   | Active positions (non-zero only)     |
| `POST`   | `/api/order`       | Place a new order (JSON body)        |
| `DELETE` | `/api/order`       | Cancel an order (`?symbol=&order_id=`) |
| `GET`    | `/api/server-time` | Binance server time                  |

#### Example: Place an order via API

```bash
curl -X POST http://localhost:8000/api/order \
  -H "Content-Type: application/json" \
  -d '{"symbol":"BTCUSDT","side":"BUY","type":"MARKET","quantity":"0.001"}'
```

---

## CLI Usage

The CLI remains fully functional for terminal-based workflows.

### Place a MARKET BUY order

```bash
python cli.py order --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001
```

### Place a LIMIT SELL order

```bash
python cli.py order --symbol ETHUSDT --side SELL --type LIMIT --quantity 0.01 --price 3100.50
```

### Place a STOP_MARKET BUY order

```bash
python cli.py order \
  --symbol BTCUSDT \
  --side BUY \
  --type STOP_MARKET \
  --quantity 0.001 \
  --stop-price 65000
```

### Check account balances

```bash
python cli.py account
```

### List open orders

```bash
python cli.py open-orders                     # All symbols
python cli.py open-orders --symbol BTCUSDT    # Specific symbol
```

### Pass credentials inline

```bash
python cli.py --api-key YOUR_KEY --api-secret YOUR_SECRET \
  order --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001
```

### Enable verbose (DEBUG) logging

```bash
python cli.py -v order --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001
```

---

## Sample CLI Output

```
╔══════════════════════════════════════════════╗
║   Binance Futures Testnet  •  Trading Bot    ║
╚══════════════════════════════════════════════╝

────────────────────────────────────────────────────────────
  ORDER REQUEST SUMMARY
────────────────────────────────────────────────────────────
  Symbol           BTCUSDT
  Side             BUY
  Type             MARKET
  Quantity         0.001
────────────────────────────────────────────────────────────

────────────────────────────────────────────────────────────
  ORDER RESPONSE
────────────────────────────────────────────────────────────
  Order ID         4105532837
  Symbol           BTCUSDT
  Side             BUY
  Type             MARKET
  Status           FILLED
  Orig Qty         0.001
  Executed Qty     0.001
  Avg Price        67845.30
  Time in Force    GTC
  Created          1718360621472
────────────────────────────────────────────────────────────

  ✓ ORDER PLACED SUCCESSFULLY
```

---

## Logging

All activity is written to `logs/trading_bot.log` (rotating, up to 5 MB × 3 files).

| Level   | Destination     | Contains                                      |
|---------|-----------------|-----------------------------------------------|
| DEBUG   | Log file only   | Full request params, raw JSON responses       |
| INFO    | File + console  | Order intent, accepted confirmations, IDs     |
| WARNING | File + console  | Retries, unexpected but non-fatal events      |
| ERROR   | File + console  | API rejections, network failures, bad input   |

---

## Validation & Error Handling

All inputs are validated **before** hitting the network:

| Field        | Rules                                                  |
|--------------|--------------------------------------------------------|
| `symbol`     | Non-empty, alphanumeric, uppercased                    |
| `side`       | Must be `BUY` or `SELL`                                |
| `order_type` | Must be `MARKET`, `LIMIT`, or `STOP_MARKET`            |
| `quantity`   | Positive decimal, below sanity cap                     |
| `price`      | Required for `LIMIT`; forbidden for `MARKET`           |
| `stop_price` | Required for `STOP_MARKET`                             |

Network / API errors produce a descriptive failure line and exit with a non-zero code.

---

## Tech Stack

| Layer     | Technology                                                |
|-----------|-----------------------------------------------------------|
| Language  | Python 3.9+                                               |
| API Client| `requests` with HMAC-SHA256 signing and retry             |
| CLI       | `argparse` with sub-commands                              |
| Web Server| FastAPI + Uvicorn                                         |
| Frontend  | Vanilla HTML / CSS / JavaScript                           |
| Design    | Glassmorphic dark theme, ambient glows, micro-animations  |
| Logging   | `logging` with `RotatingFileHandler`                      |

---

## Assumptions

- **Testnet only.** The base URL defaults to `https://testnet.binancefuture.com`. Override with `--base-url` (CLI) or `BINANCE_BASE_URL` env var (dashboard).
- **USDT-M perpetual futures.** Spot or coin-margined endpoints are not supported.
- **`timeInForce` defaults to `GTC`** for LIMIT orders.
- **Quantity precision** is passed as-is. If the exchange rejects due to lot-size filters, round your quantity accordingly.
- Credentials are never logged (the `signature` field is stripped from all debug output).

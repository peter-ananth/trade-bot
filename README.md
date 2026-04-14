# Binance Futures Testnet – Trading Bot

A clean, production-grade Python CLI application for placing orders on **Binance Futures Testnet (USDT-M)**.

---

## Project Structure

```
trading_bot/
├── bot/
│   ├── __init__.py          # Package exports
│   ├── client.py            # Binance Futures REST client (signing, HTTP, errors)
│   ├── orders.py            # Order placement logic + pretty output
│   ├── validators.py        # Input validation (raises ValueError with clear messages)
│   └── logging_config.py   # Structured logging – file (DEBUG) + console (INFO+)
├── cli.py                   # CLI entry point (argparse)
├── logs/
│   ├── market_order_sample.log
│   └── limit_order_sample.log
├── README.md
└── requirements.txt
```

---

## Setup

### 1. Prerequisites

- Python 3.9 or newer
- pip

### 2. Clone / unzip the project

```bash
unzip trading_bot.zip   # or: git clone <repo-url>
cd trading_bot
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

**Option A – `.env` file (recommended for local dev)**

Create a file named `.env` in the project root:

```dotenv
BINANCE_API_KEY=your_api_key_here
BINANCE_API_SECRET=your_api_secret_here
```

**Option B – Environment variables**

```bash
export BINANCE_API_KEY=your_api_key_here
export BINANCE_API_SECRET=your_api_secret_here
```

**Option C – CLI flags** (see examples below)

---

## How to Run

### Place a MARKET BUY order

```bash
python cli.py order --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001
```

### Place a LIMIT SELL order

```bash
python cli.py order --symbol ETHUSDT --side SELL --type LIMIT --quantity 0.01 --price 3100.50
```

### Place a STOP_MARKET BUY order (bonus order type)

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

### List open orders (all symbols)

```bash
python cli.py open-orders
```

### List open orders for a specific symbol

```bash
python cli.py open-orders --symbol BTCUSDT
```

### Pass credentials inline (CI / one-off use)

```bash
python cli.py --api-key YOUR_KEY --api-secret YOUR_SECRET \
  order --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001
```

### Enable verbose (DEBUG) logging to the console

```bash
python cli.py -v order --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001
# or
python cli.py --log-level DEBUG order ...
```

---

## Sample Output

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

The bot validates all inputs **before** hitting the network:

| Field        | Rules                                                  |
|--------------|--------------------------------------------------------|
| `symbol`     | Non-empty, alphanumeric, uppercased                    |
| `side`       | Must be `BUY` or `SELL`                                |
| `order_type` | Must be `MARKET`, `LIMIT`, or `STOP_MARKET`            |
| `quantity`   | Positive decimal, below sanity cap                     |
| `price`      | Required for `LIMIT`; forbidden for `MARKET`           |
| `stop_price` | Required for `STOP_MARKET`                             |

Network / API errors produce a descriptive failure line and exit with a non-zero code, making it safe to use in scripts.

---

## Assumptions

- **Testnet only.** The base URL is hardcoded to `https://testnet.binancefuture.com`. Pass `--base-url` to override.
- **USDT-M perpetual futures.** Spot or coin-margined endpoints are not supported.
- **`timeInForce` defaults to `GTC`** for LIMIT orders. This can be changed in `client.py` if needed.
- **Quantity precision** is passed as-is. If the exchange rejects due to lot-size filters, round your quantity to the required step size (e.g., 3 decimal places for BTCUSDT).
- Credentials are never logged (the `signature` field is stripped from all debug output).

---

## Bonus: STOP_MARKET orders

A third order type (`STOP_MARKET`) is supported out of the box. It triggers a market order when the price crosses the specified `--stop-price`, useful for stop-loss placement:

```bash
python cli.py order \
  --symbol BTCUSDT \
  --side SELL \
  --type STOP_MARKET \
  --quantity 0.001 \
  --stop-price 60000
```

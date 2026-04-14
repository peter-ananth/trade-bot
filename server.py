#!/usr/bin/env python3
"""
Binance Futures Testnet – Web Dashboard Server
===============================================

Serves a modern web dashboard and exposes REST API endpoints
that wrap the existing bot package.

Usage:
    python server.py            # Start on http://localhost:8000
    python server.py --port 3000
"""

from __future__ import annotations

import os
import sys
import argparse
from decimal import Decimal
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel, field_validator
import uvicorn

from bot import (
    BinanceFuturesClient,
    BinanceAPIError,
    BinanceNetworkError,
    setup_logging,
    get_logger,
)

# ── Load .env ──────────────────────────────────────────────────────────────────
load_dotenv(Path(__file__).parent / ".env")

setup_logging("INFO")
logger = get_logger("server")

# ── Credentials ────────────────────────────────────────────────────────────────
API_KEY = os.environ.get("BINANCE_API_KEY", "")
API_SECRET = os.environ.get("BINANCE_API_SECRET", "")
BASE_URL = os.environ.get("BINANCE_BASE_URL", "https://testnet.binancefuture.com")

if not API_KEY or not API_SECRET:
    print("\n  ✗ BINANCE_API_KEY and BINANCE_API_SECRET must be set in .env\n", file=sys.stderr)
    sys.exit(1)

client = BinanceFuturesClient(api_key=API_KEY, api_secret=API_SECRET, base_url=BASE_URL)
logger.info("Binance client initialised for dashboard server")

# ── FastAPI app ────────────────────────────────────────────────────────────────
app = FastAPI(title="Trading Bot Dashboard API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Pydantic models ───────────────────────────────────────────────────────────

class OrderRequest(BaseModel):
    symbol: str
    side: str  # BUY | SELL
    type: str  # MARKET | LIMIT | STOP_MARKET
    quantity: str
    price: Optional[str] = None
    stop_price: Optional[str] = None

    @field_validator("symbol")
    @classmethod
    def upper_symbol(cls, v: str) -> str:
        return v.strip().upper()

    @field_validator("side")
    @classmethod
    def valid_side(cls, v: str) -> str:
        v = v.strip().upper()
        if v not in ("BUY", "SELL"):
            raise ValueError("side must be BUY or SELL")
        return v

    @field_validator("type")
    @classmethod
    def valid_type(cls, v: str) -> str:
        v = v.strip().upper()
        if v not in ("MARKET", "LIMIT", "STOP_MARKET"):
            raise ValueError("type must be MARKET, LIMIT, or STOP_MARKET")
        return v


# ── API endpoints ─────────────────────────────────────────────────────────────

@app.get("/api/account")
def get_account():
    """Return account balance overview."""
    try:
        return client.get_account()
    except (BinanceAPIError, BinanceNetworkError) as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@app.get("/api/orders")
def get_orders(symbol: Optional[str] = None):
    """Return open orders."""
    try:
        return client.get_open_orders(symbol=symbol.upper() if symbol else None)
    except (BinanceAPIError, BinanceNetworkError) as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@app.get("/api/positions")
def get_positions():
    """Return position risk for all symbols with non-zero positions."""
    try:
        all_pos = client.get_positions()
        # Filter to only positions with non-zero quantity
        active = [p for p in all_pos if float(p.get("positionAmt", 0)) != 0]
        return active
    except (BinanceAPIError, BinanceNetworkError) as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@app.post("/api/order")
def place_order(req: OrderRequest):
    """Place a new order."""
    try:
        result = client.place_order(
            symbol=req.symbol,
            side=req.side,
            order_type=req.type,
            quantity=Decimal(req.quantity),
            price=Decimal(req.price) if req.price else None,
            stop_price=Decimal(req.stop_price) if req.stop_price else None,
        )
        return result
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except (BinanceAPIError, BinanceNetworkError) as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@app.delete("/api/order")
def cancel_order(symbol: str, order_id: int):
    """Cancel an open order."""
    try:
        return client.cancel_order(symbol=symbol.upper(), order_id=order_id)
    except (BinanceAPIError, BinanceNetworkError) as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@app.get("/api/server-time")
def server_time():
    """Return Binance server time."""
    try:
        return {"serverTime": client.get_server_time()}
    except (BinanceAPIError, BinanceNetworkError) as exc:
        raise HTTPException(status_code=502, detail=str(exc))


# ── Serve static dashboard ────────────────────────────────────────────────────
DASHBOARD_DIR = Path(__file__).parent / "dashboard"

@app.get("/")
def serve_index():
    return FileResponse(DASHBOARD_DIR / "index.html")

# Mount static files AFTER the API routes
app.mount("/", StaticFiles(directory=str(DASHBOARD_DIR)), name="dashboard")


# ── CLI entry point ───────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Trading Bot Dashboard Server")
    parser.add_argument("--host", default="127.0.0.1", help="Bind address (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000, help="Port (default: 8000)")
    parser.add_argument("--reload", action="store_true", help="Enable auto-reload for development")
    args = parser.parse_args()

    print(f"\n  🚀 Dashboard server starting at http://{args.host}:{args.port}\n")
    uvicorn.run(
        "server:app",
        host=args.host,
        port=args.port,
        reload=args.reload,
    )

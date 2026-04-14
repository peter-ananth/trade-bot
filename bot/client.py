"""
Low-level Binance Futures Testnet client.

Responsibilities
----------------
* HMAC-SHA256 request signing
* HTTP transport (requests) with timeout & retry
* Structured logging of every outbound request and inbound response
* Translating HTTP / API errors into typed exceptions
"""

from __future__ import annotations

import hashlib
import hmac
import time
import urllib.parse
from decimal import Decimal
from typing import Any, Dict, Optional

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .logging_config import get_logger


logger = get_logger("client")

BASE_URL = "https://testnet.binancefuture.com"

# Seconds before we give up on a single HTTP call
REQUEST_TIMEOUT = 10

# Retry config: 3 attempts, backoff, only on transient errors
_RETRY = Retry(
    total=3,
    backoff_factor=0.5,
    status_forcelist={429, 500, 502, 503, 504},
    allowed_methods={"GET", "POST", "DELETE"},
    raise_on_status=False,
)


class BinanceAPIError(Exception):
    """Raised when the Binance API returns a non-2xx response or an error payload."""

    def __init__(self, code: int, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(f"[{code}] {message}")


class BinanceNetworkError(Exception):
    """Raised on connection / timeout failures."""


class BinanceFuturesClient:
    """
    Thin authenticated wrapper around the Binance Futures REST API.

    Parameters
    ----------
    api_key : str
        Binance API key (X-MBX-APIKEY header)
    api_secret : str
        Used to sign query strings with HMAC-SHA256
    base_url : str
        Override to point at a different environment
    """

    def __init__(
        self,
        api_key: str,
        api_secret: str,
        base_url: str = BASE_URL,
    ) -> None:
        if not api_key or not api_secret:
            raise ValueError("Both api_key and api_secret must be provided.")

        self._api_key = api_key
        self._api_secret = api_secret.encode()
        self._base_url = base_url.rstrip("/")

        self._session = self._build_session()
        logger.info("BinanceFuturesClient initialised (base_url=%s)", self._base_url)

    # ── Session setup ──────────────────────────────────────────────────────────

    def _build_session(self) -> requests.Session:
        session = requests.Session()
        session.headers.update(
            {
                "X-MBX-APIKEY": self._api_key,
                "Content-Type": "application/x-www-form-urlencoded",
            }
        )
        adapter = HTTPAdapter(max_retries=_RETRY)
        session.mount("https://", adapter)
        session.mount("http://", adapter)
        return session

    # ── Signing helpers ────────────────────────────────────────────────────────

    @staticmethod
    def _timestamp() -> int:
        return int(time.time() * 1000)

    def _sign(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Add timestamp + HMAC-SHA256 signature to a params dict (mutates & returns it)."""
        params["timestamp"] = self._timestamp()
        query = urllib.parse.urlencode(params)
        sig = hmac.new(self._api_secret, query.encode(), hashlib.sha256).hexdigest()
        params["signature"] = sig
        return params

    # ── HTTP helpers ───────────────────────────────────────────────────────────

    def _request(
        self,
        method: str,
        path: str,
        params: Optional[Dict[str, Any]] = None,
        signed: bool = True,
    ) -> Dict[str, Any]:
        url = f"{self._base_url}{path}"
        params = params or {}

        if signed:
            params = self._sign(params)

        # Log request (mask secret-bearing fields)
        safe_params = {k: v for k, v in params.items() if k != "signature"}
        logger.debug("→ %s %s  params=%s", method.upper(), url, safe_params)

        try:
            response = self._session.request(
                method,
                url,
                params=params if method.upper() == "GET" else None,
                data=params if method.upper() == "POST" else None,
                timeout=REQUEST_TIMEOUT,
            )
        except requests.exceptions.Timeout as exc:
            logger.error("Request timed out: %s %s", method, url)
            raise BinanceNetworkError(f"Request timed out: {exc}") from exc
        except requests.exceptions.ConnectionError as exc:
            logger.error("Connection error: %s %s – %s", method, url, exc)
            raise BinanceNetworkError(f"Connection error: {exc}") from exc
        except requests.exceptions.RequestException as exc:
            logger.error("Unexpected request error: %s", exc)
            raise BinanceNetworkError(f"Request failed: {exc}") from exc

        logger.debug(
            "← HTTP %s  body=%s", response.status_code, response.text[:500]
        )

        return self._handle_response(response)

    @staticmethod
    def _handle_response(response: requests.Response) -> Dict[str, Any]:
        try:
            data = response.json()
        except ValueError:
            logger.error("Non-JSON response (status=%s): %s", response.status_code, response.text)
            raise BinanceAPIError(response.status_code, "Non-JSON response from server.")

        if response.status_code >= 400 or (isinstance(data, dict) and "code" in data and data["code"] < 0):
            code = data.get("code", response.status_code)
            msg = data.get("msg", response.text)
            logger.error("API error: code=%s message=%s", code, msg)
            raise BinanceAPIError(int(code), msg)

        return data  # type: ignore[return-value]

    # ── Public API methods ─────────────────────────────────────────────────────

    def get_server_time(self) -> int:
        """Return server timestamp in milliseconds."""
        data = self._request("GET", "/fapi/v1/time", signed=False)
        return data["serverTime"]

    def get_exchange_info(self) -> Dict[str, Any]:
        """Return full exchange info (symbols, filters, etc.)."""
        return self._request("GET", "/fapi/v1/exchangeInfo", signed=False)

    def get_account(self) -> Dict[str, Any]:
        """Return current account information."""
        return self._request("GET", "/fapi/v2/account")

    def place_order(
        self,
        symbol: str,
        side: str,
        order_type: str,
        quantity: Decimal,
        price: Optional[Decimal] = None,
        stop_price: Optional[Decimal] = None,
        time_in_force: str = "GTC",
    ) -> Dict[str, Any]:
        """
        Place a new order on Binance Futures Testnet.

        Parameters
        ----------
        symbol        : e.g. "BTCUSDT"
        side          : "BUY" or "SELL"
        order_type    : "MARKET", "LIMIT", or "STOP_MARKET"
        quantity      : order quantity
        price         : limit price (required for LIMIT orders)
        stop_price    : stop trigger price (required for STOP_MARKET)
        time_in_force : "GTC" (default) | "IOC" | "FOK"  – ignored for MARKET
        """
        params: Dict[str, Any] = {
            "symbol": symbol,
            "side": side,
            "type": order_type,
            "quantity": str(quantity),
        }

        if order_type == "LIMIT":
            if price is None:
                raise ValueError("Price is required for LIMIT orders.")
            params["price"] = str(price)
            params["timeInForce"] = time_in_force

        elif order_type == "STOP_MARKET":
            if stop_price is None:
                raise ValueError("Stop price is required for STOP_MARKET orders.")
            params["stopPrice"] = str(stop_price)

        logger.info(
            "Placing order: symbol=%s side=%s type=%s qty=%s price=%s stopPrice=%s",
            symbol, side, order_type, quantity, price, stop_price,
        )

        return self._request("POST", "/fapi/v1/order", params=params)

    def cancel_order(self, symbol: str, order_id: int) -> Dict[str, Any]:
        """Cancel an open order by its orderId."""
        params = {"symbol": symbol, "orderId": order_id}
        logger.info("Cancelling order: symbol=%s orderId=%s", symbol, order_id)
        return self._request("DELETE", "/fapi/v1/order", params=params)

    def get_positions(self, symbol: Optional[str] = None) -> Any:
        """Return current position information."""
        params: Dict[str, Any] = {}
        if symbol:
            params["symbol"] = symbol
        return self._request("GET", "/fapi/v2/positionRisk", params=params)

    def get_open_orders(self, symbol: Optional[str] = None) -> Any:
        """Return all open orders, optionally filtered by symbol."""
        params: Dict[str, Any] = {}
        if symbol:
            params["symbol"] = symbol
        return self._request("GET", "/fapi/v1/openOrders", params=params)

"""Minimal Kalshi REST client with request signing."""

from __future__ import annotations

import base64
import time
from pathlib import Path
from typing import Any

import httpx
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding

from kalshi_bot.config.settings import Settings


class KalshiClient:
    """Thin client for Kalshi market data and trading APIs."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._http = httpx.Client(
            base_url=settings.kalshi_base_url.rstrip("/"),
            timeout=settings.kalshi_request_timeout_seconds,
        )
        self._private_key = self._load_private_key(settings.kalshi_private_key_file)

    @staticmethod
    def _load_private_key(private_key_path: Path | None) -> Any | None:
        if private_key_path is None or not private_key_path.exists():
            return None
        return serialization.load_pem_private_key(private_key_path.read_bytes(), password=None)

    def close(self) -> None:
        """Close the underlying HTTP client."""

        self._http.close()

    def get_market(self, ticker: str) -> dict[str, Any]:
        """Fetch a single market by ticker."""

        payload = self._request("GET", f"/trade-api/v2/markets/{ticker}", auth_required=False)
        return self._extract_item(payload, "market")

    def get_markets(self, *, limit: int = 100, status: str = "open") -> list[dict[str, Any]]:
        """Fetch a page of markets."""

        payload = self._request(
            "GET",
            "/trade-api/v2/markets",
            params={"limit": limit, "status": status},
            auth_required=False,
        )
        markets = payload.get("markets", [])
        if not isinstance(markets, list):
            raise ValueError("Kalshi get_markets returned a non-list payload")
        return markets

    def get_balance(self) -> dict[str, Any]:
        """Fetch account balance information."""

        payload = self._request("GET", "/trade-api/v2/portfolio/balance", auth_required=True)
        return self._extract_item(payload, "balance")

    def place_order(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Place a live Kalshi order."""

        response = self._request(
            "POST",
            "/trade-api/v2/portfolio/orders",
            json=payload,
            auth_required=True,
        )
        return self._extract_item(response, "order")

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json: dict[str, Any] | None = None,
        auth_required: bool,
    ) -> dict[str, Any]:
        headers: dict[str, str] = {}
        if auth_required:
            headers.update(self._build_auth_headers(method=method, path=path))

        response = self._http.request(method=method, url=path, params=params, json=json, headers=headers)
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, dict):
            raise ValueError("Kalshi API returned a non-object payload")
        return payload

    def _build_auth_headers(self, *, method: str, path: str) -> dict[str, str]:
        if not self._settings.kalshi_api_key_id or self._private_key is None:
            raise RuntimeError("Kalshi trading requires KALSHI_API_KEY_ID and KALSHI_PRIVATE_KEY_PATH")

        timestamp_ms = str(int(time.time() * 1000))
        message = f"{timestamp_ms}{method.upper()}{path}".encode("utf-8")
        signature_bytes = self._private_key.sign(
            message,
            padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=padding.PSS.DIGEST_LENGTH),
            hashes.SHA256(),
        )
        signature = base64.b64encode(signature_bytes).decode("utf-8")
        return {
            "KALSHI-ACCESS-KEY": self._settings.kalshi_api_key_id,
            "KALSHI-ACCESS-SIGNATURE": signature,
            "KALSHI-ACCESS-TIMESTAMP": timestamp_ms,
        }

    @staticmethod
    def _extract_item(payload: dict[str, Any], key: str) -> dict[str, Any]:
        item = payload.get(key, payload)
        if not isinstance(item, dict):
            raise ValueError(f"Kalshi payload field '{key}' is not an object")
        return item

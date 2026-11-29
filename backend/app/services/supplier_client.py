"""Supplier integration over real HTTP via PycURL.

The abstraction boundary is deliberate: replacing the mock service with a real
vendor API later means only changing the base URL / auth headers in this file.
Every fetch attempt produces a structured result so callers can persist it to
the quotations table (success/failed/timeout/malformed).
"""
import io
import json
import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

import pycurl
from pydantic import BaseModel, ValidationError as PydanticValidationError

from ..config import get_settings

logger = logging.getLogger(__name__)

CONNECT_TIMEOUT_S = 3
TOTAL_TIMEOUT_S = 8
MAX_ATTEMPTS = 2  # 1 initial + 1 retry on transient network errors only


class QuotePayload(BaseModel):
    vendor_id: str
    item_sku: str
    unit_price_paise: int
    tax_rate: float
    total_paise: int
    availability: str
    delivery_days: int
    valid_until: str | None = None
    currency: str = "INR"


@dataclass
class SupplierResult:
    status: str                       # success | failed | timeout | malformed
    data: dict[str, Any] | None = None
    error_message: str | None = None
    http_status: int | None = None
    raw_response: dict | list | None = None
    latency_ms: int = 0


def _parse_json_body(body: bytes) -> Any:
    try:
        return json.loads(body.decode("utf-8"))
    except Exception as e:
        raise ValueError(f"invalid JSON body: {e}")


class SupplierClient:
    def __init__(self, base_url: str | None = None, connect_timeout: int = CONNECT_TIMEOUT_S, total_timeout: int = TOTAL_TIMEOUT_S):
        settings = get_settings()
        self.base_url = (base_url or settings.supplier_base_url).rstrip("/")
        self.connect_timeout = connect_timeout
        self.total_timeout = total_timeout

    def _request_once(self, method: str, path: str, params: dict[str, Any] | None = None, payload: dict | None = None, simulate: str | None = None) -> tuple[int | None, bytes]:
        import urllib.parse

        url = f"{self.base_url}{path}"
        if params:
            query = urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})
            if query:
                url = f"{url}?{query}"

        buf = io.BytesIO()
        c = pycurl.Curl()
        try:
            c.setopt(pycurl.URL, url)
            c.setopt(pycurl.CONNECTTIMEOUT, self.connect_timeout)
            c.setopt(pycurl.TIMEOUT, self.total_timeout)
            c.setopt(pycurl.NOSIGNAL, 1)
            c.setopt(pycurl.WRITEFUNCTION, buf.write)
            c.setopt(pycurl.HTTPHEADER, ["Accept: application/json", "Content-Type: application/json"])
            if simulate and simulate != "none":
                c.setopt(pycurl.HTTPHEADER, ["Accept: application/json", "Content-Type: application/json", f"X-Simulate: {simulate}"])

            if method == "POST":
                body = json.dumps(payload or {}).encode("utf-8")
                c.setopt(pycurl.POST, 1)
                c.setopt(pycurl.POSTFIELDS, body)
            else:
                c.setopt(pycurl.HTTPGET, 1)

            start = datetime.now(timezone.utc)
            try:
                c.perform()
            except pycurl.error as e:
                # Timeouts vs other network errors — both are transient-ish; we retry once.
                raise _TransientNetworkError(str(e)) from e
            latency_ms = int((datetime.now(timezone.utc) - start).total_seconds() * 1000)
            code = c.getinfo(pycurl.RESPONSE_CODE)
            return code, buf.getvalue(), latency_ms
        finally:
            c.close()

    def fetch_quote(self, vendor_ref: str, item_sku: str, qty: int, simulate: str | None = None) -> SupplierResult:
        params = {"item": item_sku, "qty": qty}
        if simulate and simulate != "none":
            params["simulate"] = simulate
        last_err: str | None = None
        for attempt in range(MAX_ATTEMPTS):
            try:
                code, body, latency_ms = self._request_once("GET", f"/quotes/{vendor_ref}", params=params, simulate=simulate)
                break
            except _TransientNetworkError as e:
                last_err = str(e)
                logger.warning("Supplier request failed (attempt %d): %s", attempt + 1, last_err)
                continue
        else:
            return SupplierResult(status="timeout" if "timed out" in (last_err or "").lower() or "operation timed out" in (last_err or "").lower() else "failed", error_message=last_err)

        # Non-2xx responses are handled without retry
        if code is None:
            return SupplierResult(status="failed", error_message="no response from supplier service")
        if not (200 <= code < 300):
            return SupplierResult(status="failed", http_status=code, error_message=f"supplier returned HTTP {code}")
        try:
            raw = _parse_json_body(body)
        except ValueError as e:
            return SupplierResult(status="malformed", http_status=code, error_message=str(e), latency_ms=latency_ms)
        try:
            quote = QuotePayload.model_validate(raw)
        except PydanticValidationError as e:
            return SupplierResult(status="malformed", http_status=code, error_message=f"schema validation failed: {e.error_count()} errors", raw_response=raw if isinstance(raw, dict) else None, latency_ms=latency_ms)
        return SupplierResult(status="success", data=quote.model_dump(), raw_response=raw, http_status=code, latency_ms=latency_ms)

    def compare(self, items: list[dict], simulate: str | None = None) -> SupplierResult:
        payload = {"items": items}
        last_err: str | None = None
        for attempt in range(MAX_ATTEMPTS):
            try:
                code, body, latency_ms = self._request_once("POST", "/compare", payload=payload, simulate=simulate)
                break
            except _TransientNetworkError as e:
                last_err = str(e)
                logger.warning("Supplier compare failed (attempt %d): %s", attempt + 1, last_err)
                continue
        else:
            return SupplierResult(status="failed", error_message=last_err)

        if not (200 <= code < 300):
            return SupplierResult(status="failed", http_status=code, error_message=f"supplier returned HTTP {code}")
        try:
            raw = _parse_json_body(body)
        except ValueError as e:
            return SupplierResult(status="malformed", http_status=code, error_message=str(e), latency_ms=latency_ms)
        if not isinstance(raw, dict) or "quotes" not in raw:
            return SupplierResult(status="malformed", http_status=code, error_message="compare response missing 'quotes'", raw_response=raw if isinstance(raw, dict) else None, latency_ms=latency_ms)
        return SupplierResult(status="success", data=raw, raw_response=raw, http_status=code, latency_ms=latency_ms)


class _TransientNetworkError(Exception):
    pass

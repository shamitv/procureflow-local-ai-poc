"""Supplier client failure modes + quotations endpoint behavior.

Unit tests monkeypatch SupplierClient._request_once so no network is needed.
Endpoint tests use the simulate= query param against the live mock service when
it is reachable; otherwise they are skipped.
"""
import json
import socket
import pytest

from app.services.supplier_client import SupplierClient, _TransientNetworkError
from .conftest import auth_headers, login, make_request_payload

VALID_QUOTE = {
    "vendor_id": "vendor-001",
    "item_sku": "LAPTOP-001",
    "unit_price_paise": 7500000,
    "tax_rate": 0.18,
    "total_paise": 8850000,
    "availability": "in_stock",
    "delivery_days": 7,
    "valid_until": "2026-12-05T00:00:00+00:00",
    "currency": "INR",
}


def _patched(monkeypatch, behavior):
    calls = []

    def fake_once(self, method, path, params=None, payload=None, simulate=None):
        calls.append({"method": method, "path": path, "params": params, "simulate": simulate})
        return behavior()

    monkeypatch.setattr(SupplierClient, "_request_once", fake_once)
    return calls


# ---------- client unit tests (no network) ----------

def test_fetch_quote_success(monkeypatch):
    _patched(monkeypatch, lambda: (200, json.dumps(VALID_QUOTE).encode(), 42))
    result = SupplierClient(base_url="http://127.0.0.1:9999").fetch_quote("vendor-001", "LAPTOP-001", 2)
    assert result.status == "success"
    assert result.data["total_paise"] == 8850000
    assert result.latency_ms == 42


def test_fetch_quote_non_2xx_fails_without_retry(monkeypatch):
    calls = _patched(monkeypatch, lambda: (503, b'{"detail": "unavailable"}', 10))
    result = SupplierClient(base_url="http://127.0.0.1:9999").fetch_quote("vendor-001", "SKU", 1)
    assert result.status == "failed"
    assert result.http_status == 503
    assert len(calls) == 1  # no retry on HTTP errors


def test_fetch_quote_invalid_json_is_malformed(monkeypatch):
    _patched(monkeypatch, lambda: (200, b"<html>not json</html>", 5))
    result = SupplierClient(base_url="http://127.0.0.1:9999").fetch_quote("vendor-001", "SKU", 1)
    assert result.status == "malformed"
    assert "invalid JSON" in result.error_message


def test_fetch_quote_schema_violation_is_malformed(monkeypatch):
    bad = {"not_a_quote": True, "garbage": [1, 2, 3]}
    _patched(monkeypatch, lambda: (200, json.dumps(bad).encode(), 5))
    result = SupplierClient(base_url="http://127.0.0.1:9999").fetch_quote("vendor-001", "SKU", 1)
    assert result.status == "malformed"
    assert "schema validation failed" in result.error_message


def test_fetch_quote_retries_transient_errors_then_succeeds(monkeypatch):
    state = {"attempts": 0}

    def behavior():
        state["attempts"] += 1
        if state["attempts"] < 2:
            raise _TransientNetworkError("connection refused")
        return 200, json.dumps(VALID_QUOTE).encode(), 33

    calls = _patched(monkeypatch, behavior)
    result = SupplierClient(base_url="http://127.0.0.1:9999").fetch_quote("vendor-001", "SKU", 1)
    assert result.status == "success"
    assert len(calls) == 2


def test_fetch_quote_timeout_after_retries(monkeypatch):
    def behavior():
        raise _TransientNetworkError("operation timed out after 8000 ms")

    _patched(monkeypatch, behavior)
    result = SupplierClient(base_url="http://127.0.0.1:9999").fetch_quote("vendor-001", "SKU", 1)
    assert result.status == "timeout"


def test_compare_requires_quotes_key(monkeypatch):
    _patched(monkeypatch, lambda: (200, json.dumps({"unexpected": True}).encode(), 5))
    result = SupplierClient(base_url="http://127.0.0.1:9999").compare([{"vendor_id": "v", "item_description": "i", "qty": 1}])
    assert result.status == "malformed"


# ---------- endpoint tests against live mock service (skipped if unreachable) ----------

def _mock_supplier_reachable():
    try:
        with socket.create_connection(("127.0.0.1", 8102), timeout=1):
            return True
    except OSError:
        return False


@pytest.mark.skipif(not _mock_supplier_reachable(), reason="mock supplier not running on port 8102")
def test_fetch_endpoint_success(client, employee_token, seeded):
    vendor = seeded["vendors"][0]
    r = client.post("/api/v1/quotations/fetch", headers=auth_headers(employee_token), json={
        "vendor_id": vendor.id, "item_description": "LAPTOP-001", "qty": 2,
    })
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "success"
    assert data["amount_paise"] is not None and data["amount_paise"] > 0
    assert data["delivery_days"] is not None


@pytest.mark.skipif(not _mock_supplier_reachable(), reason="mock supplier not running on port 8102")
def test_fetch_endpoint_unavailable_failure(client, employee_token, seeded):
    vendor = seeded["vendors"][0]
    r = client.post("/api/v1/quotations/fetch", headers=auth_headers(employee_token), json={
        "vendor_id": vendor.id, "item_description": "LAPTOP-001", "qty": 1, "simulate": "unavailable",
    })
    assert r.status_code == 200  # endpoint persists the attempt; failure is in the payload
    data = r.json()
    assert data["status"] == "failed"
    assert data["amount_paise"] is None
    assert data["error_message"]


@pytest.mark.skipif(not _mock_supplier_reachable(), reason="mock supplier not running on port 8102")
def test_compare_endpoint_picks_best_price(client, employee_token, seeded):
    v1, v2 = seeded["vendors"]
    r = client.post("/api/v1/quotations/compare", headers=auth_headers(employee_token), json={
        "items": [
            {"vendor_id": v1.id, "item_description": "LAPTOP-001", "qty": 1},
            {"vendor_id": v2.id, "item_description": "LAPTOP-001", "qty": 1},
        ]
    })
    assert r.status_code == 200
    data = r.json()
    assert len(data["items"]) == 2
    successful = [i for i in data["items"] if i["status"] == "success"]
    assert successful
    cheapest = min(successful, key=lambda i: i["amount_paise"])
    assert data["best_price_vendor_id"] == cheapest["vendor_id"]


def test_fetch_endpoint_missing_vendor_404(client, employee_token, seeded):
    r = client.post("/api/v1/quotations/fetch", headers=auth_headers(employee_token), json={
        "vendor_id": 99999, "item_description": "X", "qty": 1,
    })
    assert r.status_code == 404

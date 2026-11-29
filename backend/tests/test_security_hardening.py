"""Regression tests for security hardening — startup guard, rate limiting, headers,
error envelopes, simulate gating, export scoping, server-derived tax and money rounding."""
import csv
import io
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import app
from app.schemas import rupees_to_paise
from .conftest import DEMO_PASSWORD, auth_headers, login, make_request_payload

# ---------- A1: JWT secret startup guard ----------

def test_validate_jwt_secret_rejects_empty():
    with pytest.raises(RuntimeError, match="not set"):
        Settings(jwt_secret="").validate_jwt_secret()


def test_validate_jwt_secret_rejects_placeholder():
    with pytest.raises(RuntimeError, match="placeholder"):
        Settings(jwt_secret="change-me-in-production-use-a-long-random-string").validate_jwt_secret()


def test_validate_jwt_secret_rejects_short():
    with pytest.raises(RuntimeError, match="too short"):
        Settings(jwt_secret="x" * 31).validate_jwt_secret()


def test_validate_jwt_secret_accepts_strong():
    Settings(jwt_secret="a" * 64).validate_jwt_secret()  # must not raise


# ---------- A3: login hardening ----------

def test_login_unknown_email_returns_generic_401(client, seeded):
    r = client.post("/api/v1/auth/login", json={"email": "ghost@test.local", "password": DEMO_PASSWORD})
    assert r.status_code == 401
    assert r.json()["error"]["message"] == "Invalid email or password"


def test_login_rate_limit_returns_429_envelope(client, seeded, monkeypatch):
    from app.routers import auth as auth_module
    low_limit = Settings(jwt_secret="x" * 40, login_rate_limit_per_minute=3)
    monkeypatch.setattr(auth_module, "get_settings", lambda: low_limit)
    for _ in range(3):
        r = client.post("/api/v1/auth/login", json={"email": "employee@test.local", "password": "wrong-password"})
        assert r.status_code == 401
    r = client.post("/api/v1/auth/login", json={"email": "employee@test.local", "password": "wrong-password"})
    assert r.status_code == 429
    body = r.json()
    assert body["error"]["code"] == "rate_limited"
    assert body["error"]["message"]


# ---------- A2: security headers & error envelopes ----------

def test_security_headers_present_on_health(client):
    r = client.get("/health")
    assert r.headers.get("x-content-type-options") == "nosniff"
    assert r.headers.get("referrer-policy") == "strict-origin-when-cross-origin"
    assert r.headers.get("x-frame-options") == "DENY"
    csp = r.headers.get("content-security-policy") or ""
    assert "default-src 'self'" in csp
    # inline styles are required for the React UI (style={{}} props + recharts)
    assert "style-src 'self' 'unsafe-inline'" in csp
    assert "img-src 'self' data:" in csp
    # HSTS only when the deployment is configured as HTTPS — not by default
    assert "strict-transport-security" not in {k.lower() for k in r.headers.keys()}


def test_unhandled_exception_returns_envelope_without_leaking(client):
    @app.get("/__boom__")
    def boom():
        raise RuntimeError("kaboom-secret-details")

    try:
        with TestClient(app, raise_server_exceptions=False) as c:
            r = c.get("/__boom__")
        assert r.status_code == 500
        body = r.json()
        assert body["error"]["code"] == "internal_server_error"
        assert "kaboom" not in r.text
    finally:
        app.routes[:] = [rt for rt in app.routes if getattr(rt, "path", None) != "/__boom__"]


def test_request_validation_error_uses_envelope(client, employee_token):
    # Missing required fields — must be wrapped in the standard envelope (422)
    r = client.post("/api/v1/requests", headers=auth_headers(employee_token), json={"title": "No lines"})
    assert r.status_code == 422
    body = r.json()
    assert body["error"]["code"] == "validation_error"
    assert isinstance(body["error"]["details"], list)


# ---------- A4: money rounding & server-derived tax rate ----------

def test_rupees_to_paise_rounds_half_even():
    assert rupees_to_paise(Decimal("10.994")) == 1099
    assert rupees_to_paise(Decimal("10.995")) == 1100   # half-even → 1100 (not truncated to 1099)
    assert rupees_to_paise(Decimal("0.005")) == 0        # banker's rounding of exact .5 → even
    assert rupees_to_paise("100.00") == 10000


def test_create_request_ignores_client_tax_rate(client, employee_token, seeded):
    payload = make_request_payload(total_rupees=10_000, qty=1)
    payload["tax_rate"] = 0.50  # must be ignored — server derives the rate
    r = client.post("/api/v1/requests", headers=auth_headers(employee_token), json=payload)
    assert r.status_code == 201
    data = r.json()
    assert data["tax_rate"] == pytest.approx(0.18)
    subtotal = data["subtotal_paise"]
    assert data["tax_paise"] == int((Decimal(subtotal) * Decimal("0.18")).quantize(Decimal("1")))


# ---------- A4/A5: compare endpoint validation & simulate gating ----------

def test_compare_rejects_malformed_items_with_422(client, employee_token, seeded):
    vendor = seeded["vendors"][0]
    r = client.post("/api/v1/quotations/compare", headers=auth_headers(employee_token), json={
        "items": [{"vendor_id": vendor.id}],  # missing item_description / qty
    })
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "validation_error"

    r = client.post("/api/v1/quotations/compare", headers=auth_headers(employee_token), json={"items": []})
    assert r.status_code == 422


def test_simulate_hook_rejected_when_disabled(client, employee_token, seeded, monkeypatch):
    from app.routers import quotations as qmod
    disabled = Settings(jwt_secret="x" * 40, enable_test_hooks=False)
    monkeypatch.setattr(qmod, "get_settings", lambda: disabled)
    vendor = seeded["vendors"][0]
    r = client.post("/api/v1/quotations/fetch", headers=auth_headers(employee_token), json={
        "vendor_id": vendor.id, "item_description": "LAPTOP-001", "qty": 1, "simulate": "timeout",
    })
    assert r.status_code == 422
    body = r.json()
    assert body["error"]["code"] == "validation_error"
    assert "Simulate" in body["error"]["message"]


# ---------- A5: export scoping for purchase orders ----------

def _create_po_for(client, employee_token, manager_token, procurement_token, vendor_id, total_rupees=10_000):
    r = client.post("/api/v1/requests", headers=auth_headers(employee_token), json=make_request_payload(total_rupees=total_rupees, qty=1))
    req_id = r.json()["id"]
    client.post(f"/api/v1/requests/{req_id}/submit", headers=auth_headers(employee_token))
    client.post(f"/api/v1/requests/{req_id}/approve", headers=auth_headers(manager_token), json={})
    r = client.post("/api/v1/purchase-orders", headers=auth_headers(procurement_token), json={"request_id": req_id, "vendor_id": vendor_id})
    assert r.status_code == 201
    return r.json()["po_number"]


def test_export_purchase_orders_scoped_to_employee(client, seeded, employee_token, manager_token, procurement_token):
    # Employee A creates a PO; export as employee B must not contain it
    po_number = _create_po_for(client, employee_token, manager_token, procurement_token, seeded["vendors"][0].id)

    token_b, _ = login(client, "employee2@test.local")
    r = client.get("/api/v1/export/purchase-orders.csv", headers=auth_headers(token_b))
    assert r.status_code == 200
    rows = list(csv.reader(io.StringIO(r.text)))
    data_rows = [row for row in rows[1:] if row and any(cell.strip() for cell in row)]
    assert all(po_number not in row for row in data_rows)

    # Employee A sees their own PO
    r = client.get("/api/v1/export/purchase-orders.csv", headers=auth_headers(employee_token))
    rows = list(csv.reader(io.StringIO(r.text)))
    assert any(po_number in row for row in rows[1:])


def test_export_purchase_orders_dept_manager_scoped_to_department(client, seeded, employee_token, manager_token, procurement_token):
    po_number = _create_po_for(client, employee_token, manager_token, procurement_token, seeded["vendors"][0].id)
    r = client.get("/api/v1/export/purchase-orders.csv", headers=auth_headers(manager_token))
    assert r.status_code == 200
    rows = list(csv.reader(io.StringIO(r.text)))
    assert any(po_number in row for row in rows[1:])

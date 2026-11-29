"""Pytest fixtures — isolated SQLite database per test run.

IMPORTANT: environment variables must be set BEFORE any app module is imported.
This file is imported by pytest before test modules, so setting env here works.
"""
import os
import tempfile
from pathlib import Path

_TEST_DIR = Path(tempfile.mkdtemp(prefix="procureflow-test-"))
os.environ["DATABASE_PATH"] = str(_TEST_DIR / "test.db")
os.environ["JWT_SECRET"] = "test-secret-key-for-pytest-only-0123456789abcdef"
os.environ["SUPPLIER_BASE_URL"] = "http://127.0.0.1:8102"  # real mock service; tests needing failure modes monkeypatch this
os.environ["ENABLE_TEST_HOOKS"] = "true"  # allow simulate= failure hooks in endpoint tests (dev-only flag)
os.environ["LOG_LEVEL"] = "WARNING"

import pytest
from fastapi.testclient import TestClient

from app.database import Base, engine, SessionLocal
from app.main import app
from app.models import (
    Department, User, Vendor, ROLE_ADMIN, ROLE_DEPT_MANAGER, ROLE_EMPLOYEE,
    ROLE_FINANCE_APPROVER, ROLE_PROCUREMENT_OFFICER,
)
from app.security import hash_password

DEMO_PASSWORD = "TestPass123!"


def _reset_database():
    from sqlalchemy import text
    with engine.connect() as conn:
        conn.execute(text("PRAGMA foreign_keys=OFF"))
        for table in reversed(Base.metadata.sorted_tables):
            conn.execute(text(f'DELETE FROM "{table.name}"'))
        conn.commit()
        conn.execute(text("PRAGMA foreign_keys=ON"))


@pytest.fixture(scope="session", autouse=True)
def _setup_db():
    Base.metadata.create_all(engine)
    yield
    engine.dispose()


@pytest.fixture(autouse=True)
def clean_db():
    _reset_database()
    yield


@pytest.fixture(autouse=True)
def reset_login_rate_limiter():
    # The login limiter is a module-level singleton; do not leak attempts across tests
    from app.routers.auth import login_rate_limiter
    login_rate_limiter.reset()
    yield


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def seeded(client):
    """Minimal deterministic dataset: 1 department, all roles, 2 vendors."""
    from app.database import SessionLocal

    session = SessionLocal()
    try:
        dept = Department(code="ENG", name="Engineering", allocated_budget_paise=25_00_000 * 100)
        session.add(dept)
        session.flush()
        users = {}
        dept_roles = {ROLE_EMPLOYEE, ROLE_DEPT_MANAGER}
        for email, role in [
            ("admin@test.local", ROLE_ADMIN),
            ("manager@test.local", ROLE_DEPT_MANAGER),
            ("finance@test.local", ROLE_FINANCE_APPROVER),
            ("proc@test.local", ROLE_PROCUREMENT_OFFICER),
            ("employee@test.local", ROLE_EMPLOYEE),
            ("employee2@test.local", ROLE_EMPLOYEE),
        ]:
            u = User(email=email, full_name=email.split("@")[0].title(), password_hash=hash_password(DEMO_PASSWORD), role=role, department_id=dept.id if role in dept_roles else None, is_active=True)
            session.add(u)
            session.flush()
            users[email] = u
        vendors = []
        for i, name in enumerate(["Vendor Alpha", "Vendor Beta"]):
            v = Vendor(name=name, category="electronics", rating=4.0 + i * 0.5, status="active", supplier_service_ref=f"vendor-00{i+1}")
            session.add(v)
            session.flush()
            vendors.append(v)
        session.commit()
        return {"department": dept, "users": users, "vendors": vendors}
    finally:
        session.close()


def login(client, email, password=DEMO_PASSWORD):
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, f"login failed for {email}: {r.text}"
    data = r.json()
    return data["access_token"], data["user"]


def auth_headers(token):
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def employee_token(client, seeded):
    token, _ = login(client, "employee@test.local")
    return token


@pytest.fixture()
def manager_token(client, seeded):
    token, _ = login(client, "manager@test.local")
    return token


@pytest.fixture()
def finance_token(client, seeded):
    token, _ = login(client, "finance@test.local")
    return token


@pytest.fixture()
def procurement_token(client, seeded):
    token, _ = login(client, "proc@test.local")
    return token


@pytest.fixture()
def admin_token(client, seeded):
    token, _ = login(client, "admin@test.local")
    return token


def make_request_payload(total_rupees=10_000, qty=1, unit_price=None):
    if unit_price is None:
        unit_price = total_rupees / qty
    return {
        "title": f"Test request ({total_rupees} INR)",
        "description": "Automated test request",
        "lines": [{"item_name": "Test Item", "sku": "TEST-001", "quantity": qty, "unit_price": unit_price}],
    }

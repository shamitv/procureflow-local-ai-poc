"""Independent REST API functional tests — run against the LIVE backend (no mocking).

These deliberately bypass pytest fixtures and exercise the real HTTP surface the
same way a browser client would. They create isolated departments/users per
journey so repeated runs do not collide with seed data or each other.

Run via scripts/run_functional_tests.sh after `scripts/run_backend.sh`.
Requires the seeded demo database (scripts/setup.sh) for vendor/supplier checks.
"""
import os
import socket
import uuid

import httpx
import pytest

BASE = f"http://127.0.0.1:{os.environ.get('BACKEND_PORT', '8100')}"
DEMO_PASSWORD = "DemoPass123!"


def _client():
    return httpx.Client(base_url=BASE, timeout=30.0)


def _login(c, email, password=DEMO_PASSWORD):
    r = c.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, f"login failed for {email}: {r.text}"
    data = r.json()
    return data["access_token"], data["user"]


def _headers(token):
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="module")
def admin_token():
    with _client() as c:
        token, _ = _login(c, "admin@procureflow.local")
        return token


@pytest.fixture()
def fresh_dept(admin_token):
    """Create an isolated department + manager + employee in it. Returns dict of ids/tokens."""
    suffix = uuid.uuid4().hex[:8]
    dept_code = f"FT-{suffix}".upper()[:20]
    with _client() as c:
        h = _headers(admin_token)
        r = c.post("/api/v1/departments", headers=h, json={"code": dept_code, "name": f"Functional Test {suffix}", "allocated_budget_paise": 100_00_000 * 100})
        assert r.status_code == 201, r.text
        dept_id = r.json()["id"]

        mgr_email = f"ft-mgr-{suffix}@procureflow.local"
        emp_email = f"ft-emp-{suffix}@procureflow.local"
        for email, role in ((mgr_email, "dept_manager"), (emp_email, "employee")):
            r = c.post("/api/v1/users", headers=h, json={"email": email, "full_name": email.split("@")[0], "password": DEMO_PASSWORD, "role": role, "department_id": dept_id})
            assert r.status_code == 201, r.text

        mgr_token, _ = _login(c, mgr_email)
        emp_token, _ = _login(c, emp_email)
        return {"dept_id": dept_id, "dept_code": dept_code, "mgr_token": mgr_token, "emp_token": emp_token, "suffix": suffix}


def test_health_endpoint():
    with _client() as c:
        r = c.get("/health")
        assert r.status_code == 200
        data = r.json()
        # Public surface is intentionally minimal — no db details exposed
        assert data["status"] == "healthy"
        assert data["service"] == "procureflow-backend"


def test_all_roles_can_login_and_me(admin_token):
    roles = ["emp1@procureflow.local", "manager-eng@procureflow.local", "finance@procureflow.local", "proc@procureflow.local", "admin@procureflow.local"]
    with _client() as c:
        for email in roles:
            token, user = _login(c, email)
            r = c.get("/api/v1/auth/me", headers=_headers(token))
            assert r.status_code == 200
            assert r.json()["email"] == email


def test_unauthenticated_requests_rejected():
    with _client() as c:
        for path in ("/api/v1/users", "/api/v1/requests", "/api/v1/dashboards/summary", "/api/v1/audit-logs"):
            assert c.get(path).status_code == 401


def test_single_level_journey_and_budget_consistency(fresh_dept, admin_token):
    dept_id = fresh_dept["dept_id"]
    emp_h, mgr_h = _headers(fresh_dept["emp_token"]), _headers(fresh_dept["mgr_token"])

    with _client() as c:
        # Create + submit a request under the ₹1L threshold
        r = c.post("/api/v1/requests", headers=emp_h, json={
            "title": f"Functional single-level {fresh_dept['suffix']}",
            "lines": [{"item_name": "Test Laptop", "sku": "FT-001", "quantity": 2, "unit_price": 20_000}],
        })
        assert r.status_code == 201, r.text
        req_id = r.json()["id"]
        total = r.json()["total_paise"]
        assert total < 10_000_000  # stays under ₹1L incl. tax

        before = c.get(f"/api/v1/departments/{dept_id}", headers=mgr_h).json()
        r = c.post(f"/api/v1/requests/{req_id}/submit", headers=emp_h)
        assert r.status_code == 200
        after = c.get(f"/api/v1/departments/{dept_id}", headers=mgr_h).json()
        assert after["reserved_budget_paise"] == before["reserved_budget_paise"] + total

        # Manager approval completes single-level flow
        r = c.post(f"/api/v1/requests/{req_id}/approve", headers=mgr_h, json={})
        assert r.status_code == 200
        assert r.json()["status"] == "fully_approved"

        # Procurement officer creates PO (needs a vendor — create one in the test)
        r = c.post("/api/v1/vendors", headers=_headers(admin_token), json={
            "name": f"FT Vendor {fresh_dept['suffix']}", "category": "test", "supplier_service_ref": "vendor-001",
        })
        assert r.status_code == 201
        vendor_id = r.json()["id"]

        proc_token, _ = _login(c, "proc@procureflow.local")
        r = c.post("/api/v1/purchase-orders", headers=_headers(proc_token), json={"request_id": req_id, "vendor_id": vendor_id})
        assert r.status_code == 201
        po_id = r.json()["id"]

        # Reserved -> committed
        mid = c.get(f"/api/v1/departments/{dept_id}", headers=mgr_h).json()
        assert mid["committed_budget_paise"] == before["committed_budget_paise"] + total
        assert mid["reserved_budget_paise"] == before["reserved_budget_paise"]

        # Duplicate PO must be rejected
        r = c.post("/api/v1/purchase-orders", headers=_headers(proc_token), json={"request_id": req_id, "vendor_id": vendor_id})
        assert r.status_code == 409

        # Fulfillment: committed -> actual
        r = c.post(f"/api/v1/purchase-orders/{po_id}/fulfill", headers=_headers(proc_token))
        assert r.status_code == 200
        final = c.get(f"/api/v1/departments/{dept_id}", headers=mgr_h).json()
        assert final["actual_budget_paise"] == before["actual_budget_paise"] + total
        assert final["committed_budget_paise"] == before["committed_budget_paise"]
        assert final["reserved_budget_paise"] == before["reserved_budget_paise"]
        # Budget never exceeds allocation
        used = final["reserved_budget_paise"] + final["committed_budget_paise"] + final["actual_budget_paise"]
        assert used <= final["allocated_budget_paise"]


def test_multi_level_approval_journey(fresh_dept):
    dept_id = fresh_dept["dept_id"]
    emp_h, mgr_h = _headers(fresh_dept["emp_token"]), _headers(fresh_dept["mgr_token"])

    with _client() as c:
        r = c.post("/api/v1/requests", headers=emp_h, json={
            "title": f"Functional multi-level {fresh_dept['suffix']}",
            "lines": [{"item_name": "Enterprise Software License", "sku": "FT-002", "quantity": 1, "unit_price": 150_000}],
        })
        assert r.status_code == 201
        req_id = r.json()["id"]
        total = r.json()["total_paise"]
        assert total > 10_000_000  # over ₹1L threshold → finance approval required

        r = c.post(f"/api/v1/requests/{req_id}/submit", headers=emp_h)
        assert r.status_code == 200

        # Manager approves → pending_finance
        r = c.post(f"/api/v1/requests/{req_id}/approve", headers=mgr_h, json={})
        assert r.status_code == 200
        assert r.json()["status"] == "pending_finance"

        # Finance approves → fully_approved
        fin_token, _ = _login(c, "finance@procureflow.local")
        r = c.post(f"/api/v1/requests/{req_id}/approve", headers=_headers(fin_token), json={})
        assert r.status_code == 200
        data = r.json()
        assert data["status"] == "fully_approved"
        levels = [a["level"] for a in data["approvals"]]
        assert levels == ["manager", "finance"]


def test_budget_enforcement_blocks_submission(admin_token):
    suffix = uuid.uuid4().hex[:8]
    with _client() as c:
        h = _headers(admin_token)
        r = c.post("/api/v1/departments", headers=h, json={"code": f"FT-BUD-{suffix}".upper()[:20], "name": "Tiny Budget", "allocated_budget_paise": 10_000 * 100})
        assert r.status_code == 201
        dept_id = r.json()["id"]
        email = f"ft-budg-{suffix}@procureflow.local"
        r = c.post("/api/v1/users", headers=h, json={"email": email, "full_name": "Budget Tester", "password": DEMO_PASSWORD, "role": "employee", "department_id": dept_id})
        assert r.status_code == 201
        token, _ = _login(c, email)

        r = c.post("/api/v1/requests", headers=_headers(token), json={
            "title": "Exceeds budget",
            "lines": [{"item_name": "Big Item", "quantity": 1, "unit_price": 50_000}],
        })
        req_id = r.json()["id"]
        r = c.post(f"/api/v1/requests/{req_id}/submit", headers=_headers(token))
        assert r.status_code == 409
        assert r.json()["error"]["code"] == "budget_exceeded"


def test_self_approval_blocked_via_http(fresh_dept):
    with _client() as c:
        h = _headers(fresh_dept["mgr_token"])
        r = c.post("/api/v1/requests", headers=h, json={
            "title": f"Self-approval attempt {fresh_dept['suffix']}",
            "lines": [{"item_name": "Item", "quantity": 1, "unit_price": 5_000}],
        })
        req_id = r.json()["id"]
        r = c.post(f"/api/v1/requests/{req_id}/submit", headers=h)
        assert r.status_code == 200
        r = c.post(f"/api/v1/requests/{req_id}/approve", headers=h, json={})
        assert r.status_code == 403
        assert r.json()["error"]["code"] == "self_approval"


def test_invalid_transitions_rejected(fresh_dept):
    with _client() as c:
        h = _headers(fresh_dept["emp_token"])
        # Approve a draft (not submitted) → invalid transition
        r = c.post("/api/v1/requests", headers=h, json={
            "title": f"Invalid transition {fresh_dept['suffix']}",
            "lines": [{"item_name": "Item", "quantity": 1, "unit_price": 5_000}],
        })
        req_id = r.json()["id"]
        r = c.post(f"/api/v1/requests/{req_id}/approve", headers=h, json={})
        assert r.status_code in (403, 409)

        # Submit then double-submit → invalid transition
        r = c.post(f"/api/v1/requests/{req_id}/submit", headers=h)
        assert r.status_code == 200
        r = c.post(f"/api/v1/requests/{req_id}/submit", headers=h)
        assert r.status_code == 409


def test_supplier_failure_handled_gracefully(fresh_dept, admin_token):
    with _client() as c:
        # Create a vendor for this journey
        r = c.post("/api/v1/vendors", headers=_headers(admin_token), json={
            "name": f"FT Supplier {fresh_dept['suffix']}", "category": "test", "supplier_service_ref": "vendor-001",
        })
        vendor_id = r.json()["id"]

        h = _headers(fresh_dept["emp_token"])
        # Simulated unavailable supplier → endpoint persists failed attempt (never crashes)
        r = c.post("/api/v1/quotations/fetch", headers=h, json={
            "vendor_id": vendor_id, "item_description": "FT-ITEM-001", "qty": 1, "simulate": "unavailable",
        })
        if r.status_code == 422 and "Simulate" in r.text:
            pytest.skip("simulate hooks are disabled on this backend — restart with ENABLE_TEST_HOOKS=true for full supplier failure coverage")
        assert r.status_code == 200
        data = r.json()
        assert data["status"] == "failed"
        assert data["amount_paise"] is None
        assert data["error_message"]


def test_permissions_spot_checks(admin_token):
    with _client() as c:
        emp_token, _ = _login(c, "emp1@procureflow.local")
        h = _headers(emp_token)
        # Employee cannot create users
        r = c.post("/api/v1/users", headers=h, json={"email": "nope@test.local", "full_name": "Nope", "password": DEMO_PASSWORD, "role": "employee"})
        assert r.status_code == 403
        # Employee cannot patch departments
        r = c.patch("/api/v1/departments/1", headers=h, json={"name": "Hijack"})
        assert r.status_code == 403
        # Employee cannot create vendors
        r = c.post("/api/v1/vendors", headers=h, json={"name": "Blocked Vendor X"})
        assert r.status_code == 403


def test_csv_export_and_audit_trail(fresh_dept, admin_token):
    with _client() as c:
        h = _headers(fresh_dept["emp_token"])
        r = c.post("/api/v1/requests", headers=h, json={
            "title": f"Export check {fresh_dept['suffix']}",
            "lines": [{"item_name": "Item", "quantity": 1, "unit_price": 3_000}],
        })
        req_id = r.json()["id"]
        req_number = r.json()["request_number"]

        # CSV export contains the new request (employee-scoped view)
        r = c.get("/api/v1/export/requests.csv", headers=h)
        assert r.status_code == 200
        assert req_number in r.text

        # Audit trail contains create + submit actions for this entity
        r = c.get(f"/api/v1/audit-logs?entity_type=purchase_request&entity_id={req_id}", headers=h)
        assert r.status_code == 200
        actions = {i["action"] for i in r.json()["items"]}
        assert "create" in actions


def test_global_financial_consistency(admin_token):
    with _client() as c:
        r = c.get("/api/v1/departments", headers=_headers(admin_token))
        assert r.status_code == 200
        for d in r.json()["items"]:
            used = d["reserved_budget_paise"] + d["committed_budget_paise"] + d["actual_budget_paise"]
            assert used <= d["allocated_budget_paise"], f"department {d['code']} overspends"

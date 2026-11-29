"""Workflow state machine tests — transitions, self-approval, duplicate PO, invalid states."""
from .conftest import auth_headers, login, make_request_payload


def _create_and_submit(client, token, total_rupees=10_000):
    r = client.post("/api/v1/requests", headers=auth_headers(token), json=make_request_payload(total_rupees=total_rupees, qty=1))
    assert r.status_code == 201, r.text
    req_id = r.json()["id"]
    r = client.post(f"/api/v1/requests/{req_id}/submit", headers=auth_headers(token))
    assert r.status_code == 200, r.text
    return req_id


def test_approve_before_submit_rejected(client, manager_token, seeded):
    r = client.post("/api/v1/requests", headers=auth_headers(manager_token), json=make_request_payload())
    req_id = r.json()["id"]
    r = client.post(f"/api/v1/requests/{req_id}/approve", headers=auth_headers(manager_token), json={})
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "invalid_transition"


def test_self_approval_blocked(client, manager_token, seeded):
    # Manager creates and submits their own request — approval must be blocked as self-approval
    req_id = _create_and_submit(client, manager_token)
    r = client.post(f"/api/v1/requests/{req_id}/approve", headers=auth_headers(manager_token), json={})
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "self_approval"


def test_single_level_flow_under_threshold(client, employee_token, manager_token, seeded):
    req_id = _create_and_submit(client, employee_token, total_rupees=10_000)
    r = client.post(f"/api/v1/requests/{req_id}/approve", headers=auth_headers(manager_token), json={})
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "fully_approved"
    # Only one approval recorded (manager level; no finance needed under threshold)
    assert len(data["approvals"]) == 1
    assert data["approvals"][0]["level"] == "manager"


def test_multi_level_flow_over_threshold(client, employee_token, manager_token, finance_token, seeded):
    req_id = _create_and_submit(client, employee_token, total_rupees=150_000)
    r = client.post(f"/api/v1/requests/{req_id}/approve", headers=auth_headers(manager_token), json={})
    assert r.status_code == 200
    assert r.json()["status"] == "pending_finance"

    # Manager approving again must fail — already moved past manager stage
    r = client.post(f"/api/v1/requests/{req_id}/approve", headers=auth_headers(manager_token), json={})
    assert r.status_code in (403, 409)

    # Finance approval completes the flow
    r = client.post(f"/api/v1/requests/{req_id}/approve", headers=auth_headers(finance_token), json={})
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "fully_approved"
    levels = [a["level"] for a in data["approvals"]]
    assert levels == ["manager", "finance"]


def test_finance_cannot_approve_under_threshold_at_finance_level(client, employee_token, finance_token, seeded):
    req_id = _create_and_submit(client, employee_token, total_rupees=10_000)
    # Request is at manager level; finance approver must not be able to approve it there
    r = client.post(f"/api/v1/requests/{req_id}/approve", headers=auth_headers(finance_token), json={})
    assert r.status_code == 403


def test_rejection_requires_reason(client, employee_token, manager_token, seeded):
    req_id = _create_and_submit(client, employee_token)
    r = client.post(f"/api/v1/requests/{req_id}/reject", headers=auth_headers(manager_token), json={})
    assert r.status_code == 422


def test_rejection_records_reason_and_approval(client, employee_token, manager_token, seeded):
    req_id = _create_and_submit(client, employee_token)
    r = client.post(f"/api/v1/requests/{req_id}/reject", headers=auth_headers(manager_token), json={"reason": "Over budget for quarter"})
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "rejected"
    assert data["rejection_reason"] == "Over budget for quarter"
    assert any(a["action"] == "reject" and a["level"] == "manager" for a in data["approvals"])


def test_duplicate_po_blocked_with_409(client, employee_token, manager_token, procurement_token, seeded):
    req_id = _create_and_submit(client, employee_token)
    client.post(f"/api/v1/requests/{req_id}/approve", headers=auth_headers(manager_token), json={})
    vendor = seeded["vendors"][0]
    r = client.post("/api/v1/purchase-orders", headers=auth_headers(procurement_token), json={"request_id": req_id, "vendor_id": vendor.id})
    assert r.status_code == 201
    # Second PO attempt must be rejected — duplicate prevention
    r = client.post("/api/v1/purchase-orders", headers=auth_headers(procurement_token), json={"request_id": req_id, "vendor_id": vendor.id})
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "conflict"


def test_fulfill_then_cancel_rejected(client, employee_token, manager_token, procurement_token, seeded):
    req_id = _create_and_submit(client, employee_token)
    client.post(f"/api/v1/requests/{req_id}/approve", headers=auth_headers(manager_token), json={})
    vendor = seeded["vendors"][0]
    r = client.post("/api/v1/purchase-orders", headers=auth_headers(procurement_token), json={"request_id": req_id, "vendor_id": vendor.id})
    po_id = r.json()["id"]
    r = client.post(f"/api/v1/purchase-orders/{po_id}/fulfill", headers=auth_headers(procurement_token))
    assert r.status_code == 200
    # Request is fulfilled (terminal) — cannot be cancelled
    r = client.post(f"/api/v1/requests/{req_id}/cancel", headers=auth_headers(employee_token))
    assert r.status_code == 409


def test_fulfill_twice_rejected(client, employee_token, manager_token, procurement_token, seeded):
    req_id = _create_and_submit(client, employee_token)
    client.post(f"/api/v1/requests/{req_id}/approve", headers=auth_headers(manager_token), json={})
    vendor = seeded["vendors"][0]
    r = client.post("/api/v1/purchase-orders", headers=auth_headers(procurement_token), json={"request_id": req_id, "vendor_id": vendor.id})
    po_id = r.json()["id"]
    client.post(f"/api/v1/purchase-orders/{po_id}/fulfill", headers=auth_headers(procurement_token))
    r = client.post(f"/api/v1/purchase-orders/{po_id}/fulfill", headers=auth_headers(procurement_token))
    assert r.status_code == 409


def test_cross_department_manager_cannot_approve(client, employee_token, manager_token, admin_token, seeded):
    # Create a second department + manager in it; their request should not be approvable by ENG manager
    from app.database import SessionLocal
    from app.models import Department, User, ROLE_DEPT_MANAGER
    from app.security import hash_password
    session = SessionLocal()
    try:
        dept2 = Department(code="OPS", name="Operations", allocated_budget_paise=10_00_000 * 100)
        session.add(dept2)
        session.flush()
        u2 = User(email="manager2@test.local", full_name="Manager Two", password_hash=hash_password("TestPass123!"), role=ROLE_DEPT_MANAGER, department_id=dept2.id, is_active=True)
        session.add(u2)
        session.commit()
        dept2_id = dept2.id
    finally:
        session.close()

    # Create a request in the second department as that manager
    token, _ = login(client, "manager2@test.local")
    r = client.post("/api/v1/requests", headers=auth_headers(token), json=make_request_payload(total_rupees=5_000, qty=1))
    req_id = r.json()["id"]
    client.post(f"/api/v1/requests/{req_id}/submit", headers=auth_headers(token))

    # ENG manager (different department) tries to approve — forbidden
    r = client.post(f"/api/v1/requests/{req_id}/approve", headers=auth_headers(manager_token), json={})
    assert r.status_code == 403


def test_finance_approval_blocked_for_under_threshold(client, employee_token, manager_token, finance_token, seeded):
    # Under-threshold request fully approved by manager; finance cannot re-approve it
    req_id = _create_and_submit(client, employee_token, total_rupees=10_000)
    client.post(f"/api/v1/requests/{req_id}/approve", headers=auth_headers(manager_token), json={})
    r = client.post(f"/api/v1/requests/{req_id}/approve", headers=auth_headers(finance_token), json={})
    assert r.status_code in (409, 403)

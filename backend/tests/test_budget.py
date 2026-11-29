"""Budget arithmetic unit tests + integration through HTTP endpoints."""
import pytest

from app.exceptions import BudgetExceededError, ConflictError, ValidationError
from app.models import Department
from app.services.budget_service import (
    available_balance, reserve_funds, release_reservation, commit_reservation,
    actualize_commitment, utilization_pct,
)
from .conftest import auth_headers, login, make_request_payload


def _dept(allocated=1_000_000, reserved=0, committed=0, actual=0):
    return Department(code="TST", name="Test", allocated_budget_paise=allocated,
                      reserved_budget_paise=reserved, committed_budget_paise=committed,
                      actual_budget_paise=actual, version=1)


# ---------- pure arithmetic ----------

def test_available_balance_subtracts_all_buckets():
    d = _dept(allocated=100_00, reserved=10_00, committed=5_00, actual=3_00)
    assert available_balance(d) == 82_00


def test_reserve_funds_increments_reserved_and_version():
    d = _dept(allocated=100_00)
    v0 = d.version
    reserve_funds(d, 30_00)
    assert d.reserved_budget_paise == 30_00
    assert d.version == v0 + 1


def test_reserve_funds_rejects_overspend():
    d = _dept(allocated=50_00, reserved=40_00)
    with pytest.raises(BudgetExceededError) as exc:
        reserve_funds(d, 20_00)
    assert exc.value.details["available_paise"] == 10_00
    assert exc.value.details["requested_paise"] == 20_00
    assert d.reserved_budget_paise == 40_00  # unchanged


def test_reserve_funds_rejects_nonpositive():
    d = _dept()
    with pytest.raises(ValidationError):
        reserve_funds(d, 0)


def test_release_reservation_decrements_and_validates():
    d = _dept(allocated=100_00, reserved=40_00)
    release_reservation(d, 15_00)
    assert d.reserved_budget_paise == 25_00
    with pytest.raises(ConflictError):
        release_reservation(d, 30_00)  # more than remaining reserved
    assert d.reserved_budget_paise == 25_00


def test_commit_reservation_moves_reserved_to_committed():
    d = _dept(allocated=100_00, reserved=50_00)
    commit_reservation(d, 20_00)
    assert d.reserved_budget_paise == 30_00
    assert d.committed_budget_paise == 20_00
    with pytest.raises(ConflictError):
        commit_reservation(d, 35_00)  # exceeds remaining reserved


def test_actualize_commitment_moves_committed_to_actual():
    d = _dept(allocated=100_00, committed=30_00)
    actualize_commitment(d, 10_00)
    assert d.committed_budget_paise == 20_00
    assert d.actual_budget_paise == 10_00
    with pytest.raises(ConflictError):
        actualize_commitment(d, 25_00)  # exceeds remaining committed


def test_utilization_pct_zero_allocation():
    d = _dept(allocated=0, reserved=0)
    assert utilization_pct(d) == 0.0


def test_utilization_pct_calculation():
    d = _dept(allocated=200_00, reserved=50_00, committed=25_00, actual=25_00)
    assert utilization_pct(d) == 50.0


# ---------- integration through the API ----------

def _get_dept(client, token, dept_id):
    r = client.get(f"/api/v1/departments/{dept_id}", headers=auth_headers(token))
    assert r.status_code == 200
    return r.json()


def test_submit_reserves_budget(client, employee_token, seeded):
    payload = make_request_payload(total_rupees=10_000, qty=1)
    r = client.post("/api/v1/requests", headers=auth_headers(employee_token), json=payload)
    req_id = r.json()["id"]
    total = r.json()["total_paise"]

    before = _get_dept(client, employee_token, seeded["department"].id)
    r = client.post(f"/api/v1/requests/{req_id}/submit", headers=auth_headers(employee_token))
    assert r.status_code == 200
    after = _get_dept(client, employee_token, seeded["department"].id)
    assert after["reserved_budget_paise"] == before["reserved_budget_paise"] + total


def test_rejection_releases_reservation(client, employee_token, manager_token, seeded):
    payload = make_request_payload(total_rupees=10_000, qty=1)
    r = client.post("/api/v1/requests", headers=auth_headers(employee_token), json=payload)
    req_id = r.json()["id"]
    client.post(f"/api/v1/requests/{req_id}/submit", headers=auth_headers(employee_token))
    dept_before = _get_dept(client, manager_token, seeded["department"].id)

    r = client.post(f"/api/v1/requests/{req_id}/reject", headers=auth_headers(manager_token), json={"reason": "Not needed this quarter"})
    assert r.status_code == 200
    dept_after = _get_dept(client, manager_token, seeded["department"].id)
    assert dept_after["reserved_budget_paise"] == dept_before["reserved_budget_paise"] - r.json()["total_paise"]


def test_overspend_submission_blocked_with_409(client, employee_token, manager_token, seeded):
    # Department has ₹25L allocated; request more than that in one go
    payload = make_request_payload(total_rupees=3_000_000, qty=1)
    r = client.post("/api/v1/requests", headers=auth_headers(employee_token), json=payload)
    req_id = r.json()["id"]
    r = client.post(f"/api/v1/requests/{req_id}/submit", headers=auth_headers(employee_token))
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "budget_exceeded"


def test_full_lifecycle_commits_and_actualizes(client, employee_token, manager_token, procurement_token, seeded):
    dept_id = seeded["department"].id
    vendor = seeded["vendors"][0]

    # Create + submit (under threshold → single-level approval)
    r = client.post("/api/v1/requests", headers=auth_headers(employee_token), json=make_request_payload(total_rupees=10_000, qty=1))
    req_id = r.json()["id"]
    total = r.json()["total_paise"]
    client.post(f"/api/v1/requests/{req_id}/submit", headers=auth_headers(employee_token))
    client.post(f"/api/v1/requests/{req_id}/approve", headers=auth_headers(manager_token), json={})

    before = _get_dept(client, manager_token, dept_id)
    assert before["reserved_budget_paise"] == total

    # PO creation: reserved -> committed
    r = client.post("/api/v1/purchase-orders", headers=auth_headers(procurement_token), json={"request_id": req_id, "vendor_id": vendor.id})
    assert r.status_code == 201
    po_id = r.json()["id"]
    mid = _get_dept(client, manager_token, dept_id)
    assert mid["reserved_budget_paise"] == 0
    assert mid["committed_budget_paise"] == total

    # Fulfillment: committed -> actual
    r = client.post(f"/api/v1/purchase-orders/{po_id}/fulfill", headers=auth_headers(procurement_token))
    assert r.status_code == 200
    final = _get_dept(client, manager_token, dept_id)
    assert final["committed_budget_paise"] == 0
    assert final["actual_budget_paise"] == total
    assert final["available_budget_paise"] == final["allocated_budget_paise"] - total

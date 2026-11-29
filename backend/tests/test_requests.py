"""Purchase request CRUD, draft editing, submit validation, cancel flows."""
from .conftest import auth_headers, login, make_request_payload


def _create(client, token, total_rupees=10_000, qty=1):
    r = client.post("/api/v1/requests", headers=auth_headers(token), json=make_request_payload(total_rupees=total_rupees, qty=qty))
    assert r.status_code == 201, r.text
    return r.json()


def test_create_computes_totals(client, employee_token, seeded):
    data = _create(client, employee_token, total_rupees=20_000, qty=2)
    # subtotal = ₹20k (unit price ₹10k × 2), tax 18%, total = subtotal + tax
    assert data["subtotal_paise"] == 2_000_000
    assert data["tax_rate"] == 0.18
    assert data["tax_paise"] == int(2_000_000 * 0.18)
    assert data["total_paise"] == data["subtotal_paise"] + data["tax_paise"]
    assert data["status"] == "draft"
    assert len(data["line_items"]) == 1


def test_create_requires_department_for_non_admin(client, finance_token, seeded):
    r = client.post("/api/v1/requests", headers=auth_headers(finance_token), json=make_request_payload())
    assert r.status_code == 422


def test_create_validation_errors(client, employee_token, seeded):
    # Empty lines list — rejected
    r = client.post("/api/v1/requests", headers=auth_headers(employee_token), json={"title": "Bad", "lines": []})
    assert r.status_code == 422
    # Zero quantity — rejected
    r = client.post("/api/v1/requests", headers=auth_headers(employee_token), json={"title": "Bad", "lines": [{"item_name": "X", "quantity": 0, "unit_price": 100}]})
    assert r.status_code == 422
    # Negative unit price — rejected
    r = client.post("/api/v1/requests", headers=auth_headers(employee_token), json={"title": "Bad", "lines": [{"item_name": "X", "quantity": 1, "unit_price": -50}]})
    assert r.status_code == 422
    # Blank title — rejected
    r = client.post("/api/v1/requests", headers=auth_headers(employee_token), json={"title": "   ", "lines": [{"item_name": "X", "quantity": 1, "unit_price": 100}]})
    assert r.status_code == 422


def test_list_scoped_to_role(client, employee_token, manager_token, seeded):
    _create(client, employee_token, total_rupees=5_000)
    # Employee sees only their own requests
    r = client.get("/api/v1/requests", headers=auth_headers(employee_token))
    data = r.json()
    assert data["total"] >= 1
    for item in data["items"]:
        assert item["requester_user_id"] is not None

    # Manager sees department requests (own + others' in ENG)
    r = client.get("/api/v1/requests", headers=auth_headers(manager_token))
    assert r.status_code == 200
    dept_ids = {item["department_id"] for item in r.json()["items"]}
    assert dept_ids <= {seeded["department"].id}


def test_get_missing_returns_404(client, employee_token, seeded):
    r = client.get("/api/v1/requests/99999", headers=auth_headers(employee_token))
    assert r.status_code == 404


def test_edit_draft_recomputes_totals(client, employee_token, seeded):
    data = _create(client, employee_token, total_rupees=10_000, qty=1)
    req_id = data["id"]
    new_lines = [{"item_name": "Updated Item", "sku": "UPD-001", "quantity": 3, "unit_price": 5_000}]
    r = client.patch(f"/api/v1/requests/{req_id}", headers=auth_headers(employee_token), json={"title": "Updated Title", "lines": new_lines})
    assert r.status_code == 200
    updated = r.json()
    assert updated["title"] == "Updated Title"
    assert updated["subtotal_paise"] == 15_00_000  # ₹15k
    assert updated["tax_paise"] == int(15_00_000 * 0.18)
    assert updated["version"] > data["version"]


def test_edit_submitted_request_rejected(client, employee_token, seeded):
    data = _create(client, employee_token)
    req_id = data["id"]
    client.post(f"/api/v1/requests/{req_id}/submit", headers=auth_headers(employee_token))
    r = client.patch(f"/api/v1/requests/{req_id}", headers=auth_headers(employee_token), json={"title": "Too Late"})
    assert r.status_code == 409


def test_cannot_edit_others_draft(client, employee_token, manager_token, seeded):
    data = _create(client, employee_token)
    req_id = data["id"]
    # Manager (not owner, not admin) tries to edit the employee's draft — forbidden
    r = client.patch(f"/api/v1/requests/{req_id}", headers=auth_headers(manager_token), json={"title": "Hijacked"})
    assert r.status_code == 403


def test_cancel_draft_request(client, employee_token, seeded):
    data = _create(client, employee_token)
    req_id = data["id"]
    r = client.post(f"/api/v1/requests/{req_id}/cancel", headers=auth_headers(employee_token))
    assert r.status_code == 200
    assert r.json()["status"] == "cancelled"


def test_cancel_submitted_releases_reservation(client, employee_token, manager_token, seeded):
    data = _create(client, employee_token, total_rupees=10_000, qty=1)
    req_id = data["id"]
    dept_id = seeded["department"].id
    client.post(f"/api/v1/requests/{req_id}/submit", headers=auth_headers(employee_token))

    r = client.get(f"/api/v1/departments/{dept_id}", headers=auth_headers(manager_token))
    reserved_after_submit = r.json()["reserved_budget_paise"]

    r = client.post(f"/api/v1/requests/{req_id}/cancel", headers=auth_headers(employee_token))
    assert r.status_code == 200
    assert r.json()["status"] == "cancelled"

    r = client.get(f"/api/v1/departments/{dept_id}", headers=auth_headers(manager_token))
    assert r.json()["reserved_budget_paise"] == reserved_after_submit - data["total_paise"]


def test_double_submit_rejected(client, employee_token, seeded):
    data = _create(client, employee_token)
    req_id = data["id"]
    client.post(f"/api/v1/requests/{req_id}/submit", headers=auth_headers(employee_token))
    r = client.post(f"/api/v1/requests/{req_id}/submit", headers=auth_headers(employee_token))
    assert r.status_code == 409


def test_admin_can_view_all_requests(client, admin_token, employee_token, seeded):
    _create(client, employee_token)
    r = client.get("/api/v1/requests", headers=auth_headers(admin_token))
    assert r.status_code == 200
    assert r.json()["total"] >= 1

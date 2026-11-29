"""Admin-side endpoints — users, vendors, departments, dashboards, audit, CSV export."""
import csv
import io

from .conftest import auth_headers, login, make_request_payload


# ---------- users ----------

def test_create_user_as_admin(client, admin_token):
    r = client.post("/api/v1/users", headers=auth_headers(admin_token), json={
        "email": "newbie@test.local", "full_name": "New User", "password": "Password123!", "role": "employee",
    })
    assert r.status_code == 201
    data = r.json()
    assert data["email"] == "newbie@test.local"
    assert data["role"] == "employee"


def test_create_user_duplicate_email_rejected(client, admin_token, seeded):
    r = client.post("/api/v1/users", headers=auth_headers(admin_token), json={
        "email": "employee@test.local", "full_name": "Dup", "password": "Password123!", "role": "employee",
    })
    assert r.status_code == 422


def test_create_user_invalid_role_rejected(client, admin_token):
    r = client.post("/api/v1/users", headers=auth_headers(admin_token), json={
        "email": "bad@test.local", "full_name": "Bad Role", "password": "Password123!", "role": "superuser",
    })
    assert r.status_code == 422


def test_update_user_changes_fields(client, admin_token, seeded):
    user_id = seeded["users"]["employee@test.local"].id
    r = client.patch(f"/api/v1/users/{user_id}", headers=auth_headers(admin_token), json={"full_name": "Renamed Employee"})
    assert r.status_code == 200
    assert r.json()["full_name"] == "Renamed Employee"


def test_self_deactivation_blocked(client, admin_token, seeded):
    admin_id = seeded["users"]["admin@test.local"].id
    r = client.patch(f"/api/v1/users/{admin_id}", headers=auth_headers(admin_token), json={"is_active": False})
    assert r.status_code == 422


def test_update_missing_user_404(client, admin_token):
    r = client.patch("/api/v1/users/99999", headers=auth_headers(admin_token), json={"full_name": "Ghost"})
    assert r.status_code == 404


# ---------- vendors ----------

def test_vendor_crud_flow(client, procurement_token, admin_token, employee_token, seeded):
    # Read access for all roles
    r = client.get("/api/v1/vendors", headers=auth_headers(employee_token))
    assert r.status_code == 200
    assert r.json()["total"] >= 2

    # Employee cannot create (403)
    r = client.post("/api/v1/vendors", headers=auth_headers(employee_token), json={"name": "Blocked Vendor"})
    assert r.status_code == 403

    # Procurement officer creates
    r = client.post("/api/v1/vendors", headers=auth_headers(procurement_token), json={
        "name": "New Supplier Co", "category": "logistics", "rating": 4.5, "supplier_service_ref": "vendor-009",
    })
    assert r.status_code == 201
    vendor_id = r.json()["id"]

    # Duplicate name rejected
    r = client.post("/api/v1/vendors", headers=auth_headers(procurement_token), json={"name": "New Supplier Co"})
    assert r.status_code == 422

    # Update via admin
    r = client.patch(f"/api/v1/vendors/{vendor_id}", headers=auth_headers(admin_token), json={
        "name": "New Supplier Co", "category": "logistics", "rating": 3.9, "supplier_service_ref": "vendor-009",
    })
    assert r.status_code == 200
    assert r.json()["rating"] == 3.9

    # Deactivate (soft delete)
    r = client.delete(f"/api/v1/vendors/{vendor_id}", headers=auth_headers(procurement_token))
    assert r.status_code == 200
    r = client.get(f"/api/v1/vendors/{vendor_id}", headers=auth_headers(employee_token))
    assert r.json()["status"] == "inactive"


def test_missing_vendor_404(client, employee_token):
    r = client.get("/api/v1/vendors/99999", headers=auth_headers(employee_token))
    assert r.status_code == 404


# ---------- departments ----------

def test_department_crud_flow(client, admin_token, employee_token, seeded):
    dept_id = seeded["department"].id
    r = client.get(f"/api/v1/departments/{dept_id}", headers=auth_headers(employee_token))
    assert r.status_code == 200
    data = r.json()
    assert data["allocated_budget_paise"] > 0
    assert data["available_budget_paise"] >= 0

    # Employee cannot create (403)
    r = client.post("/api/v1/departments", headers=auth_headers(employee_token), json={"code": "X", "name": "X", "allocated_budget_paise": 1000})
    assert r.status_code == 403

    # Admin creates a department
    r = client.post("/api/v1/departments", headers=auth_headers(admin_token), json={
        "code": "QA", "name": "Quality Assurance", "allocated_budget_paise": 500_00,
    })
    assert r.status_code == 201
    new_id = r.json()["id"]

    # Duplicate code rejected
    r = client.post("/api/v1/departments", headers=auth_headers(admin_token), json={
        "code": "QA", "name": "Dup", "allocated_budget_paise": 1000,
    })
    assert r.status_code == 422

    # Admin updates name + budget (above usage — allowed)
    r = client.patch(f"/api/v1/departments/{new_id}", headers=auth_headers(admin_token), json={"name": "QA Renamed", "allocated_budget_paise": 600_00})
    assert r.status_code == 200
    assert r.json()["name"] == "QA Renamed"
    assert r.json()["allocated_budget_paise"] == 600_00


def test_department_reduction_below_usage_rejected(client, admin_token, employee_token, manager_token, seeded):
    dept_id = seeded["department"].id
    # Submit a request so the department has reserved funds
    r = client.post("/api/v1/requests", headers=auth_headers(employee_token), json=make_request_payload(total_rupees=10_000, qty=1))
    req_id = r.json()["id"]
    total = r.json()["total_paise"]
    client.post(f"/api/v1/requests/{req_id}/submit", headers=auth_headers(employee_token))

    # Try to reduce budget below usage — rejected with 422
    r = client.patch(f"/api/v1/departments/{dept_id}", headers=auth_headers(admin_token), json={"allocated_budget_paise": 1000})
    assert r.status_code == 422
    assert "minimum_allowed_paise" in (r.json()["error"]["details"] or {})


# ---------- dashboards ----------

def test_dashboard_summary_shape(client, employee_token, manager_token, seeded):
    for token in (employee_token, manager_token):
        r = client.get("/api/v1/dashboards/summary", headers=auth_headers(token))
        assert r.status_code == 200
        data = r.json()
        for key in ("total_requests", "pending_approval", "approved", "rejected", "fulfilled",
                    "total_spend_paise", "purchase_order_count", "budget_utilization_pct",
                    "budget_allocated_paise", "budget_used_paise", "department_count"):
            assert key in data


def test_budget_utilization_endpoint(client, manager_token, seeded):
    r = client.get("/api/v1/dashboards/budget-utilization", headers=auth_headers(manager_token))
    assert r.status_code == 200
    items = r.json()["items"]
    assert len(items) >= 1
    assert items[0]["id"] == seeded["department"].id


def test_monthly_spend_and_approval_latency(client, admin_token, employee_token, seeded):
    r = client.get("/api/v1/dashboards/monthly-spend?months=6", headers=auth_headers(admin_token))
    assert r.status_code == 200
    assert isinstance(r.json()["items"], list)

    r = client.get("/api/v1/dashboards/approval-latency", headers=auth_headers(employee_token))
    assert r.status_code == 200
    data = r.json()
    assert "average_days" in data and "sample_size" in data


# ---------- audit logs ----------

def test_audit_logs_scoping_and_filters(client, employee_token, manager_token, seeded):
    # Employee sees only own actions (the create we just did is theirs)
    r = client.post("/api/v1/requests", headers=auth_headers(employee_token), json=make_request_payload())
    req_id = r.json()["id"]

    r = client.get("/api/v1/audit-logs?entity_type=purchase_request", headers=auth_headers(employee_token))
    assert r.status_code == 200
    items = r.json()["items"]
    assert all(i["actor_user_id"] for i in items)

    # Manager can filter by entity id
    r = client.get(f"/api/v1/audit-logs?entity_id={req_id}", headers=auth_headers(manager_token))
    assert r.status_code == 200
    assert r.json()["total"] >= 1


# ---------- CSV export ----------

def test_export_requests_csv(client, employee_token, seeded):
    client.post("/api/v1/requests", headers=auth_headers(employee_token), json=make_request_payload())
    r = client.get("/api/v1/export/requests.csv", headers=auth_headers(employee_token))
    assert r.status_code == 200
    assert "text/csv" in r.headers["content-type"]
    rows = list(csv.reader(io.StringIO(r.text)))
    assert rows[0] == ["request_number", "title", "status", "subtotal_inr", "tax_inr", "total_inr", "currency", "submitted_at", "created_at"]
    assert len(rows) >= 2


def test_export_purchase_orders_csv(client, admin_token, seeded):
    r = client.get("/api/v1/export/purchase-orders.csv", headers=auth_headers(admin_token))
    assert r.status_code == 200
    rows = list(csv.reader(io.StringIO(r.text)))
    assert rows[0][0] == "po_number"


def test_export_audit_csv(client, employee_token, seeded):
    client.post("/api/v1/requests", headers=auth_headers(employee_token), json=make_request_payload())
    r = client.get("/api/v1/export/audit.csv", headers=auth_headers(employee_token))
    assert r.status_code == 200
    rows = list(csv.reader(io.StringIO(r.text)))
    assert rows[0][0] == "entity_type"
    # Employee export is scoped to their own actions only
    assert all(row[3] != "" for row in rows[1:])

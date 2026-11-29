"""Authentication and authorization tests."""
from .conftest import DEMO_PASSWORD, auth_headers, login, make_request_payload


def test_login_success(client, seeded):
    r = client.post("/api/v1/auth/login", json={"email": "employee@test.local", "password": DEMO_PASSWORD})
    assert r.status_code == 200
    data = r.json()
    assert data["access_token"]
    assert data["user"]["role"] == "employee"
    assert data["user"]["email"] == "employee@test.local"


def test_login_wrong_password(client, seeded):
    r = client.post("/api/v1/auth/login", json={"email": "employee@test.local", "password": "wrong-password"})
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "unauthorized"


def test_login_unknown_email(client, seeded):
    r = client.post("/api/v1/auth/login", json={"email": "ghost@test.local", "password": DEMO_PASSWORD})
    assert r.status_code == 401


def test_me_requires_token(client, seeded):
    r = client.get("/api/v1/auth/me")
    assert r.status_code == 401


def test_me_with_valid_token(client, seeded):
    token, _ = login(client, "manager@test.local")
    r = client.get("/api/v1/auth/me", headers=auth_headers(token))
    assert r.status_code == 200
    assert r.json()["role"] == "dept_manager"


def test_invalid_token_rejected(client, seeded):
    r = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer not-a-real-token"})
    assert r.status_code == 401


def test_employee_cannot_access_admin_endpoint(client, employee_token):
    r = client.post("/api/v1/users", headers=auth_headers(employee_token), json={
        "email": "new@test.local", "full_name": "New User", "password": "Password123!", "role": "employee"
    })
    assert r.status_code == 403


def test_employee_cannot_approve_requests(client, employee_token, seeded):
    # Create a request as the employee first
    r = client.post("/api/v1/requests", headers=auth_headers(employee_token), json=make_request_payload())
    req_id = r.json()["id"]
    client.post(f"/api/v1/requests/{req_id}/submit", headers=auth_headers(employee_token))
    # Employee trying to approve — forbidden even though it's their own request (self-approval also blocked)
    r = client.post(f"/api/v1/requests/{req_id}/approve", headers=auth_headers(employee_token), json={})
    assert r.status_code in (403, 422)


def test_admin_can_list_users(client, admin_token):
    r = client.get("/api/v1/users", headers=auth_headers(admin_token))
    assert r.status_code == 200
    assert r.json()["total"] >= 6


def test_non_admin_sees_only_own_department(client, manager_token, seeded):
    r = client.get("/api/v1/users", headers=auth_headers(manager_token))
    data = r.json()
    emails = {u["email"] for u in data["items"]}
    # Manager sees users in ENG department only — not the admin (no dept) or finance (no dept)
    assert "admin@test.local" not in emails
    assert "finance@test.local" not in emails

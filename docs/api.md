# ProcureFlow — API Reference

All endpoints are mounted under `/api/v1` (except `/health` at the root). All responses use a consistent envelope:

```jsonc
// Success (most endpoints return the resource directly or {items, total, limit, offset} for lists)
{ "id": 42, ... }

// Error
{ "error": { "code": "budget_exceeded", "message": "Insufficient budget: only 46000.00 INR available, requested 59000.00 INR", "details": null } }
```

Auth: `Authorization: Bearer <jwt>` header OR the httpOnly session cookie set by `POST /auth/login` (browser clients). An explicit Bearer header always takes precedence over a stale browser cookie. Every authenticated endpoint accepts either. Money is integer paise in JSON; INR amounts appear as Decimal at the request boundary (e.g. `unit_price` in requests) and as paise in responses. Lists are paginated via `limit` (default 50, max 200) and `offset` (default 0).

Common error codes: `unauthorized` (401) · `forbidden` (403) · `not_found` (404) · `validation_error` (422) · `conflict` (409 — e.g. `duplicate_po`, `invalid_transition`, `self_approval`) · `budget_exceeded` (409) · `internal_error` (500).

---

## Health

| Method | Path | Auth | Description |
|---|---|---|---|
| GET | `/health` | none | Liveness — returns `{status, service}` only (no db detail exposed); 503 when degraded |

## Auth

| Method | Path | Body | Response |
|---|---|---|---|
| POST | `/auth/login` | `{email, password}` | `{access_token, token_type, expires_in, user}` |
| POST | `/auth/logout` | – | `{message: "Logged out"}` (clears the httpOnly cookie server-side; stateless JWT — no revocation list) |
| GET | `/auth/me` | – | Current user (re-read from DB each request) |

## Users (admin only)

| Method | Path | Notes |
|---|---|---|
| GET | `/users?role=&department_id=&limit=&offset=` | List users |
| POST | `/users` | Create user — body: `{email, full_name, password, role, department_id?}` → 201 |
| PATCH | `/users/{user_id}` | Update name/role/department/is_active |

## Departments

| Method | Path | Notes |
|---|---|---|
| GET | `/departments?limit=&offset=` | List departments with budget utilization |
| GET | `/departments/{id}` | Detail incl. allocated/reserved/committed/actual/available + utilization_pct |
| POST | `/departments` | Admin — create `{code, name, allocated_budget_paise}` → 201 |
| PATCH | `/departments/{id}` | Admin — update `{name?, allocated_budget_paise?}` |

## Purchase requests

| Method | Path | Body / Notes |
|---|---|---|
| POST | `/requests` | Create draft — `{title, description?, tax_rate?, lines: [{item_name, sku?, quantity>0, unit_price≥0 (INR)}]}` → 201; totals computed server-side (subtotal + tax = total) |
| GET | `/requests?status=&department_id=&requester_user_id=&limit=&offset=` | Role-scoped list (employee sees own; manager sees dept; others see all) |
| GET | `/requests/{id}` | Detail with line items + approval timeline |
| PATCH | `/requests/{id}` | Draft only — edit title/description/lines → recomputes totals |
| POST | `/requests/{id}/submit` | Submit for approval — reserves budget atomically; 409 `budget_exceeded` if insufficient available balance |
| POST | `/requests/{id}/cancel` | Cancel a submitted request — releases reservation; terminal state |

## Approvals

| Method | Path | Body / Notes |
|---|---|---|
| POST | `/requests/{id}/approve` | Approve at the currently pending level (manager → finance). Body optional: `{comment?}`. Self-approval blocked (409 `self_approval`). Invalid status → 409 `invalid_transition` |
| POST | `/requests/{id}/reject` | Reject at current level. Body required: `{reason}`. Releases reservation; terminal state |
| GET | `/requests/{id}/approvals` | Timeline of approvals/rejections with actor + comment |

Approval threshold: ≤ ₹1,00,000 incl. tax → manager only; > ₹1,00,000 → manager then finance.

## Vendors (procurement officer + admin write)

| Method | Path | Notes |
|---|---|---|
| GET | `/vendors?status=&limit=&offset=` | List vendors |
| GET | `/vendors/{id}` | Detail |
| POST | `/vendors` | Create — body: `{name, category?, contact_email?, phone?, address?, rating?, status?, supplier_service_ref?}` → 201 |
| PATCH | `/vendors/{id}` | Update any field |
| DELETE | `/vendors/{id}` | Soft-delete by setting status inactive |

## Quotations (supplier integration via PycURL)

| Method | Path | Body / Notes |
|---|---|---|
| POST | `/quotations/fetch` | Fetch a quote — body: `{vendor_id, item_description, qty>0, request_id?, simulate?: "none"\|"timeout"\|"malformed"\|"unavailable"\|"slow"}`. Every attempt logged as a quotation row; failures return the error envelope but keep the audit row |
| POST | `/quotations/compare` | Compare multiple quotes — body: `{items: [{vendor_id, item_description, qty}]}` → cheapest price + fastest delivery ranking |
| GET | `/quotations?vendor_id=&status=&limit=&offset=` | List quotation attempts (success and failure rows kept) |
| GET | `/quotations/{id}` | Detail incl. raw response JSON |

## Purchase orders

| Method | Path | Body / Notes |
|---|---|---|
| POST | `/purchase-orders` | Create from fully approved request — body: `{request_id, vendor_id}` → 201. Atomic: commits reservation→committed inside the same transaction. Duplicate PO for a request → 409 `duplicate_po` |
| GET | `/purchase-orders?status=&limit=&offset=` | List POs (created/fulfilled/cancelled) |
| GET | `/purchase-orders/{id}` | Detail with line snapshot |
| POST | `/purchase-orders/{id}/fulfill` | Fulfill — converts committed→actual; terminal state |

## Dashboards (role-scoped KPIs)

| Method | Path | Returns |
|---|---|---|
| GET | `/dashboards/summary` | total_requests, pending_approval, approved, rejected, fulfilled, total_spend (paise) + po_count, budget utilization % of scope |
| GET | `/dashboards/budget-utilization` | Per-department allocated/reserved/committed/actual/available + utilization_pct |
| GET | `/dashboards/monthly-spend` | Spend by month (last 6 months) for charting |
| GET | `/dashboards/approval-latency` | Average approval time in days based on fully approved requests |

## Audit logs

| Method | Path | Notes |
|---|---|---|
| GET | `/audit-logs?entity_type=&entity_id=&actor_user_id=&limit=&offset=` | Role-scoped: employees see only their own actions; others see all. Filters narrow further |

## Export (CSV, role-scoped)

| Method | Path | Query params |
|---|---|---|
| GET | `/export/requests.csv` | `status?` — employee sees own; manager sees dept; others see all |
| GET | `/export/purchase-orders.csv` | none — procurement officer + admin scope |
| GET | `/export/audit.csv` | none — admin scope |

Responses are `text/csv` streams with `Content-Disposition: attachment`.

---

## Mock supplier service (separate app, default :8102)

Not part of the main API but the real HTTP target for supplier integration:

| Method | Path | Notes |
|---|---|---|
| GET | `/health` | Liveness |
| GET | `/quotes/{vendorId}?item=&qty=` | Deterministic seeded pricing by vendor+item (sha256 hash); availability + delivery days + valid_until |
| POST | `/compare` | Cheapest price + fastest delivery across items |

Failure simulation hooks via query param `?simulate=timeout|malformed|unavailable|slow` or header `X-Simulate: <mode>` — **dev only**: rejected with a 422 envelope unless the backend runs with `ENABLE_TEST_HOOKS=true`. Used by tests and e2e failure scenarios. The mock never touches the main database.

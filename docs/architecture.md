# ProcureFlow — Architecture

## Overview

ProcureFlow is an enterprise procurement management system built as three local services plus a test suite:

```
┌──────────────┐   HTTP/JSON    ┌─────────────────┐   PycURL (HTTP)   ┌──────────────────┐
│ React SPA    │ ─────────────▶ │ FastAPI backend │ ────────────────▶ │ Mock supplier    │
│ :5173        │ ◀───────────── │ :8100           │ ◀──────────────── │ :8102            │
└──────────────┘                └────────┬────────┘                  └──────────────────┘
                                         │ SQLAlchemy 2.x (WAL)
                                         ▼
                                   SQLite database
                                   data/procureflow.db
```

All ports are environment-configurable (`BACKEND_PORT`, `MOCK_SUPPLIER_PORT`, `FRONTEND_PORT`; see `.env.example`). Port 8090 is deliberately avoided — it is reserved for a local LLM server on this machine.

## Repository layout

```
backend/            FastAPI application package `app` + pytest suite
  app/main.py       App factory: lifespan, exception handlers, router mounting, CORS
  app/config.py     pydantic-settings configuration (all env-var driven)
  app/database.py   Engine setup (SQLite WAL), session factory, WRITE_LOCK, write_transaction()
  app/models.py     SQLAlchemy models (schema below)
  app/schemas.py    Pydantic v2 request/response schemas
  app/security.py   JWT HS256 issue/verify, bcrypt hashing
  app/deps.py       Auth dependencies (get_current_user, require_roles)
  app/routers/      auth, users, departments, requests, approvals, vendors, quotations,
                    purchase_orders, dashboards, audit, export
  app/services/     budget_service, workflow_service, supplier_client (PycURL), audit_service
  app/seed_data.py  Deterministic demo dataset generator (clears and rebuilds; gated behind PROCFLOW_ALLOW_SEED=true)
  tests/            pytest unit + integration suite (TestClient), concurrency test
mock-supplier/      Separate FastAPI service: deterministic quotes + failure simulation hooks
frontend/           React 18 + TypeScript + Vite SPA
  src/pages/        Login, Dashboard, Requests(+New/Detail), Approvals, FinanceQueue, Budget,
                    PurchaseOrders, Vendors, Quotations, Users, AuditLog, SystemHealth
  src/components/   Layout shell (sidebar/topbar/bottom nav), UI primitives (Card, Badge,
                    DataTable, Modal, Tabs, FormField, ErrorBanner, EmptyState, PageHeader…)
  src/store/        AuthContext (httpOnly session cookie, /auth/me hydration), ThemeContext
  src/lib/          api client (typed fetch wrapper), format helpers (INR via Intl en-IN)
  e2e/              Playwright specs + globalSetup isolated-workspace creation
tests/functional/   Independent REST API functional tests (httpx, no mocking, live backend)
tests/load/         Concurrent load + financial-integrity test (writes reports/performance.md)
scripts/            setup.sh, run_backend.sh, run_frontend.sh, stop.sh, run_tests.sh,
                    run_functional_tests.sh, run_playwright.sh, load_test.sh
docs/               architecture.md, api.md, decisions.md
reports/            performance.md, playwright-report/, coverage artifacts
screenshots/        Visual inspection captures (desktop light/dark + mobile)
```

## Data model (SQLite, integer paise everywhere)

| Table | Key columns | Notes |
|---|---|---|
| `users` | email UNIQUE, full_name, role ENUM(5 roles), department_id FK NULL, is_active, password_hash | Roles: employee, dept_manager, finance_approver, procurement_officer, admin |
| `departments` | code UNIQUE, name, allocated/reserved/committed/actual_budget_paise, version | Budget arithmetic lives here; see below |
| `vendors` | name, category, contact fields, rating, supplier_service_ref, status | External ref used by mock supplier |
| `purchase_requests` | request_number UNIQUE, title, department_id FK, status ENUM, tax_rate snapshot, subtotal/tax/total_paise, rejection_reason, version | Status machine: draft → submitted → pending_finance → fully_approved → fulfilled (+ rejected/cancelled terminals) |
| `request_line_items` | request_id FK CASCADE, item_name, quantity > 0, unit_price_paise, line_total_paise | Immutable after submit |
| `approvals` | request_id FK, level ENUM(manager\|finance), action ENUM(approve\|reject), comment, actor_user_id FK | Full approval timeline |
| `quotations` | vendor_id FK, item_description, availability enum, delivery_days, raw_response JSON, status success/failed/timeout/malformed, error_message | Every fetch attempt logged — failure rows kept for audit |
| `purchase_orders` | po_number UNIQUE, request_id UNIQUE (hard duplicate guard), vendor_id FK, total_paise, status created\|fulfilled\|cancelled | UNIQUE(request_id) makes double-PO impossible |
| `po_lines` | purchase_order_id FK CASCADE, snapshot of lines | Immutable PO contents |
| `audit_logs` | entity_type, entity_id, action, actor_user_id FK NULL, details JSON | Written in the same transaction as the change it describes |

Constraints: foreign keys ON via engine event listener; CHECK amounts >= 0; indexes on all FKs and on `requests(status, department_id)`, `approvals(request_id)`, `audit_logs(entity_type, entity_id)`.

## Budget lifecycle (financial core)

```
submit   → check available = allocated − reserved − committed − actual ≥ total; increment reserved
reject   → decrement reserved
cancel   → decrement reserved (drafts have no reservation)
PO create→ convert reserved → committed (atomic with PO insert; UNIQUE(request_id) rejects duplicates with 409)
fulfill  → convert committed → actual
```

Every financial mutation runs inside `write_transaction()` — an application-level `threading.RLock` wrapping a single SQLAlchemy session — so the read-check-write sequence is atomic within this process. WAL mode + `busy_timeout=5000` + `synchronous=NORMAL` handle multi-connection reads/writes at the SQLite level. Integer paise everywhere eliminates float drift; INR is only formatted at the API boundary (Pydantic Decimal / Intl en-IN in the UI).

The concurrency centerpiece: a pytest integration test spawns N threads submitting against one limited-budget department and asserts final balances never overspend and reserved equals the sum of successful submissions exactly. The load test (`tests/load/load_test.py`) does the same end-to-end over HTTP at 25 concurrent writers, reconciling via the live API.

## Approval workflow

- **≤ ₹1,00,000 (incl. tax)** → department manager approval only → fully approved.
- **> ₹1,00,000** → manager approval → pending finance → finance approver approval → fully approved.
- Self-approval is blocked at insert time (actor cannot approve their own request).
- Submitted requests are immutable except for workflow actions (approve/reject/cancel/fulfill).
- Rejection requires a reason; every action appends to `approvals` + writes an audit log entry atomically.
- Invalid transitions return 409 with machine-readable codes (e.g. `invalid_transition`, `budget_exceeded`, `duplicate_po`).

## Authentication & authorization

JWT HS256 bearer tokens (12h expiry, secret from env var — placeholder documented as changeable). Role and department are re-read from the database on every authenticated request; JWT claims are used only as routing hints. Server-side permission matrix enforced via `require_roles()` dependencies; the UI mirrors it through role-gated navigation (Dashboard/Requests/Approvals/Budget per role) but the backend is authoritative.

| Action | Employee | Dept Manager | Finance Approver | Procurement Officer | Admin |
|---|:--:|:--:|:--:|:--:|:--:|
| Create/submit own requests | ✅ | ✅ | – | – | – |
| Approve at manager level | – | ✅ (own dept) | – | – | ✅ |
| Approve at finance level | – | – | ✅ | – | ✅ |
| Reject at current level | – | ✅ | ✅ | – | ✅ |
| View all spend / budgets | – | own dept | ✅ | ✅ | ✅ |
| Vendor CRUD | – | – | – | ✅ | ✅ |
| PO create/fulfill | – | – | – | ✅ | ✅ |
| User management | – | – | – | – | ✅ |
| Department PATCH | – | – | – | – | ✅ |
| Audit log view | – | – | – | – | ✅ |

## Supplier integration (PycURL)

The main app calls the mock supplier service over real HTTP via **pycurl** (not httpx) — `SupplierClient` wraps it with:

- CONNECT_TIMEOUT_S=3, TOTAL_TIMEOUT_S=8; one retry on transient network errors only (never on 4xx).
- Pydantic validation of responses before any persistence.
- Every attempt logged as a `quotations` row (success/failed/timeout/malformed) — failure rows are kept for audit and surfaced in the UI as warning banners.
- Failure simulation hooks in the mock service via `?simulate=timeout|malformed|unavailable|slow` or the `X-Simulate` header, so tests never depend on real network behavior.

The abstraction is swappable: replacing the mock with a real vendor API means changing only `SUPPLIER_BASE_URL` and adding auth headers in one place.

## Frontend architecture

React 18 + TypeScript + Vite SPA. Server state via TanStack Query v5 (all dashboard numbers come from backend endpoints — no hardcoded business data). Routing via react-router v7 with role-gated layout shell (sidebar on desktop, bottom nav on mobile ≤768px). Design system = plain CSS custom properties with light/dark themes applied via `[data-theme]` on `<html>`, persisted to localStorage with prefers-color-scheme fallback. Charts via recharts (single-series bar chart, direct title naming the series, text tokens for labels, hover tooltip — per the dataviz method). Forms use controlled inputs with inline validation; line-item totals computed client-side and re-verified server-side. CSV export uses authenticated fetch → blob download (no unauthenticated links).

## Testing strategy

| Suite | Tool | Scope | Gate |
|---|---|---|---|
| Backend unit+integration | pytest + TestClient | paise math, tax calc, state machine, budget arithmetic, self-approval prevention, duplicate PO rejection, role guards, concurrency test, supplier failure modes (monkeypatched pycurl) | ≥80% meaningful coverage (89.28% actual) |
| Frontend unit | vitest + jsdom + @testing-library/react | forms/validation, line-item totals incl. tax, role-gated nav, approval queue interaction, theme toggle persistence, CSV trigger, error banner | all pass |
| API functional | httpx vs live backend | full journeys over HTTP: create→submit→approve(1/2-level)→reject→PO→fulfill, permissions spot checks, financial consistency after workflow completion, invalid transitions, supplier failure handling | all pass |
| Browser e2e | Playwright (chromium) | login per role, single/multi-level flows, rejection releases reservation, budget enforcement blocks submission, quotation success+failure recovery, PO creation+fulfillment, dashboard renders real data, unauthorized redirect, mobile viewport smoke, restart persistence | all pass |
| Load / integrity | tests/load (threads) | 1/10/25 concurrent readers; 25 concurrent writers against a limited-budget dept; reconciliation via live API | zero invariant violations |

## Key trade-offs (see docs/decisions.md for ADRs)

- **SQLite instead of PostgreSQL** — mandated by the requirements; mitigated with WAL + busy_timeout + application-level write mutex + integer paise arithmetic + post-hoc reconciliation in load tests. Documented honestly as a single-process design.
- **create_all instead of Alembic migrations** — the unused alembic dependency was removed from requirements; schema bootstrapping via `init_db()` keeps setup one command. Trade-off documented.
- **httpOnly cookie sessions** — tokens live in an httpOnly SameSite=Lax cookie set by the backend on login; JS never sees the token. Bearer headers remain supported for API clients (e2e/load tests).

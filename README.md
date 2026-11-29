# ProcureFlow — Enterprise Procurement Management System

A full-stack procurement system: purchase requests with line items, budget reservation lifecycle, multi-level approval workflow, PO creation and fulfillment, supplier quotations via a mock supplier service (real HTTP through PycURL), role-scoped dashboards, CSV exports, audit trail, dark/light themes, and mobile-responsive UI.

**Stack:** FastAPI + SQLAlchemy 2.x + SQLite (WAL) · React 18 + TypeScript + Vite · TanStack Query · recharts · JWT auth (HS256) · pycurl · pytest / vitest / Playwright / httpx functional tests.

---

## Quick start

```bash
# One-shot setup: venv + deps + .env + seed data
bash scripts/setup.sh

# Start backend + mock supplier (background)
bash scripts/run_backend.sh

# Start the frontend dev server (background)
bash scripts/run_frontend.sh
```

Then open **http://127.0.0.1:5173** and sign in with any demo credential below.

Health checks: `GET http://127.0.0.1:8100/health` · `GET http://127.0.0.1:8102/health`

Stop everything: `bash scripts/stop.sh`

## Run with Docker

Single all-in-one image — FastAPI backend serves the built React SPA from one port, plus the mock supplier on loopback inside the same container (not published). SQLite lives at `/data/procureflow.db` **inside the container** (ephemeral filesystem — no volume mount; data is lost when the container is removed or recreated).

```bash
# Build the image
docker build -t procureflow .

# Deploy (JWT_SECRET injected at runtime — never baked into the image)
docker run -d --name procureflow \
  -p 8100:8100 \
  -e JWT_SECRET="$(openssl rand -hex 32)" \
  procureflow
```

Then open **http://<host-lan-ip>:8100** from any machine on the LAN (the port binds to `0.0.0.0`; plain HTTP behind a trusted LAN boundary — see HTTPS note below). The app fails fast at startup if `JWT_SECRET` is missing or a known placeholder.

Optional demo seed after first start (destructive demo data, opt-in only — clears and rebuilds the dataset):

```bash
docker exec -w /app/backend -e PROCFLOW_ALLOW_SEED=true procureflow python -m app.seed_data
```

Stop / remove: `docker stop procureflow && docker rm procureflow` (all data lost with removal). Restart keeps data within the container's lifetime: `docker restart procureflow`.

Notes:
- Test hooks stay OFF in the image (no `VITE_ENABLE_TEST_HOOKS` build flag, no `ENABLE_TEST_HOOKS` env var) — simulate controls are hidden and rejected.
- Health check runs inside the container every 30s against `/health` (`docker ps` shows healthy/unhealthy).
- **HTTPS**: not terminated by this container — put it behind a reverse proxy (e.g. Caddy/nginx with TLS) for internet-facing use; SameSite=Lax cookies work same-origin either way.

### Configuration

All ports and URLs are environment-configurable — see [.env.example](.env.example). Defaults: backend `8100`, mock supplier `8102`, frontend `5173`. Port `8090` is deliberately avoided (reserved for a local LLM server on this machine). Copy `.env.example` to `.env` and edit before deploying; **change `JWT_SECRET`** from its placeholder value.

## Demo credentials

All seeded users share the password **`DemoPass123!`**:

| Role | Email | Notes |
|---|---|---|
| Administrator | `admin@procureflow.local` | User management, departments, audit log, system health |
| Department Manager (ENG) | `manager-eng@procureflow.local` | Approvals queue (Engineering) |
| Department Manager (MKT) | `manager-mkt@procureflow.local` | Approvals queue (Marketing) |
| Department Manager (HR) | `manager-hr@procureflow.local` | Approvals queue (Human Resources) |
| Department Manager (OPS) | `manager-ops@procureflow.local` | Approvals queue (Operations) |
| Finance Approver | `finance@procureflow.local` | Finance queue + budget utilization |
| Procurement Officer | `proc@procureflow.local` | Purchase orders + vendors + quotations |
| Employee (ENG) | `emp1@procureflow.local` · `emp2@procureflow.local` | Create/submit requests |
| Employee (MKT) | `emp3@procureflow.local` | Create/submit requests |
| Employee (HR) | `emp4@procureflow.local` | Create/submit requests |
| Employee (OPS) | `emp5@procureflow.local` | Create/submit requests |

The seeded demo database spans ~6 months of activity across 4 departments: 20 purchase requests, 8 fulfilled POs, 8 quotations, full approval history and audit trail. Re-seed anytime with `( cd backend && PROCFLOW_ALLOW_SEED=true ../.venv/bin/python -m app.seed_data )` — it clears and rebuilds the dataset deterministically. The seed refuses to run without the opt-in flag.

## How to use it (business flow)

1. **Employee** creates a draft request (line items, tax rate) → submits for approval. Submission atomically reserves budget in their department; if the reservation would exceed available balance, submission is blocked with an insufficient-budget error.
2. **Department Manager** reviews the queue → approves or rejects (with reason). Requests ≤ ₹1,00,000 incl. tax go straight to fully approved; larger ones move to pending finance.
3. **Finance Approver** approves the finance level → fully approved.
4. **Procurement Officer** converts a fully approved request into a PO (reservation commits atomically; duplicate POs are rejected with 409) → fulfills it (committed converts to actual spend).
5. **Dashboards** (role-scoped) show total requests, pending approvals, spend vs budget utilization, monthly spend chart, average approval latency. CSV export available per role. Audit log records every action.

Supplier quotations: procurement officer fetches quotes from the mock supplier service over real HTTP (PycURL) — deterministic pricing seeded by vendor+item; failure modes (timeout/malformed/unavailable/slow) are simulated via query param and surfaced as logged warning banners.

## Testing

```bash
bash scripts/run_tests.sh            # backend pytest + coverage gate (≥80%)
bash scripts/run_functional_tests.sh # independent httpx suite vs live backend
bash scripts/run_playwright.sh       # browser e2e (chromium) incl. screenshot capture
bash scripts/load_test.sh            # concurrent load + financial-integrity test
cd frontend && npm test -- --run     # frontend vitest suite
```

Results at last verified run (2026-11-28/29):

| Suite | Result |
|---|---|
| Backend pytest | **77 passed** · 89.28% coverage (gate ≥80%) |
| Functional API tests | **12 passed** |
| Frontend vitest | **35 passed** |
| Playwright e2e | **16 passed** |
| Load / integrity | PASS — reads 0 errors @ 1/10/25 users; writes reconcile exactly (6 submitted / 19 budget-blocked / 0 failed) |

See [reports/performance.md](reports/performance.md) for the full performance table and [docs/architecture.md](docs/architecture.md) for the design.

## Project structure

```
backend/        FastAPI app (app/) + pytest suite (tests/)
mock-supplier/  Separate deterministic supplier service with failure simulation hooks
frontend/       React+TS+Vite SPA (src/) + Playwright specs (e2e/)
tests/functional/   Independent REST API functional tests (httpx, no mocking)
tests/load/         Concurrent load + financial-integrity test
scripts/        setup / run / stop / test / load-test scripts
docs/           architecture.md · api.md · decisions.md (ADRs)
screenshots/    Visual inspection captures (desktop light/dark + mobile)
reports/        performance.md · playwright-report/ · coverage artifacts
data/           SQLite database (gitignored)
```

## Key design decisions

Integer paise internally (₹1 = 100 paise; INR only at the boundary) · application-level write mutex around financial mutations (SQLite single-writer model — see [ADR-002](docs/decisions.md)) · JWT HS256 with role re-read from DB per request · duplicate PO prevention via `UNIQUE(request_id)` · self-approval blocked at insert time · submitted requests immutable except workflow actions · every supplier attempt logged as a quotations row · demo password documented above and changeable via env var.

Full rationale in [docs/decisions.md](docs/decisions.md). Architecture overview in [docs/architecture.md](docs/architecture.md). API reference in [docs/api.md](docs/api.md).

## Limitations & honest notes

- **Single-process SQLite**: writes serialize through an application-level lock; throughput ceiling ~tens of writes/sec under contention. Load tests verify correctness, not high throughput. Migration path to Postgres is documented in ADR-001.
- **Alembic not adopted**: schema bootstrapping uses `init_db()` create_all; the unused alembic dependency was removed from requirements (see ADR-004).
- **httpOnly cookie sessions**: auth tokens are stored in an httpOnly SameSite=Lax cookie set by the backend on login — no token in JS storage. Bearer headers remain supported for API clients (e2e/load tests). Logout clears the cookie server-side (stateless JWT — see ADR-005).
- **Demo seed data** is deterministic (fixed RNG seed) — re-seeding clears all rows including test workspaces.
- Port 8090 avoided deliberately (local LLM server). All ports env-configurable.

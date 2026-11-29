# ProcureFlow — Final Verification Report

**Date:** 2026-11-28/29 · **Status:** All stages complete and green

## Architecture decisions (summary — full ADRs in docs/decisions.md)

SQLite (WAL, busy_timeout=5000) with integer paise internally and INR at the boundary · application-level `threading.RLock` write mutex around financial mutations (replaces BEGIN IMMEDIATE which SQLite dialect rejects) · JWT HS256 with role/department re-read from DB per request · `UNIQUE(request_id)` duplicate-PO guard · self-approval blocked at insert time · every supplier attempt logged as a quotations row · deterministic mock supplier service over real HTTP via PycURL · create_all schema bootstrapping (Alembic not adopted — dependency removed) · React 18 + TypeScript + Vite with TanStack Query, recharts, role-gated navigation, dark/light themes.

## Features completed

Full business flow end-to-end through both API and browser automation:

- Authentication & authorization: login/logout/me; 5 roles enforced server-side (and mirrored in UI nav); unauthorized access redirects to /login; wrong-password error banner
- Purchase requests: draft creation with line items (server-computed totals incl. tax), edit while draft only, submit (atomic budget reservation), cancel (releases reservation), immutable after submission except workflow actions
- Budget lifecycle: reserve at submit → release at reject/cancel → commit at PO creation → actualize at fulfillment; insufficient-budget submission blocked with machine-readable error; verified under concurrency
- Multi-level approval workflow: ≤ ₹1L incl. tax → manager only; > ₹1L → manager then finance; self-approval prevention; rejection requires reason; full approval timeline per request
- Purchase orders: create from fully approved request (duplicate → 409 `duplicate_po`), fulfill (committed→actual), duplicate-PO hard guard via UNIQUE constraint
- Supplier quotations: fetch + multi-vendor compare via PycURL against mock supplier service; deterministic seeded pricing; failure modes (timeout/malformed/unavailable/slow) surfaced as logged warning banners; every attempt persisted for audit
- Role-scoped dashboards: summary KPIs, monthly spend chart (hover tooltip), per-department utilization bars, average approval latency — all from live backend data
- CSV export (requests / purchase orders / audit log) role-scoped via authenticated blob download
- Audit trail: every action recorded in the same transaction as the change it describes
- Admin console: user management, department PATCH (budget allocation), system health endpoint, audit log view with filters
- Dark/light themes (persisted to localStorage, prefers-color-scheme fallback), mobile-responsive shell (bottom nav ≤768px), INR formatting via Intl en-IN
- Seed data: 4 departments, 12 users across 5 roles, 5 vendors, 20 requests, 8 fulfilled POs, 8 quotations spanning ~6 months of activity

## Source files & lines of code

| Area | Files | Lines |
|---|---|---|
| Backend app (`backend/app/`) | — | 2,638 |
| Mock supplier (`mock-supplier/`) | — | 143 |
| Frontend src (`frontend/src/`) | — | 2,810 |
| Playwright e2e (`frontend/e2e/`) | — | 469 |
| Functional + load tests (`tests/`) | — | 585 |
| **Total tracked source** | **114 files** | **~7,434** |

(Excludes node_modules, .venv, build artifacts, lockfiles.)

## Tests executed / passed / failed by category

| Suite | Result | Notes |
|---|---|---|
| Backend pytest (unit + integration, incl. concurrency test) | **77 passed / 0 failed** | Coverage **89.28%** (gate ≥80%; seed generator and logging config omitted per pyproject) |
| Independent API functional tests (httpx vs live backend) | **12 passed / 0 failed** | Full journeys over HTTP: create→submit→approve(1/2-level)→reject→PO→fulfill, permissions spot checks, financial consistency after workflow completion, invalid transitions, supplier failure handling |
| Frontend vitest (jsdom + @testing-library/react) | **35 passed / 0 failed** | Forms/validation, line-item totals incl. tax, role-gated nav, approval queue interaction, theme toggle persistence, CSV trigger, error banner |
| Playwright e2e (chromium, isolated E2E workspace via globalSetup) | **16 passed / 0 failed** | Auth ×5, budget enforcement, dashboard render, mobile viewport, multi-level flow, session persistence, PO create+fulfill, quotation success+failure recovery, rejection releases reservation, screenshot capture ×2, single-level flow |
| Load / financial integrity | **PASS** | Reads at 1/10/25 users: 0 errors; writes at 25 concurrent writers: 6 submitted / 19 budget-blocked / 0 failed; reconciliation exact |

## Coverage detail (backend, last verified run)

Total 89.28% — routers 84–95% per file, services 87–100%, schemas 98%, security 90%. Uncovered lines are mostly defensive branches and admin edge cases. Gate ≥80% enforced in CI configuration (`fail_under = 80`).

## Performance results (see reports/performance.md for the full table)

Read workload (login + requests list + dashboard summary + vendor list):

| Concurrency | Operations | Throughput | p50 | p95 | Errors |
|---|---|---|---|---|---|
| 1 | 16 | 15.1 ops/s | 5.5 ms | 236.6 ms | 0 |
| 10 | 160 | 63.2 ops/s | 19.9 ms | 643.7 ms | 0 |
| 25 | 400 | 64.6 ops/s | 115.1 ms | 1357.4 ms | 0 |

Write workload (25 concurrent employees against one isolated ₹400,000-budget department; per-request total ₹59,000 incl. tax): wall time 1.60s · throughput 31.3 ops/s · p50 102.2ms · p95 116.8ms · **submitted 6 / blocked by budget enforcement 19 / failed 0** · reconciliation exact (reserved 35,400,000 paise = 6 × 5,900,000; available 4,600,000 ≥ 0; reserved+committed+actual ≤ allocated). No double-reservations or overspending occurred.

## Defects encountered and corrected (full list in PROGRESS.md)

Backend: python-dotenv pin conflict → bumped to 1.2.4 · SQLite `isolation_level=IMMEDIATE` rejected → application-level write mutex · seed FK deletion order violation → children first · StopIteration missing HR/OPS managers → added · CHECK constraint exceeded budgets → scaled allocations · conftest assigned departments to cross-departmental roles → only employee+dept_manager get departments · JWT test secret too short for HS256 → lengthened · users.py PATCH returned stale cached user → existence check moved inside transaction · Department version default missing → set explicitly.

Frontend/e2e: __dirname ESM fix (globalSetup/helpers/screenshots) · TS2580 process types → @types/node installed · Playwright browser v1255 download required → `npx playwright install chromium` · React hooks violation in PurchaseOrders (useMemo after early returns) → moved above · dashboard.spec strict-mode violation → exact matchers · rejection.spec strict-mode violation → role=note locator · screenshots spec procurement officer clicking Budget link (no such nav item) → finance approver flow with conditional light theme · FormField label association via useId (getByLabel couldn't find fields) · PO table now renders vendor names instead of raw IDs.

Load testing: tuple-unpacking bug in write worker (`r, _dt = c.post(...)`) — all 25 writers failed spuriously · SQLAlchemy pool size raised from default 15 to 50 connections (reads at L=25 had p95 30.6s and 11 errors before the fix; now 1.36s p95, 0 errors).

## Artifact locations

| Artifact | Path |
|---|---|
| Architecture docs | `docs/architecture.md` · `docs/api.md` · `docs/decisions.md` (ADRs) |
| README + demo credentials | `README.md` |
| Performance report | `reports/performance.md` |
| Playwright HTML report | `reports/playwright-report/` |
| Visual inspection captures | `screenshots/admin-dashboard-light.png` · `employee-requests-dark.png` · `manager-approvals.png` · `procurement-pos.png` · `finance-budget.png` · `mobile-dashboard.png` |
| Progress tracker | `PROGRESS.md` |
| Backend coverage | terminal output (89.28%); omit config in `backend/pyproject.toml` |

All screenshots were visually inspected during this delivery — admin dashboard light theme (stat tiles + monthly spend chart with hover tooltip + per-department utilization bars), employee requests dark theme (real data: rejected/fulfilled/fully-approved rows with correct INR totals and status badges), manager approvals queue (empty state with role-filtered nav), procurement POs (mono PO numbers, vendor names, green Fulfilled badges), finance budget utilization (portfolio totals + gradient util bars), mobile dashboard (390px viewport, bottom nav visible, no overflow, stat tiles 2-col grid).

## URLs & credentials

| Service | URL | Notes |
|---|---|---|
| Frontend (dev server) | http://127.0.0.1:5173 | All demo users share password `DemoPass123!` — full list in README.md |
| Backend API | http://127.0.0.1:8100 | Docs at /docs · health at /health |
| Mock supplier | http://127.0.0.1:8102 | Health at /health |

Default ports avoid 8090 (local LLM server); all env-configurable via `.env`.

## Remaining limitations (honest notes)

- Single-process SQLite design — writes serialize through an application-level lock; throughput ceiling ~tens of writes/sec under contention. Load tests verify correctness, not high throughput. Migration path to Postgres documented in ADR-001.
- Alembic not adopted — schema bootstrapping uses `init_db()` create_all; the unused alembic dependency was removed from requirements (see ADR-004).
- httpOnly cookie sessions — tokens live in an httpOnly SameSite=Lax cookie set by the backend on login; no token in JS storage (Bearer header retained for API clients). Logout clears the cookie server-side; stateless JWT means no revocation list (see ADR-005).
- Demo seed data is deterministic and re-seeding clears all rows including test workspaces.
- Frontend dev server is Vite's dev server, not a production build — `npm run build` produces the optimized bundle if needed.

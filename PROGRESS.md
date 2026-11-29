# ProcureFlow — Implementation Progress Tracker

Status legend: ✅ done · 🔄 in progress · ⬜ pending
Last updated: 2026-11-29

## Stages
| # | Stage | Status | Notes |
|---|-------|--------|-------|
| 1 | Inspect environment | ✅ | Python 3.14.4, Node 22.22.1, ports verified; pycurl wheel OK |
| 2 | Requirements & plan | ✅ | Plan approved; this tracker maintained throughout |
| 3 | Architecture design | ✅ | Schema + API spec finalized (see docs/architecture.md, api.md, decisions.md) |
| 4 | Backend implementation | ✅ | FastAPI app complete; seed data deterministic; smoke tested |
| 5 | Frontend implementation | ✅ | React+TS+Vite shell: role pages, dashboards (recharts), forms, dark/light theme, mobile responsive, CSV export, role-gated nav |
| 6 | Start services | ✅ | Mock supplier :8102 and backend :8100 live (health checks pass); frontend dev server :5173 |
| 7 | Unit/integration tests | ✅ | 77 passed, coverage 89.28% (gate ≥80%) — test_auth/budget/workflow/requests/supplier/concurrency/admin |
| 8 | API functional tests | ✅ | 12 passed against live backend — full journeys over HTTP incl. financial consistency + invalid transitions + supplier failure handling |
| 9 | Browser e2e (Playwright) | ✅ | 16/16 passed — auth ×5, budget enforcement, dashboard render, mobile viewport, multi-level flow, session persistence, PO create+fulfill, quotation success+failure recovery, rejection releases reservation, screenshot capture ×2, single-level flow |
| 10 | Visual inspection | ✅ | All screenshots inspected: admin dashboard light, employee requests dark, manager approvals, procurement POs, finance budget, mobile dashboard — all render correctly with real data |
| 11 | Regression re-run | ✅ | Full suite green after fixes: 77 pytest @89.28% · 12 functional · 35 vitest · 16 Playwright · load PASS (0 errors reads; writes reconcile exactly) |
| 12 | Documentation & verification | ✅ | README (credentials + quick start), docs/architecture.md, docs/api.md, docs/decisions.md (ADRs), reports/final-report.md, PROGRESS.md updated |

## Key decisions
- Integer paise internally for all money; INR at the API boundary.
- Application-level WRITE_LOCK (threading.RLock) around financial mutations instead of BEGIN IMMEDIATE (SQLite dialect rejects execution options); WAL mode + busy_timeout=5000. Single-process trade-off documented in docs/decisions.md (ADR-002).
- JWT HS256 with role/department re-read from DB per request.
- Alembic listed in deps but NOT used — init_db() create_all is the primary schema mechanism; deliberate deferral documented in docs/decisions.md (ADR-004).
- Mock supplier service on :8102 via real HTTP through PycURL; failure simulation hooks via ?simulate= / X-Simulate header.
- Demo password: DemoPass123! (seeded users) — documented in README.
- SQLAlchemy pool raised from default 15 to 50 connections (reads at L=25 had p95 30.6s and 11 errors before the fix; now 1.36s p95, 0 errors).

## Defects encountered and corrected
### Backend
1. python-dotenv pin conflict → bumped to 1.2.4.
2. SQLite isolation_level=IMMEDIATE rejected by dialect → application-level write mutex.
3. Seed FK deletion order violation → delete children first (AL,Q,PL,PO,A,RLI,PR,V,U,D).
4. Seed StopIteration (missing HR/OPS managers) → added manager-hr/manager-ops.
5. Seed CHECK constraint exceeded budgets → scaled allocations ENG ₹25L / MKT ₹18L / HR ₹12L / OPS ₹20L.
6. conftest fixture assigned department to cross-departmental roles → only employee+dept_manager get departments.
7. JWT test secret too short for HS256 → lengthened to ≥32 bytes.
8. users.py PATCH returned stale cached user (outer session pre-load before inner transaction commit) → moved existence check inside transaction; response now reads fresh.
9. Unit tests constructed Department without version default → set version=1 explicitly.

### Frontend / e2e
10. __dirname ESM fix in globalSetup/helpers/screenshots specs (fileURLToPath).
11. TS2580 process types → @types/node installed as devDependency.
12. Playwright browser v1255 missing → npx playwright install chromium.
13. React hooks violation in PurchaseOrders (useMemo after early returns) → moved above conditional returns.
14. dashboard.spec strict-mode violation (getByText matched 3 elements) → exact:true matchers on all stat labels.
15. rejection.spec strict-mode violation (getByText matched 2 elements) → div[role=note] locator with hasText.
16. screenshots spec — procurement officer clicking Budget link (no such nav item for that role) → finance approver flow with conditional light theme + waitForURL.
17. FormField label association via useId — getByLabel couldn't find fields without explicit id props.
18. PO table rendered raw vendor IDs → now renders vendor names (vendors query always enabled, not just when modal open).
19. run_tests.sh used --cov=app which overrides pyproject omit list → plain --cov respects it (89.28% honest figure vs 82.77% misleading one).

### Load testing
20. Tuple-unpacking bug in write worker (`r = c.post(...)` returned tuple; .status_code failed) → `r, _dt = c.post(...)`; all 25 writers failed spuriously before the fix.
21. SQLAlchemy pool size default (5+10=15) insufficient for 25 concurrent readers → pool_size=20, max_overflow=30; reads at L=25 went from p95 30.6s/11 errors to p95 1.36s/0 errors.

## Artifact locations
- Backend: `backend/` · Mock supplier: `mock-supplier/` · Frontend: `frontend/`
- Tests: `backend/tests/` (pytest) · `tests/functional/` (httpx functional) · `tests/load/` (concurrent load + integrity)
- Docs: `docs/architecture.md` · `docs/api.md` · `docs/decisions.md`
- Reports: `reports/performance.md` · `reports/final-report.md` · `reports/playwright-report/`
- Screenshots: `screenshots/` (admin dashboard light · employee requests dark · manager approvals · procurement POs · finance budget · mobile dashboard)

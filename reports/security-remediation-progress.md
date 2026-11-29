# ProcureFlow — Security Audit & Fix Progress Report

**Date:** 2026-11-29 · **Status:** Complete — all findings addressed and verified green
**Time taken:** ~2.5 hours of active work across the day (~16:20–18:55 IST by file timestamps; exact wall clock not continuously tracked — treat as an estimate), including two full backend suite passes (~117s each), one frontend vitest pass (~7s), and a dedicated Playwright re-run cycle for verification

---

## Scope

Static code review + dependency vulnerability scan of the app as it stood at end of the initial build (FastAPI backend + React/Vite SPA + mock supplier, SQLite, JWT auth). The audit produced 17 findings (2 Critical / 4 High / 6 Medium / 5 Low). This report covers the fix journey: what was found, how long each phase took, issues faced during verification, and how each resolved. Full finding-by-finding detail lives in [security-audit.md](security-audit.md); this is the progress narrative with timeline and issue log.

## Timeline

| Phase | When | Notes |
|---|---|---|
| Audit & remediation plan | ~16:00–16:20 | Static review + pip-audit / npm audit runs; plan approved via plan mode |
| Backend fixes (JWT guard, rate limiting, tax-rate server derivation, scoping, headers, envelopes, rounding, size limits, simulate gating) | ~16:20–17:30 | setup.sh regenerated to mint secrets + chmod 600 (16:20) · .env.example documented (17:23) · rate_limit.py created (17:28) |
| Frontend dependency upgrade (zod removal, react-router-dom v7, vite ^8, vitest ^5, jsdom ^29) | ~17:30–18:00 | npm audit → 0 vulnerabilities |
| Verification cycle #1 — Playwright e2e | ~18:00–18:10 | Initial run failed 16/16 at login → root-caused and fixed (see Issues #1) → **15 passed / 1 skipped** |
| Final hardening pass | ~18:03–18:55 | quotations spec honest skip (18:03) · Dashboard Rules-of-Hooks fix (18:04) · DB reseeded with fresh secret (18:06) · security-audit.md finalized with Playwright results (18:10) · middleware CSP extension for Docker serving (18:54) · regression test updated (18:55) |
| Final verification | ~19:04–19:35 | Full backend pytest after static-serving rewrite: **92/92 passed** (~117s); frontend vitest: **35/35** (6.7s) |

## Findings addressed (summary)

All 17 findings resolved — see [security-audit.md](security-audit.md) for the per-finding table with implementation details. Highlights:

- **Critical:** placeholder JWT secret default + world-readable .env → no default, `validate_jwt_secret()` in lifespan before traffic (rejects unset / known placeholder / <32 chars), local .env regenerated with fresh random secret and chmod 600, setup.sh generates one via `openssl rand -hex 32` when missing/placeholder. No login rate limiting / timing channel → per-IP fixed-window limiter on /auth/login (default 10 failures/min, configurable), only failed attempts consume budget, constant-time path against a dummy hash for unknown accounts, generic 401 message retained.
- **High:** client-controlled tax rate → server derives from settings, Decimal ROUND_HALF_EVEN. Unscoped export & quotations → role-scoped CSV exports (employee→own, dept_manager→department, finance/procurement/admin→all); employee quotation endpoints scoped to own fetches (404 otherwise); simulate hooks gated behind ENABLE_TEST_HOOKS=true. X-Forwarded-For spoofing → honored only when TRUST_X_FORWARDED_FOR=true. Frontend vulnerable deps → zod removed entirely + react-router-dom ^7.18.7 · vite ^8.4.0 · @vitejs/plugin-react ^6.3.0 · vitest ^5.1.2 · jsdom ^29.1.1 → npm audit **0 vulnerabilities**.
- **Medium:** missing security headers → pure-ASGI middleware (nosniff, referrer-policy, DENY frame, CSP — extended later for Docker serving). Wildcard CORS w/ credentials → methods restricted to GET/POST/PATCH/DELETE, headers to Authorization+Content-Type. Money truncation → half-even rounding both sides. Unhandled errors → catch-all 500 envelope without leaking internals; RequestValidationError wrapped in app envelope (422, sanitized details); typed budget service errors (409 conflict / 422 validation / 503 database unavailable); compare endpoint typed model. localStorage token storage → httpOnly SameSite=Lax cookie set by backend on login, Bearer fallback for API clients, AuthContext hydrates via /auth/me with no stored credential; source maps disabled in production builds. Destructive seed → refuses to run without PROCFLOW_ALLOW_SEED=true opt-in flag.
- **Low:** health endpoint exposure → returns only {status, service}. Role list in error message → generic permission message. JWT claim staleness → payload reduced to sub/iat/exp. No request size limits → bounded middleware (default 1 MB, 413 envelope, chunked-safe). Mock supplier hooks exposed → gated at API boundary; mock supplier binds loopback only.

## Issues faced and resolutions

### 1. Initial Playwright e2e failed 16/16 at login — stale vite dev server
The first verification run failed every test at `getByLabel('Email')` timeout during loginAs. Root cause was a pre-upgrade vite process (started Nov 28) still serving broken optimized deps — "504 Outdated Optimize Dep" plus `__SERVER_FORWARD_CONSOLE__ is not defined` errors in the browser console. **Resolution:** killed the stale pids (14020/14019/14007); Playwright spawns its own fresh webServer per run. Result: **15 passed / 1 skipped** against the default (hooks-disabled) stack. The one skip is the simulated-unavailability half of the quotations flow, which needs the dev-only simulate control — verified end-to-end separately with an isolated hooks-enabled backend + vite build (VITE_ENABLE_TEST_HOOKS=true / ENABLE_TEST_HOOKS=true on ports 8124/5173 with an isolated DB copy) → full spec passes.

### 2. React Rules-of-Hooks violation in Dashboard.tsx
`useAuth()` was called after early returns (loading check, error states) — violates the rules of hooks and caused intermittent render failures. **Resolution:** moved `useAuth()` to the top of the component alongside the other hooks; quickLinks derived from `user?.role ?? ''` after the loading gate. No other files had the pattern (verified by grep).

### 3. Quotations spec failed honestly when simulate control hidden
With test hooks disabled (production posture), the e2e spec tried to select a "Simulate failure" option that doesn't exist, failing instead of skipping. **Resolution:** added an explicit count check — if the control is absent, `test.skip(true, 'simulate hooks disabled on this build/backend — restart with VITE_ENABLE_TEST_HOOKS=true + ENABLE_TEST_HOOKS=true for full coverage')`. The default suite now reports honest results rather than false failures.

### 4. jsdom ^31 blocked by engine constraint
The plan called for jsdom ^31, but its engines require Node ^22.22.2+ / ^24.15.0+ while this machine runs Node v22.22.1. **Resolution:** chose jsdom ^29.1.1 (engines ^20.19.0 || ^22.13.0 || >=24.0.0) — compatible major; documented in security-audit.md as a deliberate deviation.

### 5. Temp stack teardown left survivors (hooks-enabled verification run)
First kill round killed parent shells but uvicorn worker and vite processes survived (ports stayed bound). **Resolution:** explicit pid-list kill, verified ports 5173 and 8124 dead before proceeding; live backend on :8100 untouched throughout.

## Verification results (final state)

| Check | Result |
|---|---|
| Backend pytest | **92/92 passed** (~117s per run) incl. 15 new regression tests (JWT guard ×4 · login hardening ×2 · headers/envelopes ×3 · money rounding ×2 · tax-rate ignoring ×1 · compare validation ×1 · simulate gating ×1 · export scoping ×2) |
| pip-audit | Clean on all three requirement files |
| Frontend build + tsc | Clean after dependency upgrades |
| npm audit | **0 vulnerabilities** |
| Frontend vitest | **35/35 passed** (6.7s) |
| Functional API tests (httpx vs live backend) | **11 passed / 1 skipped** — supplier-failure journey requires dev-only simulate hooks; verified separately with hooks enabled → passes |
| Playwright e2e (default stack) | **15 passed / 1 skipped** — skip is the simulated-unavailability half of quotations flow (honest skip, see Issues #3); full path verified separately with hooks enabled |
| Load / financial integrity | PASS — reads 0 errors @ 1/10/25 users; writes reconcile exactly (6 submitted / 19 budget-blocked / 0 failed) |

## Deferred / documented as future work

React major upgrade (18→19): no advisories against React 18.3.1. Alembic adoption: dependency removed rather than left half-configured (ADR-004). Logout revocation list: JWT is stateless — a stolen cookie remains valid until expiry; short lifetime + rotation remain future work. HSTS/Secure cookies: emitted only when COOKIE_SECURE=true (HTTPS deployments). recharts v2→v3: no known CVEs, migration deferred. SameSite=Lax requires same-origin deployment (vite proxy locally, reverse proxy in production). jsdom ^29 instead of ^31 (engine constraint, Issue #4).

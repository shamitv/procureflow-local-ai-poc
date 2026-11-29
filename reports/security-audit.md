# ProcureFlow — Security Audit Report

**Date:** 2026-11-29 · **Scope:** static code review + dependency vulnerability scan (report-only, no fixes applied) · **Environment:** local dev setup (SQLite, 127.0.0.1 bindings)

---

## Executive summary

ProcureFlow is a well-structured application with good fundamentals (pinned algorithms, parameterized queries, per-request DB re-validation, WAL mode, transactional audit logging). However, it is **not production-ready as-is**. The single most urgent issue is that the JWT signing secret defaults to a publicly known placeholder and the current `.env` ships exactly that placeholder with world-readable permissions — anyone who knows this repository can mint valid tokens for any user. Beyond that, there is no login rate limiting or lockout, client-controlled tax rates undermine financial integrity, several data endpoints are unscoped, and the frontend carries 9 vulnerable packages including one runtime dependency (zod) with a high-severity advisory.

**Overall posture:** functional demo/dev quality — do not deploy outside a trusted network without addressing Critical/High findings.

| Severity | Count | Examples |
|---|---|---|
| Critical | 2 | Placeholder JWT secret + weak file perms · No login throttling / timing side channel |
| High | 4 | Client-controlled tax rate · Unscoped CSV export & quotation endpoints · X-Forwarded-For spoofing · Frontend deps (zod, vitest, tinypool, vite) |
| Medium | 6 | Missing security headers · Wildcard CORS w/ credentials · Money truncation · Unhandled-error gaps · localStorage token storage · Source maps shipped |
| Low | 5 | Health endpoint exposure · Role list in error message · Inconsistent error envelope · JWT claim staleness · Destructive seed script |

---

## Remediation status — 2026-11-29 (all findings addressed unless noted)

All findings from the audit were resolved in this pass. Verification: backend suite **92/92 passed** (incl. 15 new regression tests), pip-audit clean on all three requirement files, frontend `tsc -b` + build clean, 35/35 unit tests pass, npm audit **0 vulnerabilities**, functional tests against a live hardened backend **11 passed / 1 skipped** (supplier-failure journey requires the dev-only simulate hooks; verified separately with hooks enabled → passes), Playwright e2e **15 passed / 1 skipped** against the default (hooks-disabled) stack — the one skip is the simulated-unavailability half of the quotations flow, which needs the dev-only simulate control; that path was verified end-to-end with an isolated hooks-enabled backend + vite build (VITE_ENABLE_TEST_HOOKS=true / ENABLE_TEST_HOOKS=true) → full spec passes. Two defects found and fixed during verification: a stale pre-upgrade vite dev server serving broken deps (caused the initial 16-test failure at login) and a React Rules-of-Hooks violation in Dashboard.tsx (useAuth called after early returns).

| Finding | Status | What changed |
|---|---|---|
| C1 Placeholder JWT secret | ✅ Fixed | `jwt_secret` now has no default; `validate_jwt_secret()` runs in lifespan before serving traffic (rejects unset / known placeholder / <32 chars with a clear error). Local `.env` regenerated with a fresh random secret and `chmod 600`. `scripts/setup.sh` generates one via `openssl rand -hex 32` when missing/placeholder and always chmods 600. `.env.example` documents generation instructions. |
| C2 No login rate limiting / timing channel | ✅ Fixed | Per-IP fixed-window limiter on `/auth/login` (default 10 failures/min, configurable via `LOGIN_RATE_LIMIT_PER_MINUTE`) — only failed attempts consume budget so legitimate repeated logins are never blocked; returns 429 envelope. Constant-time path: unknown/inactive accounts run the same bcrypt verification as wrong passwords against a process-level dummy hash. Generic "Invalid email or password" message retained. |
| H1 Client-controlled tax rate | ✅ Fixed | `tax_rate` removed from `RequestCreate`; server always derives it from `settings.tax_rate_default` (client-supplied values are silently ignored by pydantic v2 defaults). Tax computed with Decimal ROUND_HALF_EVEN. |
| H2 Unscoped export & quotations | ✅ Fixed | `purchase-orders.csv` now role-scoped (employee → own source requests; dept_manager → department; finance/procurement/admin → all) and joins PurchaseRequest instead of multiplying rows. Quotation list/detail endpoints scope employees to their own fetched quotes (and return 404 for others' quotes rather than leaking existence). Simulate hooks gated behind `ENABLE_TEST_HOOKS=true` (default false) — rejected with 422 otherwise. |
| H3 X-Forwarded-For spoofing | ✅ Fixed | `get_client_ip()` only honors XFF when `TRUST_X_FORWARDED_FOR=true`; otherwise uses the direct peer address. |
| H4 Frontend vulnerable deps | ✅ Fixed | zod removed entirely (declared but unused anywhere in src/e2e/scripts) along with @hookform/resolvers + react-hook-form (also unused). Upgraded: react-router-dom ^7.18.7 · vite ^8.4.0 · @vitejs/plugin-react ^6.3.0 · vitest ^5.1.2 · jsdom ^29.1.1 (see note below). npm audit now reports **0 vulnerabilities**. Build + unit tests green after upgrade. |
| M1 Missing security headers | ✅ Fixed | New pure-ASGI middleware adds `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, `X-Frame-Options: DENY`, `CSP: default-src 'self'` to every response; `Strict-Transport-Security` only when `COOKIE_SECURE=true` (HSTS over plain HTTP would pin browsers to a broken scheme). |
| M2 Wildcard CORS w/ credentials | ✅ Fixed | Methods restricted to GET/POST/PATCH/DELETE; headers to Authorization + Content-Type; origins remain the configured dev ports; credentials retained. |
| M3 Money truncation | ✅ Fixed | `rupees_to_paise()` rounds with ROUND_HALF_EVEN instead of truncating (₹10.999 → 1100 paise). Frontend totals helper mirrors half-even math (documented approximate at exact .5 boundaries due to binary float representation). |
| M4 Unhandled errors / envelope gaps | ✅ Fixed | Catch-all handler returns 500 `internal_server_error` envelope without leaking details (full traceback logged server-side). `RequestValidationError` handler wraps FastAPI validation failures in the app envelope (422 `validation_error`, sanitized details — no ctx/raw values). Budget service raises typed errors: non-positive amounts → ValidationError (422); over-release/over-commit/over-actualize → ConflictError (409); reserve overspend → BudgetExceededError (409, keeps available/requested details). Compare endpoint now uses a typed `CompareItemIn` model (vendor_id, item_description 1..300 chars, qty gt=0 le=100000, simulate Literal) — malformed items return 422 instead of KeyError/ValueError 500. IntegrityError → 409 constraint_violation; OperationalError → 503 database_unavailable. |
| M5 localStorage token storage + source maps | ✅ Fixed | Token storage removed entirely — backend sets an httpOnly SameSite=Lax cookie on login (`procureflow_token`, path=/, max-age = token lifetime, secure flag from `COOKIE_SECURE`) and reads it first with Bearer fallback for API clients (explicit Bearer always wins over a stale browser cookie). Frontend never sees the token; AuthContext hydrates via /auth/me without any stored credential. Logout clears the cookie server-side. Production builds no longer ship source maps (`sourcemap: false`). |
| M6 Demo credentials + destructive seed | ✅ Fixed | Seed script refuses to run unless `PROCFLOW_ALLOW_SEED=true` is explicitly set (fail-fast RuntimeError with clear message); setup.sh passes the flag when seeding. Demo password remains documented as dev-only in README. |
| L1 Health endpoint exposure | ✅ Fixed | `/health` returns only `{status, service}` — db up/down detail dropped from the public surface (still 503 on degraded). |
| L2 Role list leaked in errors | ✅ Fixed | `require_roles` raises a generic "You do not have permission to perform this action" — allowed roles are never included. |
| L3 JWT claims staleness | ✅ Fixed | Token payload reduced to `sub`/`iat`/`exp` — role/department removed (routers already re-read fresh DB state; nothing consumed them). Documented that logout remains stateless (no revocation list) — see deferred items. |
| L4 No request size limits | ✅ Fixed | New middleware rejects bodies > `MAX_REQUEST_BYTES` (default 1 MB) with a 413 envelope (`payload_too_large`), covering chunked/unknown-length requests by buffering bounded input. |
| L5 Mock supplier hooks exposed | ✅ Fixed | Simulate hooks gated behind `ENABLE_TEST_HOOKS=true` (default false) at the API boundary; the mock supplier itself binds loopback only and is dev tooling. |

### Deferred / documented as future work
- **React major upgrade** (18 → 19): no advisories against React 18.3.1; out of scope for this pass. react-router-dom v7 was upgraded because it carried advisories.
- **Alembic adoption**: dependency removed rather than left half-configured (see ADR-004). Schema still bootstrapped via `init_db()` create_all.
- **Logout revocation list**: JWT is stateless — a stolen cookie remains valid until expiry. Short token lifetime + rotation remain future work. Logout clears the browser cookie server-side.
- **HSTS / Secure cookies**: emitted only when `COOKIE_SECURE=true` (HTTPS deployments). Local HTTP dev intentionally leaves them off.
- **recharts v2 → v3**: npm warns the v2 line is no longer actively maintained, but there are no known CVEs; migration deferred.
- **jsdom ^29 instead of ^31**: plan called for jsdom ^31, but its engines require Node ^22.22.2+/^24.15.0+ and this machine runs Node v22.22.1 — ^29.1.1 (engines ^20.19.0 || ^22.13.0 || >=24.0.0) was chosen as the compatible major.
- **SameSite=Lax requires same-origin deployment**: vite dev proxy locally (`/api` + `/health` → backend), reverse proxy in production. Cross-site deployments must switch to Bearer tokens or SameSite=None+Secure with explicit CORS.
- Cookie-based sessions rely on the browser sending credentials; API clients continue to use Bearer headers (unchanged behavior).

---

## Findings

### Critical

#### C1 — Default placeholder JWT secret, no startup guard, world-readable `.env`
- **Evidence:** `backend/app/config.py:23` sets `jwt_secret: str = "change-me-in-production-use-a-long-random-string"` with no validation at startup; `.env` exists and contains the same placeholder pattern (verified by grep, value not printed); file permissions are **664** (group/other readable) — see `stat .env` output (`-rw-rw-r--`). The repo is gitignored for `.env` (only `.env.example` is tracked) so this does not leak via git, but it is a publicly known signing key on disk.
- **Impact:** Anyone who knows or guesses the default can sign valid HS256 tokens for any user ID — full authentication bypass. Tokens also carry `role`/`department_id` claims that are never re-validated server-side.
- **Remediation:** Fail fast at startup when `JWT_SECRET` is unset/placeholder/short (e.g. <32 chars); generate a random secret in `scripts/setup.sh` if missing; `chmod 600 .env`; document rotation procedure.

#### C2 — No rate limiting / lockout on login + timing side channel
- **Evidence:** `backend/app/routers/auth.py:16-26` — no limiter dependency anywhere in the app (no middleware, no per-route throttle); line 19 short-circuits (`if user is None or ... or not verify_password(...)`), so "user does not exist" returns measurably faster than "wrong password" → online password guessing and account enumeration. Combined with the placeholder secret above this is an unauthenticated attack path.
- **Impact:** Online brute force against demo credentials or real ones; enumeration of valid emails.
- **Remediation:** Add per-IP/per-account rate limiting (e.g. slowapi or a small middleware); constant-time comparison by always running `verify_password` (against a dummy hash when the user is missing); consider progressive lockout after N failures.

### High

#### H1 — Client-controlled tax rate on request creation
- **Evidence:** `backend/app/schemas.py:39` — `RequestCreate.tax_rate` is optional client input bounded only by `ge=0 / le=1`; `backend/app/routers/requests.py` stores it verbatim on create (the update path correctly reuses the stored rate). A caller can submit `tax_rate=0` and understate totals in budget reservations.
- **Impact:** Financial integrity loss — requests, budget reservations and POs computed from attacker-supplied rates.
- **Remediation:** Derive tax server-side from settings (`tax_rate_default`) or a per-tenant rule; ignore/reject client-supplied rates; validate against expected range with explicit rejection.

#### H2 — Unscoped data exposure: CSV export + quotations endpoints
- **Evidence:**
  - `backend/app/routers/export.py:46-52` — `GET /export/purchase-orders.csv` has no role scoping: any authenticated user (including employees) downloads every PO with amounts and vendor IDs. (`requests.csv` scopes employee→self / dept_manager→department; other roles get everything; `audit.csv` scopes only employee→self.)
  - `backend/app/routers/quotations.py:104-121` — list/detail quotations have no ownership or role filter: any authenticated user can read all supplier quotes including raw responses (vendor pricing, availability).
  - `backend/app/schemas.py:232` + `backend/app/services/supplier_client.py` — the production API accepts a `simulate` test hook (`none|timeout|malformed|unavailable|slow`) from clients and forwards it to the supplier as header/query param, letting any caller force simulated failures/success in production.
- **Impact:** Cross-role data disclosure; ability to degrade or mask real supplier behavior.
- **Remediation:** Scope export endpoints by role like dashboards do; add ownership filtering for quotations (or admin/procurement-only access); remove the `simulate` parameter from the production path (gate behind an explicit dev flag).

#### H3 — Audit trail IP addresses are spoofable
- **Evidence:** `backend/app/deps.py:45-49` — `get_client_ip()` blindly trusts the first `X-Forwarded-For` value with no proxy validation. Any client can send arbitrary IPs into the audit log.
- **Impact:** Tampered audit trail — unreliable forensics.
- **Remediation:** Only honor `X-Forwarded-For` when the request actually arrives via a trusted reverse proxy (validate against configured proxy set / use uvicorn's `--proxy-headers` + `forwarded-allow-ips`); otherwise use the direct peer address.

#### H4 — Frontend dependencies with known vulnerabilities
- **Evidence:** `npm audit --json` (2026-11-29) reports 9 vulnerable packages, including runtime dependency zod and critical dev-tooling issues (full details in Dependency section below). Notably:
  - `zod@3.25.76` (runtime) — high severity memory exhaustion while validating oversized constrained collections (GHSA-mrhx-c7xc-m3w5, CVSS 7.5) → fixed in ≥4.6.7.
  - `vitest@2.1.9` (dev) — critical: UI server file read/execute (GHSA-5xrq-8626-4rwp, CVSS 9.8), plus tinypool prototype pollution RCE (GHSA-5gmw-xhrv-c9v3, GHSA-85c8-ppgw-ccpr) and @vitest/mocker path traversal/code injection → fixed in vitest ≥5.1.2.
  - `vite@5.4.21` (build tool) — high: multiple advisories incl. fs.allow bypass / custom middleware cross-origin script execution → fixed in ≥8.x (major upgrade).
  - `react-router-dom@6.30.6` — moderate: open redirect via backslash in `<Link>`/useNavigate + SSR deserializeErrors constructor injection (GHSA-wrjc-x8rr-h8h6, GHSA-337j-9hxr-rhxg) → fixed in ≥7.18.7.
- **Impact:** zod is a production dependency; the rest are dev/build tooling but still expose developer machines to risk.
- **Remediation:** Upgrade zod to ^4.6.7 (API changes needed), vite to ^8 (breaking), vitest to ^5.1.2, react-router-dom to ^7.18.7; re-run full test suite after each major bump. Note all fixes require semver-major upgrades — plan them individually with regression testing.

### Medium

#### M1 — No security headers middleware
- **Evidence:** `backend/app/main.py:33-39` registers only CORSMiddleware — no CSP, X-Frame-Options, HSTS, Referrer-Policy, or X-Content-Type-Options anywhere in the app.
- **Remediation:** Add a small middleware setting baseline headers (e.g. `X-Content-Type-Options: nosniff`, `Referrer-Policy: same-origin`, `X-Frame-Options: DENY`, and a restrictive CSP once inline scripts are audited).

#### M2 — Wildcard CORS methods/headers with credentials
- **Evidence:** `backend/app/main.py:37-38` — `allow_methods=["*"]`, `allow_headers=["*"]`, `allow_credentials=True`. Origin allowlist is decent for dev but broader than needed; combined with C2 this widens the CSRF/cross-origin surface.
- **Remediation:** Restrict to the actual verbs/headers used (GET/POST/PATCH/DELETE + Authorization, Content-Type); make origins configurable via env.

#### M3 — Money conversion truncates instead of rounding
- **Evidence:** `backend/app/schemas.py:11-13` — `rupees_to_paise()` uses `int(d * 100)`, truncating e.g. ₹10.999 → 1099 paise instead of 1100. Financial amounts should round explicitly (e.g. `ROUND_HALF_EVEN`) at the boundary.
- **Remediation:** Use `Decimal.quantize(Decimal('1'), ROUND_HALF_EVEN)` on the final paise value.

#### M4 — Unhandled errors fall through to inconsistent 500s
- **Evidence:** No catch-all exception handler in `main.py` — unhandled exceptions return Starlette's plain-text 500 rather than the app's `{"error": {...}}` envelope. Specifically:
  - `budget_service.py:17,27,29,37,39,48,50` raise bare `ValueError` for overspend/overcommit guards → unhandled 500 instead of a clean 409.
  - `quotations.py:59-65` — items are free dicts from `CompareIn.items: list[dict]` (schemas.py:236); `item["item_description"]` and `int(item.get("qty", 1))` can raise KeyError/ValueError → 500.
  - FastAPI request validation failures also return the default `{"detail": [...]}` shape, not the app envelope.
- **Remediation:** Add a catch-all handler mapping unexpected exceptions to the app envelope with a generic message; convert budget `ValueError`s into typed `BudgetExceededError`/validation errors; give compare items a real Pydantic schema.

#### M5 — JWT in localStorage + source maps shipped to production builds
- **Evidence:** `frontend/src/lib/api.ts:1-21` stores the bearer token in `localStorage` (XSS-readable); `frontend/vite.config.ts:13` sets `sourcemap: true` so prod builds ship full source maps.
- **Remediation:** Prefer httpOnly Secure SameSite cookies for auth tokens (requires backend cookie support); disable or gate sourcemaps in production builds.

#### M6 — Hardcoded demo credentials + destructive seed script
- **Evidence:** `backend/app/seed_data.py:28` — `DEMO_PASSWORD = "DemoPass123!"` for all seeded users with known emails (admin@procureflow.local etc.); the seed script deletes ALL rows before rebuilding (not exposed via API, but dangerous if run against real data).
- **Impact:** If ever run against a shared environment, every account is publicly documented.
- **Remediation:** Gate the seed script behind an explicit dev flag and refuse to run when the database contains non-demo data; never commit or document a live password.

### Low

#### L1 — Unauthenticated health endpoint exposes DB status
- **Evidence:** `main.py:55-60` — `GET /health` returns db up/down without authentication. Acceptable for internal services; minor info disclosure.
- **Remediation:** Restrict to network perimeter or remove from public surface.

#### L2 — Role list leaked in error messages
- **Evidence:** `deps.py:39` — `require_roles` raises ForbiddenError including `sorted(allowed)` roles. Minor information disclosure to unauthorized callers.
- **Remediation:** Return a generic "insufficient permissions" message; log the detailed reason server-side.

#### L3 — JWT claims embedded at issue time are not re-validated
- **Evidence:** `security.py:23-33` embeds `role`/`department_id` in the token; routers correctly re-read fresh state from the DB, so authorization is safe today — but the stale claims are misleading dead weight and invite future bugs if any consumer trusts them. There is also no token revocation on logout/password change (stateless JWT).
- **Remediation:** Keep authz strictly on DB state; consider removing role/department from tokens or documenting that they are informational only; add short-lived access tokens + refresh rotation for hardened deployments.

#### L4 — No request size limits configured
- **Evidence:** FastAPI/Starlette defaults apply; no body-size middleware anywhere in `main.py`. Combined with H2 this widens DoS surface marginally.
- **Remediation:** Add a max request body size limit (e.g. 1 MB) via middleware or uvicorn config.

#### L5 — Mock supplier service has no auth and test hooks exposed
- **Evidence:** `mock-supplier/app/main.py` — unauthenticated, binds to 127.0.0.1:8102 by default, accepts `?simulate=` / `X-Simulate` header controlling timeout/malformed/unavailable responses. Fine as a dev fixture; must never be publicly reachable or deployed alongside production data.
- **Remediation:** Bind to loopback only (already the case), keep off public networks, remove or gate simulate hooks outside dev.

---

## Dependency review

### Python backend (pip-audit, run 2026-11-29 against all three requirement files)

> **Pre-remediation snapshot** — re-run after remediation confirms the same result (no known vulnerabilities in any of the three files). Note: `alembic==1.20.1` was removed from requirements during remediation (see ADR-004).

| File | Result |
|---|---|
| `backend/requirements.txt` | No known vulnerabilities found |
| `backend/requirements-dev.txt` | No known vulnerabilities found |
| `mock-supplier/requirements.txt` | No known vulnerabilities found |

At audit time all pinned versions were at the latest published releases on PyPI (fastapi 0.165.0 · uvicorn[standard] 0.55.0 · sqlalchemy 2.1.9 · alembic 1.20.1 · pydantic 2.14.4 · pydantic-settings 2.16.3 · python-dotenv 1.2.4 · PyJWT 2.15.1 · bcrypt 5.0.0 · pycurl 7.49.0 · pytest 9.2.0 · httpx 0.29.0). **Remediation note:** `alembic==1.20.1` was removed (no migration files existed; schema is created from metadata via `create_all`) — see ADR-004. All other pins remain unchanged and pip-audit re-confirmed clean after remediation.

### Frontend (npm audit --json, run 2026-11-29)

> **Pre-remediation snapshot** — post-upgrade npm audit reports **0 vulnerabilities** (zod removed; react-router-dom ^7.18.7 · vite ^8.4.0 · @vitejs/plugin-react ^6.3.0 · vitest ^5.1.2 · jsdom ^29.1.1). The table below documents what the audit found before the fix.

9 vulnerable packages (metadata: 2 critical, 2 high, 5 moderate; prod deps: zod; dev deps: vitest, tinypool, vite, esbuild, react-router-dom chain).

| Package | Severity | Advisory (abbreviated) | Fixed in |
|---|---|---|---|
| `vitest@2.1.9` (direct, dev) | critical | UI server arbitrary file read/execute (CVSS 9.8) + @vitest/mocker path traversal & code injection | ≥5.1.2 (major) |
| `tinypool@<=2.1.1` (transitive) | critical | Prototype pollution → RCE in worker options / run() options | ≥2.1.2 / fixed by vitest upgrade |
| `vite@5.4.21` (direct, build) | high | fs.allow bypass on non-Windows paths; custom middleware cross-origin script execution; Windows-only launch-editor advisories; esbuild dev-server request forgery | ≥6.x+ (advise ^8.4.0, major) |
| `zod@3.25.76` (direct, **runtime**) | high | Memory exhaustion while validating oversized constrained collections (CVSS 7.5) | ≥4.6.7 (major) |
| `react-router-dom@6.30.6` (direct) | moderate | Open redirect via backslash in Link/useNavigate (CVE-2025-68470 bypass); SSR deserializeErrors constructor injection (CVSS 6.1) | ≥7.18.7 (major) |
| `esbuild@<=0.24.2` (transitive) | moderate | Any website can send requests to the dev server and read responses | via vite upgrade |
| `@vitest/mocker` (transitive) | moderate | Path traversal / arbitrary file read; code injection via manual mock registration | via vitest upgrade |
| `vite-node` (transitive) | moderate | Via vite dependency chain | via vitest upgrade |

**Version lag (npm outdated, direct deps):** react/react-dom 18.3.1 → 19.3.1 · @types/react(-dom) 18.x → 19.x · recharts 2.15.4 → 3.11.2 · jsdom 25.0.1 → 31.0.1 · typescript 5.6.3 → 7.0.2 · @vitejs/plugin-react 4.7.0 → 6.3.0 · @hookform/resolvers 3.10.0 → 7.0.9 · @testing-library/jest-dom 6.9.1 → 8.0.0 · zod 3.25.76 → 4.6.7 · react-router-dom 6.30.6 → 7.18.7 · vite 5.4.21 → 8.4.0 · vitest 2.1.9 → 5.1.2. Most are major bumps; none are security-critical except the flagged advisories above.

---

## Positive observations (what is done well)

- JWT algorithm pinned to HS256 on both encode and decode — no `alg=none` confusion possible (`security.py:9,36-39`).
- Generic login failure message ("Invalid email or password") avoids direct account enumeration via response content (only timing leaks it — see C2).
- Current user re-fetched from DB every request; deactivated users rejected even with valid unexpired tokens (`deps.py:30-32`).
- bcrypt hashing with fresh salt per password (`security.py:12-14`); malformed hashes handled gracefully.
- All queries parameterized through SQLAlchemy; the only f-string LIKE patterns use code constants (`PR-`/`PO-` prefixes), never user input.
- SQLite WAL mode + foreign keys + busy_timeout=5000ms + synchronous=NORMAL enforced on every connection (`database.py`).
- Check constraints on money columns; integer paise internally; UNIQUE(request_id) duplicate-PO guard; self-approval blocked at insert time.
- Audit log written in the same transaction as the change it describes (`audit_service.py`).
- Role scoping exists for dashboards, requests and audit views; employee data is scoped to self/department.
- Test suite sets its own inline JWT secret (conftest.py) and never uses production paths.

---

## Out of scope / limitations

- No live exploit testing was performed against running services — this is a static review plus dependency scans. Findings should be verified by reproducing each one against a staging deployment before remediation is declared complete.
- No penetration testing of the mock supplier service or network exposure beyond configuration review.
- Dependency advisories reflect PyPI/npm metadata as of 2026-11-29; newer CVEs may exist after that date.
- The `.env` file itself was not printed or copied anywhere; only its existence, permissions and placeholder pattern were checked.

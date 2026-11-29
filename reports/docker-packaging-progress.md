# ProcureFlow — Docker Packaging Progress Report

**Date:** 2026-11-29 · **Status:** Complete — image built, deployed on LAN port 8100, verified end-to-end
**Time taken:** ~45 minutes of active work (18:54–19:40 IST), excluding test runs that ran concurrently; two full backend pytest passes (~2 min each) and one cold build (~5 min wall clock) were part of the loop

---

## Scope

Package the existing app (FastAPI backend + React/Vite SPA + mock supplier) as a single all-in-one container and expose HTTP externally on the LAN. Decisions made up front (approved via plan mode): single multi-stage Dockerfile (no compose by default) · FastAPI serves the built frontend from the same origin · SQLite at `/data/procureflow.db` inside the container (ephemeral filesystem — no volume mount, user-selected) · JWT_SECRET injected at runtime only · plain HTTP on 0.0.0.0:8100 behind trusted LAN boundary · HTTPS deferred to a reverse proxy · test hooks stay OFF in the image.

## What was done

| Step | Detail | Result |
|---|---|---|
| Plan approval | Single all-in-one container, ephemeral DB, opt-in seeding | Approved |
| `backend/app/middleware.py` | Extended CSP: `default-src 'self'` → `default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:` | Done |
| `backend/tests/test_security_hardening.py` | Replaced single CSP assertion with three-part check (default-src + style-src + img-src) | Done |
| `backend/app/main.py` | Static serving block rewritten as an exception handler for StarletteHTTPException (SPA fallback with realpath containment check; API routes matched first; later-registered routes never shadowed) | Done |
| `Dockerfile` (new) | Multi-stage: node:22-alpine builds frontend → python:3.14-slim builder installs deps (gcc + libcurl4-openssl-dev for pycurl, `pip install --prefix=/install`) → slim runtime copies site-packages + backend app + mock supplier + dist; non-root `app` user; HEALTHCHECK via urllib on :8100/health; EXPOSE 8100; JWT_SECRET deliberately NOT set in image | Done |
| `.dockerignore` (new) | Secrets, data/logs, node_modules, dist, tests, .git excluded — fixed to nested patterns after first build exposed the bug (see Issues #3) | Done |
| `scripts/docker-entrypoint.sh` (new) | Starts mock supplier bg (127.0.0.1 only, bounded health wait) → uvicorn fg on 0.0.0.0:8100 → trap TERM/INT kills both children → shell stays PID 1 (no exec, so cleanup runs) | Done |
| `README.md` | New "Run with Docker" section: build/run commands, ephemeral DB note, optional seed step (`docker exec -w /app/backend -e PROCFLOW_ALLOW_SEED=true procureflow python -m app.seed_data`), LAN access note, HTTPS deferral note | Done |
| Build + deploy + verify | See Verification table below | Done |

## Issues faced and resolutions

### 1. CSP would render the UI unstyled (caught during planning)
The security-headers middleware set `default-src 'self'` with no `style-src`. The UI relies on ~106 inline `style={{}}` attributes (React + recharts) — under that CSP every inline style attribute is blocked and the page renders completely unstyled. **Resolution:** extended the CSP to include `style-src 'self' 'unsafe-inline'; img-src 'self' data:` before serving HTML through the middleware; added a regression assertion in test_security_hardening.py. Same-origin deployment makes this safe (no third-party styles involved).

### 2. Static-serving catch-all route shadowed post-creation routes → pytest failure
First implementation used a catch-all GET route registered at app creation time. A background pytest run then failed 1/92: `test_unhandled_exception_returns_envelope_without_leaking` expected 500 but got 200 — the temp `@app.get("/__boom__")` route added by the test *after* app creation was never reached because the catch-all matched first (routes match in addition order). **Resolution:** rewrote the static block as an exception handler for StarletteHTTPException instead of a catch-all route. Exception handlers dispatch by exception type MRO only when NO route matches, so later-registered routes stay intact; API paths keep their default error shapes (guarded by `path.startswith(("/api/", "/health", "/assets/"))`). Re-ran full suite: **92/92 passed** (~117s per run). Smoke-tested via TestClient: health JSON, root HTML, deep links, traversal safety, missing asset 404, unauthenticated API 401 envelope, unknown API path 404 with default shape, real asset content type, and the temp-route pattern all correct.

### 3. `.dockerignore` nested patterns missed → 182 MB build context
First cold build transferred **182.69 MB** of context to the daemon — dockerignore patterns without a leading `**/` are anchored to the context root, so `node_modules/` did not match `frontend/node_modules/` (197 MB on disk). The build still succeeded (npm ci deletes node_modules before installing; runtime stage copies specific paths anyway) but every rebuild would pay the transfer cost. **Resolution:** rewrote patterns as `**/node_modules/`, `**/__pycache__/`, `**/*.pem` etc. Second build transferred **5.74 kB** and completed from cache in seconds. Image size: **322 MB**.

### 4. Port conflict with native dev stack
Deploying on :8100 was blocked by the live native backend (pid 34345) and mock supplier (pid 10825). Killing those processes is disruptive, so I asked the user how to proceed. **User chose: stop the native stack and use 8100 for the container** — ran `scripts/stop.sh` (backend stopped cleanly; stale frontend pidfile skipped) plus direct kill of the untracked mock-supplier process, verified ports free, then deployed. Native dev can be resumed anytime via `bash scripts/run_backend.sh && bash scripts/run_frontend.sh` after stopping the container.

### 5. `docker run --rm procureflow ls -la /app` printed nothing useful
Docker passes args after the image name *to* the entrypoint, which ignores them — the entrypoint started both services instead of listing files. **Resolution:** used `--entrypoint ls` / `--entrypoint sh` overrides for inspection commands. Also confirmed the fail-fast guard works as designed: without JWT_SECRET the app exits immediately with a clear RuntimeError (JWT_SECRET not set) before serving traffic.

### 6. No curl in slim runtime image
The entrypoint's health wait originally planned to use `curl`, but python:3.14-slim does not ship it. **Resolution:** switched the bounded health wait to `python -c "import urllib.request;..."` (same approach as the HEALTHCHECK). Both processes inherit stdout/stderr so Docker logs capture interleaved output with no extra tooling.

## Verification results (all green)

| Check | Result |
|---|---|
| Image build (cold) | ✓ ~5 min wall clock; npm ci 7s · vite build 4.7s · pip install 6.8s · apt steps ~26s; second cached rebuild seconds |
| Secrets in image | ✓ no `.env` anywhere (find → nothing); only config reference is the required setting, no value baked in |
| Container start + health | ✓ healthy in ~6s; fails fast with clear error if JWT_SECRET missing |
| LAN access (http://10.0.2.15:8100/) | ✓ HTML containing `<div id="root">` |
| Hashed asset under /assets/ | ✓ 200 `text/javascript` |
| Deep links `/requests`, `/requests/123` | ✓ 200 index.html (SPA fallback) |
| Raw + encoded traversal to /etc/passwd | ✓ 200 but zero file contents leaked (falls back to index.html) |
| Unknown API path | ✓ 404 `{"detail":"Not Found"}` shape preserved |
| Security headers on HTML | ✓ nosniff · DENY frame · referrer-policy · extended CSP incl. style-src 'unsafe-inline' |
| Seed step inside container | ✓ 4 dept / 12 users / 5 vendors / 20 requests / 8 POs / 8 quotations |
| Login over LAN | ✓ 200, httpOnly SameSite=Lax cookie (secure flag correctly off for plain HTTP) |
| Quotations fetch through mock supplier (pycurl) | ✓ 200 — real HTTP via loopback :8102; deterministic pricing returned |
| `docker restart` → DB persists | ✓ 9 quotations before and after; healthy status |
| Graceful `docker stop` | ✓ 0.4s clean shutdown — trap killed both processes, no forced kill; restarted healthy |
| Only :8100 published | ✓ mock supplier not exposed on host port 8102 |
| Backend pytest | ✓ **92 passed** (~117s) after static-serving rewrite |
| Frontend vitest | ✓ **35 passed** (6.7s) |

## Deployed state (as of report time)

Container `procureflow` running and healthy on `0.0.0.0:8100` (LAN-reachable at http://<host-lan-ip>:8100), seeded with demo data. SQLite lives inside the container at /data/procureflow.db — ephemeral by design; survives restarts within the container's lifetime, lost on removal/recreation. HTTPS termination deferred to a reverse proxy (documented in README). Test hooks OFF in the image (no VITE_ENABLE_TEST_HOOKS build flag, no ENABLE_TEST_HOOKS env var) — simulate controls hidden and rejected server-side.

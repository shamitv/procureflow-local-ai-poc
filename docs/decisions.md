# ProcureFlow — Architecture Decision Records

## ADR-001: SQLite instead of PostgreSQL

**Status:** Accepted (mandated by requirements)
**Context:** The project mandates SQLite and local Linux execution without paid services.
**Decision:** Use SQLite via SQLAlchemy 2.x with WAL mode, `busy_timeout=5000`, `synchronous=NORMAL`, foreign keys ON via engine event listener.
**Consequences:** Single-process design — concurrent writers queue on the write lock rather than running truly parallel transactions. Throughput ceiling ~tens of writes/sec under contention (measured: 25 concurrent submitters complete in ~1.6s wall time with correct reconciliation). This is documented honestly as a known limitation, not hidden. If scale demands it, the migration path is Postgres: models are portable (no dialect-specific columns except integer paise which works everywhere); only `database.py` engine creation and the WRITE_LOCK removal would change.

## ADR-002: Application-level write mutex instead of BEGIN IMMEDIATE

**Status:** Accepted
**Context:** Financial mutations need read-check-write atomicity across threads in this process (e.g. budget check → increment reserved).
**Decision:** A single process-wide `threading.RLock` (`WRITE_LOCK`) wraps every financial mutation transaction (`write_transaction()`). All DB work happens inside it; no external HTTP calls allowed inside.
**Why not BEGIN IMMEDIATE:** SQLite's SQLAlchemy dialect rejects `execution_options={"isolation_level": "IMMEDIATE"}` at connection time (raises on `BEGIN IMMEDIATE`). The application-level lock achieves the same serialization portably, keeps transactions short, and composes with WAL readers that don't block writers.
**Trade-off:** Writers serialize globally within the process — acceptable for a single-process deployment; documented here so nobody mistakes it for multi-node safety. Multi-instance deployments would need Postgres + real row locking.

## ADR-003: Integer paise internally, INR at the boundary

**Status:** Accepted
**Context:** Money math must never drift under concurrency or repeated arithmetic.
**Decision:** All monetary values are stored and computed as integer paise (₹1 = 100 paise). Decimal is used only at the API request boundary (Pydantic `Money` type); responses expose integer paise plus formatted INR in the UI via `Intl.NumberFormat('en-IN', {style: 'currency', currency: 'INR'})`.
**Consequences:** No float rounding errors in budget arithmetic; Indian digit grouping (lakh style) renders correctly in the UI; tests assert exact paise equality after concurrent submits.

## ADR-004: Schema bootstrapping via init_db() create_all — Alembic not adopted

**Status:** Accepted (dependency removed; adoption deferred)
**Context:** Requirements call for "migrations" deliverable alongside the repo.
**Decision:** The primary schema mechanism is `init_db()` → `Base.metadata.create_all()`, run at startup/seed time. No Alembic configuration exists (no `alembic.ini`, no versions), so the unused `alembic` dependency was removed from requirements rather than left as dead attack surface with false confidence in schema management. This keeps setup to one command and avoids a half-configured migration framework that would silently drift from reality.
**How to adopt later:** `alembic init`, autogenerate against current models, review the revision, then switch startup from `init_db()` to `alembic upgrade head`. The decision is documented here so the gap is explicit rather than invisible.

## ADR-005: httpOnly cookie sessions with Bearer fallback, role re-read per request

**Status:** Accepted (supersedes earlier localStorage decision)
**Context:** Simple single-page app needs auth without external identity providers.
**Decision:** HS256 JWT (12h expiry, secret from env var; startup refuses empty/placeholder/short secrets) is issued by `POST /auth/login` which sets an **httpOnly, SameSite=Lax cookie** (`procureflow_token`, path=/, max-age = token lifetime) alongside keeping `access_token` in the response body for API clients (e2e/load tests). The browser never sees the token — JS cannot read it. The backend reads the cookie first and falls back to the Bearer header when both are present (explicit credentials always win). Role and department are re-read from the database on every authenticated request — JWT claims are routing hints only, never authorization evidence. Logout clears the cookie server-side.
**Trade-off:** Stateless JWT means no revocation list — a stolen cookie remains valid until expiry. Short token lifetime + rotation remain future work. Cookies require same-origin deployment (vite dev proxy locally, reverse proxy in production) so SameSite=Lax works; cross-site deployments must switch to Bearer tokens or SameSite=None+Secure with explicit CORS.

## ADR-006: PycURL for supplier integration

**Status:** Accepted (mandated by requirements)
**Context:** External HTTP must go through PycURL.
**Decision:** All supplier calls go through `SupplierClient` wrapping pycurl (CONNECT_TIMEOUT_S=3, TOTAL_TIMEOUT_S=8, one retry on transient network errors only — never on 4xx). Responses validated with Pydantic before persistence; every attempt logged as a quotations row including failures.
**Consequences:** Timeout/malformed/unavailable failure modes are real and tested via monkeypatched pycurl responses + mock-service simulation hooks. The abstraction is swappable — a real vendor API means changing `SUPPLIER_BASE_URL` and adding auth headers in one place.

## ADR-007: Mock supplier as a separate service

**Status:** Accepted
**Context:** Supplier integration needs to be testable without external dependencies or flaky networks.
**Decision:** A standalone FastAPI app on its own port (default 8102) exposing deterministic seeded pricing (sha256 of vendor+item) plus explicit failure simulation hooks (`?simulate=timeout|malformed|unavailable|slow` / `X-Simulate` header). It never touches the main database.
**Consequences:** Tests exercise the full HTTP path through PycURL exactly as production would, while remaining fully deterministic and offline-capable.

## ADR-008: Role-gated UI mirrored by server-side enforcement

**Status:** Accepted
**Context:** Five roles with distinct permissions; requirements demand enforcement on both frontend and backend.
**Decision:** Frontend mirrors the permission matrix via role-gated navigation (sidebar/bottom-nav items per role) for UX clarity, but every action is re-authorized server-side via `require_roles()` dependencies and ownership checks in routers/services. Self-approval blocked at insert time; submitted requests immutable except workflow actions.
**Consequences:** The UI can be trusted to show the right buttons but is never trusted for authorization; e2e tests verify unauthorized access redirects AND API-level 403s independently.

## ADR-009: Integer paise + version column optimistic defense

**Status:** Accepted
**Context:** Budget arithmetic must survive concurrent writers even if the application lock were ever bypassed.
**Decision:** Every budget-bearing entity carries a `version` column incremented on each mutation, plus CHECK constraints on amounts >= 0. Combined with UNIQUE constraints (request_number, po_number, purchase_orders.request_id), duplicates fail cleanly instead of corrupting state.
**Consequences:** Defense in depth — even without the write mutex, unique constraints prevent double POs; integer paise prevents rounding drift; reconciliation after load tests verifies exact equality between expected and actual reserved budgets.

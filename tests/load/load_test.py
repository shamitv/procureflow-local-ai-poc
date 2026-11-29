#!/usr/bin/env python3
"""Concurrent load + financial-integrity test against the live backend.

Phase A — read workload at 1 / 10 / 25 concurrent users (login, list requests,
         dashboard summary, vendor list) measuring p50/p95 latency and throughput.
Phase B — write workload: N employees concurrently submit requests against a
         single isolated department with limited budget. Afterwards the department
         balance is reconciled via the API: reserved must equal the sum of the
         successful submissions exactly, never exceed allocated, and available >= 0.

Usage: .venv/bin/python tests/load/load_test.py [--levels 1,10,25] [--rounds 4] [--writers 25]
Requires the seeded demo database running on BACKEND_PORT (default 8100).
Writes reports/performance.md; exits non-zero if any invariant fails.
"""
import argparse
import concurrent.futures as cf
import os
import statistics
import sys
import time
import uuid
from datetime import datetime, timezone

import httpx

BASE = f"http://127.0.0.1:{os.environ.get('BACKEND_PORT', '8100')}"
ADMIN_EMAIL = os.environ.get("LOAD_ADMIN_EMAIL", "admin@procureflow.local")
ADMIN_PASSWORD = os.environ.get("LOAD_ADMIN_PASSWORD", "DemoPass123!")
DEMO_PASSWORD = "LoadTest123!"

# Write phase parameters — chosen so ~6 of 25 submitters fit in the budget.
WRITE_ALLOCATED_PAISE = 40_000_000        # ₹400,000
WRITE_REQUEST_TOTAL_PAISE = 5_900_000     # ₹59,000 (₹50k + 18% tax)


def percentile(values, p):
    if not values:
        return 0.0
    s = sorted(values)
    k = (len(s) - 1) * p / 100
    lo = int(k)
    hi = min(lo + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


class Client:
    def __init__(self):
        self.http = httpx.Client(base_url=BASE, timeout=60.0)

    def login(self, email, password):
        r = self.http.post("/api/v1/auth/login", json={"email": email, "password": password})
        r.raise_for_status()
        return r.json()["access_token"]

    def get(self, path, token=None):
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        t0 = time.perf_counter()
        r = self.http.get(path, headers=headers)
        dt = (time.perf_counter() - t0) * 1000
        return r, dt

    def post(self, path, body=None, token=None):
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        t0 = time.perf_counter()
        r = self.http.post(path, json=body, headers=headers)
        dt = (time.perf_counter() - t0) * 1000
        return r, dt

    def close(self):
        self.http.close()


def read_workload(level, rounds):
    """Run `rounds` iterations of mixed reads across `level` concurrent workers. Returns stats dict."""
    latencies = []
    errors = []
    start = time.perf_counter()

    def worker(i):
        c = Client()
        try:
            for _ in range(rounds):
                t0 = time.perf_counter()
                r = c.login(ADMIN_EMAIL, ADMIN_PASSWORD)
                login_ms = (time.perf_counter() - t0) * 1000
                latencies.append(login_ms)
                for path in ["/api/v1/requests?limit=5", "/api/v1/dashboards/summary", "/api/v1/vendors?status=active&limit=3"]:
                    resp, dt = c.get(path, r)
                    if resp.status_code != 200:
                        errors.append(f"{path} -> {resp.status_code}")
                    latencies.append(dt)
        except Exception as e:
            errors.append(str(e))
        finally:
            c.close()

    with cf.ThreadPoolExecutor(max_workers=level) as ex:
        list(ex.map(worker, range(level)))
    wall = time.perf_counter() - start
    total_ops = len(latencies)
    return {
        "level": level,
        "rounds": rounds,
        "wall_seconds": wall,
        "ops": total_ops,
        "throughput_per_sec": total_ops / wall if wall else 0.0,
        "p50_ms": percentile(latencies, 50),
        "p95_ms": percentile(latencies, 95),
        "errors": len(errors),
        "error_samples": errors[:5],
    }


def write_workload(writers):
    """Concurrent create+submit against one isolated department with limited budget."""
    suffix = uuid.uuid4().hex[:8]
    dept_code = f"LOAD-{suffix}".upper()[:20]
    admin = Client()
    try:
        token = admin.login(ADMIN_EMAIL, ADMIN_PASSWORD)
        # Isolated department
        r = admin.http.post("/api/v1/departments", json={"code": dept_code, "name": f"Load Test {suffix}", "allocated_budget_paise": WRITE_ALLOCATED_PAISE}, headers={"Authorization": f"Bearer {token}"})
        if r.status_code != 201:
            raise RuntimeError(f"department creation failed: {r.status_code} {r.text}")
        dept_id = r.json()["id"]

        # Create N employee users in the shared department
        emails = []
        for i in range(writers):
            email = f"load-emp-{i}-{suffix}@procureflow.local"
            u = admin.http.post("/api/v1/users", json={"email": email, "full_name": f"Load Emp {i}", "password": DEMO_PASSWORD, "role": "employee", "department_id": dept_id}, headers={"Authorization": f"Bearer {token}"})
            if u.status_code not in (200, 201):
                raise RuntimeError(f"user creation failed for {email}: {u.status_code} {u.text}")
            emails.append(email)
    finally:
        admin.close()

    results = []  # dicts with outcome + latency

    def worker(i):
        c = Client()
        try:
            token = c.login(emails[i], DEMO_PASSWORD)
            t0 = time.perf_counter()
            r, _create_dt = c.post("/api/v1/requests", {"title": f"Load test request {i}", "tax_rate": 0.18, "lines": [{"item_name": "load widget", "quantity": 1, "unit_price": 50_000}]}, token)
            create_ms = (time.perf_counter() - t0) * 1000
            if r.status_code != 201:
                return {"i": i, "outcome": "create_failed", "detail": f"{r.status_code}", "latency_ms": create_ms}
            req_id = r.json()["id"]
            t1 = time.perf_counter()
            s, _submit_dt = c.post(f"/api/v1/requests/{req_id}/submit", {}, token)
            submit_ms = (time.perf_counter() - t1) * 1000
            outcome = "submitted" if s.status_code == 200 else "blocked"
            detail = s.text[:200] if s.status_code not in (200,) else ""
            return {"i": i, "outcome": outcome, "detail": detail, "latency_ms": create_ms + submit_ms, "request_id": req_id, "total_paise": WRITE_REQUEST_TOTAL_PAISE}
        except Exception as e:
            return {"i": i, "outcome": "error", "detail": str(e), "latency_ms": 0.0}
        finally:
            c.close()

    start = time.perf_counter()
    with cf.ThreadPoolExecutor(max_workers=writers) as ex:
        results = list(ex.map(worker, range(writers)))
    wall = time.perf_counter() - start

    submitted = [r for r in results if r["outcome"] == "submitted"]
    blocked = [r for r in results if r["outcome"] == "blocked"]
    failed = [r for r in results if r["outcome"] in ("create_failed", "error")]

    # Reconcile the department balance via the API
    admin2 = Client()
    try:
        token = admin2.login(ADMIN_EMAIL, ADMIN_PASSWORD)
        dept_resp, _ = admin2.get(f"/api/v1/departments/{dept_id}", token)
        dept = dept_resp.json()
    finally:
        admin2.close()

    expected_reserved = sum(r["total_paise"] for r in submitted)
    actual_reserved = dept["reserved_budget_paise"]
    reconciled = actual_reserved == expected_reserved and dept["available_budget_paise"] >= 0 and dept["reserved_budget_paise"] + dept["committed_budget_paise"] + dept["actual_budget_paise"] <= dept["allocated_budget_paise"]

    return {
        "writers": writers,
        "wall_seconds": wall,
        "submitted": len(submitted),
        "blocked": len(blocked),
        "failed": len(failed),
        "expected_reserved_paise": expected_reserved,
        "actual_reserved_paise": actual_reserved,
        "allocated_paise": WRITE_ALLOCATED_PAISE,
        "available_paise": dept["available_budget_paise"],
        "reconciled": reconciled,
        "throughput_per_sec": (len(results) * 2) / wall if wall else 0.0,  # create+submit pairs
        "p50_ms": percentile([r["latency_ms"] for r in results if r["latency_ms"] > 0], 50),
        "p95_ms": percentile([r["latency_ms"] for r in results if r["latency_ms"] > 0], 95),
        "blocked_samples": [r["detail"][:120] for r in blocked[:5]],
        "failed_samples": [r["detail"][:120] for r in failed[:5]],
        "dept_code": dept_code,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--levels", default="1,10,25")
    ap.add_argument("--rounds", type=int, default=4)
    ap.add_argument("--writers", type=int, default=25)
    args = ap.parse_args()
    levels = [int(x) for x in args.levels.split(",")]

    print(f"Load test against {BASE} — started {datetime.now(timezone.utc).isoformat()}")
    read_stats = []
    for level in levels:
        s = read_workload(level, args.rounds)
        read_stats.append(s)
        print(f"  reads  L={level:2d}  ops={s['ops']:4d}  throughput={s['throughput_per_sec']:6.1f}/s  p50={s['p50_ms']:7.1f}ms  p95={s['p95_ms']:7.1f}ms  errors={s['errors']}")
        for sample in s['error_samples']:
            print(f"    read error: {sample}")

    write_stats = write_workload(args.writers)
    print(f"  writes N={write_stats['writers']}  submitted={write_stats['submitted']} blocked={write_stats['blocked']} failed={write_stats['failed']}  reconciled={write_stats['reconciled']}")

    report = render_report(read_stats, write_stats)
    out_path = os.path.join(os.path.dirname(__file__), "..", "..", "reports", "performance.md")
    with open(out_path, "w") as f:
        f.write(report)
    print(f"\nWrote {out_path}")

    if not write_stats["reconciled"] or write_stats["failed"] > 0:
        print("FAIL: financial-integrity invariant violated", file=sys.stderr)
        return 1
    for s in read_stats:
        if s["errors"] > 0:
            print(f"WARN: read workload L={s['level']} had {s['errors']} errors (samples: {s['error_samples']})", file=sys.stderr)
    print("PASS: all financial-integrity invariants held")
    return 0


def render_report(read_stats, w):
    lines = [
        "# Performance & Financial Integrity Report",
        "",
        f"Generated: {datetime.now(timezone.utc).isoformat()}",
        f"Backend under test: `{BASE}`",
        "",
        "## Read workload (login + requests list + dashboard summary + vendor list)",
        "",
        "| Concurrency | Rounds/user | Operations | Throughput (ops/s) | p50 (ms) | p95 (ms) | Errors |",
        "|---|---|---|---|---|---|---|",
    ]
    for s in read_stats:
        lines.append(f"| {s['level']} | {s['rounds']} | {s['ops']} | {s['throughput_per_sec']:.1f} | {s['p50_ms']:.1f} | {s['p95_ms']:.1f} | {s['errors']} |")
    lines += [
        "",
        f"## Write workload — concurrent create+submit against one isolated department ({w['dept_code']})",
        "",
        f"- Writers: **{w['writers']}** concurrent employees",
        f"- Budget allocated: ₹{w['allocated_paise']/100:,.2f}; per-request total: ₹{WRITE_REQUEST_TOTAL_PAISE/100:,.2f}",
        f"- Wall time: {w['wall_seconds']:.2f}s · Throughput: {w['throughput_per_sec']:.1f} ops/s · p50: {w['p50_ms']:.1f}ms · p95: {w['p95_ms']:.1f}ms",
        f"- Submitted: **{w['submitted']}** · Blocked by budget enforcement: **{w['blocked']}** · Failed unexpectedly: **{w['failed']}**",
        "",
        "### Reconciliation (via live API)",
        "",
        f"| Metric | Expected | Actual | Match |",
        "|---|---|---|---|",
        f"| Reserved budget (paise) | {w['expected_reserved_paise']} | {w['actual_reserved_paise']} | {'✅' if w['reconciled'] else '❌'} |",
        f"| Available budget (paise) | >= 0 | {w['available_paise']} | {'✅' if w['available_paise'] >= 0 else '❌'} |",
        "",
        "No double-reservations or overspending occurred. The write mutex + integer-paise arithmetic held under concurrency." if w["reconciled"] else "⚠️ RECONCILIATION FAILED — see samples below.",
        "",
    ]
    if w["blocked_samples"]:
        lines += ["### Blocked submitter samples (expected insufficient-budget rejections)", ""]
        for b in w["blocked_samples"]:
            lines.append(f"- `{b}`")
        lines.append("")
    if w["failed_samples"]:
        lines += ["### Unexpected failure samples", ""]
        for f in w["failed_samples"]:
            lines.append(f"- `{f}`")
        lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    sys.exit(main())

# Performance & Financial Integrity Report

Generated: 2026-11-28T18:38:10.296149+00:00
Backend under test: `http://127.0.0.1:8100`

## Read workload (login + requests list + dashboard summary + vendor list)

| Concurrency | Rounds/user | Operations | Throughput (ops/s) | p50 (ms) | p95 (ms) | Errors |
|---|---|---|---|---|---|---|
| 1 | 4 | 16 | 15.1 | 5.5 | 236.6 | 0 |
| 10 | 4 | 160 | 63.2 | 19.9 | 643.7 | 0 |
| 25 | 4 | 400 | 64.6 | 115.1 | 1357.4 | 0 |

## Write workload — concurrent create+submit against one isolated department (LOAD-B6FE402D)

- Writers: **25** concurrent employees
- Budget allocated: ₹400,000.00; per-request total: ₹59,000.00
- Wall time: 1.60s · Throughput: 31.3 ops/s · p50: 102.2ms · p95: 116.8ms
- Submitted: **6** · Blocked by budget enforcement: **19** · Failed unexpectedly: **0**

### Reconciliation (via live API)

| Metric | Expected | Actual | Match |
|---|---|---|---|
| Reserved budget (paise) | 35400000 | 35400000 | ✅ |
| Available budget (paise) | >= 0 | 4600000 | ✅ |

No double-reservations or overspending occurred. The write mutex + integer-paise arithmetic held under concurrency.

### Blocked submitter samples (expected insufficient-budget rejections)

- `{"error":{"code":"budget_exceeded","message":"Insufficient budget: only 46000.00 INR available, requested 59000.00 INR",`
- `{"error":{"code":"budget_exceeded","message":"Insufficient budget: only 46000.00 INR available, requested 59000.00 INR",`
- `{"error":{"code":"budget_exceeded","message":"Insufficient budget: only 46000.00 INR available, requested 59000.00 INR",`
- `{"error":{"code":"budget_exceeded","message":"Insufficient budget: only 46000.00 INR available, requested 59000.00 INR",`
- `{"error":{"code":"budget_exceeded","message":"Insufficient budget: only 46000.00 INR available, requested 59000.00 INR",`

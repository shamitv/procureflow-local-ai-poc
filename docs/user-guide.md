# ProcureFlow — User Guide

A practical, role-by-role walkthrough of the ProcureFlow enterprise procurement management system. Every screenshot below was captured from the live application running on this machine (frontend at http://127.0.0.1:5173, backend at http://127.0.0.1:8100) and has been visually inspected before inclusion.

## Overview

ProcureFlow manages the full purchase request lifecycle: an **employee** creates a draft request with line items → submits it for approval (which atomically reserves budget in their department) → a **department manager** reviews and approves or rejects → requests over ₹1,00,000 incl. tax also require **finance approval** → a **procurement officer** converts fully approved requests into purchase orders and fulfills them → every state change is recorded in an audit trail. All monetary values are stored as integer paise internally and rendered as Indian-format INR (lakh grouping) throughout the UI.

### Quick start

```bash
bash scripts/setup.sh        # venv + dependencies + .env + seed data
bash scripts/run_backend.sh  # backend :8100 + mock supplier :8102
bash scripts/run_frontend.sh # frontend dev server :5173
```

Then open **http://127.0.0.1:5173** and sign in with any demo credential below. Signing out returns you to the login page; your session persists across reloads until you sign out.

![Login page](images/login-page.png)

*The login screen — brand mark, Email/Password fields, Sign in button, demo credentials hint, and a link back to home.*

### Demo credentials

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

The seeded demo database spans ~6 months of activity: 4 departments, 12 users across the 5 roles, 5 vendors, 20 purchase requests, 8 fulfilled POs and 8 supplier quotation attempts. Re-seed anytime with `( cd backend && PROCFLOW_ALLOW_SEED=true ../.venv/bin/python -m app.seed_data )` — it clears and rebuilds the dataset deterministically. The seed refuses to run without the opt-in flag.

### Themes & layout

Every page has a **Dark / Light** toggle in the top bar (persisted to localStorage; falls back to your system preference on first visit). The shell is mobile-responsive: below 768px the sidebar collapses into a bottom navigation bar. All pages are role-scoped — you only see navigation items for actions your role can perform, and every action is also enforced server-side.

---

## Administrator

Login as `admin@procureflow.local`. The admin dashboard shows portfolio-wide KPIs from live data — total requests, pending approval, approved count, total spend and budget utilization — plus a monthly spend chart and per-department utilization bars.

![Admin dashboard](images/admin-dashboard.png)

*Admin dashboard — stat tiles (Total Requests 20 · Pending Approval 4 · Approved 12 · Total Spend ₹16,47,988.32 · Budget Utilization 36.1%), monthly spend chart with hover tooltips, per-department utilization bars (ENG 55.0% · MKT 49.6% · HR 24.1% · OPS 7.6%), quick links to each admin section.*

From here the admin can:

- **Manage users** — list all users with role and department, add new users, deactivate accounts.

![User management](images/admin-users.png)

*Users page — name / email / role / dept / status columns, Deactivate action per row, + Add user button.*

- **View departments** — see allocated vs reserved vs committed vs actual vs available budget per department (budget utilization is also visible on the finance side; admins get the same data via the Departments nav item).
- **Audit log** — every state change recorded with actor and details, filterable by entity type, exportable as CSV.

![Audit log](images/audit-log.png)

*Audit Log — entity-type filter, Export CSV button, entries showing when / action / entity / actor / details (e.g. login events and purchase_request create/submit actions).*

- **System health** — live status of the backend service and its database connection, plus endpoint details.

![System health](images/system-health.png)

*System Health — Backend Healthy · Database up (SQLite WAL mode) · Service procureflow-backend, GET /health SUCCESS, API base URL and database path shown in Endpoint Details.*

---

## Employee

Login as `emp1@procureflow.local` (or any employee). The employee dashboard shows role-scoped KPIs for their own requests: total requests, pending approval, approved count, total spend and budget utilization against their department's allocation.

The main workflow:

1. **Create a draft request** via *New Request* (the nav item only appears for employees). Fill in title, optional description, GST tax rate, and one or more line items (item name, quantity, unit price). Totals are computed server-side — subtotal + tax = grand total. A hint under the total tells you which approval level your request will need: ≤ ₹1,00,000 incl. tax → Department Manager only; larger → also Finance Approver.

![New request form](images/new-request-form.png)

*New Request form — REQUEST DETAILS (title, description, tax rate dropdown), LINE ITEMS (item name / qty / unit price with + Add line item), TOTALS panel (subtotal, tax, total, approval threshold hint).*

2. **Submit for approval** from the draft. Submission atomically reserves budget in your department — if the reservation would exceed the available balance, submission is blocked with an insufficient-budget error and nothing is reserved. After submission the request becomes immutable except for workflow actions (approve/reject by approvers, cancel by you while still submitted).
3. **Track requests** via *Requests* — status tabs (All / Drafts / Submitted / Pending Finance / Approved / Rejected / Fulfilled) plus an Export CSV button. Each row shows INR totals and a colored status badge.

![Employee requests list](images/employee-requests.png)

*Requests list — role-filtered nav (Dashboard · Requests · New Request · Quotations), status tabs, green Fully Approved / Fulfilled badges, Indian-format INR totals.*

4. **Open a request detail** to see line items, subtotal/tax/total breakdown and the full approval timeline (who approved at each level, with comments).

![Request detail](images/request-detail.png)

*Request detail — PR number and title, FULLY APPROVED badge, created/updated timestamps, LINE ITEMS table (SKU, qty, unit price, total per line), subtotal/tax/total, APPROVAL TIMELINE showing Manager → Approved and Finance → Approval with their comments.*

5. **Fetch supplier quotations** via *Quotations* if you want pricing before committing to a purchase (see Procurement Officer section for the full feature; employees can fetch quotes too).

---

## Department Manager

Login as `manager-eng@procureflow.local` (or another department's manager). The manager dashboard shows role-scoped KPIs plus quick links to the Approval Queue, Budget Utilization and Requests.

The main workflow:

1. Open the **Approvals** queue — requests submitted by your department's employees that are awaiting manager sign-off. Each card shows the request number, submitter and date, item count, status badge (SUBMITTED) and INR total, an optional comment field, and Reject / Approve buttons.
2. **Approve** the request — it moves to fully approved if ≤ ₹1,00,000 incl. tax, or to pending finance if larger. You cannot approve your own request (self-approval is blocked at insert time).
3. **Reject** with a reason — required; rejection releases the budget reservation atomically and marks the request terminal.
4. Use **Budget** to see utilization for your department (allocated vs reserved/committed/actual/available with gradient bars).

![Manager approvals queue](images/manager-approvals.png)

*Approval Queue — two SUBMITTED requests from user #9 (₹7,201.59 and ₹47,996.02), each with an optional approval comment field and Reject / Approve buttons. Role-filtered nav: Dashboard · Requests · Approvals · Budget.*

---

## Finance Approver

Login as `finance@procureflow.local`. The finance dashboard shows role-scoped KPIs plus quick links to the Finance Queue and Budget Utilization.

The main workflow:

1. Open the **Finance Queue** (nav item *Finance Queue*) — requests that passed manager approval but are still pending finance sign-off (> ₹1,00,000 incl. tax). Same approve/reject pattern as the manager queue, including self-approval prevention and mandatory rejection reasons.
2. **Approve** the finance level → the request becomes fully approved and is eligible for PO creation.
3. Use **Budget** to monitor portfolio-wide budget utilization across all departments.

![Finance budget utilization](images/finance-budget.png)

*Budget Utilization — PORTFOLIO TOTALS (Allocated ₹75,00,000.00 · Reserved ₹10,61,159.35 · Committed ₹0.00 · Actual ₹16,47,988.32 · Available ₹47,90,852.33), per-department cards with gradient utilization bars (ENG 55.0% · MKT 49.6% · HR 24.1%), each showing reserved/committed/actual/available splits reconciled against live backend data.*

---

## Procurement Officer

Login as `proc@procureflow.local`. The procurement dashboard shows role-scoped KPIs plus quick links to Purchase Orders, Vendors and Quotations.

The main workflow:

1. Open **Purchase Orders** — status tabs (All / Created / Fulfilled / Cancelled), Export CSV button, New PO button. Each row shows the mono PO number, linked request number, vendor name, INR total, green Fulfilled badge and creation date.
2. Click **New PO** — pick a fully approved request from the dropdown and a vendor; submitting commits the budget reservation atomically inside the same transaction. Creating a second PO for the same request is rejected with 409 duplicate_po.
3. **Fulfill** a created PO — converts committed → actual spend. Fulfillment is terminal.
4. Manage **Vendors** — list with name / category / rating / supplier ref / status, Edit or Deactivate per row, + Add vendor button.
5. Use **Quotations** to fetch live quotes from the mock supplier service over real HTTP (PycURL). Pick a vendor, item description and quantity; optionally select a failure mode (timeout / malformed / unavailable / slow) to exercise the resilience path — never in production. Every attempt is logged as an audit-trail quotation row, including failures. The Compare Vendors panel lets you add the same item across multiple vendors and rank by cheapest price and fastest delivery.

![Purchase orders](images/procurement-pos.png)

*Purchase Orders — Export CSV + New PO buttons, All/Created/Fulfilled/Cancelled tabs, PO table with mono numbers (PO-2026-000004 …), linked request numbers, vendor names (PrintPro Services · OfficeMart Supplies · Global Logistics Co · TechSource India), green Fulfilled badges, INR totals.*

![Vendors](images/vendors.png)

*Vendors — CloudHost Solutions (saas, 4.8★) · Global Logistics Co (logistics, 3.8★) · OfficeMart Supplies (office-supplies, 4.2★) · PrintPro Services (printing, 4.0★) · TechSource India (electronics, 4.6★), all ACTIVE with Edit / Deactivate actions.*

![Supplier quotations](images/quotations.png)

*Supplier Quotations — Fetch a Quote form (vendor dropdown, item description, quantity, failure simulation hook with "never use in production" hint), Compare Vendors panel, and Recent Attempts audit trail showing SUCCESS rows with amounts/delivery times plus one FAILED attempt (red badge, no amount).*

---

## Mobile view

The shell is responsive: below 768px the sidebar collapses into a bottom navigation bar, stat tiles reflow into a two-column grid, and charts remain legible without horizontal overflow. The dashboard works fully on small screens — same data, same KPIs, role-scoped as usual.

![Mobile dashboard](images/mobile-dashboard.png)

*Mobile dashboard (390×844 viewport, employee role) — top bar with theme toggle and user chip, Total Requests 4 · Pending Approval 0 · Approved 4 · Total Spend ₹5,98,455.30 · Budget Utilization 55.0% of ₹25,00,000.00 allocated, monthly spend chart, bottom nav (Dashboard · Requests · New · Quotations).*

---

## Reference

### Status flow

```
draft → submitted → pending_finance → fully_approved → fulfilled
                ↘ rejected (terminal)   ↘ cancelled (terminal)
```

- **Draft** — editable; totals computed server-side; no budget reserved yet.
- **Submitted** — immutable except workflow actions; budget reserved atomically at submit time.
- **Pending finance** — passed manager approval but > ₹1,00,000 incl. tax; awaiting finance sign-off.
- **Fully approved** — eligible for PO creation.
- **Rejected / Cancelled** — terminal; reservation released.
- **Fulfilled** — PO created and fulfilled; committed converts to actual spend.

### CSV export

Role-scoped exports are available from the Requests page (status filter + Export CSV), Purchase Orders page (Export CSV) and Audit Log page (Export CSV). Downloads stream as `text/csv` with a `Content-Disposition: attachment` header. Employees see only their own rows; managers see department rows; others see all rows in scope.

### Where things live

| Artifact | Path |
|---|---|
| Architecture & ADRs | `docs/architecture.md` · `docs/decisions.md` |
| API reference | `docs/api.md` |
| README (credentials, quick start) | `README.md` |
| Performance results | `reports/performance.md` |
| Final verification report | `reports/final-report.md` |
| Progress tracker | `PROGRESS.md` |

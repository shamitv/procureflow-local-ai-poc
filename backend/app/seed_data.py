"""Deterministic demonstration data generator.

Creates realistic multi-department procurement activity spanning ~6 months:
departments, users (all 5 roles), vendors, purchase requests (draft→submitted→approved→PO→fulfilled),
a few rejected/cancelled ones, quotations and audit trail entries.

Usage: python -m app.seed_data   (run from backend/ directory)
"""
import os
import random
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from .config import get_settings
from .database import SessionLocal, init_db, engine
from .models import (
    APPROVAL_ACTION_APPROVE, APPROVAL_ACTION_REJECT,
    APPROVAL_LEVEL_FINANCE, APPROVAL_LEVEL_MANAGER,
    PO_CREATED, PO_FULFILLED,
    REQUEST_DRAFT, REQUEST_SUBMITTED, REQUEST_PENDING_FINANCE, REQUEST_FULLY_APPROVED,
    REQUEST_REJECTED, REQUEST_CANCELLED, REQUEST_FULFILLED,
    ROLE_ADMIN, ROLE_DEPT_MANAGER, ROLE_EMPLOYEE, ROLE_FINANCE_APPROVER, ROLE_PROCUREMENT_OFFICER,
    Department, PurchaseOrder, PurchaseRequest, RequestLineItem, Approval, Quotation, User, Vendor, AuditLog, POLine,
    utcnow,
)
from .security import hash_password
from .services.budget_service import commit_reservation, actualize_commitment

DEMO_PASSWORD = "DemoPass123!"

DEPARTMENTS = [
    ("ENG", "Engineering", 25_00_000 * 100),     # ₹25,00,000
    ("MKT", "Marketing", 18_00_000 * 100),       # ₹18,00,000
    ("HR", "Human Resources", 12_00_000 * 100),  # ₹12,00,000
    ("OPS", "Operations", 20_00_000 * 100),      # ₹20,00,000
]

USERS = [
    # (email, full_name, role, department code or None)
    ("admin@procureflow.local", "Aarav Admin", ROLE_ADMIN, None),
    ("manager-eng@procureflow.local", "Meera Sharma", ROLE_DEPT_MANAGER, "ENG"),
    ("manager-mkt@procureflow.local", "Rohan Iyer", ROLE_DEPT_MANAGER, "MKT"),
    ("manager-hr@procureflow.local", "Priya Nair", ROLE_DEPT_MANAGER, "HR"),
    ("manager-ops@procureflow.local", "Nikhil Verma", ROLE_DEPT_MANAGER, "OPS"),
    ("finance@procureflow.local", "Kavya Nair", ROLE_FINANCE_APPROVER, None),
    ("proc@procureflow.local", "Vikram Patel", ROLE_PROCUREMENT_OFFICER, None),
    ("emp1@procureflow.local", "Aditya Rao", ROLE_EMPLOYEE, "ENG"),
    ("emp2@procureflow.local", "Sneha Kulkarni", ROLE_EMPLOYEE, "ENG"),
    ("emp3@procureflow.local", "Karthik Reddy", ROLE_EMPLOYEE, "MKT"),
    ("emp4@procureflow.local", "Divya Menon", ROLE_EMPLOYEE, "HR"),
    ("emp5@procureflow.local", "Arjun Joshi", ROLE_EMPLOYEE, "OPS"),
]

VENDORS = [
    ("TechSource India", "electronics", "techsource@example.com", "+91-9876543210", "4.6", "vendor-001"),
    ("OfficeMart Supplies", "office-supplies", "orders@officemart.in", "+91-9123456789", "4.2", "vendor-002"),
    ("Global Logistics Co", "logistics", "sales@globallogistics.com", "+91-9988776655", "3.8", "vendor-003"),
    ("PrintPro Services", "printing", "info@printpro.in", "+91-9112233445", "4.0", "vendor-004"),
    ("CloudHost Solutions", "saas", "billing@cloudhost.io", "+91-9000112233", "4.8", "vendor-005"),
]

ITEMS = [
    ("Laptop Dell Inspiron 15", "LAPTOP-001", 75_000),
    ("Ergonomic Chair", "CHAIR-002", 12_500),
    ("Wireless Mouse", "MOUSE-003", 1_850),
    ("Monitor LG 27 inch", "MON-004", 18_750),
    ("Office Desk", "DESK-005", 22_000),
    ("Printer HP LaserJet", "PRN-006", 28_400),
    ("Standing Desk Converter", "STAND-007", 9_900),
    ("Conference Room AV Kit", "AVKIT-008", 45_000),
    ("Network Switch 24-port", "SWITCH-009", 32_500),
    ("Cable Management Kit", "CAB-010", 2_300),
]

TITLES = [
    "Laptop refresh for engineering team",
    "Ergonomic office setup",
    "Marketing campaign materials",
    "HR onboarding kits",
    "Operations equipment upgrade",
    "Quarterly conference supplies",
    "Office network infrastructure",
    "Printing and stationery restock",
    "New hire workstation bundle",
    "Warehouse logistics equipment",
]


def seed_database(session=None) -> dict:
    """Idempotent — clears existing demo rows and rebuilds. Returns summary counts.

    Destructive by design (wipes all tables first), so it only runs when explicitly
    opted in via the PROCFLOW_ALLOW_SEED=true environment variable.
    """
    if os.environ.get("PROCFLOW_ALLOW_SEED", "").lower() not in ("1", "true", "yes", "on"):
        raise RuntimeError(
            "Refusing to seed: this script DELETES ALL DATA. Set PROCFLOW_ALLOW_SEED=true "
            "in the environment to opt in (e.g. `PROCFLOW_ALLOW_SEED=true python -m app.seed_data`)."
        )
    own_session = session is None
    if own_session:
        init_db()
        session = SessionLocal()
    try:
        # Clear existing data (order matters for FKs)
        from .models import AuditLog as AL, Quotation as Q, POLine as PL, PurchaseOrder as PO, Approval as A, RequestLineItem as RLI, PurchaseRequest as PR, Vendor as V, Department as D, User as U
        for model in (AL, Q, PL, PO, A, RLI, PR, V, U, D):
            session.query(model).delete()
        session.commit()

        rng = random.Random(20261128)
        now = datetime.now(timezone.utc)

        departments = {}
        for code, name, budget in DEPARTMENTS:
            d = Department(code=code, name=name, allocated_budget_paise=budget)
            session.add(d)
            session.flush()
            departments[code] = d

        users = {}
        for email, full_name, role, dept_code in USERS:
            u = User(email=email, full_name=full_name, password_hash=hash_password(DEMO_PASSWORD), role=role, department_id=departments[dept_code].id if dept_code else None, is_active=True)
            session.add(u)
            session.flush()
            users[email] = u

        vendors = []
        for name, category, contact_email, phone, rating, ref in VENDORS:
            v = Vendor(name=name, category=category, contact_email=contact_email, phone=phone, rating=float(rating), status="active", supplier_service_ref=ref)
            session.add(v)
            session.flush()
            vendors.append(v)

        # Build ~20 purchase requests across the last 6 months with realistic statuses
        employee_emails = [e for e, _, r, _ in USERS if r == ROLE_EMPLOYEE]
        manager_by_dept = {d.code: next(u for u in users.values() if u.role == ROLE_DEPT_MANAGER and u.department_id == d.id) for d in departments.values()}
        finance_user = next(u for u in users.values() if u.role == ROLE_FINANCE_APPROVER)
        proc_officer = next(u for u in users.values() if u.role == ROLE_PROCUREMENT_OFFICER)

        created_requests = []
        for i in range(20):
            emp_email = employee_emails[i % len(employee_emails)]
            emp = users[emp_email]
            dept = departments[next(c for c, d in departments.items() if d.id == emp.department_id)]
            item_count = rng.choice([1, 2, 3])
            chosen_items = rng.sample(ITEMS, item_count)
            lines = []
            subtotal = 0
            for j, (item_name, sku, unit_price_rupees) in enumerate(chosen_items):
                qty = rng.choice([1, 2, 3, 5])
                unit_paise = int(Decimal(str(unit_price_rupees * rng.uniform(0.85, 1.15))) * 100)
                line_total = qty * unit_paise
                subtotal += line_total
                lines.append({"item_name": item_name, "sku": sku, "quantity": qty, "unit_price_paise": unit_paise, "line_total_paise": line_total, "sort_order": j})
            tax_rate = Decimal("0.18")
            tax = int(Decimal(subtotal) * tax_rate)
            total = subtotal + tax

            # Status distribution
            status_roll = i % 10
            if status_roll < 4:      # approved & fulfilled (with PO)
                target_status = REQUEST_FULFILLED
            elif status_roll < 6:    # fully approved (PO not created yet)
                target_status = REQUEST_FULLY_APPROVED
            elif status_roll < 8:    # submitted / pending finance awaiting approval
                target_status = REQUEST_PENDING_FINANCE if total > get_settings().approval_threshold_paise else REQUEST_SUBMITTED
            elif status_roll == 8:   # rejected
                target_status = REQUEST_REJECTED
            else:                    # cancelled draft-ish
                target_status = REQUEST_CANCELLED

            days_ago = rng.randint(1, 170)
            created_at = now - timedelta(days=days_ago)
            req = PurchaseRequest(
                request_number=f"PR-2026-{i+1:06d}",
                requester_user_id=emp.id,
                department_id=dept.id,
                title=TITLES[i % len(TITLES)],
                description=f"Demo request for {dept.name} — item set {i+1}",
                currency="INR",
                subtotal_paise=subtotal,
                tax_rate=float(tax_rate),
                tax_paise=tax,
                total_paise=total,
                status=target_status if target_status != REQUEST_DRAFT else REQUEST_SUBMITTED,
                submitted_at=created_at + timedelta(hours=2) if target_status not in (REQUEST_CANCELLED,) else None,
                rejection_reason="Budget exceeded at time of submission" if target_status == REQUEST_REJECTED else None,
                created_at=created_at,
                updated_at=created_at + timedelta(days=rng.randint(0, 5)),
            )
            session.add(req)
            session.flush()
            for ld in lines:
                session.add(RequestLineItem(request_id=req.id, **ld))

            # Budget lifecycle per status
            if target_status in (REQUEST_FULFILLED, REQUEST_FULLY_APPROVED, REQUEST_PENDING_FINANCE, REQUEST_SUBMITTED):
                dept.reserved_budget_paise += total
            if target_status in (REQUEST_FULFILLED,):
                commit_reservation(dept, total)   # reserved -> committed
                actualize_commitment(dept, total)  # committed -> actual
                po = PurchaseOrder(po_number=f"PO-2026-{i+1:06d}", request_id=req.id, vendor_id=vendors[i % len(vendors)].id, procurement_officer_user_id=proc_officer.id, subtotal_paise=subtotal, tax_paise=tax, total_paise=total, status=PO_FULFILLED, created_at=created_at + timedelta(days=3), fulfilled_at=created_at + timedelta(days=rng.randint(4, 12)))
                session.add(po)
                session.flush()
                for j, ld in enumerate(lines):
                    session.add(POLine(po_id=po.id, description=ld["item_name"], quantity=ld["quantity"], unit_price_paise=ld["unit_price_paise"], line_total_paise=ld["line_total_paise"], sort_order=j))
            # Approval history (consistent with status)
            manager = manager_by_dept[next(c for c, d in departments.items() if d.id == dept.id)]
            if target_status in (REQUEST_FULLY_APPROVED, REQUEST_FULFILLED, REQUEST_PENDING_FINANCE):
                session.add(Approval(request_id=req.id, approver_user_id=manager.id, level=APPROVAL_LEVEL_MANAGER, action=APPROVAL_ACTION_APPROVE, comment="Looks good — approved by demo data", created_at=created_at + timedelta(hours=3)))
                if total > get_settings().approval_threshold_paise and target_status != REQUEST_PENDING_FINANCE:
                    session.add(Approval(request_id=req.id, approver_user_id=finance_user.id, level=APPROVAL_LEVEL_FINANCE, action=APPROVAL_ACTION_APPROVE, comment="Finance approval granted", created_at=created_at + timedelta(days=1)))
            elif target_status == REQUEST_REJECTED:
                manager = manager_by_dept[next(c for c, d in departments.items() if d.id == dept.id)]
                session.add(Approval(request_id=req.id, approver_user_id=manager.id, level=APPROVAL_LEVEL_MANAGER, action=APPROVAL_ACTION_REJECT, comment="Budget exceeded at time of submission", created_at=created_at + timedelta(hours=5)))
            # Audit trail entries
            session.add(AuditLog(actor_user_id=emp.id, entity_type="purchase_request", entity_id=req.id, action="create", details={"title": req.title}, created_at=created_at))
            session.add(AuditLog(actor_user_id=emp.id, entity_type="purchase_request", entity_id=req.id, action="submit", details={"total_paise": total}, created_at=req.submitted_at or created_at))
            created_requests.append(req)

        # A few quotations (success + one simulated failure for audit realism)
        for i in range(8):
            vendor = vendors[i % len(vendors)]
            item = ITEMS[i % len(ITEMS)]
            failed = (i == 7)
            q = Quotation(
                vendor_id=vendor.id,
                requested_by_user_id=users[employee_emails[i % len(employee_emails)]].id,
                item_description=item[0],
                amount_paise=None if failed else int(Decimal(str(item[2] * rng.uniform(0.9, 1.1))) * 100),
                availability_status=None if failed else ("in_stock" if i % 3 != 0 else "low_stock"),
                delivery_days=None if failed else rng.randint(3, 14),
                raw_response={"error": "simulated failure"} if failed else {"vendor_id": vendor.supplier_service_ref, "item_sku": item[1], "unit_price_paise": int(Decimal(str(item[2])) * 100), "tax_rate": 0.18, "total_paise": int(Decimal(str(item[2])) * 100), "availability": "in_stock", "delivery_days": 5, "currency": "INR"},
                status="failed" if failed else "success",
                error_message="Simulated supplier timeout during demo seeding" if failed else None,
                fetched_at=now - timedelta(days=rng.randint(0, 30)),
            )
            session.add(q)

        # Re-apply version bumps so departments reflect seeded state consistently
        for d in departments.values():
            d.version += 1

        session.commit()
        return {
            "departments": len(departments),
            "users": len(users),
            "vendors": len(vendors),
            "requests": len(created_requests),
            "purchase_orders": sum(1 for r in created_requests if r.status == REQUEST_FULFILLED),
            "quotations": 8,
        }
    finally:
        if own_session:
            session.close()


if __name__ == "__main__":
    summary = seed_database()
    print("Seeded demo data:", summary)

"""Dashboard endpoints — role-scoped KPIs computed from real backend data."""
from datetime import datetime, timezone
from collections import defaultdict

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..database import get_session
from ..deps import get_current_user
from ..models import (
    REQUEST_FULLY_APPROVED, REQUEST_REJECTED, REQUEST_SUBMITTED, REQUEST_PENDING_FINANCE,
    REQUEST_FULFILLED, ROLE_DEPT_MANAGER, ROLE_EMPLOYEE, Department, PurchaseOrder, PurchaseRequest, User,
)
from ..services.budget_service import utilization_pct

router = APIRouter(prefix="/dashboards", tags=["dashboards"])


def _scope_filter(q, current_user: User, model_attr_department=None, model_attr_requester=None):
    if current_user.role == ROLE_EMPLOYEE and model_attr_requester is not None:
        return q.filter(model_attr_requester == current_user.id)
    if current_user.role == ROLE_DEPT_MANAGER and model_attr_department is not None:
        return q.filter(model_attr_department == current_user.department_id)
    return q


@router.get("/summary")
def summary(current_user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    req_q = session.query(PurchaseRequest)
    req_q = _scope_filter(req_q, current_user, PurchaseRequest.department_id, PurchaseRequest.requester_user_id)
    total_requests = req_q.count()
    pending = req_q.filter(PurchaseRequest.status.in_([REQUEST_SUBMITTED, REQUEST_PENDING_FINANCE])).count()
    approved = req_q.filter(PurchaseRequest.status.in_([REQUEST_FULLY_APPROVED, REQUEST_FULFILLED])).count()
    rejected = req_q.filter(PurchaseRequest.status == REQUEST_REJECTED).count()
    fulfilled = req_q.filter(PurchaseRequest.status == REQUEST_FULFILLED).count()

    po_q = session.query(func.sum(PurchaseOrder.total_paise), func.count(PurchaseOrder.id)).select_from(PurchaseOrder)
    if current_user.role in (ROLE_EMPLOYEE, ROLE_DEPT_MANAGER):
        # Scope POs via their request's department/requester
        po_q = po_q.join(PurchaseRequest, PurchaseOrder.request_id == PurchaseRequest.id)
        if current_user.role == ROLE_EMPLOYEE:
            po_q = po_q.filter(PurchaseRequest.requester_user_id == current_user.id)
        else:
            po_q = po_q.filter(PurchaseRequest.department_id == current_user.department_id)
    total_spend, po_count = po_q.first() or (0, 0)

    dept_q = session.query(Department)
    if current_user.role in (ROLE_EMPLOYEE, ROLE_DEPT_MANAGER) and current_user.department_id is not None:
        dept_q = dept_q.filter(Department.id == current_user.department_id)
    departments = dept_q.all()
    budget_used = sum(d.reserved_budget_paise + d.committed_budget_paise + d.actual_budget_paise for d in departments)
    budget_allocated = sum(d.allocated_budget_paise for d in departments)

    return {
        "total_requests": total_requests,
        "pending_approval": pending,
        "approved": approved,
        "rejected": rejected,
        "fulfilled": fulfilled,
        "total_spend_paise": int(total_spend or 0),
        "purchase_order_count": int(po_count or 0),
        "budget_utilization_pct": round(100.0 * budget_used / budget_allocated, 2) if budget_allocated else 0.0,
        "budget_allocated_paise": budget_allocated,
        "budget_used_paise": budget_used,
        "department_count": len(departments),
    }


@router.get("/budget-utilization")
def budget_utilization(current_user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    q = session.query(Department)
    if current_user.role in (ROLE_EMPLOYEE, ROLE_DEPT_MANAGER) and current_user.department_id is not None:
        q = q.filter(Department.id == current_user.department_id)
    items = []
    for d in q.all():
        items.append({
            "id": d.id,
            "code": d.code,
            "name": d.name,
            "allocated_budget_paise": d.allocated_budget_paise,
            "reserved_budget_paise": d.reserved_budget_paise,
            "committed_budget_paise": d.committed_budget_paise,
            "actual_budget_paise": d.actual_budget_paise,
            "available_budget_paise": d.available_budget_paise,
            "utilization_pct": utilization_pct(d),
        })
    return {"items": items}


@router.get("/monthly-spend")
def monthly_spend(months: int = Query(6, ge=1, le=24), current_user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    po_q = session.query(PurchaseOrder)
    if current_user.role in (ROLE_EMPLOYEE, ROLE_DEPT_MANAGER):
        po_q = po_q.join(PurchaseRequest, PurchaseOrder.request_id == PurchaseRequest.id)
        if current_user.role == ROLE_EMPLOYEE:
            po_q = po_q.filter(PurchaseRequest.requester_user_id == current_user.id)
        else:
            po_q = po_q.filter(PurchaseRequest.department_id == current_user.department_id)
    rows = po_q.all()
    buckets: dict[str, int] = defaultdict(int)
    for po in rows:
        key = po.created_at.strftime("%Y-%m")
        buckets[key] += po.total_paise
    items = [{"month": k, "spend_paise": v} for k, v in sorted(buckets.items())][-months:]
    return {"items": items}


@router.get("/approval-latency")
def approval_latency(current_user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    req_q = session.query(PurchaseRequest).filter(PurchaseRequest.status.in_([REQUEST_FULLY_APPROVED, REQUEST_FULFILLED]))
    if current_user.role == ROLE_EMPLOYEE:
        req_q = req_q.filter(PurchaseRequest.requester_user_id == current_user.id)
    elif current_user.role == ROLE_DEPT_MANAGER:
        req_q = req_q.filter(PurchaseRequest.department_id == current_user.department_id)
    latencies = []
    for r in req_q.all():
        if r.submitted_at and r.updated_at:
            delta = (r.updated_at - r.submitted_at).total_seconds() / 86400.0
            if delta >= 0:
                latencies.append(delta)
    avg = sum(latencies) / len(latencies) if latencies else 0.0
    return {"average_days": round(avg, 2), "sample_size": len(latencies)}

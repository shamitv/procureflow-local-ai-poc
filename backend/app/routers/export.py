"""CSV export endpoints — role-scoped exports of business data."""
import csv
import io
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from ..database import get_session
from ..deps import get_current_user
from ..models import PurchaseOrder, PurchaseRequest, User, ROLE_EMPLOYEE, ROLE_DEPT_MANAGER

router = APIRouter(prefix="/export", tags=["export"])


def _csv_response(filename: str, rows: list[list[str]], headers: list[str]) -> StreamingResponse:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(headers)
    for row in rows:
        writer.writerow(row)
    buf.seek(0)

    def generate():
        yield buf.getvalue()

    return StreamingResponse(generate(), media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@router.get("/requests.csv")
def export_requests(status: str | None = None, current_user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    q = session.query(PurchaseRequest)
    if current_user.role == "employee":
        q = q.filter(PurchaseRequest.requester_user_id == current_user.id)
    elif current_user.role == "dept_manager":
        q = q.filter(PurchaseRequest.department_id == current_user.department_id)
    if status is not None:
        q = q.filter(PurchaseRequest.status == status)
    rows = []
    for r in q.order_by(PurchaseRequest.created_at.desc()).all():
        rows.append([r.request_number, r.title, r.status, f"{r.subtotal_paise/100:.2f}", f"{r.tax_paise/100:.2f}", f"{r.total_paise/100:.2f}", r.currency, r.submitted_at.isoformat() if r.submitted_at else "", r.created_at.isoformat()])
    return _csv_response(f"requests-{datetime.now(timezone.utc).strftime('%Y%m%d')}.csv", rows, ["request_number", "title", "status", "subtotal_inr", "tax_inr", "total_inr", "currency", "submitted_at", "created_at"])


@router.get("/purchase-orders.csv")
def export_purchase_orders(current_user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    # Scope by the source request's owner/department — employees must not see other people's POs
    q = session.query(PurchaseOrder).join(PurchaseRequest, PurchaseOrder.request_id == PurchaseRequest.id)
    if current_user.role == ROLE_EMPLOYEE:
        q = q.filter(PurchaseRequest.requester_user_id == current_user.id)
    elif current_user.role == ROLE_DEPT_MANAGER:
        q = q.filter(PurchaseRequest.department_id == current_user.department_id)
    rows = []
    for po in q.order_by(PurchaseOrder.created_at.desc()).all():
        rows.append([po.po_number, str(po.vendor_id), po.status, f"{po.subtotal_paise/100:.2f}", f"{po.tax_paise/100:.2f}", f"{po.total_paise/100:.2f}", po.created_at.isoformat(), po.fulfilled_at.isoformat() if po.fulfilled_at else ""])
    return _csv_response(f"purchase-orders-{datetime.now(timezone.utc).strftime('%Y%m%d')}.csv", rows, ["po_number", "vendor_id", "status", "subtotal_inr", "tax_inr", "total_inr", "created_at", "fulfilled_at"])


@router.get("/audit.csv")
def export_audit(current_user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    from ..models import AuditLog
    q = session.query(AuditLog)
    if current_user.role == "employee":
        q = q.filter(AuditLog.actor_user_id == current_user.id)
    rows = []
    for a in q.order_by(AuditLog.created_at.desc()).limit(1000).all():
        rows.append([a.entity_type, str(a.entity_id or ""), a.action, str(a.actor_user_id or ""), a.created_at.isoformat()])
    return _csv_response(f"audit-{datetime.now(timezone.utc).strftime('%Y%m%d')}.csv", rows, ["entity_type", "entity_id", "action", "actor_user_id", "created_at"])

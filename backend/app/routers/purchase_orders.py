"""Purchase order endpoints — creation from approved requests, fulfillment."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..database import get_session, write_transaction
from ..deps import get_current_user, require_roles
from ..exceptions import NotFoundError, ValidationError, WorkflowTransitionError, ConflictError
from ..models import (
    PO_CREATED, PO_FULFILLED, REQUEST_FULLY_APPROVED, ROLE_ADMIN, ROLE_PROCUREMENT_OFFICER,
    Department, PurchaseOrder, PurchaseRequest, POLine, User, Vendor,
)
from ..schemas import MessageResponse, POCreateIn, PurchaseOrderOut
from ..services.audit_service import log_action
from ..services.budget_service import commit_reservation, actualize_commitment
from ..services.workflow_service import mark_fulfilled, require_status

router = APIRouter(prefix="/purchase-orders", tags=["purchase-orders"])

WRITE_ROLES = {ROLE_ADMIN, ROLE_PROCUREMENT_OFFICER}


def _next_po_number(tx: Session) -> str:
    year = datetime.now(timezone.utc).year
    pattern = f"PO-{year}-%"
    last = tx.query(PurchaseOrder.po_number).filter(PurchaseOrder.po_number.like(pattern)).order_by(PurchaseOrder.po_number.desc()).first()
    if last is None:
        seq = 1
    else:
        try:
            seq = int(last[0].rsplit("-", 1)[1]) + 1
        except ValueError:
            seq = 1
    return f"PO-{year}-{seq:06d}"


@router.post("", status_code=201)
def create_purchase_order(body: POCreateIn, current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_PROCUREMENT_OFFICER)), session: Session = Depends(get_session)):
    with write_transaction() as tx:
        req = tx.get(PurchaseRequest, body.request_id)
        if req is None:
            raise NotFoundError("purchase request", body.request_id)
        require_status(req, {REQUEST_FULLY_APPROVED}, "convert to purchase order")
        vendor = tx.get(Vendor, body.vendor_id)
        if vendor is None:
            raise NotFoundError("vendor", body.vendor_id)
        if vendor.status != "active":
            raise ValidationError("Cannot create a PO for an inactive vendor")
        # Duplicate PO prevention (hard guard via unique constraint + explicit check)
        existing_po = tx.query(PurchaseOrder).filter(PurchaseOrder.request_id == req.id).first()
        if existing_po is not None:
            raise ConflictError(f"A purchase order already exists for request {req.request_number}", {"existing_po_id": existing_po.id, "existing_po_number": existing_po.po_number})
        dept = tx.get(Department, req.department_id) if req.department_id else None
        if dept is None:
            raise ValidationError("Request has no department assigned — cannot commit budget")
        # Convert reserved -> committed atomically with PO creation
        commit_reservation(dept, req.total_paise)
        po = PurchaseOrder(
            po_number=_next_po_number(tx),
            request_id=req.id,
            vendor_id=vendor.id,
            procurement_officer_user_id=current_user.id,
            subtotal_paise=req.subtotal_paise,
            tax_paise=req.tax_paise,
            total_paise=req.total_paise,
            status=PO_CREATED,
        )
        tx.add(po)
        tx.flush()
        for i, li in enumerate(req.line_items):
            tx.add(POLine(po_id=po.id, description=li.item_name, quantity=li.quantity, unit_price_paise=li.unit_price_paise, line_total_paise=li.line_total_paise, sort_order=i))
        log_action(tx, current_user.id, "purchase_order", "create", po.id, {"po_number": po.po_number, "request_id": req.id, "vendor_id": vendor.id, "total_paise": req.total_paise})
        created_id = po.id
    return PurchaseOrderOut.model_validate(session.get(PurchaseOrder, created_id))


@router.get("")
def list_purchase_orders(status: str | None = Query(default=None), vendor_id: int | None = Query(default=None), limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0), current_user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    q = session.query(PurchaseOrder)
    if status is not None:
        q = q.filter(PurchaseOrder.status == status)
    if vendor_id is not None:
        q = q.filter(PurchaseOrder.vendor_id == vendor_id)
    total = q.count()
    items = q.order_by(PurchaseOrder.created_at.desc()).offset(offset).limit(limit).all()
    return {"items": [PurchaseOrderOut.model_validate(p) for p in items], "total": total, "limit": limit, "offset": offset}


@router.get("/{po_id}")
def get_purchase_order(po_id: int, current_user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    po = session.get(PurchaseOrder, po_id)
    if po is None:
        raise NotFoundError("purchase order", po_id)
    return PurchaseOrderOut.model_validate(po)


@router.post("/{po_id}/fulfill")
def fulfill_purchase_order(po_id: int, current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_PROCUREMENT_OFFICER)), session: Session = Depends(get_session)):
    with write_transaction() as tx:
        po = tx.get(PurchaseOrder, po_id)
        if po is None:
            raise NotFoundError("purchase order", po_id)
        if po.status != PO_CREATED:
            raise WorkflowTransitionError(f"Cannot fulfill a PO in status '{po.status}' (allowed: ['created'])")
        req = tx.get(PurchaseRequest, po.request_id)
        dept = tx.get(Department, req.department_id) if req and req.department_id else None
        if dept is None:
            raise ValidationError("Request has no department assigned — cannot actualize budget")
        # Convert committed -> actual atomically with fulfillment
        actualize_commitment(dept, po.total_paise)
        po.status = PO_FULFILLED
        po.fulfilled_at = datetime.now(timezone.utc)
        if req is not None:
            mark_fulfilled(req)
        log_action(tx, current_user.id, "purchase_order", "fulfill", po.id, {"po_number": po.po_number, "total_paise": po.total_paise})
        tx.flush()
    return PurchaseOrderOut.model_validate(session.get(PurchaseOrder, po_id))

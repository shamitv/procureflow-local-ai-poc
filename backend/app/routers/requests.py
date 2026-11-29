"""Purchase request endpoints — CRUD, submit (budget reservation), cancel."""
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_EVEN

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_session, write_transaction
from ..deps import get_current_user, get_client_ip
from ..exceptions import NotFoundError, ForbiddenError, ValidationError
from ..models import (
    REQUEST_CANCELLED, REQUEST_DRAFT, REQUEST_SUBMITTED, Department, PurchaseRequest,
    RequestLineItem, User, ROLE_ADMIN, ROLE_DEPT_MANAGER, ROLE_EMPLOYEE,
)
from ..schemas import LineItemIn, MessageResponse, PurchaseRequestOut, RequestCreate, RequestUpdate, rupees_to_paise
from ..services.audit_service import log_action
from ..services.budget_service import reserve_funds, release_reservation
from ..services.workflow_service import cancel_request, require_status, submit_request, validate_editable

router = APIRouter(prefix="/requests", tags=["requests"])


def _next_number(tx: Session, prefix: str) -> str:
    year = datetime.now(timezone.utc).year
    pattern = f"{prefix}-{year}-%"
    last = tx.query(PurchaseRequest.request_number).filter(PurchaseRequest.request_number.like(pattern)).order_by(PurchaseRequest.request_number.desc()).first()
    if last is None:
        seq = 1
    else:
        try:
            seq = int(last[0].rsplit("-", 1)[1]) + 1
        except ValueError:
            seq = 1
    return f"{prefix}-{year}-{seq:06d}"


def _compute_totals(lines: list[LineItemIn], tax_rate: Decimal) -> tuple[int, int, int]:
    subtotal = sum(l.quantity * rupees_to_paise(l.unit_price) for l in lines)
    # Round to whole paise using banker's rounding instead of truncating
    tax = int((Decimal(subtotal) * tax_rate).quantize(Decimal("1"), rounding=ROUND_HALF_EVEN))
    return subtotal, tax, subtotal + tax


def _line_items_from(lines: list[LineItemIn]) -> list[dict]:
    out = []
    for i, l in enumerate(lines):
        unit_price_paise = rupees_to_paise(l.unit_price)
        line_total = l.quantity * unit_price_paise
        out.append({
            "item_name": l.item_name,
            "sku": l.sku,
            "quantity": l.quantity,
            "unit_price_paise": unit_price_paise,
            "line_total_paise": line_total,
            "sort_order": i,
        })
    return out


def _can_view(current_user: User, request: PurchaseRequest) -> bool:
    if current_user.role == ROLE_ADMIN:
        return True
    if current_user.role in (ROLE_DEPT_MANAGER,):
        return request.department_id == current_user.department_id or request.requester_user_id == current_user.id
    if current_user.role == ROLE_EMPLOYEE:
        return request.requester_user_id == current_user.id
    # finance approver & procurement officer see all requests
    return True


@router.post("", status_code=201)
def create_request(body: RequestCreate, current_user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    settings = get_settings()
    if current_user.department_id is None and current_user.role != ROLE_ADMIN:
        raise ValidationError("You must be assigned to a department to create purchase requests")
    # Tax rate is always derived server-side — the client cannot influence it
    tax_rate = Decimal(str(settings.tax_rate_default))
    subtotal, tax, total = _compute_totals(body.lines, tax_rate)
    line_dicts = _line_items_from(body.lines)

    with write_transaction() as tx:
        req = PurchaseRequest(
            request_number=_next_number(tx, "PR"),
            requester_user_id=current_user.id,
            department_id=current_user.department_id,
            title=body.title,
            description=body.description,
            currency="INR",
            subtotal_paise=subtotal,
            tax_rate=float(tax_rate),
            tax_paise=tax,
            total_paise=total,
            status=REQUEST_DRAFT,
        )
        tx.add(req)
        tx.flush()
        for ld in line_dicts:
            tx.add(RequestLineItem(request_id=req.id, **ld))
        log_action(tx, current_user.id, "purchase_request", "create", req.id, {"title": req.title, "total_paise": total})
        created_id = req.id
    return PurchaseRequestOut.model_validate(session.get(PurchaseRequest, created_id))


@router.get("")
def list_requests(
    status: str | None = Query(default=None),
    department_id: int | None = Query(default=None),
    requester_user_id: int | None = Query(default=None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    q = session.query(PurchaseRequest)
    if current_user.role == ROLE_EMPLOYEE:
        q = q.filter(PurchaseRequest.requester_user_id == current_user.id)
    elif current_user.role == ROLE_DEPT_MANAGER:
        q = q.filter(PurchaseRequest.department_id == current_user.department_id)
    # finance approver / procurement officer / admin see everything (with optional filters)
    if status is not None:
        q = q.filter(PurchaseRequest.status == status)
    if department_id is not None and current_user.role in (ROLE_ADMIN, "finance_approver", "procurement_officer"):
        q = q.filter(PurchaseRequest.department_id == department_id)
    if requester_user_id is not None and current_user.role in (ROLE_ADMIN, "finance_approver", "procurement_officer", ROLE_DEPT_MANAGER):
        q = q.filter(PurchaseRequest.requester_user_id == requester_user_id)
    total = q.count()
    items = q.order_by(PurchaseRequest.created_at.desc()).offset(offset).limit(limit).all()
    return {"items": [PurchaseRequestOut.model_validate(r) for r in items], "total": total, "limit": limit, "offset": offset}


@router.get("/{request_id}")
def get_request(request_id: int, current_user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    req = session.get(PurchaseRequest, request_id)
    if req is None:
        raise NotFoundError("purchase request", request_id)
    if not _can_view(current_user, req):
        raise ForbiddenError("You do not have access to this request")
    return PurchaseRequestOut.model_validate(req)


@router.patch("/{request_id}")
def update_request(request_id: int, body: RequestUpdate, current_user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    with write_transaction() as tx:
        req = tx.get(PurchaseRequest, request_id)
        if req is None:
            raise NotFoundError("purchase request", request_id)
        validate_editable(req)
        if req.requester_user_id != current_user.id and current_user.role != ROLE_ADMIN:
            raise ForbiddenError("Only the request owner (or an admin) can edit a draft")
        settings = get_settings()
        tax_rate = Decimal(str(req.tax_rate))
        new_lines = body.lines if body.lines is not None else [LineItemIn(item_name=li.item_name, sku=li.sku, quantity=li.quantity, unit_price=Decimal(li.unit_price_paise) / 100) for li in req.line_items]
        subtotal, tax, total = _compute_totals(new_lines, tax_rate)
        if body.title is not None:
            req.title = body.title.strip()
        if body.description is not None:
            req.description = body.description
        # Replace line items
        for li in list(req.line_items):
            tx.delete(li)
        for ld in _line_items_from(new_lines):
            tx.add(RequestLineItem(request_id=req.id, **ld))
        req.subtotal_paise = subtotal
        req.tax_paise = tax
        req.total_paise = total
        req.version += 1
        log_action(tx, current_user.id, "purchase_request", "update", req.id, {"total_paise": total})
        tx.flush()
    return PurchaseRequestOut.model_validate(session.get(PurchaseRequest, request_id))


@router.post("/{request_id}/submit")
def submit_request_endpoint(request_id: int, current_user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    with write_transaction() as tx:
        req = tx.get(PurchaseRequest, request_id)
        if req is None:
            raise NotFoundError("purchase request", request_id)
        require_status(req, {REQUEST_DRAFT}, "submit")
        if req.requester_user_id != current_user.id and current_user.role != ROLE_ADMIN:
            raise ForbiddenError("Only the request owner (or an admin) can submit a request")
        dept = tx.get(Department, req.department_id) if req.department_id else None
        if dept is None:
            raise ValidationError("Request has no department assigned — cannot reserve budget")
        # Reserve funds BEFORE flipping status; raises BudgetExceededError on overspend
        reserve_funds(dept, req.total_paise)
        submit_request(req)
        log_action(tx, current_user.id, "purchase_request", "submit", req.id, {"total_paise": req.total_paise, "reserved_budget_paise": dept.reserved_budget_paise})
        tx.flush()
    return PurchaseRequestOut.model_validate(session.get(PurchaseRequest, request_id))


@router.post("/{request_id}/cancel")
def cancel_request_endpoint(request_id: int, current_user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    with write_transaction() as tx:
        req = tx.get(PurchaseRequest, request_id)
        if req is None:
            raise NotFoundError("purchase request", request_id)
        require_status(req, {REQUEST_DRAFT, REQUEST_SUBMITTED}, "cancel")
        if req.requester_user_id != current_user.id and current_user.role != ROLE_ADMIN:
            raise ForbiddenError("Only the request owner (or an admin) can cancel a request")
        # Release reservation if it was submitted (reserved at submit time)
        if req.status == REQUEST_SUBMITTED:
            dept = tx.get(Department, req.department_id) if req.department_id else None
            if dept is not None:
                release_reservation(dept, req.total_paise)
        cancel_request(req)
        log_action(tx, current_user.id, "purchase_request", "cancel", req.id, {"status": "cancelled"})
        tx.flush()
    return PurchaseRequestOut.model_validate(session.get(PurchaseRequest, request_id))

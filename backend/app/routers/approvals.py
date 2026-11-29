"""Approval endpoints — manager & finance levels, rejection with reasons."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..database import get_session, write_transaction
from ..deps import get_current_user
from ..exceptions import NotFoundError, ValidationError
from ..models import (
    APPROVAL_LEVEL_FINANCE, APPROVAL_LEVEL_MANAGER, REQUEST_SUBMITTED,
    PurchaseRequest, User, ROLE_ADMIN,
)
from ..schemas import ApproveRejectIn, MessageResponse, PurchaseRequestOut, RejectIn
from ..services.audit_service import log_action
from ..services.budget_service import release_reservation
from ..services.workflow_service import (
    approve_finance, approve_manager, reject_finance, reject_manager, validate_approval_permission,
)
from ..models import Department

router = APIRouter(prefix="/requests/{request_id}", tags=["approvals"])


def _load_for_action(tx: Session, request_id: int, current_user: User) -> PurchaseRequest:
    req = tx.get(PurchaseRequest, request_id)
    if req is None:
        raise NotFoundError("purchase request", request_id)
    return req


@router.post("/approve")
def approve_at_current_level(request_id: int, body: ApproveRejectIn | None = None, current_user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    """Approve at the level currently pending for this request."""
    with write_transaction() as tx:
        req = _load_for_action(tx, request_id, current_user)
        # Determine which level is pending based on status
        from ..models import REQUEST_PENDING_FINANCE

        if req.status == REQUEST_SUBMITTED:
            level = APPROVAL_LEVEL_MANAGER
        elif req.status == REQUEST_PENDING_FINANCE:
            level = APPROVAL_LEVEL_FINANCE
        else:
            from ..exceptions import WorkflowTransitionError
            raise WorkflowTransitionError(f"Request cannot be approved in status '{req.status}'")
        validate_approval_permission(current_user, level, req)
        comment = body.comment if body else None
        approval = approve_finance(req, current_user, comment) if level == APPROVAL_LEVEL_FINANCE else approve_manager(req, current_user, comment)
        tx.add(approval)
        log_action(tx, current_user.id, "purchase_request", f"approve_{level}", req.id, {"level": level, "comment": comment})
        tx.flush()
    return PurchaseRequestOut.model_validate(session.get(PurchaseRequest, request_id))


@router.post("/reject")
def reject_at_current_level(request_id: int, body: RejectIn, current_user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    with write_transaction() as tx:
        req = _load_for_action(tx, request_id, current_user)
        from ..models import REQUEST_PENDING_FINANCE

        if req.status == REQUEST_SUBMITTED:
            level = APPROVAL_LEVEL_MANAGER
        elif req.status == REQUEST_PENDING_FINANCE:
            level = APPROVAL_LEVEL_FINANCE
        else:
            from ..exceptions import WorkflowTransitionError
            raise WorkflowTransitionError(f"Request cannot be rejected in status '{req.status}'")
        validate_approval_permission(current_user, level, req)
        approval = reject_finance(req, current_user, body.reason) if level == APPROVAL_LEVEL_FINANCE else reject_manager(req, current_user, body.reason)
        tx.add(approval)
        # Release the budget reservation on rejection
        dept = tx.get(Department, req.department_id) if req.department_id else None
        if dept is not None:
            release_reservation(dept, req.total_paise)
        log_action(tx, current_user.id, "purchase_request", f"reject_{level}", req.id, {"level": level, "reason": body.reason})
        tx.flush()
    return PurchaseRequestOut.model_validate(session.get(PurchaseRequest, request_id))


@router.get("/approvals")
def list_approvals(request_id: int, current_user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    req = session.get(PurchaseRequest, request_id)
    if req is None:
        raise NotFoundError("purchase request", request_id)
    from .requests import _can_view
    if not _can_view(current_user, req):
        from ..exceptions import ForbiddenError
        raise ForbiddenError("You do not have access to this request")
    return [
        {
            "id": a.id,
            "request_id": a.request_id,
            "approver_user_id": a.approver_user_id,
            "level": a.level,
            "action": a.action,
            "comment": a.comment,
            "created_at": a.created_at,
        }
        for a in req.approvals
    ]

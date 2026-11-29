"""Workflow state machine for purchase requests and approvals.

States: draft -> submitted -> [pending_finance] -> fully_approved -> fulfilled
        draft/submitted -> rejected | cancelled (terminal states)
Transitions are enforced here only; routers never mutate status directly.
"""
from datetime import datetime, timezone

from ..config import get_settings
from ..exceptions import WorkflowTransitionError, SelfApprovalError, ForbiddenError
from ..models import (
    APPROVAL_ACTION_APPROVE, APPROVAL_ACTION_REJECT,
    APPROVAL_LEVEL_FINANCE, APPROVAL_LEVEL_MANAGER,
    REQUEST_CANCELLED, REQUEST_DRAFT, REQUEST_FULLY_APPROVED, REQUEST_PENDING_FINANCE,
    REQUEST_REJECTED, REQUEST_SUBMITTED, REQUEST_FULFILLED,
    Approval, PurchaseRequest, User,
)

TERMINAL_STATUSES = {REQUEST_REJECTED, REQUEST_CANCELLED, REQUEST_FULFILLED}
EDITABLE_STATUSES = {REQUEST_DRAFT}


def requires_finance(request: PurchaseRequest) -> bool:
    settings = get_settings()
    return request.total_paise > settings.approval_threshold_paise


def require_status(request: PurchaseRequest, allowed: set[str], action: str) -> None:
    if request.status not in allowed:
        raise WorkflowTransitionError(
            f"Cannot {action} a request in status '{request.status}' (allowed: {sorted(allowed)})",
            {"current_status": request.status, "allowed_statuses": sorted(allowed)},
        )


def validate_editable(request: PurchaseRequest) -> None:
    if request.status not in EDITABLE_STATUSES:
        raise WorkflowTransitionError(f"Only draft requests can be edited (current: {request.status})")


def submit_request(request: PurchaseRequest) -> None:
    """submitted transition — caller must reserve budget first and set submitted_at."""
    require_status(request, {REQUEST_DRAFT}, "submit")
    request.status = REQUEST_SUBMITTED
    request.submitted_at = datetime.now(timezone.utc)
    request.version += 1


def cancel_request(request: PurchaseRequest) -> None:
    require_status(request, {REQUEST_DRAFT, REQUEST_SUBMITTED}, "cancel")
    request.status = REQUEST_CANCELLED
    request.version += 1


def approve_manager(request: PurchaseRequest, approver: User, comment: str | None = None) -> Approval:
    require_status(request, {REQUEST_SUBMITTED}, "approve at manager level")
    _check_not_self(request, approver)
    approval = Approval(request_id=request.id, approver_user_id=approver.id, level=APPROVAL_LEVEL_MANAGER, action=APPROVAL_ACTION_APPROVE, comment=comment)
    if requires_finance(request):
        request.status = REQUEST_PENDING_FINANCE
    else:
        request.status = REQUEST_FULLY_APPROVED
    request.version += 1
    return approval


def reject_manager(request: PurchaseRequest, approver: User, reason: str, comment: str | None = None) -> Approval:
    require_status(request, {REQUEST_SUBMITTED}, "reject at manager level")
    _check_not_self(request, approver)
    approval = Approval(request_id=request.id, approver_user_id=approver.id, level=APPROVAL_LEVEL_MANAGER, action=APPROVAL_ACTION_REJECT, comment=reason or comment)
    request.status = REQUEST_REJECTED
    request.rejection_reason = reason
    request.version += 1
    return approval


def approve_finance(request: PurchaseRequest, approver: User, comment: str | None = None) -> Approval:
    require_status(request, {REQUEST_PENDING_FINANCE}, "approve at finance level")
    _check_not_self(request, approver)
    if not requires_finance(request):
        raise WorkflowTransitionError("Finance approval is only required for requests above the threshold")
    approval = Approval(request_id=request.id, approver_user_id=approver.id, level=APPROVAL_LEVEL_FINANCE, action=APPROVAL_ACTION_APPROVE, comment=comment)
    request.status = REQUEST_FULLY_APPROVED
    request.version += 1
    return approval


def reject_finance(request: PurchaseRequest, approver: User, reason: str) -> Approval:
    require_status(request, {REQUEST_PENDING_FINANCE}, "reject at finance level")
    _check_not_self(request, approver)
    approval = Approval(request_id=request.id, approver_user_id=approver.id, level=APPROVAL_LEVEL_FINANCE, action=APPROVAL_ACTION_REJECT, comment=reason)
    request.status = REQUEST_REJECTED
    request.rejection_reason = reason
    request.version += 1
    return approval


def mark_fulfilled(request: PurchaseRequest) -> None:
    require_status(request, {REQUEST_FULLY_APPROVED}, "mark as fulfilled")
    request.status = REQUEST_FULFILLED
    request.version += 1


def _check_not_self(request: PurchaseRequest, approver: User) -> None:
    if request.requester_user_id == approver.id:
        raise SelfApprovalError()


def can_approve_at_level(approver: User, level: str, request: PurchaseRequest) -> bool:
    """Role check for an approval attempt (manager vs finance)."""
    from ..models import ROLE_ADMIN, ROLE_DEPT_MANAGER, ROLE_FINANCE_APPROVER

    if approver.role == ROLE_ADMIN:
        return True
    if level == APPROVAL_LEVEL_MANAGER and approver.role == ROLE_DEPT_MANAGER:
        # Manager must belong to the same department as the request
        return approver.department_id == request.department_id
    if level == APPROVAL_LEVEL_FINANCE and approver.role == ROLE_FINANCE_APPROVER:
        return True
    return False


def validate_approval_permission(approver: User, level: str, request: PurchaseRequest) -> None:
    if not can_approve_at_level(approver, level, request):
        raise ForbiddenError(f"Your role cannot approve at {level} level for this request", code="not_authorized_for_level")

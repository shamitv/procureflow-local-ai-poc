"""Audit trail endpoints — role-scoped visibility."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..database import get_session
from ..deps import get_current_user
from ..models import ROLE_DEPT_MANAGER, ROLE_EMPLOYEE, AuditLog, User

router = APIRouter(prefix="/audit-logs", tags=["audit"])


@router.get("")
def list_audit_logs(
    entity_type: str | None = None,
    entity_id: int | None = None,
    actor_user_id: int | None = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    q = session.query(AuditLog)
    # Role scoping: employees only see their own actions; everyone else sees all (internal staff with visibility into business data)
    if current_user.role == ROLE_EMPLOYEE:
        q = q.filter(AuditLog.actor_user_id == current_user.id)
    if entity_type is not None:
        q = q.filter(AuditLog.entity_type == entity_type)
    if entity_id is not None:
        q = q.filter(AuditLog.entity_id == entity_id)
    if actor_user_id is not None and current_user.role not in (ROLE_EMPLOYEE, ROLE_DEPT_MANAGER):
        q = q.filter(AuditLog.actor_user_id == actor_user_id)
    total = q.count()
    items = q.order_by(AuditLog.created_at.desc()).offset(offset).limit(limit).all()
    return {"items": [{
        "id": a.id,
        "actor_user_id": a.actor_user_id,
        "entity_type": a.entity_type,
        "entity_id": a.entity_id,
        "action": a.action,
        "details": a.details,
        "ip_address": a.ip_address,
        "created_at": a.created_at,
    } for a in items], "total": total, "limit": limit, "offset": offset}

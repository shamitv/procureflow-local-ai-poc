"""Department endpoints (read for all roles; admin-only writes)."""
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..database import get_session, write_transaction
from ..deps import get_current_user, require_roles
from ..exceptions import NotFoundError, ValidationError
from ..models import ROLE_ADMIN, Department, User
from ..schemas import DepartmentOut
from ..services.budget_service import utilization_pct
from ..services.audit_service import log_action

router = APIRouter(prefix="/departments", tags=["departments"])


def _dept_out(d: Department) -> dict:
    return {
        "id": d.id,
        "code": d.code,
        "name": d.name,
        "allocated_budget_paise": d.allocated_budget_paise,
        "reserved_budget_paise": d.reserved_budget_paise,
        "committed_budget_paise": d.committed_budget_paise,
        "actual_budget_paise": d.actual_budget_paise,
        "available_budget_paise": d.available_budget_paise,
        "utilization_pct": utilization_pct(d),
        "version": d.version,
        "created_at": d.created_at,
    }


@router.get("")
def list_departments(limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0), current_user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    q = session.query(Department)
    total = q.count()
    items = q.order_by(Department.name).offset(offset).limit(limit).all()
    return {"items": [_dept_out(d) for d in items], "total": total, "limit": limit, "offset": offset}


@router.get("/{department_id}")
def get_department(department_id: int, current_user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    dept = session.get(Department, department_id)
    if dept is None:
        raise NotFoundError("department", department_id)
    return _dept_out(dept)


class DepartmentCreateIn(BaseModel):
    code: str = Field(min_length=1, max_length=20)
    name: str = Field(min_length=1, max_length=200)
    allocated_budget_paise: int = Field(ge=0)


class DepartmentUpdateIn(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    allocated_budget_paise: int | None = Field(default=None, ge=0)


@router.post("", status_code=201)
def create_department(body: DepartmentCreateIn, current_user: User = Depends(require_roles(ROLE_ADMIN)), session: Session = Depends(get_session)):
    with write_transaction() as tx:
        existing = tx.query(Department).filter(Department.code == body.code.upper().strip()).first()
        if existing is not None:
            raise ValidationError("A department with this code already exists", {"field": "code"})
        dept = Department(code=body.code.upper().strip(), name=body.name.strip(), allocated_budget_paise=body.allocated_budget_paise)
        tx.add(dept)
        tx.flush()
        log_action(tx, current_user.id, "department", "create", dept.id, {"code": dept.code, "name": dept.name})
        created_id = dept.id
    return _dept_out(session.get(Department, created_id))


@router.patch("/{department_id}")
def update_department(department_id: int, body: DepartmentUpdateIn, current_user: User = Depends(require_roles(ROLE_ADMIN)), session: Session = Depends(get_session)):
    with write_transaction() as tx:
        dept = tx.get(Department, department_id)
        if dept is None:
            raise NotFoundError("department", department_id)
        changed = {}
        if body.name is not None and body.name.strip() != dept.name:
            dept.name = body.name.strip(); changed["name"] = dept.name
        if body.allocated_budget_paise is not None:
            used = dept.reserved_budget_paise + dept.committed_budget_paise + dept.actual_budget_paise
            if body.allocated_budget_paise < used:
                raise ValidationError(
                    f"Cannot reduce allocated budget below committed usage ({used/100:.2f} INR already reserved/committed/actual)",
                    {"minimum_allowed_paise": used},
                )
            dept.allocated_budget_paise = body.allocated_budget_paise
            changed["allocated_budget_paise"] = body.allocated_budget_paise
        if changed:
            dept.version += 1
            log_action(tx, current_user.id, "department", "update", dept.id, changed)
        tx.flush()
    return _dept_out(session.get(Department, department_id))

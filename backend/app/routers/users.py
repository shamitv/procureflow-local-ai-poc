"""User management endpoints (admin-only writes; role-scoped reads)."""
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..database import get_session, write_transaction
from ..deps import get_current_user, require_roles
from ..exceptions import NotFoundError, ValidationError
from ..models import ROLE_ADMIN, User
from ..schemas import MessageResponse, UserOut
from ..security import hash_password
from ..services.audit_service import log_action

router = APIRouter(prefix="/users", tags=["users"])


class UserCreateIn(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    full_name: str = Field(min_length=1, max_length=200)
    password: str = Field(min_length=8, max_length=200)
    role: str
    department_id: int | None = None


class UserUpdateIn(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=200)
    role: str | None = None
    department_id: int | None = None
    is_active: bool | None = None


@router.get("")
def list_users(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    department_id: int | None = None,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    q = session.query(User)
    if current_user.role != ROLE_ADMIN:
        # Non-admins only see users in their own department (or self if no dept)
        if current_user.department_id is not None:
            q = q.filter(User.department_id == current_user.department_id)
        else:
            q = q.filter(User.id == current_user.id)
    if department_id is not None and current_user.role == ROLE_ADMIN:
        q = q.filter(User.department_id == department_id)
    total = q.count()
    items = q.order_by(User.full_name).offset(offset).limit(limit).all()
    return {"items": [UserOut.model_validate(u) for u in items], "total": total, "limit": limit, "offset": offset}


@router.post("", status_code=201)
def create_user(body: UserCreateIn, current_user: User = Depends(require_roles(ROLE_ADMIN)), session: Session = Depends(get_session)):
    from ..models import VALID_ROLES

    email = body.email.lower().strip()
    if body.role not in VALID_ROLES:
        raise ValidationError(f"Invalid role '{body.role}'", {"valid_roles": sorted(VALID_ROLES)})
    with write_transaction() as tx:
        existing = tx.query(User).filter(User.email == email).first()
        if existing is not None:
            raise ValidationError("A user with this email already exists", {"field": "email"})
        new_user = User(email=email, full_name=body.full_name.strip(), password_hash=hash_password(body.password), role=body.role, department_id=body.department_id, is_active=True)
        tx.add(new_user)
        tx.flush()
        log_action(tx, current_user.id, "user", "create", new_user.id, {"email": email, "role": body.role})
        created_id = new_user.id
    return UserOut.model_validate(session.get(User, created_id))


@router.patch("/{user_id}")
def update_user(user_id: int, body: UserUpdateIn, current_user: User = Depends(require_roles(ROLE_ADMIN)), session: Session = Depends(get_session)):
    from ..models import VALID_ROLES

    with write_transaction() as tx:
        fresh = tx.get(User, user_id)
        if fresh is None:
            raise NotFoundError("user", user_id)
        changed = {}
        if body.full_name is not None and body.full_name.strip() != fresh.full_name:
            fresh.full_name = body.full_name.strip(); changed["full_name"] = fresh.full_name
        if body.role is not None:
            if body.role not in VALID_ROLES:
                raise ValidationError(f"Invalid role '{body.role}'")
            if body.role != fresh.role:
                fresh.role = body.role; changed["role"] = body.role
        if body.department_id is not None and body.department_id != fresh.department_id:
            fresh.department_id = body.department_id; changed["department_id"] = body.department_id
        if body.is_active is not None and bool(body.is_active) != bool(fresh.is_active):
            # Prevent self-deactivation lockout
            if fresh.id == current_user.id and not body.is_active:
                raise ValidationError("You cannot deactivate your own account")
            fresh.is_active = 1 if body.is_active else 0
            changed["is_active"] = body.is_active
        if changed:
            log_action(tx, current_user.id, "user", "update", fresh.id, changed)
        tx.flush()
    return UserOut.model_validate(session.get(User, user_id))

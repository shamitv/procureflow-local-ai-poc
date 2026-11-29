"""FastAPI dependencies: authentication, role guards, pagination."""
from typing import Any, Callable, Generator

import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .database import get_session
from .exceptions import ForbiddenError, UnauthorizedError
from .models import (
    ROLE_ADMIN, ROLE_DEPT_MANAGER, ROLE_EMPLOYEE, ROLE_FINANCE_APPROVER,
    ROLE_PROCUREMENT_OFFICER, User,
)
from .security import decode_token

bearer = HTTPBearer(auto_error=False)

ROLES_ALL = {ROLE_EMPLOYEE, ROLE_DEPT_MANAGER, ROLE_FINANCE_APPROVER, ROLE_PROCUREMENT_OFFICER, ROLE_ADMIN}


def get_current_user(request: Request, credentials: HTTPAuthorizationCredentials | None = Depends(bearer), session: Session = Depends(get_session)) -> User:
    if credentials is None or not credentials.credentials:
        raise UnauthorizedError()
    try:
        payload = decode_token(credentials.credentials)
        user_id = int(payload["sub"])
    except (jwt.InvalidTokenError, KeyError, ValueError):
        raise UnauthorizedError("Invalid or expired token")
    user = session.get(User, user_id)
    if user is None or not bool(user.is_active):
        raise UnauthorizedError("User account is inactive or no longer exists")
    return user


def require_roles(*allowed: str) -> Callable:
    def dependency(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed:
            raise ForbiddenError(f"Role '{current_user.role}' cannot access this resource (requires one of: {sorted(allowed)})")
        return current_user

    return dependency


def get_client_ip(request: Request) -> str | None:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else None

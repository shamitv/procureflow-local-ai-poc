"""FastAPI dependencies: authentication, role guards, client IP helper."""
from typing import Any, Callable, Generator

import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .config import get_settings
from .database import get_session
from .exceptions import ForbiddenError, UnauthorizedError
from .models import (
    ROLE_ADMIN, ROLE_DEPT_MANAGER, ROLE_EMPLOYEE, ROLE_FINANCE_APPROVER,
    ROLE_PROCUREMENT_OFFICER, User,
)
from .security import decode_token

bearer = HTTPBearer(auto_error=False)

ROLES_ALL = {ROLE_EMPLOYEE, ROLE_DEPT_MANAGER, ROLE_FINANCE_APPROVER, ROLE_PROCUREMENT_OFFICER, ROLE_ADMIN}

AUTH_COOKIE_NAME = "procureflow_token"


def _extract_token(request: Request, credentials: HTTPAuthorizationCredentials | None) -> str | None:
    # An explicit Bearer header always wins (API clients); otherwise fall back to the
    # httpOnly session cookie set by /auth/login. This keeps a stale browser cookie from
    # silently overriding an explicitly-supplied token.
    if credentials is not None and credentials.credentials:
        return credentials.credentials
    return request.cookies.get(AUTH_COOKIE_NAME)


def get_current_user(request: Request, credentials: HTTPAuthorizationCredentials | None = Depends(bearer), session: Session = Depends(get_session)) -> User:
    token = _extract_token(request, credentials)
    if not token:
        raise UnauthorizedError()
    try:
        payload = decode_token(token)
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
            # Do not leak which roles are required — the caller already lacks permission
            raise ForbiddenError("You do not have permission to perform this action")
        return current_user

    return dependency


def get_client_ip(request: Request) -> str | None:
    """Return the client IP for audit logging. Only honor X-Forwarded-For when explicitly
    configured behind a trusted proxy; otherwise use the direct peer address so clients
    cannot spoof their origin by sending arbitrary headers."""
    settings = get_settings()
    if settings.trust_x_forwarded_for:
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return request.client.host if request.client else None

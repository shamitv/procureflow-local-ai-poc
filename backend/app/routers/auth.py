"""Authentication endpoints."""
from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_session
from ..deps import AUTH_COOKIE_NAME, get_current_user, get_client_ip
from ..exceptions import RateLimitError, UnauthorizedError
from ..models import User
from ..rate_limit import FixedWindowRateLimiter
from ..schemas import LoginRequest, MessageResponse, TokenResponse, UserOut
from ..security import create_token, dummy_verify, verify_password
from ..services.audit_service import log_action

router = APIRouter(prefix="/auth", tags=["auth"])

# Module-level fixed-window limiter for the login endpoint (single-process app).
login_rate_limiter = FixedWindowRateLimiter(max_attempts=10, window_seconds=60.0)


def _set_auth_cookie(response: Response, token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key=AUTH_COOKIE_NAME,
        value=token,
        max_age=settings.jwt_expire_hours * 3600,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, request: Request, response: Response, session: Session = Depends(get_session)):
    settings = get_settings()
    client_host = request.client.host if request.client else "unknown"
    # Keep the singleton limiter in sync with the configured limit
    global login_rate_limiter
    if login_rate_limiter.max_attempts != settings.login_rate_limit_per_minute:
        login_rate_limiter = FixedWindowRateLimiter(max_attempts=settings.login_rate_limit_per_minute, window_seconds=60.0)
    # Only failed attempts consume budget — legitimate repeated logins are unaffected
    if login_rate_limiter.is_blocked(client_host):
        raise RateLimitError()

    user = session.query(User).filter(User.email == body.email.lower().strip()).first()
    if user is None or not bool(user.is_active):
        # Constant-time path: run the same bcrypt verification as a wrong password would
        dummy_verify(body.password)
        login_rate_limiter.record_failure(client_host)
        raise UnauthorizedError("Invalid email or password")
    if not verify_password(body.password, user.password_hash):
        login_rate_limiter.record_failure(client_host)
        raise UnauthorizedError("Invalid email or password")

    token = create_token(user.id)
    _set_auth_cookie(response, token)
    # Audit in a short standalone transaction (not tied to the request lifecycle)
    from ..database import write_transaction
    with write_transaction() as audit_session:
        log_action(audit_session, user.id, "user", "login", user.id, {"email": user.email}, get_client_ip(request))
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@router.post("/logout", response_model=MessageResponse)
def logout(response: Response, current_user: User = Depends(get_current_user)):
    # JWT is stateless — server-side nothing to revoke; clear the browser cookie instead.
    response.delete_cookie(AUTH_COOKIE_NAME, path="/")
    return MessageResponse(message="Logged out")


@router.get("/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user)):
    return current_user

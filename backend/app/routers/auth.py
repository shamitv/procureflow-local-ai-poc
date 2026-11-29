"""Authentication endpoints."""
from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from ..database import get_session
from ..deps import get_current_user, get_client_ip
from ..exceptions import UnauthorizedError
from ..models import User
from ..schemas import LoginRequest, MessageResponse, TokenResponse, UserOut
from ..security import create_token, verify_password
from ..services.audit_service import log_action

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, request: Request, session: Session = Depends(get_session)):
    user = session.query(User).filter(User.email == body.email.lower().strip()).first()
    if user is None or not bool(user.is_active) or not verify_password(body.password, user.password_hash):
        raise UnauthorizedError("Invalid email or password")
    token = create_token(user.id, user.role, user.department_id)
    # Audit in a short standalone transaction (not tied to the request lifecycle)
    from ..database import write_transaction
    with write_transaction() as audit_session:
        log_action(audit_session, user.id, "user", "login", user.id, {"email": user.email}, get_client_ip(request))
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@router.post("/logout", response_model=MessageResponse)
def logout(current_user: User = Depends(get_current_user)):
    # JWT is stateless — client discards the token. Server-side nothing to revoke.
    return MessageResponse(message="Logged out")


@router.get("/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user)):
    return current_user

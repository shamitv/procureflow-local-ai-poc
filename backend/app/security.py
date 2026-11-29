"""Authentication: bcrypt password hashing + JWT issue/verify."""
import bcrypt
import jwt
from datetime import datetime, timedelta, timezone

from .config import get_settings

ALGORITHM = "HS256"

# Process-level dummy hash used to equalize timing when a login attempt targets an
# unknown/inactive account — keeps response times uniform so accounts cannot be
# enumerated by measuring how long verification takes.
_DUMMY_HASH: str | None = None


def _get_dummy_hash() -> str:
    global _DUMMY_HASH
    if _DUMMY_HASH is None:
        _DUMMY_HASH = bcrypt.hashpw(b"not-a-real-password", bcrypt.gensalt()).decode("utf-8")
    return _DUMMY_HASH


def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
    except ValueError:
        return False


def dummy_verify(plain: str) -> None:
    """Run a real bcrypt verification against the process-level dummy hash so that
    unknown-account login attempts take the same time as wrong-password attempts."""
    verify_password(plain, _get_dummy_hash())


def create_token(user_id: int) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + timedelta(hours=settings.jwt_expire_hours),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=ALGORITHM)


def decode_token(token: str) -> dict:
    """Decode and validate a JWT. Raises jwt.InvalidTokenError on failure."""
    settings = get_settings()
    return jwt.decode(token, settings.jwt_secret, algorithms=[ALGORITHM])

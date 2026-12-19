from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash

from app.core.config import settings
from app.core.exceptions import NotAuthenticatedError

ALGORITHM = "HS256"

_hasher = PasswordHash.recommended()  # Argon2id

# Used to burn the same CPU time when the email doesn't exist,
# so response time doesn't reveal which emails are registered.
DUMMY_HASH = _hasher.hash("not-a-real-password")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _hasher.verify(password, password_hash)
    except Exception:
        return False


def create_access_token(admin_id: int, role: str) -> str:
    now = datetime.now(timezone.utc)

    payload = {
        "sub": str(admin_id),  # JWT spec: subject must be a string
        "role": role,
        "iat": now,
        "exp": now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    }

    return jwt.encode(payload, settings.SECRET_KEY, algorithm=ALGORITHM)


def decode_access_token(token: str) -> int:
    """Returns the admin id or raises NotAuthenticatedError."""
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[ALGORITHM],
            options={"require": ["exp", "sub"]}
        )
        return int(payload["sub"])
    except (jwt.PyJWTError, ValueError, KeyError) as exc:
        raise NotAuthenticatedError("Invalid or expired token") from exc

"""
Security utilities: password hashing and JWT token management.
"""
from datetime import datetime, timedelta, timezone
from typing import Any

from jose import JWTError, jwt
from passlib.context import CryptContext

from app.core.config import settings
from app.core.exceptions import TokenExpired, TokenInvalid

# bcrypt is the gold standard for password hashing
_pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


# ── Password ──────────────────────────────────────────────────────────────────

def hash_password(plain_password: str) -> str:
    """Hash a plaintext password. Never store plaintext."""
    return _pwd_context.hash(plain_password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Return True if plain_password matches the stored hash."""
    return _pwd_context.verify(plain_password, hashed_password)


# ── JWT ───────────────────────────────────────────────────────────────────────

def create_access_token(
    subject: str | Any,
    expires_delta: timedelta | None = None,
    extra_claims: dict[str, Any] | None = None,
) -> str:
    """
    Create a signed JWT access token.

    Args:
        subject:      The token subject (typically user ID as string).
        expires_delta: Override default expiry.
        extra_claims:  Additional claims to embed (e.g. org_id, role).
    """
    now = datetime.now(timezone.utc)
    expire = now + (
        expires_delta
        or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )

    payload: dict[str, Any] = {
        "sub": str(subject),
        "iat": now,
        "exp": expire,
        "type": "access",
    }
    if extra_claims:
        payload.update(extra_claims)

    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def create_refresh_token(subject: str | Any) -> str:
    """Create a longer-lived refresh token."""
    return create_access_token(
        subject=subject,
        expires_delta=timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        extra_claims={"type": "refresh"},
    )


def decode_access_token(token: str) -> dict[str, Any]:
    """
    Decode and validate a JWT token.

    Raises:
        TokenExpired: if the token has expired.
        TokenInvalid: if the token cannot be decoded or has invalid claims.
    """
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM],
        )
    except JWTError as exc:
        msg = str(exc).lower()
        if "expired" in msg:
            raise TokenExpired() from exc
        raise TokenInvalid() from exc

    if payload.get("type") not in ("access", None):
        raise TokenInvalid(message="Token type is not 'access'.")

    return payload


def get_subject_from_token(token: str) -> str:
    """Convenience wrapper that returns the 'sub' claim."""
    payload = decode_access_token(token)
    sub = payload.get("sub")
    if not sub:
        raise TokenInvalid(message="Token missing 'sub' claim.")
    return sub

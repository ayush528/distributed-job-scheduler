"""
Auth dependencies — FastAPI dependency for extracting current user from JWT.
"""
import uuid

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AuthenticationError, TokenInvalid
from app.core.security import decode_access_token
from app.db.session import get_db
from app.users.models import User
from app.users.repository import UserRepository

_bearer = HTTPBearer(auto_error=True)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(_bearer),
    db: AsyncSession = Depends(get_db),
) -> User:
    """
    Decode the Bearer token, look up the user, and return it.
    Raises AuthenticationError if the token is invalid or the user doesn't exist.
    """
    token = credentials.credentials
    payload = decode_access_token(token)  # raises TokenExpired / TokenInvalid

    user_id_str: str | None = payload.get("sub")
    if not user_id_str:
        raise TokenInvalid()

    try:
        user_id = uuid.UUID(user_id_str)
    except ValueError:
        raise TokenInvalid()

    repo = UserRepository(db)
    user = await repo.get_by_id(user_id)
    if not user or not user.is_active:
        raise AuthenticationError(message="User not found or inactive.")

    return user


async def get_current_superuser(
    current_user: User = Depends(get_current_user),
) -> User:
    """Require the current user to be a superuser."""
    if not current_user.is_superuser:
        from app.core.exceptions import PermissionDenied
        raise PermissionDenied()
    return current_user

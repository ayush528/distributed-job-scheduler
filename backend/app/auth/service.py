"""
Auth service — register, login logic.
"""
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import DuplicateEmail, InvalidCredentials
from app.core.security import create_access_token, hash_password, verify_password
from app.users.models import User
from app.users.repository import UserRepository


class AuthService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.user_repo = UserRepository(db)

    async def register(
        self,
        email: str,
        password: str,
        full_name: str | None = None,
    ) -> User:
        existing = await self.user_repo.get_by_email(email)
        if existing:
            raise DuplicateEmail()

        hashed = hash_password(password)
        user = await self.user_repo.create(
            email=email,
            hashed_password=hashed,
            full_name=full_name,
        )
        return user

    async def login(self, email: str, password: str) -> str:
        """Returns an access token string on success."""
        user = await self.user_repo.get_by_email(email)
        if not user:
            raise InvalidCredentials()
        if not verify_password(password, user.hashed_password):
            raise InvalidCredentials()
        if not user.is_active:
            raise InvalidCredentials()

        token = create_access_token(
            subject=str(user.id),
            extra_claims={"email": user.email},
        )
        return token

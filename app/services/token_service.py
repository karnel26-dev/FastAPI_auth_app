import uuid
import hashlib
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import RefreshToken
from app.core.security import create_access_token, create_refresh_token, decode_token
from app.core.config import settings


def _hash_token(token: str) -> str:
    """Получить SHA-256 хэш токена для безопасного хранения в БД."""
    return hashlib.sha256(token.encode()).hexdigest()


class TokenService:

    @staticmethod
    async def create_token_pair(db: AsyncSession, user_id: uuid.UUID) -> tuple[str, str]:
        """Создать пару access + refresh токенов и сохранить хэш refresh в БД."""
        access_token = create_access_token({"sub": str(user_id)})
        refresh_token = create_refresh_token({"sub": str(user_id)})

        # Сохраняем хэш refresh-токена, а не сам токен
        token_hash = _hash_token(refresh_token)
        expires_at = datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)

        db_token = RefreshToken(
            user_id=user_id,
            token_hash=token_hash,
            expires_at=expires_at,
        )
        db.add(db_token)
        await db.flush()

        return access_token, refresh_token

    @staticmethod
    async def validate_refresh_token(db: AsyncSession, refresh_token: str) -> Optional[uuid.UUID]:
        """
        Проверить refresh-токен: подпись, тип и статус в БД.
        Вернуть UUID пользователя или None если токен невалидный.
        """
        payload = decode_token(refresh_token)
        if not payload or payload.get("type") != "refresh":
            return None

        token_hash = _hash_token(refresh_token)
        result = await db.execute(
            select(RefreshToken).where(
                RefreshToken.token_hash == token_hash,
                RefreshToken.revoked == False,  # noqa: E712
                RefreshToken.expires_at > datetime.now(timezone.utc),
            )
        )
        db_token = result.scalar_one_or_none()
        if not db_token:
            return None

        return uuid.UUID(payload["sub"])

    @staticmethod
    async def revoke_token(db: AsyncSession, refresh_token: str) -> bool:
        """Отозвать конкретный refresh-токен (logout текущей сессии)."""
        token_hash = _hash_token(refresh_token)
        result = await db.execute(
            select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        )
        db_token = result.scalar_one_or_none()
        if not db_token:
            return False
        db_token.revoked = True
        db_token.revoked_at = datetime.now(timezone.utc)
        await db.flush()
        return True

    @staticmethod
    async def revoke_all_user_tokens(db: AsyncSession, user_id: uuid.UUID) -> None:
        """Отозвать все активные refresh-токены пользователя (logout со всех устройств)."""
        result = await db.execute(
            select(RefreshToken).where(
                RefreshToken.user_id == user_id,
                RefreshToken.revoked == False,  # noqa: E712
            )
        )
        for token in result.scalars().all():
            token.revoked = True
            token.revoked_at = datetime.now(timezone.utc)
        await db.flush()

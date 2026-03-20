import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import User, Role, UserRole
from app.core.security import get_password_hash, verify_password
from app.schemas import UserRegister, UserUpdate


class UserService:

    @staticmethod
    async def get_by_email(db: AsyncSession, email: str) -> Optional[User]:
        """Найти пользователя по email."""
        result = await db.execute(select(User).where(User.email == email))
        return result.scalar_one_or_none()

    @staticmethod
    async def get_by_id(db: AsyncSession, user_id: uuid.UUID) -> Optional[User]:
        """Найти пользователя по UUID."""
        result = await db.execute(select(User).where(User.id == user_id))
        return result.scalar_one_or_none()

    @staticmethod
    async def get_all(db: AsyncSession, skip: int = 0, limit: int = 50) -> list[User]:
        """Получить список всех пользователей с пагинацией."""
        result = await db.execute(select(User).offset(skip).limit(limit))
        return list(result.scalars().all())

    @staticmethod
    async def create(db: AsyncSession, data: UserRegister) -> User:
        """Создать нового пользователя. Выбрасывает ValueError если email уже занят."""
        existing = await UserService.get_by_email(db, data.email)
        if existing:
            raise ValueError("Email already registered")

        user = User(
            first_name=data.first_name,
            last_name=data.last_name,
            middle_name=data.middle_name,
            email=data.email,
            hashed_password=get_password_hash(data.password),
        )
        db.add(user)
        await db.flush()
        await db.refresh(user)
        return user

    @staticmethod
    async def update(db: AsyncSession, user: User, data: UserUpdate) -> User:
        """Обновить профиль пользователя. Выбрасывает ValueError если новый email уже занят."""
        if data.first_name is not None:
            user.first_name = data.first_name
        if data.last_name is not None:
            user.last_name = data.last_name
        if data.middle_name is not None:
            user.middle_name = data.middle_name
        if data.email is not None:
            existing = await UserService.get_by_email(db, data.email)
            if existing and existing.id != user.id:
                raise ValueError("Email already in use")
            user.email = data.email
        user.updated_at = datetime.now(timezone.utc)
        await db.flush()
        await db.refresh(user)
        return user

    @staticmethod
    async def soft_delete(db: AsyncSession, user: User) -> User:
        """
        Мягкое удаление: деактивировать аккаунт, сохранив запись в БД.
        Отзывает все активные refresh-токены пользователя.
        """
        user.is_active = False
        user.updated_at = datetime.now(timezone.utc)

        # Отзываем все активные refresh-токены
        from app.models import RefreshToken
        tokens_result = await db.execute(
            select(RefreshToken).where(
                RefreshToken.user_id == user.id,
                RefreshToken.revoked == False  # noqa: E712
            )
        )
        for token in tokens_result.scalars().all():
            token.revoked = True
            token.revoked_at = datetime.now(timezone.utc)
        await db.flush()
        return user

    @staticmethod
    async def authenticate(db: AsyncSession, email: str, password: str) -> Optional[User]:
        """Проверить учётные данные. Вернуть пользователя или None."""
        user = await UserService.get_by_email(db, email)
        if not user or not user.is_active:
            return None
        if not verify_password(password, user.hashed_password):
            return None
        return user

    @staticmethod
    async def get_role_names(db: AsyncSession, user: User) -> list[str]:
        """Получить список названий ролей пользователя."""
        result = await db.execute(
            select(Role.name)
            .join(UserRole, UserRole.role_id == Role.id)
            .where(UserRole.user_id == user.id)
        )
        return list(result.scalars().all())

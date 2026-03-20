"""
Сервис авторизации — RBAC с поддержкой прямых переопределений разрешений.

Алгоритм разрешения прав:
1. Собрать все permission_id из ролей пользователя  →  множество разрешённых id
2. Собрать все записи UserPermission для пользователя:
   - effect=DENY  →  добавить в deny_set  (явный запрет ВСЕГДА приоритетнее)
   - effect=ALLOW →  добавить в allow_set (дополняет права из ролей)
3. Итоговое решение:
   - Если permission_id в deny_set  →  ЗАПРЕЩЕНО
   - Если permission_id в allow_set ИЛИ в role_allow_set  →  РАЗРЕШЕНО
   - Иначе  →  ЗАПРЕЩЕНО
4. Особый случай: действие MANAGE на ресурсе предоставляет все действия на нём.
"""

import uuid
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    User, Role, UserRole, RolePermission, Permission,
    UserPermission, PermissionEffect, Resource, ActionEnum
)


class AuthorizationService:

    @staticmethod
    async def get_user_permission_ids(db: AsyncSession, user_id: uuid.UUID) -> tuple[set, set]:
        """
        Вернуть (allowed_ids, denied_ids) — множества UUID разрешений пользователя.
        """
        # 1. Разрешения через роли
        role_perm_result = await db.execute(
            select(RolePermission.permission_id)
            .join(UserRole, UserRole.role_id == RolePermission.role_id)
            .where(UserRole.user_id == user_id)
        )
        allowed_ids: set[uuid.UUID] = set(role_perm_result.scalars().all())

        # 2. Прямые переопределения
        direct_result = await db.execute(
            select(UserPermission).where(UserPermission.user_id == user_id)
        )
        denied_ids: set[uuid.UUID] = set()
        for up in direct_result.scalars().all():
            if up.effect == PermissionEffect.DENY:
                denied_ids.add(up.permission_id)
            else:
                allowed_ids.add(up.permission_id)

        # Убираем явно запрещённые из разрешённых
        allowed_ids -= denied_ids
        return allowed_ids, denied_ids

    @staticmethod
    async def has_permission(
        db: AsyncSession,
        user_id: uuid.UUID,
        action: ActionEnum,
        resource_name: str,
    ) -> bool:
        """Проверить, может ли пользователь выполнить `action` на `resource_name`."""

        # Найти ресурс по имени
        res_result = await db.execute(
            select(Resource).where(Resource.name == resource_name)
        )
        resource = res_result.scalar_one_or_none()
        if not resource:
            return False  # неизвестный ресурс → запрещено

        # Все разрешения для этого ресурса
        perm_result = await db.execute(
            select(Permission).where(Permission.resource_id == resource.id)
        )
        all_resource_perms: list[Permission] = list(perm_result.scalars().all())

        # Найти id целевого разрешения и разрешения MANAGE
        target_perm_id: Optional[uuid.UUID] = None
        manage_perm_id: Optional[uuid.UUID] = None
        for p in all_resource_perms:
            if p.action == action:
                target_perm_id = p.id
            if p.action == ActionEnum.MANAGE:
                manage_perm_id = p.id

        if target_perm_id is None:
            return False  # такое разрешение не определено → запрещено

        allowed_ids, denied_ids = await AuthorizationService.get_user_permission_ids(db, user_id)

        # Сначала проверяем явные запреты (целевое или MANAGE)
        if target_perm_id in denied_ids:
            return False
        if manage_perm_id and manage_perm_id in denied_ids:
            return False

        # Проверяем разрешения
        if target_perm_id in allowed_ids:
            return True
        if manage_perm_id and manage_perm_id in allowed_ids:
            return True  # MANAGE работает как маска на все действия ресурса

        return False

    @staticmethod
    async def is_admin(db: AsyncSession, user_id: uuid.UUID) -> bool:
        """Проверить, имеет ли пользователь роль 'admin'."""
        result = await db.execute(
            select(UserRole)
            .join(Role, Role.id == UserRole.role_id)
            .where(UserRole.user_id == user_id, Role.name == "admin")
        )
        return result.scalar_one_or_none() is not None

    # -----------------------------------------------------------------------
    # Вспомогательные методы управления (для администратора)
    # -----------------------------------------------------------------------

    @staticmethod
    async def assign_role_to_user(db: AsyncSession, user_id: uuid.UUID, role_id: uuid.UUID) -> None:
        """Назначить роль пользователю (идемпотентно)."""
        result = await db.execute(
            select(UserRole).where(
                UserRole.user_id == user_id, UserRole.role_id == role_id
            )
        )
        if result.scalar_one_or_none():
            return  # роль уже назначена
        db.add(UserRole(user_id=user_id, role_id=role_id))
        await db.flush()

    @staticmethod
    async def remove_role_from_user(db: AsyncSession, user_id: uuid.UUID, role_id: uuid.UUID) -> None:
        """Снять роль с пользователя."""
        result = await db.execute(
            select(UserRole).where(
                UserRole.user_id == user_id, UserRole.role_id == role_id
            )
        )
        ur = result.scalar_one_or_none()
        if ur:
            await db.delete(ur)
            await db.flush()

    @staticmethod
    async def assign_permission_to_role(
        db: AsyncSession, role_id: uuid.UUID, permission_id: uuid.UUID
    ) -> None:
        """Добавить разрешение к роли (идемпотентно)."""
        result = await db.execute(
            select(RolePermission).where(
                RolePermission.role_id == role_id,
                RolePermission.permission_id == permission_id,
            )
        )
        if result.scalar_one_or_none():
            return  # разрешение уже есть у роли
        db.add(RolePermission(role_id=role_id, permission_id=permission_id))
        await db.flush()

    @staticmethod
    async def remove_permission_from_role(
        db: AsyncSession, role_id: uuid.UUID, permission_id: uuid.UUID
    ) -> None:
        """Убрать разрешение из роли."""
        result = await db.execute(
            select(RolePermission).where(
                RolePermission.role_id == role_id,
                RolePermission.permission_id == permission_id,
            )
        )
        rp = result.scalar_one_or_none()
        if rp:
            await db.delete(rp)
            await db.flush()

    @staticmethod
    async def set_direct_permission(
        db: AsyncSession,
        user_id: uuid.UUID,
        permission_id: uuid.UUID,
        effect: PermissionEffect,
        reason: Optional[str] = None,
    ) -> None:
        """Установить прямое переопределение разрешения для пользователя (allow или deny)."""
        result = await db.execute(
            select(UserPermission).where(
                UserPermission.user_id == user_id,
                UserPermission.permission_id == permission_id,
            )
        )
        up = result.scalar_one_or_none()
        if up:
            # Обновить существующую запись
            up.effect = effect
            up.reason = reason
        else:
            db.add(UserPermission(
                user_id=user_id,
                permission_id=permission_id,
                effect=effect,
                reason=reason,
            ))
        await db.flush()

    @staticmethod
    async def remove_direct_permission(
        db: AsyncSession, user_id: uuid.UUID, permission_id: uuid.UUID
    ) -> None:
        """Удалить прямое переопределение разрешения."""
        result = await db.execute(
            select(UserPermission).where(
                UserPermission.user_id == user_id,
                UserPermission.permission_id == permission_id,
            )
        )
        up = result.scalar_one_or_none()
        if up:
            await db.delete(up)
            await db.flush()

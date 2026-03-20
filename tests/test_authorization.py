"""
Tests for the AuthorizationService RBAC engine.
Covers role-based allows, manage wildcard, and explicit deny overrides.

The `seed` fixture is session-scoped; each test uses a fresh `db` session.
Direct-permission mutations are cleaned up after each relevant test.
"""
import pytest
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models import (
    ActionEnum, PermissionEffect, UserPermission,
    User, Role, UserRole, RolePermission, Permission, Resource,
)
from app.services.authorization_service import AuthorizationService

pytestmark = pytest.mark.asyncio


class TestRoleBasedAccess:
    async def test_admin_can_read_document(self, db: AsyncSession, seed):
        uid = seed["users"]["admin"]
        assert await AuthorizationService.has_permission(db, uid, ActionEnum.READ, "document")

    async def test_admin_can_create_document(self, db: AsyncSession, seed):
        """admin has MANAGE:document → wildcard covers CREATE."""
        uid = seed["users"]["admin"]
        assert await AuthorizationService.has_permission(db, uid, ActionEnum.CREATE, "document")

    async def test_admin_can_delete_document(self, db: AsyncSession, seed):
        uid = seed["users"]["admin"]
        assert await AuthorizationService.has_permission(db, uid, ActionEnum.DELETE, "document")

    async def test_viewer_can_read_document(self, db: AsyncSession, seed):
        uid = seed["users"]["viewer"]
        assert await AuthorizationService.has_permission(db, uid, ActionEnum.READ, "document")

    async def test_viewer_cannot_create_document(self, db: AsyncSession, seed):
        uid = seed["users"]["viewer"]
        assert not await AuthorizationService.has_permission(db, uid, ActionEnum.CREATE, "document")

    async def test_viewer_cannot_delete_document(self, db: AsyncSession, seed):
        uid = seed["users"]["viewer"]
        assert not await AuthorizationService.has_permission(db, uid, ActionEnum.DELETE, "document")

    async def test_plain_user_denied_everything(self, db: AsyncSession, seed):
        uid = seed["users"]["plain"]
        for action in (ActionEnum.READ, ActionEnum.CREATE, ActionEnum.DELETE):
            result = await AuthorizationService.has_permission(db, uid, action, "document")
            assert result is False, f"Expected DENY for {action}"

    async def test_unknown_resource_is_denied(self, db: AsyncSession, seed):
        uid = seed["users"]["admin"]
        assert not await AuthorizationService.has_permission(db, uid, ActionEnum.READ, "nonexistent_resource")


class TestManageWildcard:
    async def test_manage_grants_read(self, db: AsyncSession, seed):
        uid = seed["users"]["admin"]
        assert await AuthorizationService.has_permission(db, uid, ActionEnum.READ, "document")

    async def test_manage_grants_create(self, db: AsyncSession, seed):
        uid = seed["users"]["admin"]
        assert await AuthorizationService.has_permission(db, uid, ActionEnum.CREATE, "document")

    async def test_manage_grants_delete(self, db: AsyncSession, seed):
        uid = seed["users"]["admin"]
        assert await AuthorizationService.has_permission(db, uid, ActionEnum.DELETE, "document")


class TestDirectPermissionOverride:
    async def test_direct_allow_grants_access_without_role(self, db: AsyncSession, seed):
        uid   = seed["users"]["plain"]
        perm_id = seed["permissions"]["create_document"]

        await AuthorizationService.set_direct_permission(db, uid, perm_id, PermissionEffect.ALLOW)
        await db.commit()

        assert await AuthorizationService.has_permission(db, uid, ActionEnum.CREATE, "document")

        # Cleanup
        await AuthorizationService.remove_direct_permission(db, uid, perm_id)
        await db.commit()

    async def test_direct_deny_blocks_role_allow(self, db: AsyncSession, seed):
        uid     = seed["users"]["viewer"]
        perm_id = seed["permissions"]["read_document"]

        before = await AuthorizationService.has_permission(db, uid, ActionEnum.READ, "document")
        assert before is True

        await AuthorizationService.set_direct_permission(db, uid, perm_id, PermissionEffect.DENY)
        await db.commit()

        assert not await AuthorizationService.has_permission(db, uid, ActionEnum.READ, "document")

        # Cleanup
        await AuthorizationService.remove_direct_permission(db, uid, perm_id)
        await db.commit()

    async def test_remove_direct_permission_restores_role_access(self, db: AsyncSession, seed):
        uid     = seed["users"]["viewer"]
        perm_id = seed["permissions"]["read_document"]

        await AuthorizationService.set_direct_permission(db, uid, perm_id, PermissionEffect.DENY)
        await db.commit()

        assert not await AuthorizationService.has_permission(db, uid, ActionEnum.READ, "document")

        await AuthorizationService.remove_direct_permission(db, uid, perm_id)
        await db.commit()

        assert await AuthorizationService.has_permission(db, uid, ActionEnum.READ, "document")


class TestIsAdmin:
    async def test_admin_user_is_admin(self, db: AsyncSession, seed):
        assert await AuthorizationService.is_admin(db, seed["users"]["admin"])

    async def test_viewer_is_not_admin(self, db: AsyncSession, seed):
        assert not await AuthorizationService.is_admin(db, seed["users"]["viewer"])

    async def test_plain_is_not_admin(self, db: AsyncSession, seed):
        assert not await AuthorizationService.is_admin(db, seed["users"]["plain"])

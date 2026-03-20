"""
Test configuration.

Uses a FILE-BASED SQLite database (/tmp/test_auth.db) which is completely
independent of async event loops and connection pools. Tables are created
once at module import via a synchronous call, and the file is deleted after
the session. This eliminates all event-loop/in-memory-SQLite sharing issues.
"""

import asyncio
import os
import uuid
from pathlib import Path
from typing import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

from app.db.session import Base, get_db
from app.main import app
from app.models import (
    User, Role, Resource, Permission,
    UserRole, RolePermission, UserPermission,
    ActionEnum, PermissionEffect,
)
from app.core.security import get_password_hash

# ---------------------------------------------------------------------------
# File-based test DB — survives across event loops
# ---------------------------------------------------------------------------
TEST_DB_PATH = Path("/tmp/pytest_auth_test.db")
TEST_DATABASE_URL = f"sqlite+aiosqlite:///{TEST_DB_PATH}"

test_engine = create_async_engine(
    TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
    echo=False,
)
TestSessionLocal = async_sessionmaker(
    test_engine, class_=AsyncSession, expire_on_commit=False
)


# Create tables synchronously at import time — happens once before anything else
def _bootstrap():
    async def _inner():
        async with test_engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
    asyncio.run(_inner())


if not TEST_DB_PATH.exists():
    _bootstrap()


# ---------------------------------------------------------------------------
# Dependency override
# ---------------------------------------------------------------------------
async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
    async with TestSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


app.dependency_overrides[get_db] = override_get_db


# ---------------------------------------------------------------------------
# Per-test DB session
# ---------------------------------------------------------------------------
@pytest_asyncio.fixture()
async def db() -> AsyncGenerator[AsyncSession, None]:
    async with TestSessionLocal() as session:
        yield session
        await session.rollback()


# ---------------------------------------------------------------------------
# HTTP client
# ---------------------------------------------------------------------------
@pytest_asyncio.fixture()
async def client() -> AsyncGenerator[AsyncClient, None]:
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        yield ac


# ---------------------------------------------------------------------------
# Session-scoped seed — idempotent: only inserts if DB is empty
# ---------------------------------------------------------------------------
_seed_cache: dict | None = None


@pytest_asyncio.fixture(scope="session", autouse=True)
async def seed():
    global _seed_cache
    if _seed_cache is not None:
        return _seed_cache

    async with TestSessionLocal() as db:
        from sqlalchemy import select, func

        # Check if already seeded (file DB persists between runs in same pytest session)
        count = await db.execute(select(func.count()).select_from(Resource))
        if count.scalar() > 0:
            # Already seeded — load existing IDs
            resources = (await db.execute(select(Resource))).scalars().all()
            res = {r.name: r.id for r in resources}
            perms_rows = (await db.execute(select(Permission))).scalars().all()
            perm_map = {}
            for p in perms_rows:
                r = next(r for r in resources if r.id == p.resource_id)
                perm_map[f"{p.action.value}_{r.name}"] = p.id
            roles = (await db.execute(select(Role))).scalars().all()
            role_map = {r.name: r.id for r in roles}
            users = (await db.execute(select(User))).scalars().all()
            user_map = {u.email.split("@")[0]: u.id for u in users}
        else:
            # Fresh seed
            doc  = Resource(name="document", description="Business documents")
            proj = Resource(name="project",  description="Company projects")
            rep  = Resource(name="report",   description="Analytics reports")
            db.add_all([doc, proj, rep])
            await db.flush()

            doc_read   = Permission(action=ActionEnum.READ,   resource_id=doc.id)
            doc_create = Permission(action=ActionEnum.CREATE, resource_id=doc.id)
            doc_delete = Permission(action=ActionEnum.DELETE, resource_id=doc.id)
            doc_manage = Permission(action=ActionEnum.MANAGE, resource_id=doc.id)
            proj_read  = Permission(action=ActionEnum.READ,   resource_id=proj.id)
            proj_delete= Permission(action=ActionEnum.DELETE, resource_id=proj.id)
            rep_read   = Permission(action=ActionEnum.READ,   resource_id=rep.id)
            rep_create = Permission(action=ActionEnum.CREATE, resource_id=rep.id)
            db.add_all([doc_read, doc_create, doc_delete, doc_manage,
                        proj_read, proj_delete, rep_read, rep_create])
            await db.flush()

            admin_role  = Role(name="admin",  description="Full access", is_system=True)
            viewer_role = Role(name="viewer", description="Read only")
            db.add_all([admin_role, viewer_role])
            await db.flush()

            db.add_all([
                RolePermission(role_id=admin_role.id,  permission_id=doc_manage.id),
                RolePermission(role_id=admin_role.id,  permission_id=proj_read.id),
                RolePermission(role_id=admin_role.id,  permission_id=proj_delete.id),
                RolePermission(role_id=admin_role.id,  permission_id=rep_read.id),
                RolePermission(role_id=admin_role.id,  permission_id=rep_create.id),
                RolePermission(role_id=viewer_role.id, permission_id=doc_read.id),
            ])
            await db.flush()

            admin_user  = User(first_name="Alice", last_name="Admin",
                               email="admin@test.com",
                               hashed_password=get_password_hash("AdminPass1!"))
            viewer_user = User(first_name="Carol", last_name="Viewer",
                               email="viewer@test.com",
                               hashed_password=get_password_hash("ViewerPass1!"))
            plain_user  = User(first_name="Dave",  last_name="Plain",
                               email="plain@test.com",
                               hashed_password=get_password_hash("PlainPass1!"))
            db.add_all([admin_user, viewer_user, plain_user])
            await db.flush()

            db.add_all([
                UserRole(user_id=admin_user.id,  role_id=admin_role.id),
                UserRole(user_id=viewer_user.id, role_id=viewer_role.id),
            ])
            await db.commit()

            res       = {"document": doc.id,        "project": proj.id, "report": rep.id}
            perm_map  = {
                "read_document":   doc_read.id,   "create_document": doc_create.id,
                "delete_document": doc_delete.id, "manage_document": doc_manage.id,
                "read_project":    proj_read.id,  "read_report":     rep_read.id,
            }
            role_map  = {"admin": admin_role.id,  "viewer": viewer_role.id}
            user_map  = {"admin": admin_user.id,  "viewer": viewer_user.id,
                         "plain": plain_user.id}

    _seed_cache = {
        "resources":   res,
        "permissions": perm_map,
        "roles":       role_map,
        "users":       user_map,
    }
    return _seed_cache


# ---------------------------------------------------------------------------
# Cleanup: delete the test DB file after the full session
# ---------------------------------------------------------------------------
@pytest.fixture(scope="session", autouse=True)
def cleanup_db():
    yield
    TEST_DB_PATH.unlink(missing_ok=True)
    Path(str(TEST_DB_PATH) + "-shm").unlink(missing_ok=True)
    Path(str(TEST_DB_PATH) + "-wal").unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------
async def _login(client: AsyncClient, email: str, password: str) -> str:
    resp = await client.post(
        "/api/v1/auth/login", json={"email": email, "password": password}
    )
    assert resp.status_code == 200, f"Login failed ({resp.status_code}): {resp.text}"
    return resp.json()["access_token"]

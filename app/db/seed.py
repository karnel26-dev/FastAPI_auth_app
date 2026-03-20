"""
Seed script: creates initial roles, resources, permissions and test users.

Test accounts created:
  admin@example.com     / Admin1234!   → role: admin
  manager@example.com   / Manager123!  → role: manager
  viewer@example.com    / Viewer123!   → role: viewer
  bob@example.com       / Bob12345!    → role: viewer + direct DENY on delete:document
"""

import asyncio
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy import select

from app.core.config import settings
from app.core.security import get_password_hash
from app.db.session import Base
from app.models import (
    User, Role, Resource, Permission, UserRole, RolePermission,
    UserPermission, ActionEnum, PermissionEffect
)


engine = create_async_engine(settings.DATABASE_URL, echo=False)
AsyncSessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def get_or_create(db: AsyncSession, model, defaults: dict = None, **kwargs):
    result = await db.execute(select(model).filter_by(**kwargs))
    instance = result.scalar_one_or_none()
    if instance:
        return instance, False
    params = {**kwargs, **(defaults or {})}
    instance = model(**params)
    db.add(instance)
    await db.flush()
    await db.refresh(instance)
    return instance, True


async def seed():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with AsyncSessionLocal() as db:
        # ---------------------------------------------------------------
        # 1. Resources
        # ---------------------------------------------------------------
        resource_defs = [
            ("document", "Business documents"),
            ("project",  "Company projects"),
            ("report",   "Analytics reports"),
            ("user_account", "User account management"),
        ]
        resources: dict[str, Resource] = {}
        for name, desc in resource_defs:
            r, created = await get_or_create(db, Resource, {"description": desc}, name=name)
            resources[name] = r
            if created:
                print(f"  [+] Resource: {name}")

        # ---------------------------------------------------------------
        # 2. Permissions  (action x resource)
        # ---------------------------------------------------------------
        perm_defs = [
            # document
            (ActionEnum.CREATE, "document"),
            (ActionEnum.READ,   "document"),
            (ActionEnum.UPDATE, "document"),
            (ActionEnum.DELETE, "document"),
            (ActionEnum.MANAGE, "document"),
            # project
            (ActionEnum.CREATE, "project"),
            (ActionEnum.READ,   "project"),
            (ActionEnum.UPDATE, "project"),
            (ActionEnum.DELETE, "project"),
            (ActionEnum.MANAGE, "project"),
            # report
            (ActionEnum.CREATE, "report"),
            (ActionEnum.READ,   "report"),
            (ActionEnum.UPDATE, "report"),
            (ActionEnum.DELETE, "report"),
            (ActionEnum.MANAGE, "report"),
            # user_account
            (ActionEnum.READ,   "user_account"),
            (ActionEnum.UPDATE, "user_account"),
            (ActionEnum.DELETE, "user_account"),
            (ActionEnum.MANAGE, "user_account"),
        ]
        perms: dict[tuple, Permission] = {}
        for action, res_name in perm_defs:
            p, created = await get_or_create(
                db, Permission,
                {"description": f"{action.value} on {res_name}"},
                action=action, resource_id=resources[res_name].id
            )
            perms[(action, res_name)] = p
            if created:
                print(f"  [+] Permission: {action.value}:{res_name}")

        # ---------------------------------------------------------------
        # 3. Roles
        # ---------------------------------------------------------------
        role_defs = [
            ("admin",   "Full system access",           True),
            ("manager", "Read/write business resources", False),
            ("viewer",  "Read-only access",              False),
        ]
        roles: dict[str, Role] = {}
        for name, desc, is_system in role_defs:
            r, created = await get_or_create(
                db, Role, {"description": desc, "is_system": is_system}, name=name
            )
            roles[name] = r
            if created:
                print(f"  [+] Role: {name}")

        # ---------------------------------------------------------------
        # 4. Role → Permission assignments
        # ---------------------------------------------------------------
        role_perm_map: dict[str, list[tuple]] = {
            "admin": [
                # admin has MANAGE on everything
                (ActionEnum.MANAGE, "document"),
                (ActionEnum.MANAGE, "project"),
                (ActionEnum.MANAGE, "report"),
                (ActionEnum.MANAGE, "user_account"),
            ],
            "manager": [
                (ActionEnum.CREATE, "document"),
                (ActionEnum.READ,   "document"),
                (ActionEnum.UPDATE, "document"),
                (ActionEnum.CREATE, "project"),
                (ActionEnum.READ,   "project"),
                (ActionEnum.UPDATE, "project"),
                (ActionEnum.CREATE, "report"),
                (ActionEnum.READ,   "report"),
                (ActionEnum.UPDATE, "report"),
                (ActionEnum.READ,   "user_account"),
            ],
            "viewer": [
                (ActionEnum.READ, "document"),
                (ActionEnum.READ, "project"),
                (ActionEnum.READ, "report"),
            ],
        }
        for role_name, perm_list in role_perm_map.items():
            for action, res_name in perm_list:
                perm = perms[(action, res_name)]
                _, created = await get_or_create(
                    db, RolePermission,
                    role_id=roles[role_name].id,
                    permission_id=perm.id,
                )
                if created:
                    print(f"  [+] {role_name} → {action.value}:{res_name}")

        # ---------------------------------------------------------------
        # 5. Test Users
        # ---------------------------------------------------------------
        user_defs = [
            {
                "email": "admin@example.com",
                "password": "Admin1234!",
                "first_name": "Alice",
                "last_name": "Admin",
                "middle_name": None,
                "roles": ["admin"],
            },
            {
                "email": "manager@example.com",
                "password": "Manager123!",
                "first_name": "Bob",
                "last_name": "Manager",
                "middle_name": "Borisovich",
                "roles": ["manager"],
            },
            {
                "email": "viewer@example.com",
                "password": "Viewer123!",
                "first_name": "Carol",
                "last_name": "Viewer",
                "middle_name": None,
                "roles": ["viewer"],
            },
            {
                "email": "bob@example.com",
                "password": "Bob12345!",
                "first_name": "Dave",
                "last_name": "Restricted",
                "middle_name": None,
                "roles": ["viewer"],
                # will also get a DENY on delete:document via direct permission
            },
        ]

        created_users: dict[str, User] = {}
        for ud in user_defs:
            user, created = await get_or_create(
                db, User,
                {
                    "hashed_password": get_password_hash(ud["password"]),
                    "first_name": ud["first_name"],
                    "last_name": ud["last_name"],
                    "middle_name": ud.get("middle_name"),
                    "is_active": True,
                },
                email=ud["email"],
            )
            created_users[ud["email"]] = user
            if created:
                print(f"  [+] User: {ud['email']}")

            # Assign roles
            for role_name in ud["roles"]:
                _, rc = await get_or_create(
                    db, UserRole,
                    user_id=user.id,
                    role_id=roles[role_name].id,
                )
                if rc:
                    print(f"      → role: {role_name}")

        # ---------------------------------------------------------------
        # 6. Direct permission override: bob@example.com → DENY delete:document
        # ---------------------------------------------------------------
        bob = created_users["bob@example.com"]
        deny_perm = perms[(ActionEnum.DELETE, "document")]
        _, created = await get_or_create(
            db, UserPermission,
            {
                "effect": PermissionEffect.DENY,
                "reason": "Explicit restriction for demo purposes",
            },
            user_id=bob.id,
            permission_id=deny_perm.id,
        )
        if created:
            print("  [+] Direct DENY: bob@example.com → delete:document")

        await db.commit()
        print("\n✅  Seed complete.")
        print("\nTest accounts:")
        print("  admin@example.com   / Admin1234!   → admin role")
        print("  manager@example.com / Manager123!  → manager role")
        print("  viewer@example.com  / Viewer123!   → viewer role (read-only)")
        print("  bob@example.com     / Bob12345!    → viewer + DENY delete:document")


if __name__ == "__main__":
    asyncio.run(seed())

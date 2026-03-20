"""Tests for /api/v1/admin/* endpoints — requires admin role."""
import pytest
from httpx import AsyncClient

from tests.conftest import _login

pytestmark = pytest.mark.asyncio


class TestAdminAccess:
    async def test_admin_can_list_users(self, client: AsyncClient, seed):
        token = await _login(client, "admin@test.com", "AdminPass1!")
        resp = await client.get(
            "/api/v1/admin/users",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)

    async def test_viewer_cannot_access_admin(self, client: AsyncClient, seed):
        token = await _login(client, "viewer@test.com", "ViewerPass1!")
        resp = await client.get(
            "/api/v1/admin/users",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 403

    async def test_unauthenticated_cannot_access_admin(self, client: AsyncClient, seed):
        resp = await client.get("/api/v1/admin/users")
        assert resp.status_code == 401


class TestRoleManagement:
    async def test_admin_can_create_role(self, client: AsyncClient, seed):
        token = await _login(client, "admin@test.com", "AdminPass1!")
        resp = await client.post(
            "/api/v1/admin/roles",
            json={"name": "analyst", "description": "Data analyst role"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["name"] == "analyst"
        assert data["is_system"] is False

    async def test_duplicate_role_rejected(self, client: AsyncClient, seed):
        token = await _login(client, "admin@test.com", "AdminPass1!")
        payload = {"name": "unique_role_xyz"}
        await client.post("/api/v1/admin/roles", json=payload,
                          headers={"Authorization": f"Bearer {token}"})
        resp = await client.post("/api/v1/admin/roles", json=payload,
                                 headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 400

    async def test_admin_can_list_roles(self, client: AsyncClient, seed):
        token = await _login(client, "admin@test.com", "AdminPass1!")
        resp = await client.get("/api/v1/admin/roles",
                                headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 200
        names = [r["name"] for r in resp.json()]
        assert "admin" in names
        assert "viewer" in names


class TestResourceManagement:
    async def test_admin_can_create_resource(self, client: AsyncClient, seed):
        token = await _login(client, "admin@test.com", "AdminPass1!")
        resp = await client.post(
            "/api/v1/admin/resources",
            json={"name": "invoice", "description": "Invoice resource"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 201
        assert resp.json()["name"] == "invoice"

    async def test_admin_can_list_resources(self, client: AsyncClient, seed):
        token = await _login(client, "admin@test.com", "AdminPass1!")
        resp = await client.get("/api/v1/admin/resources",
                                headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 200
        names = [r["name"] for r in resp.json()]
        assert "document" in names


class TestPermissionAssignment:
    async def test_assign_permission_to_role(self, client: AsyncClient, seed):
        token = await _login(client, "admin@test.com", "AdminPass1!")
        roles = await client.get("/api/v1/admin/roles",
                                 headers={"Authorization": f"Bearer {token}"})
        viewer_id = next(r["id"] for r in roles.json() if r["name"] == "viewer")

        project_resource_id = str(seed["resources"]["project"])
        perms = await client.get("/api/v1/admin/permissions",
                                 headers={"Authorization": f"Bearer {token}"})
        proj_read_id = next(
            (p["id"] for p in perms.json()
             if p["action"] == "read" and str(p["resource_id"]) == project_resource_id),
            None,
        )
        if proj_read_id is None:
            pytest.skip("proj_read permission not found in admin API")

        resp = await client.post(
            f"/api/v1/admin/roles/{viewer_id}/permissions/{proj_read_id}",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200

        # Cleanup: remove the permission we just added
        await client.delete(
            f"/api/v1/admin/roles/{viewer_id}/permissions/{proj_read_id}",
            headers={"Authorization": f"Bearer {token}"},
        )

    async def test_assign_role_to_user(self, client: AsyncClient, seed):
        token = await _login(client, "admin@test.com", "AdminPass1!")
        plain_id = str(seed["users"]["plain"])

        roles = await client.get("/api/v1/admin/roles",
                                 headers={"Authorization": f"Bearer {token}"})
        viewer_id = next(r["id"] for r in roles.json() if r["name"] == "viewer")

        resp = await client.post(
            f"/api/v1/admin/users/{plain_id}/roles/{viewer_id}",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200

        # Cleanup: remove the role we just assigned
        await client.delete(
            f"/api/v1/admin/users/{plain_id}/roles/{viewer_id}",
            headers={"Authorization": f"Bearer {token}"},
        )

    async def test_set_direct_deny_permission(self, client: AsyncClient, seed):
        token = await _login(client, "admin@test.com", "AdminPass1!")
        viewer_id   = str(seed["users"]["viewer"])
        doc_read_id = str(seed["permissions"]["read_document"])

        resp = await client.post(
            f"/api/v1/admin/users/{viewer_id}/permissions",
            json={
                "user_id": viewer_id,
                "permission_id": doc_read_id,
                "effect": "deny",
                "reason": "suspended for review",
            },
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200
        assert "deny" in resp.json()["message"].lower()

        # Cleanup: remove the direct permission override
        await client.delete(
            f"/api/v1/admin/users/{viewer_id}/permissions/{doc_read_id}",
            headers={"Authorization": f"Bearer {token}"},
        )

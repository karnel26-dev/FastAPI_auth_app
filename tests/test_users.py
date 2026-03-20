"""Tests for /api/v1/users/* endpoints."""
import pytest
from httpx import AsyncClient

from tests.conftest import _login

pytestmark = pytest.mark.asyncio


class TestGetMe:
    async def test_get_me_success(self, client: AsyncClient, seed):
        token = await _login(client, "admin@test.com", "AdminPass1!")
        resp = await client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["email"] == "admin@test.com"
        assert "roles" in data
        assert "admin" in data["roles"]

    async def test_get_me_unauthenticated(self, client: AsyncClient):
        resp = await client.get("/api/v1/users/me")
        assert resp.status_code == 401

    async def test_get_me_invalid_token(self, client: AsyncClient):
        resp = await client.get(
            "/api/v1/users/me",
            headers={"Authorization": "Bearer totally.invalid.token"},
        )
        assert resp.status_code == 401


class TestUpdateMe:
    async def test_update_name(self, client: AsyncClient, seed):
        token = await _login(client, "viewer@test.com", "ViewerPass1!")
        resp = await client.patch(
            "/api/v1/users/me",
            json={"first_name": "Updated", "last_name": "Name"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200
        assert resp.json()["first_name"] == "Updated"

    async def test_update_email_to_taken(self, client: AsyncClient, seed):
        """Changing email to one already used by another user must fail."""
        token = await _login(client, "viewer@test.com", "ViewerPass1!")
        resp = await client.patch(
            "/api/v1/users/me",
            json={"email": "admin@test.com"},   # already taken
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 400

    async def test_update_requires_auth(self, client: AsyncClient):
        resp = await client.patch("/api/v1/users/me", json={"first_name": "X"})
        assert resp.status_code == 401


class TestDeleteMe:
    async def test_soft_delete(self, client: AsyncClient, seed):
        # Register a throwaway user
        reg = await client.post("/api/v1/auth/register", json={
            "first_name": "Del",
            "last_name": "Me",
            "email": "deleteme@test.com",
            "password": "Delete123!",
            "password_confirm": "Delete123!",
        })
        assert reg.status_code == 201

        token = await _login(client, "deleteme@test.com", "Delete123!")

        # Delete account
        del_resp = await client.delete(
            "/api/v1/users/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert del_resp.status_code == 200

    async def test_deleted_user_cannot_login(self, client: AsyncClient, seed):
        # Register & immediately delete
        await client.post("/api/v1/auth/register", json={
            "first_name": "Gone",
            "last_name": "User",
            "email": "gone@test.com",
            "password": "Gone1234!",
            "password_confirm": "Gone1234!",
        })
        token = await _login(client, "gone@test.com", "Gone1234!")
        await client.delete("/api/v1/users/me", headers={"Authorization": f"Bearer {token}"})

        # Try to log in → must fail
        resp = await client.post("/api/v1/auth/login", json={
            "email": "gone@test.com", "password": "Gone1234!"
        })
        assert resp.status_code == 401

    async def test_delete_requires_auth(self, client: AsyncClient):
        resp = await client.delete("/api/v1/users/me")
        assert resp.status_code == 401

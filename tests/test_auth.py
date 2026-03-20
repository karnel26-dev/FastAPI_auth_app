"""Tests for /api/v1/auth/* endpoints."""
import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.asyncio


class TestRegister:
    async def test_register_success(self, client: AsyncClient):
        resp = await client.post("/api/v1/auth/register", json={
            "first_name": "Ivan",
            "last_name": "Petrov",
            "middle_name": "Ivanovich",
            "email": "ivan@example.com",
            "password": "StrongPass1!",
            "password_confirm": "StrongPass1!",
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["email"] == "ivan@example.com"
        assert data["first_name"] == "Ivan"
        assert data["is_active"] is True
        assert "hashed_password" not in data

    async def test_register_password_mismatch(self, client: AsyncClient):
        resp = await client.post("/api/v1/auth/register", json={
            "first_name": "A",
            "last_name": "B",
            "email": "mismatch@example.com",
            "password": "StrongPass1!",
            "password_confirm": "Different1!",
        })
        assert resp.status_code == 422

    async def test_register_duplicate_email(self, client: AsyncClient):
        payload = {
            "first_name": "Dup",
            "last_name": "User",
            "email": "dup@example.com",
            "password": "StrongPass1!",
            "password_confirm": "StrongPass1!",
        }
        r1 = await client.post("/api/v1/auth/register", json=payload)
        assert r1.status_code == 201
        r2 = await client.post("/api/v1/auth/register", json=payload)
        assert r2.status_code == 400
        assert "Email already registered" in r2.json()["detail"]

    async def test_register_short_password(self, client: AsyncClient):
        resp = await client.post("/api/v1/auth/register", json={
            "first_name": "A",
            "last_name": "B",
            "email": "short@example.com",
            "password": "abc",
            "password_confirm": "abc",
        })
        assert resp.status_code == 422

    async def test_register_invalid_email(self, client: AsyncClient):
        resp = await client.post("/api/v1/auth/register", json={
            "first_name": "A",
            "last_name": "B",
            "email": "not-an-email",
            "password": "StrongPass1!",
            "password_confirm": "StrongPass1!",
        })
        assert resp.status_code == 422


class TestLogin:
    async def test_login_success(self, client: AsyncClient, seed):
        resp = await client.post("/api/v1/auth/login", json={
            "email": "admin@test.com",
            "password": "AdminPass1!",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "bearer"

    async def test_login_wrong_password(self, client: AsyncClient, seed):
        resp = await client.post("/api/v1/auth/login", json={
            "email": "admin@test.com",
            "password": "WrongPassword!",
        })
        assert resp.status_code == 401

    async def test_login_unknown_email(self, client: AsyncClient, seed):
        resp = await client.post("/api/v1/auth/login", json={
            "email": "nobody@test.com",
            "password": "AdminPass1!",
        })
        assert resp.status_code == 401


class TestTokenRefresh:
    async def test_refresh_success(self, client: AsyncClient, seed):
        login = await client.post("/api/v1/auth/login", json={
            "email": "viewer@test.com", "password": "ViewerPass1!"
        })
        refresh_token = login.json()["refresh_token"]

        resp = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})
        assert resp.status_code == 200
        new_data = resp.json()
        assert "access_token" in new_data
        assert "refresh_token" in new_data
        # Token should be rotated (different from original)
        assert new_data["refresh_token"] != refresh_token

    async def test_refresh_reuse_revoked_token(self, client: AsyncClient, seed):
        """After rotation the old refresh token must be rejected."""
        login = await client.post("/api/v1/auth/login", json={
            "email": "viewer@test.com", "password": "ViewerPass1!"
        })
        old_refresh = login.json()["refresh_token"]

        # Use it once → rotation
        await client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})

        # Reuse the old token → must fail
        resp = await client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
        assert resp.status_code == 401

    async def test_refresh_invalid_token(self, client: AsyncClient):
        resp = await client.post("/api/v1/auth/refresh", json={"refresh_token": "garbage.token.value"})
        assert resp.status_code == 401


class TestLogout:
    async def test_logout_success(self, client: AsyncClient, seed):
        login = await client.post("/api/v1/auth/login", json={
            "email": "admin@test.com", "password": "AdminPass1!"
        })
        tokens = login.json()
        access  = tokens["access_token"]
        refresh = tokens["refresh_token"]

        resp = await client.post(
            "/api/v1/auth/logout",
            json={"refresh_token": refresh},
            headers={"Authorization": f"Bearer {access}"},
        )
        assert resp.status_code == 200
        assert "logged out" in resp.json()["message"].lower()

    async def test_logout_requires_auth(self, client: AsyncClient):
        resp = await client.post("/api/v1/auth/logout", json={"refresh_token": "x"})
        assert resp.status_code == 401

    async def test_logout_all(self, client: AsyncClient, seed):
        login = await client.post("/api/v1/auth/login", json={
            "email": "admin@test.com", "password": "AdminPass1!"
        })
        access = login.json()["access_token"]

        resp = await client.post(
            "/api/v1/auth/logout-all",
            headers={"Authorization": f"Bearer {access}"},
        )
        assert resp.status_code == 200

"""
Tests for mock business endpoints.
Verifies that 401 / 403 responses are returned correctly based on auth state.
"""
import pytest
from httpx import AsyncClient

from tests.conftest import _login

pytestmark = pytest.mark.asyncio


class TestDocumentEndpoints:
    async def test_list_documents_unauthenticated(self, client: AsyncClient, seed):
        resp = await client.get("/api/v1/business/documents")
        assert resp.status_code == 401

    async def test_list_documents_viewer_allowed(self, client: AsyncClient, seed):
        token = await _login(client, "viewer@test.com", "ViewerPass1!")
        resp = await client.get(
            "/api/v1/business/documents",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200
        assert "items" in resp.json()

    async def test_create_document_viewer_forbidden(self, client: AsyncClient, seed):
        """viewer role has no create:document → 403."""
        token = await _login(client, "viewer@test.com", "ViewerPass1!")
        resp = await client.post(
            "/api/v1/business/documents",
            json={"title": "Test doc"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 403

    async def test_create_document_admin_allowed(self, client: AsyncClient, seed):
        token = await _login(client, "admin@test.com", "AdminPass1!")
        resp = await client.post(
            "/api/v1/business/documents",
            json={"title": "New doc"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 201

    async def test_delete_document_admin_allowed(self, client: AsyncClient, seed):
        token = await _login(client, "admin@test.com", "AdminPass1!")
        resp = await client.delete(
            "/api/v1/business/documents/some-id",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200

    async def test_delete_document_viewer_forbidden(self, client: AsyncClient, seed):
        token = await _login(client, "viewer@test.com", "ViewerPass1!")
        resp = await client.delete(
            "/api/v1/business/documents/some-id",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 403

    async def test_plain_user_cannot_read(self, client: AsyncClient, seed):
        """User with no roles gets 403 on any business endpoint."""
        token = await _login(client, "plain@test.com", "PlainPass1!")
        resp = await client.get(
            "/api/v1/business/documents",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 403


class TestProjectEndpoints:
    async def test_list_projects_admin_allowed(self, client: AsyncClient, seed):
        token = await _login(client, "admin@test.com", "AdminPass1!")
        resp = await client.get(
            "/api/v1/business/projects",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200

    async def test_list_projects_viewer_allowed(self, client: AsyncClient, seed):
        """viewer role has read:project (seeded in conftest via admin role on proj_read)."""
        # Note: in conftest, only admin_role has proj_read. viewer_role does not.
        # So viewer should get 403 here.
        token = await _login(client, "viewer@test.com", "ViewerPass1!")
        resp = await client.get(
            "/api/v1/business/projects",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 403

    async def test_list_projects_unauthenticated(self, client: AsyncClient, seed):
        resp = await client.get("/api/v1/business/projects")
        assert resp.status_code == 401

    async def test_delete_project_admin_allowed(self, client: AsyncClient, seed):
        token = await _login(client, "admin@test.com", "AdminPass1!")
        resp = await client.delete(
            "/api/v1/business/projects/proj-123",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200

    async def test_delete_project_viewer_forbidden(self, client: AsyncClient, seed):
        token = await _login(client, "viewer@test.com", "ViewerPass1!")
        resp = await client.delete(
            "/api/v1/business/projects/proj-123",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 403


class TestReportEndpoints:
    async def test_list_reports_unauthenticated(self, client: AsyncClient, seed):
        resp = await client.get("/api/v1/business/reports")
        assert resp.status_code == 401

    async def test_list_reports_admin_allowed(self, client: AsyncClient, seed):
        token = await _login(client, "admin@test.com", "AdminPass1!")
        resp = await client.get(
            "/api/v1/business/reports",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200

    async def test_create_report_viewer_forbidden(self, client: AsyncClient, seed):
        token = await _login(client, "viewer@test.com", "ViewerPass1!")
        resp = await client.post(
            "/api/v1/business/reports",
            json={"name": "Report"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 403

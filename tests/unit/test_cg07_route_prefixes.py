"""CG07 route-prefix behavior for direct and mounted LP applications."""

from __future__ import annotations

import httpx
import pytest
from cryptography.fernet import Fernet
from starlette.applications import Starlette
from starlette.routing import Mount

from learning_platform.api.app import create_app
from learning_platform.config import Settings
from tests.unit.test_oidc_interactive import FakeSessionStore


def _settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "environment": "test",
        "database_url": "sqlite+aiosqlite:///:memory:",
        "s3_access_key": "test",
        "s3_secret_key": "test",
    }
    values.update(overrides)
    return Settings(**values)


def _interactive_settings() -> Settings:
    return _settings(
        auth_interactive_enabled=True,
        oidc_issuer="https://identity.example.test",
        oidc_audience="https://lp-api.example.test",
        oidc_client_id="lp-web-client",
        oidc_discovery_url="https://identity.example.test/.well-known/openid-configuration",
        oidc_redirect_uri="https://proxy.example.test/lp/auth/callback",
        oidc_transaction_encryption_key=Fernet.generate_key().decode("ascii"),
    )


async def _close(app) -> None:
    for callback in app.router.on_shutdown:
        await callback()


@pytest.mark.asyncio
async def test_direct_application_uses_relative_paths() -> None:
    app = create_app(_settings())
    try:
        paths = sorted(app.openapi()["paths"])
        assert "/api/courses/organizations/{organization_id}" in paths
        assert "/api/documents/upload" in paths
        assert not any(path.startswith("/lp/") for path in paths)

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="https://lp.example.test"
        ) as client:
            for path in ("/health", "/docs", "/redoc", "/openapi.json"):
                assert (await client.get(path)).status_code == 200
            assert (
                await client.options(
                    "/api/courses/organizations/00000000-0000-0000-0000-000000000001"
                )
            ).status_code == 405
            assert (await client.get("/api/documents/upload")).status_code == 405
            assert (await client.get("/docs/oauth2-redirect")).status_code == 200
    finally:
        await _close(app)


@pytest.mark.asyncio
async def test_host_mount_supplies_the_single_lp_prefix() -> None:
    child = create_app(_settings())
    host = Starlette(routes=[Mount("/lp", app=child)])
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=host), base_url="https://host.example.test"
        ) as client:
            for path in (
                "/lp/health",
                "/lp/docs",
                "/lp/redoc",
                "/lp/openapi.json",
                "/lp/docs/oauth2-redirect",
            ):
                assert (await client.get(path)).status_code == 200
            assert (
                await client.options(
                    "/lp/api/courses/organizations/00000000-0000-0000-0000-000000000001"
                )
            ).status_code == 405
            assert (await client.get("/lp/api/documents/upload")).status_code == 405
            for path in (
                "/lp/lp/docs",
                "/lp/lp/redoc",
                "/lp/lp/openapi.json",
                "/lp/lp/api/courses/organizations/00000000-0000-0000-0000-000000000001",
                "/lp/lp/api/documents/upload",
            ):
                assert (await client.get(path)).status_code == 404
    finally:
        await _close(child)


@pytest.mark.asyncio
async def test_interactive_auth_routes_remain_relative_when_mounted() -> None:
    child = create_app(_interactive_settings(), authentication_session_store=FakeSessionStore())
    host = Starlette(routes=[Mount("/lp", app=child)])
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=host), base_url="https://host.example.test"
        ) as client:
            assert (await client.get("/lp/auth/callback")).status_code == 401
            assert (await client.get("/lp/lp/auth/callback")).status_code == 404
    finally:
        await _close(child)

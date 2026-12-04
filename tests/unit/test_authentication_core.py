"""Tests for provider-neutral authentication contracts."""
from __future__ import annotations

from typing import Any

import pytest
from starlette.requests import Request

from learning_platform.authentication.exceptions import UnknownProviderError
from learning_platform.authentication.principal import AuthenticatedPrincipal
from learning_platform.authentication.registry import AuthenticationRegistry
from learning_platform.authentication.service import ConfiguredProviderResolver


class FakeProvider:
    name = "test"

    def __init__(self, principal: AuthenticatedPrincipal) -> None:
        self.principal = principal
        self.calls = 0

    async def authenticate_api(self, request: Request) -> AuthenticatedPrincipal:
        self.calls += 1
        return self.principal


def _request() -> Request:
    async def receive() -> dict[str, Any]:
        return {"type": "http.request", "body": b"", "more_body": False}

    return Request(
        {
            "type": "http",
            "http_version": "1.1",
            "method": "GET",
            "scheme": "https",
            "path": "/protected",
            "raw_path": b"/protected",
            "query_string": b"",
            "headers": [],
            "client": ("127.0.0.1", 1234),
            "server": ("testserver", 443),
        },
        receive,
    )


def test_principal_identity_is_issuer_scoped() -> None:
    first = AuthenticatedPrincipal(issuer="https://issuer-a", subject="user-1")
    second = AuthenticatedPrincipal(issuer="https://issuer-b", subject="user-1")

    assert first.identity_key == ("https://issuer-a", "user-1")
    assert first.identity_key != second.identity_key


def test_principal_is_immutable_and_normalizes_collections() -> None:
    principal = AuthenticatedPrincipal(
        issuer=" issuer ",
        subject=" subject ",
        roles={"learner"},  # type: ignore[arg-type]
    )

    assert principal.issuer == "issuer"
    assert principal.subject == "subject"
    assert principal.roles == frozenset({"learner"})
    with pytest.raises(AttributeError):
        principal.subject = "changed"  # type: ignore[misc]


@pytest.mark.parametrize(
    ("issuer", "subject"),
    [("", "subject"), ("issuer", ""), ("  ", "subject")],
)
def test_principal_rejects_empty_identity(issuer: str, subject: str) -> None:
    with pytest.raises(ValueError):
        AuthenticatedPrincipal(issuer=issuer, subject=subject)


@pytest.mark.asyncio
async def test_configured_resolver_uses_only_configured_provider() -> None:
    principal = AuthenticatedPrincipal(issuer="issuer", subject="subject")
    provider = FakeProvider(principal)
    registry = AuthenticationRegistry({"test": provider})
    resolver = ConfiguredProviderResolver(registry, "TEST")

    assert await resolver(_request()) is principal
    assert provider.calls == 1


def test_registry_rejects_unknown_provider() -> None:
    registry = AuthenticationRegistry({})
    with pytest.raises(UnknownProviderError):
        registry.get("unconfigured")


def test_registry_rejects_registration_name_mismatch() -> None:
    with pytest.raises(ValueError, match="does not match"):
        AuthenticationRegistry({"other": FakeProvider(AuthenticatedPrincipal("i", "s"))})


@pytest.mark.asyncio
async def test_custom_callback_provider_returns_normalized_principal() -> None:
    from learning_platform.authentication.providers.custom import CallbackAuthenticationProvider

    principal = AuthenticatedPrincipal("https://host.example.test", "host-user-3")

    async def authenticate(request: Request) -> AuthenticatedPrincipal:
        return principal

    provider = CallbackAuthenticationProvider("host", authenticate)
    assert await provider.authenticate_api(_request()) is principal


def test_application_factory_keeps_principal_resolvers_app_scoped() -> None:
    from learning_platform.api.app import create_app
    from learning_platform.config import Settings

    settings = Settings(
        environment="test",
        database_url="sqlite+aiosqlite:///:memory:",
        s3_access_key="minioadmin",
        s3_secret_key="minioadmin",
    )

    async def first(request: Request) -> AuthenticatedPrincipal:
        return AuthenticatedPrincipal("issuer-a", "subject")

    async def second(request: Request) -> AuthenticatedPrincipal:
        return AuthenticatedPrincipal("issuer-b", "subject")

    first_app = create_app(settings, principal_resolver=first)
    second_app = create_app(settings, principal_resolver=second)

    assert first_app.state.principal_resolver is first
    assert second_app.state.principal_resolver is second
    assert first_app.state.principal_resolver is not second_app.state.principal_resolver


def test_non_test_app_rejects_missing_authentication_configuration() -> None:
    from learning_platform.api.app import create_app
    from learning_platform.config import Settings

    settings = Settings(
        environment="production",
        database_url="postgresql+asyncpg://lp_user:strongpass@localhost:5433/lp_prod",
        s3_access_key="lp-access",
        s3_secret_key="lp-secret",
        _env_file=None,
    )
    with pytest.raises(ValueError, match="Authentication must be configured"):
        create_app(settings)

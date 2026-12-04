"""Tests for OIDC interactive authorization and session issuance."""
from __future__ import annotations

import json

from datetime import UTC, datetime
from typing import Any
from uuid import UUID
from urllib.parse import parse_qs, urlparse
from uuid import uuid4

import httpx
import pytest
from cryptography.fernet import Fernet

from learning_platform.authentication.exceptions import InvalidCredentialsError
from learning_platform.authentication.principal import AuthenticatedPrincipal
from learning_platform.authentication.providers.oidc.api_bearer import OIDCProviderConfig
from learning_platform.authentication.providers.oidc.interactive import (
    InteractiveOIDCConfig,
    InteractiveOIDCService,
)


class FakeOIDCProvider:
    async def get_metadata(self) -> dict[str, object]:
        return {
            "authorization_endpoint": "https://identity.example.test/authorize",
            "token_endpoint": "https://identity.example.test/token",
        }

    async def validate_interactive_id_token(
        self, token: str, expected_nonce: str
    ) -> dict[str, object]:
        assert token == "signed-id-token"
        return {
            "iss": "https://identity.example.test",
            "sub": "oidc-user-9",
            "nonce": expected_nonce,
            "email": "person@example.test",
        }


class FakeSessionStore:
    def __init__(self) -> None:
        self.states: dict[str, datetime] = {}
        self.sessions: dict[str, dict[str, object]] = {}

    async def purge_expired_login_states(self, now: datetime) -> None:
        self.states = {key: expiry for key, expiry in self.states.items() if expiry > now}

    async def create_login_state(self, state_hash: str, expires_at: datetime) -> None:
        self.states[state_hash] = expires_at

    async def consume_login_state(self, state_hash: str, now: datetime) -> bool:
        expiry = self.states.pop(state_hash, None)
        return expiry is not None and expiry > now

    async def create_session(
        self,
        token_hash: str,
        csrf_token_hash: str,
        principal: AuthenticatedPrincipal,
        expires_at: datetime,
    ) -> UUID:
        session_id = uuid4()
        self.sessions[token_hash] = {
            "csrf": csrf_token_hash,
            "principal": principal,
            "expires_at": expires_at,
        }
        return session_id

    async def load_session(
        self, token_hash: str, now: datetime, idle_timeout_seconds: int
    ) -> None:
        return None

    async def revoke_session(self, token_hash: str, now: datetime) -> None:
        self.sessions.pop(token_hash, None)


def _config() -> InteractiveOIDCConfig:
    provider = OIDCProviderConfig(
        name="test-oidc",
        issuer="https://identity.example.test",
        audience="https://lp-api.example.test",
        client_id="lp-web-client",
        discovery_url="https://identity.example.test/.well-known/openid-configuration",
    )
    return InteractiveOIDCConfig(
        provider=provider,
        redirect_uri="https://lp.example.test/auth/callback",
        transaction_encryption_key=Fernet.generate_key().decode("ascii"),
    )


@pytest.mark.asyncio
async def test_interactive_login_uses_state_nonce_pkce_and_creates_session(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token_request: dict[str, list[str]] = {}

    async def handler(request: httpx.Request) -> httpx.Response:
        token_request.update(parse_qs(request.content.decode()))
        return httpx.Response(200, json={"id_token": "signed-id-token"})

    transport = httpx.MockTransport(handler)
    original_client = httpx.AsyncClient

    def client_factory(*args: Any, **kwargs: Any) -> httpx.AsyncClient:
        kwargs["transport"] = transport
        return original_client(*args, **kwargs)

    monkeypatch.setattr(httpx, "AsyncClient", client_factory)
    store = FakeSessionStore()
    service = InteractiveOIDCService(
        _config(),
        FakeOIDCProvider(),  # type: ignore[arg-type]
        store,  # type: ignore[arg-type]
    )
    try:
        authorization_url, encrypted = await service.begin_login("/courses")
        query = parse_qs(urlparse(authorization_url).query)
        assert query["response_type"] == ["code"]
        assert query["code_challenge_method"] == ["S256"]
        assert query["state"][0] in authorization_url
        state = query["state"][0]

        result = await service.complete_login("authorization-code", state, encrypted)
        assert result.principal.identity_key == (
            "https://identity.example.test",
            "oidc-user-9",
        )
        assert result.return_to == "/courses"
        assert result.session_token
        assert result.csrf_token
        assert token_request["code_verifier"]
        assert token_request["code"] == ["authorization-code"]
        assert len(store.sessions) == 1

        with pytest.raises(InvalidCredentialsError):
            await service.complete_login("authorization-code", state, encrypted)
    finally:
        await service.aclose()


@pytest.mark.asyncio
async def test_interactive_login_rejects_external_return_to() -> None:
    service = InteractiveOIDCService(
        _config(),
        FakeOIDCProvider(),  # type: ignore[arg-type]
        FakeSessionStore(),  # type: ignore[arg-type]
    )
    try:
        with pytest.raises(InvalidCredentialsError):
            await service.begin_login("https://attacker.example/")
    finally:
        await service.aclose()


@pytest.mark.asyncio
async def test_interactive_login_rejects_redirect_from_token_endpoint(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(302, json={"id_token": "signed-id-token"})

    transport = httpx.MockTransport(handler)
    original_client = httpx.AsyncClient

    def client_factory(*args: Any, **kwargs: Any) -> httpx.AsyncClient:
        kwargs["transport"] = transport
        return original_client(*args, **kwargs)

    monkeypatch.setattr(httpx, "AsyncClient", client_factory)
    store = FakeSessionStore()
    config = _config()
    service = InteractiveOIDCService(
        config,
        FakeOIDCProvider(),  # type: ignore[arg-type]
        store,  # type: ignore[arg-type]
    )
    try:
        _, encrypted = await service.begin_login()
        from cryptography.fernet import Fernet

        payload = json.loads(
            Fernet(config.transaction_encryption_key.encode()).decrypt(encrypted.encode())
        )
        with pytest.raises(InvalidCredentialsError):
            await service.complete_login("authorization-code", payload["state"], encrypted)
        assert not store.sessions
    finally:
        await service.aclose()

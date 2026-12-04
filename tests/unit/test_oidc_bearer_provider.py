"""Tests for configured OIDC JWT bearer validation."""
from __future__ import annotations

import json
import time
from typing import Any

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from starlette.requests import Request

from learning_platform.authentication.exceptions import (
    AuthenticationUnavailableError,
    InvalidCredentialsError,
)
from learning_platform.authentication.providers.oidc import (
    OIDCJWTBearerProvider,
    OIDCProviderConfig,
)


def _request(token: str) -> Request:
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
            "headers": [(b"authorization", f"Bearer {token}".encode())],
            "client": ("127.0.0.1", 1234),
            "server": ("testserver", 443),
        },
        receive,
    )


@pytest.mark.asyncio
async def test_oidc_provider_validates_issuer_audience_and_signature(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    issuer = "https://identity.example.test"
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public_key = private_key.public_key()
    jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(public_key))
    jwk.update({"kid": "key-1", "use": "sig", "alg": "RS256"})
    payload = {
        "iss": issuer,
        "sub": "person-7",
        "aud": "learning-platform-api",
        "iat": int(time.time()),
        "exp": int(time.time()) + 600,
        "roles": ["learner"],
        "scp": "resource.read resource.write",
    }
    token = jwt.encode(payload, private_key, algorithm="RS256", headers={"kid": "key-1"})

    async def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/.well-known/openid-configuration":
            return httpx.Response(
                200,
                json={
                    "issuer": issuer,
                    "jwks_uri": f"{issuer}/keys",
                },
            )
        if request.url.path == "/keys":
            return httpx.Response(200, json={"keys": [jwk]})
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    original_client = httpx.AsyncClient

    def client_factory(*args: Any, **kwargs: Any) -> httpx.AsyncClient:
        kwargs["transport"] = transport
        return original_client(*args, **kwargs)

    monkeypatch.setattr(httpx, "AsyncClient", client_factory)
    provider = OIDCJWTBearerProvider(
        OIDCProviderConfig(
            name="test-oidc",
            issuer=issuer,
            audience="learning-platform-api",
            client_id="learning-platform-web",
            discovery_url=f"{issuer}/.well-known/openid-configuration",
            roles_claim="roles",
            permissions_claim="scp",
        )
    )
    try:
        principal = await provider.authenticate_api(_request(token))
        assert principal.identity_key == (issuer, "person-7")
        assert principal.roles == frozenset({"learner"})
        assert principal.permissions == frozenset({"resource.read", "resource.write"})
    finally:
        await provider.aclose()


@pytest.mark.asyncio
async def test_oidc_provider_rejects_wrong_audience(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    issuer = "https://identity.example.test"
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(private_key.public_key()))
    jwk.update({"kid": "key-1", "use": "sig", "alg": "RS256"})
    token = jwt.encode(
        {
            "iss": issuer,
            "sub": "person-7",
            "aud": "another-api",
            "exp": int(time.time()) + 600,
        },
        private_key,
        algorithm="RS256",
        headers={"kid": "key-1"},
    )

    async def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/.well-known/openid-configuration":
            return httpx.Response(200, json={"issuer": issuer, "jwks_uri": f"{issuer}/keys"})
        return httpx.Response(200, json={"keys": [jwk]})

    transport = httpx.MockTransport(handler)
    original_client = httpx.AsyncClient

    def client_factory(*args: Any, **kwargs: Any) -> httpx.AsyncClient:
        kwargs["transport"] = transport
        return original_client(*args, **kwargs)

    monkeypatch.setattr(httpx, "AsyncClient", client_factory)
    provider = OIDCJWTBearerProvider(
        OIDCProviderConfig(
            name="test-oidc",
            issuer=issuer,
            audience="learning-platform-api",
            client_id="learning-platform-web",
            discovery_url=f"{issuer}/.well-known/openid-configuration",
        )
    )
    try:
        with pytest.raises(InvalidCredentialsError):
            await provider.authenticate_api(_request(token))
    finally:
        await provider.aclose()


def test_oidc_configuration_rejects_http_discovery_url() -> None:
    with pytest.raises(ValueError, match="HTTPS"):
        OIDCProviderConfig(
            name="bad",
            issuer="https://identity.example.test",
            audience="lp-api",
            client_id="lp-web",
            discovery_url="http://identity.example.test/.well-known/openid-configuration",
        )


@pytest.mark.asyncio
async def test_oidc_provider_rejects_token_also_audienced_to_interactive_client(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    issuer = "https://identity.example.test"
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key()))
    jwk.update({"kid": "key-1", "use": "sig", "alg": "RS256"})
    token = jwt.encode(
        {
            "iss": issuer,
            "sub": "person-7",
            "aud": ["learning-platform-api", "learning-platform-web"],
            "exp": int(time.time()) + 600,
        },
        key,
        algorithm="RS256",
        headers={"kid": "key-1"},
    )

    async def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/.well-known/openid-configuration":
            return httpx.Response(200, json={"issuer": issuer, "jwks_uri": f"{issuer}/keys"})
        return httpx.Response(200, json={"keys": [jwk]})

    transport = httpx.MockTransport(handler)
    original = httpx.AsyncClient
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda *args, **kwargs: original(*args, transport=transport, **kwargs),
    )
    provider = OIDCJWTBearerProvider(
        OIDCProviderConfig(
            name="test-oidc",
            issuer=issuer,
            audience="learning-platform-api",
            client_id="learning-platform-web",
            discovery_url=f"{issuer}/.well-known/openid-configuration",
        )
    )
    try:
        with pytest.raises(InvalidCredentialsError):
            await provider.authenticate_api(_request(token))
    finally:
        await provider.aclose()


@pytest.mark.asyncio
async def test_oidc_provider_refreshes_jwks_for_rotated_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    issuer = "https://identity.example.test"
    old_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    new_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    old_jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(old_key.public_key()))
    old_jwk.update({"kid": "old", "use": "sig", "alg": "RS256"})
    new_jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(new_key.public_key()))
    new_jwk.update({"kid": "new", "use": "sig", "alg": "RS256"})
    token = jwt.encode(
        {
            "iss": issuer,
            "sub": "person-7",
            "aud": "learning-platform-api",
            "exp": int(time.time()) + 600,
        },
        new_key,
        algorithm="RS256",
        headers={"kid": "new"},
    )
    discovery_count = 0

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal discovery_count
        if request.url.path == "/.well-known/openid-configuration":
            discovery_count += 1
            return httpx.Response(200, json={"issuer": issuer, "jwks_uri": f"{issuer}/keys"})
        return httpx.Response(200, json={"keys": [old_jwk] if discovery_count == 1 else [new_jwk]})

    transport = httpx.MockTransport(handler)
    original = httpx.AsyncClient
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda *args, **kwargs: original(*args, transport=transport, **kwargs),
    )
    provider = OIDCJWTBearerProvider(
        OIDCProviderConfig(
            name="test-oidc",
            issuer=issuer,
            audience="learning-platform-api",
            client_id="learning-platform-web",
            discovery_url=f"{issuer}/.well-known/openid-configuration",
        )
    )
    try:
        principal = await provider.authenticate_api(_request(token))
        assert principal.subject == "person-7"
        assert discovery_count == 2
    finally:
        await provider.aclose()


@pytest.mark.asyncio
async def test_oidc_provider_rejects_untrusted_jwks_host(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    issuer = "https://identity.example.test"

    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"issuer": issuer, "jwks_uri": "https://attacker.example/keys"},
        )

    transport = httpx.MockTransport(handler)
    original = httpx.AsyncClient
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda *args, **kwargs: original(*args, transport=transport, **kwargs),
    )
    provider = OIDCJWTBearerProvider(
        OIDCProviderConfig(
            name="test-oidc",
            issuer=issuer,
            audience="learning-platform-api",
            client_id="learning-platform-web",
            discovery_url=f"{issuer}/.well-known/openid-configuration",
        )
    )
    try:
        with pytest.raises(AuthenticationUnavailableError):
            await provider.get_metadata()
    finally:
        await provider.aclose()


@pytest.mark.asyncio
async def test_oidc_interactive_id_token_validates_nonce_and_client_audience(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    issuer = "https://identity.example.test"
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key()))
    jwk.update({"kid": "key-1", "use": "sig", "alg": "RS256"})
    token = jwt.encode(
        {
            "iss": issuer,
            "sub": "person-7",
            "aud": "learning-platform-web",
            "exp": int(time.time()) + 600,
            "nonce": "expected-nonce",
        },
        key,
        algorithm="RS256",
        headers={"kid": "key-1"},
    )

    async def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/.well-known/openid-configuration":
            return httpx.Response(200, json={"issuer": issuer, "jwks_uri": f"{issuer}/keys"})
        return httpx.Response(200, json={"keys": [jwk]})

    transport = httpx.MockTransport(handler)
    original = httpx.AsyncClient
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda *args, **kwargs: original(*args, transport=transport, **kwargs),
    )
    provider = OIDCJWTBearerProvider(
        OIDCProviderConfig(
            name="test-oidc",
            issuer=issuer,
            audience="learning-platform-api",
            client_id="learning-platform-web",
            discovery_url=f"{issuer}/.well-known/openid-configuration",
        )
    )
    try:
        claims = await provider.validate_interactive_id_token(token, "expected-nonce")
        assert claims["sub"] == "person-7"
        with pytest.raises(InvalidCredentialsError):
            await provider.validate_interactive_id_token(token, "wrong-nonce")
    finally:
        await provider.aclose()

"""Persistence and request-resolution tests for LP-owned sessions."""
from __future__ import annotations

import hashlib
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from starlette.requests import Request

from learning_platform.authentication.exceptions import InvalidCredentialsError
from learning_platform.authentication.principal import AuthenticatedPrincipal
from learning_platform.authentication.session_resolver import SessionPrincipalResolver
from learning_platform.authentication.session_store import SqlAlchemyAuthenticationSessionStore
from learning_platform.infrastructure.persistence.models.authentication import (
    AuthenticationSessionRow,
    OIDCLoginStateRow,
)


@pytest.mark.asyncio
async def test_session_store_create_load_revoke_and_one_time_state() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(AuthenticationSessionRow.__table__.create)
        await connection.run_sync(OIDCLoginStateRow.__table__.create)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    store = SqlAlchemyAuthenticationSessionStore(factory)
    now = datetime.now(UTC)
    principal = AuthenticatedPrincipal(
        issuer="https://issuer.example.test",
        subject="subject-1",
        roles=frozenset({"learner"}),
    )
    token = "session-secret"
    csrf = "csrf-secret"
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    csrf_hash = hashlib.sha256(csrf.encode()).hexdigest()

    try:
        await store.create_session(
            token_hash,
            csrf_hash,
            principal,
            now + timedelta(hours=1),
        )
        loaded = await store.load_session(token_hash, now, 900)
        assert loaded is not None
        assert loaded.principal.identity_key == principal.identity_key
        assert loaded.principal.roles == frozenset({"learner"})
        assert loaded.csrf_token_hash == csrf_hash

        await store.revoke_session(token_hash, now)
        assert await store.load_session(token_hash, now, 900) is None

        state_hash = hashlib.sha256(b"state-1").hexdigest()
        await store.create_login_state(state_hash, now + timedelta(minutes=5))
        assert await store.consume_login_state(state_hash, now) is True
        assert await store.consume_login_state(state_hash, now) is False

        expired_hash = hashlib.sha256(b"expired-state").hexdigest()
        await store.create_login_state(expired_hash, now - timedelta(seconds=1))
        assert await store.consume_login_state(expired_hash, now) is False
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_session_resolver_requires_double_submit_csrf_for_writes() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(AuthenticationSessionRow.__table__.create)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    store = SqlAlchemyAuthenticationSessionStore(factory)
    now = datetime.now(UTC)
    principal = AuthenticatedPrincipal("https://issuer.example.test", "subject-1")
    token = "session-secret"
    csrf = "csrf-secret"
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    csrf_hash = hashlib.sha256(csrf.encode()).hexdigest()
    await store.create_session(token_hash, csrf_hash, principal, now + timedelta(hours=1))
    resolver = SessionPrincipalResolver(store)

    def request(method: str, csrf_header: str | None) -> Request:
        headers = []
        if csrf_header is not None:
            headers.append((b"x-csrf-token", csrf_header.encode()))
        scope: dict[str, Any] = {
            "type": "http",
            "http_version": "1.1",
            "method": method,
            "scheme": "https",
            "path": "/protected",
            "raw_path": b"/protected",
            "query_string": b"",
            "headers": headers,
            "client": ("127.0.0.1", 1234),
            "server": ("testserver", 443),
        }
        scope["app"] = type("App", (), {"state": type("State", (), {})()})()
        scope["app"].state = type("State", (), {"principal_resolver": None})()
        req = Request(scope)
        req._cookies = {"lp_session": token, "lp_csrf": csrf}
        return req

    try:
        resolved = await resolver(request("GET", None))
        assert resolved.identity_key == principal.identity_key
        with pytest.raises(InvalidCredentialsError):
            await resolver(request("POST", None))
        resolved_write = await resolver(request("POST", csrf))
        assert resolved_write.identity_key == principal.identity_key
    finally:
        await engine.dispose()

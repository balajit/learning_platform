"""Tests for the API's provider-neutral authentication dependency."""
from __future__ import annotations

from typing import Any

import pytest
from fastapi import FastAPI, HTTPException
from starlette.requests import Request

from learning_platform.api.auth import get_current_user
from learning_platform.authentication.principal import AuthenticatedPrincipal


def _request(app: FastAPI) -> Request:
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
            "app": app,
        },
        receive,
    )


@pytest.mark.asyncio
async def test_current_user_is_derived_from_verified_principal() -> None:
    app = FastAPI()
    principal = AuthenticatedPrincipal(
        issuer="https://identity.example.test",
        subject="stable-subject",
        email="person@example.test",
        roles=frozenset({"learner"}),
    )

    async def resolver(request: Request) -> AuthenticatedPrincipal:
        return principal

    app.state.principal_resolver = resolver
    user = await get_current_user(_request(app))

    assert user["iss"] == "https://identity.example.test"
    assert user["sub"] == "stable-subject"
    assert user["roles"] == ["learner"]
    assert "id" not in user


@pytest.mark.asyncio
async def test_current_user_fails_closed_without_resolver() -> None:
    app = FastAPI()
    with pytest.raises(HTTPException) as exc:
        await get_current_user(_request(app))
    assert exc.value.status_code == 500

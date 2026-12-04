"""Opaque LP session resolution and explicit credential-mode composition."""
from __future__ import annotations

import hashlib
import hmac
from datetime import UTC, datetime

from starlette.requests import Request

from learning_platform.authentication.exceptions import InvalidCredentialsError
from learning_platform.authentication.principal import AuthenticatedPrincipal
from learning_platform.authentication.protocols import PrincipalResolver
from learning_platform.authentication.session_store import AuthenticationSessionStore


class SessionPrincipalResolver:
    """Resolve a revocable LP session cookie and enforce CSRF on unsafe methods."""

    def __init__(
        self,
        store: AuthenticationSessionStore,
        *,
        session_cookie_name: str = "lp_session",
        csrf_cookie_name: str = "lp_csrf",
        csrf_header_name: str = "x-csrf-token",
        idle_timeout_seconds: int = 1800,
    ) -> None:
        if idle_timeout_seconds <= 0:
            raise ValueError("session idle timeout must be positive")
        self._store = store
        self._session_cookie_name = session_cookie_name
        self._csrf_cookie_name = csrf_cookie_name
        self._csrf_header_name = csrf_header_name
        self._idle_timeout_seconds = idle_timeout_seconds

    async def __call__(self, request: Request) -> AuthenticatedPrincipal:
        token = request.cookies.get(self._session_cookie_name)
        if not token:
            raise InvalidCredentialsError("LP session is missing")
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        stored = await self._store.load_session(
            token_hash, datetime.now(UTC), self._idle_timeout_seconds
        )
        if stored is None:
            raise InvalidCredentialsError("LP session is expired or revoked")

        if request.method.upper() not in {"GET", "HEAD", "OPTIONS", "TRACE"}:
            csrf_cookie = request.cookies.get(self._csrf_cookie_name, "")
            csrf_header = request.headers.get(self._csrf_header_name, "")
            if not csrf_cookie or not csrf_header or not hmac.compare_digest(
                csrf_cookie, csrf_header
            ):
                raise InvalidCredentialsError("CSRF validation failed")
            supplied_hash = hashlib.sha256(csrf_header.encode("utf-8")).hexdigest()
            if not hmac.compare_digest(supplied_hash, stored.csrf_token_hash):
                raise InvalidCredentialsError("CSRF validation failed")
        return stored.principal


class CompositePrincipalResolver:
    """Select one explicitly enabled credential mode; reject ambiguous requests."""

    def __init__(
        self,
        *,
        bearer_resolver: PrincipalResolver | None,
        session_resolver: PrincipalResolver | None,
    ) -> None:
        if bearer_resolver is None and session_resolver is None:
            raise ValueError("at least one authentication mode must be enabled")
        self._bearer_resolver = bearer_resolver
        self._session_resolver = session_resolver

    async def __call__(self, request: Request) -> AuthenticatedPrincipal:
        authorization = request.headers.get("authorization", "")
        has_bearer = authorization.lower().startswith("bearer ")
        has_session = bool(request.cookies.get("lp_session"))
        if authorization and has_session:
            raise InvalidCredentialsError("Multiple credential modes are not accepted together")
        if has_bearer and self._bearer_resolver is not None:
            return await self._bearer_resolver(request)
        if has_session and self._session_resolver is not None:
            return await self._session_resolver(request)
        if has_bearer or has_session:
            raise InvalidCredentialsError("Credential mode is not enabled")
        raise InvalidCredentialsError("Authentication credentials are required")

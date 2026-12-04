"""OIDC Authorization Code + PKCE login and LP session lifecycle."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode, urlparse

import httpx
from cryptography.fernet import Fernet, InvalidToken

from learning_platform.authentication.exceptions import (
    AuthenticationUnavailableError,
    InvalidCredentialsError,
)
from learning_platform.authentication.principal import AuthenticatedPrincipal
from learning_platform.authentication.providers.oidc.api_bearer import (
    OIDCJWTBearerProvider,
    OIDCProviderConfig,
)
from learning_platform.authentication.session_store import AuthenticationSessionStore


def _claim_values(value: object, *, split_string: bool = False) -> set[str]:
    if isinstance(value, str):
        return set(value.split()) if split_string else {value}
    if isinstance(value, list):
        return {item for item in value if isinstance(item, str)}
    return set()


@dataclass(frozen=True, slots=True)
class InteractiveOIDCConfig:
    provider: OIDCProviderConfig
    redirect_uri: str
    transaction_encryption_key: str
    client_secret: str = ""
    login_state_ttl_seconds: int = 300
    session_absolute_ttl_seconds: int = 28800

    def __post_init__(self) -> None:
        parsed = urlparse(self.redirect_uri)
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.username
            or parsed.password
            or parsed.fragment
            or parsed.port not in (None, 443)
        ):
            raise ValueError("OIDC redirect URI must be a trusted absolute HTTPS URL")
        if self.login_state_ttl_seconds <= 0 or self.session_absolute_ttl_seconds <= 0:
            raise ValueError("OIDC state and session TTLs must be positive")
        # Validate key format at application construction, not during login.
        Fernet(self.transaction_encryption_key.encode("ascii"))


@dataclass(frozen=True, slots=True)
class LoginResult:
    principal: AuthenticatedPrincipal
    session_token: str
    csrf_token: str
    return_to: str


class InteractiveOIDCService:
    """Perform external OIDC login and issue revocable LP-owned sessions."""

    def __init__(
        self,
        config: InteractiveOIDCConfig,
        provider: OIDCJWTBearerProvider,
        store: AuthenticationSessionStore,
    ) -> None:
        self._config = config
        self._provider = provider
        self._store = store
        self._fernet = Fernet(config.transaction_encryption_key.encode("ascii"))
        self._client = httpx.AsyncClient(
            timeout=httpx.Timeout(config.provider.request_timeout_seconds),
            follow_redirects=False,
        )
        self._trusted_hosts = config.provider.trusted_endpoint_hosts or frozenset(
            {urlparse(config.provider.issuer).hostname or ""}
        )

    async def aclose(self) -> None:
        await self._client.aclose()

    async def begin_login(self, return_to: str = "/") -> tuple[str, str]:
        """Create a one-time login transaction and authorization redirect."""
        safe_return_to = self._validate_return_to(return_to)
        metadata = await self._provider.get_metadata()
        authorization_endpoint = self._trusted_endpoint(metadata.get("authorization_endpoint"))
        state = secrets.token_urlsafe(32)
        nonce = secrets.token_urlsafe(32)
        verifier = secrets.token_urlsafe(64)
        challenge = base64.urlsafe_b64encode(
            hashlib.sha256(verifier.encode("ascii")).digest()
        ).rstrip(b"=").decode("ascii")
        now = datetime.now(UTC)
        await self._store.purge_expired_login_states(now)
        await self._store.create_login_state(
            hashlib.sha256(state.encode("ascii")).hexdigest(),
            now + timedelta(seconds=self._config.login_state_ttl_seconds),
        )
        transaction = {
            "state": state,
            "nonce": nonce,
            "verifier": verifier,
            "return_to": safe_return_to,
        }
        encrypted = self._fernet.encrypt(json.dumps(transaction).encode("utf-8")).decode("ascii")
        query = urlencode(
            {
                "client_id": self._config.provider.client_id,
                "response_type": "code",
                "redirect_uri": self._config.redirect_uri,
                "scope": "openid profile email",
                "state": state,
                "nonce": nonce,
                "code_challenge": challenge,
                "code_challenge_method": "S256",
            }
        )
        separator = "&" if "?" in authorization_endpoint else "?"
        return f"{authorization_endpoint}{separator}{query}", encrypted

    async def complete_login(
        self, code: str, state: str, encrypted_transaction: str
    ) -> LoginResult:
        """Validate callback, exchange code, validate ID token, and create session."""
        if not code or not state or not encrypted_transaction:
            raise InvalidCredentialsError("OIDC callback is incomplete")
        try:
            payload = json.loads(
                self._fernet.decrypt(
                    encrypted_transaction.encode("ascii"),
                    ttl=self._config.login_state_ttl_seconds,
                )
            )
        except (InvalidToken, ValueError, UnicodeError, json.JSONDecodeError) as exc:
            raise InvalidCredentialsError("OIDC login transaction is invalid or expired") from exc
        expected_state = payload.get("state")
        if not isinstance(expected_state, str) or not hmac.compare_digest(expected_state, state):
            raise InvalidCredentialsError("OIDC state validation failed")
        state_hash = hashlib.sha256(state.encode("ascii")).hexdigest()
        consumed = await self._store.consume_login_state(state_hash, datetime.now(UTC))
        if not consumed:
            raise InvalidCredentialsError("OIDC state is expired or already used")

        verifier = payload.get("verifier")
        nonce = payload.get("nonce")
        return_to = payload.get("return_to")
        if not all(isinstance(value, str) and value for value in (verifier, nonce)):
            raise InvalidCredentialsError("OIDC transaction is malformed")
        metadata = await self._provider.get_metadata()
        token_endpoint = self._trusted_endpoint(metadata.get("token_endpoint"))
        form = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": self._config.redirect_uri,
            "client_id": self._config.provider.client_id,
            "code_verifier": verifier,
        }
        if self._config.client_secret:
            form["client_secret"] = self._config.client_secret
        try:
            response = await self._client.post(token_endpoint, data=form)
            if response.status_code == 429 or response.status_code >= 500:
                raise AuthenticationUnavailableError("OIDC token endpoint is unavailable")
            if response.status_code < 200 or response.status_code >= 300:
                raise InvalidCredentialsError("OIDC authorization code was rejected")
            token_response = response.json()
        except (httpx.TimeoutException, httpx.NetworkError) as exc:
            raise AuthenticationUnavailableError("OIDC token endpoint is unavailable") from exc
        except httpx.HTTPStatusError as exc:
            raise AuthenticationUnavailableError("OIDC token endpoint is unavailable") from exc
        except ValueError as exc:
            raise AuthenticationUnavailableError("OIDC token response is malformed") from exc
        if not isinstance(token_response, dict):
            raise AuthenticationUnavailableError("OIDC token response is malformed")
        id_token = token_response.get("id_token")
        if not isinstance(id_token, str) or not id_token:
            raise InvalidCredentialsError("OIDC token response has no ID token")
        claims = await self._provider.validate_interactive_id_token(id_token, nonce)
        principal = AuthenticatedPrincipal(
            issuer=self._config.provider.issuer,
            subject=str(claims["sub"]),
            email=(
                claims.get(self._config.provider.email_claim)
                if self._config.provider.email_claim
                and isinstance(claims.get(self._config.provider.email_claim), str)
                else None
            ),
            display_name=(
                claims.get(self._config.provider.display_name_claim)
                if self._config.provider.display_name_claim
                and isinstance(claims.get(self._config.provider.display_name_claim), str)
                else None
            ),
            roles=frozenset(
                _claim_values(claims.get(self._config.provider.roles_claim))
                if self._config.provider.roles_claim else set()
            ),
            permissions=frozenset(
                _claim_values(
                    claims.get(self._config.provider.permissions_claim), split_string=True
                )
                if self._config.provider.permissions_claim else set()
            ),
            authentication_method="oidc-interactive",
        )
        session_token = secrets.token_urlsafe(32)
        csrf_token = secrets.token_urlsafe(32)
        expires_at = datetime.now(UTC) + timedelta(
            seconds=self._config.session_absolute_ttl_seconds
        )
        session_id = await self._store.create_session(
            hashlib.sha256(session_token.encode("ascii")).hexdigest(),
            hashlib.sha256(csrf_token.encode("ascii")).hexdigest(),
            principal,
            expires_at,
        )
        return LoginResult(
            principal=replace(principal, session_id=str(session_id)),
            session_token=session_token,
            csrf_token=csrf_token,
            return_to=self._validate_return_to(return_to if isinstance(return_to, str) else "/"),
        )

    async def logout(self, session_token: str) -> None:
        """Revoke the current opaque LP session."""
        if session_token:
            await self._store.revoke_session(
                hashlib.sha256(session_token.encode("utf-8")).hexdigest(),
                datetime.now(UTC),
            )

    def _trusted_endpoint(self, value: object) -> str:
        if not isinstance(value, str):
            raise AuthenticationUnavailableError("OIDC discovery endpoint is missing")
        parsed = urlparse(value)
        if (
            parsed.scheme != "https"
            or parsed.hostname not in self._trusted_hosts
            or parsed.username
            or parsed.password
            or parsed.fragment
            or parsed.port not in (None, 443)
        ):
            raise AuthenticationUnavailableError("OIDC endpoint host is not trusted")
        return value

    @staticmethod
    def _validate_return_to(value: str) -> str:
        parsed = urlparse(value)
        if (
            parsed.scheme
            or parsed.netloc
            or not value.startswith("/")
            or value.startswith("//")
            or any(ord(character) < 32 for character in value)
            or chr(92) in value
        ):
            raise InvalidCredentialsError("Post-login destination must be a local path")
        return value

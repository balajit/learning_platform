"""OIDC discovery/JWKS validation for JWT access tokens.

The discovery URL and expected issuer/audience are deployment configuration.
No endpoint is ever selected from an untrusted token claim.
"""
from __future__ import annotations

import asyncio
import hmac
import time
from dataclasses import dataclass, field
from urllib.parse import urlparse

import httpx
import jwt
from fastapi.security.utils import get_authorization_scheme_param
from starlette.requests import Request

from learning_platform.authentication.exceptions import (
    AuthenticationConfigurationError,
    AuthenticationUnavailableError,
    InvalidCredentialsError,
)
from learning_platform.authentication.principal import AuthenticatedPrincipal


@dataclass(frozen=True, slots=True)
class OIDCProviderConfig:
    """Trusted OIDC API token validation configuration."""

    name: str
    issuer: str
    audience: str | None
    client_id: str
    discovery_url: str
    algorithms: tuple[str, ...] = ("RS256",)
    cache_ttl_seconds: int = 300
    request_timeout_seconds: float = 3.0
    trusted_endpoint_hosts: frozenset[str] = field(default_factory=frozenset)
    access_token_claim: str | None = None
    access_token_claim_value: str | None = None
    roles_claim: str | None = None
    permissions_claim: str | None = None
    email_claim: str | None = "email"
    display_name_claim: str | None = "name"

    def __post_init__(self) -> None:
        name = self.name.strip().lower()
        issuer = self.issuer.strip()
        audience = self.audience.strip() if self.audience and self.audience.strip() else None
        client_id = self.client_id.strip()
        discovery_url = self.discovery_url.strip()
        if not name or not issuer or not client_id:
            raise ValueError("OIDC provider name, issuer, audience, and client ID are required")
        if audience is not None and audience == client_id:
            raise ValueError("OIDC API audience must differ from the interactive client ID")
        if not self.algorithms or any(
            alg not in {"RS256", "RS384", "RS512", "ES256", "ES384"}
            for alg in self.algorithms
        ):
            raise ValueError("OIDC algorithms must be a non-empty asymmetric allow-list")
        for value, label in ((issuer, "issuer"), (discovery_url, "discovery URL")):
            parsed = urlparse(value)
            if (
                parsed.scheme != "https"
                or not parsed.hostname
                or parsed.username
                or parsed.password
                or parsed.query
                or parsed.fragment
                or parsed.port not in (None, 443)
            ):
                raise ValueError(f"OIDC {label} must be an absolute trusted HTTPS URL")
        object.__setattr__(self, "name", name)
        object.__setattr__(self, "issuer", issuer)
        object.__setattr__(self, "audience", audience)
        object.__setattr__(self, "client_id", client_id)
        object.__setattr__(self, "discovery_url", discovery_url)
        trusted_hosts = frozenset(
            host.strip().lower() for host in self.trusted_endpoint_hosts if host.strip()
        ) or frozenset({urlparse(issuer).hostname or ""})
        if urlparse(discovery_url).hostname not in trusted_hosts:
            raise ValueError("OIDC discovery URL host is not in the trusted endpoint allow-list")
        object.__setattr__(self, "trusted_endpoint_hosts", trusted_hosts)
        if not 1 <= self.cache_ttl_seconds <= 86400:
            raise ValueError("OIDC cache TTL must be between 1 and 86400 seconds")
        if not 0.1 <= self.request_timeout_seconds <= 30:
            raise ValueError("OIDC request timeout must be between 0.1 and 30 seconds")


class OIDCJWTBearerProvider:
    """Validate configured JWT access tokens using OIDC discovery and JWKS."""

    def __init__(self, config: OIDCProviderConfig) -> None:
        self.name = config.name.strip().lower()
        self._config = config
        self._client = httpx.AsyncClient(
            timeout=httpx.Timeout(config.request_timeout_seconds),
            follow_redirects=False,
        )
        self._lock = asyncio.Lock()
        self._discovery: dict[str, object] | None = None
        self._jwks: dict[str, object] | None = None
        self._cache_expiry = 0.0

    async def aclose(self) -> None:
        """Close the provider's HTTP client during application shutdown."""
        await self._client.aclose()

    async def authenticate_api(self, request: Request) -> AuthenticatedPrincipal:
        if not self._config.audience:
            raise AuthenticationConfigurationError("OIDC API audience is not configured")
        authorization = request.headers.get("authorization", "")
        scheme, token = get_authorization_scheme_param(authorization)
        if scheme.lower() != "bearer" or not token:
            raise InvalidCredentialsError("Bearer credentials are required")
        try:
            header = jwt.get_unverified_header(token)
            kid = header.get("kid")
            algorithm = header.get("alg")
            if not isinstance(kid, str) or not kid:
                raise InvalidCredentialsError("Token signing key identifier is missing")
            if header.get("crit"):
                raise InvalidCredentialsError("Critical JWT headers are not supported")
            if algorithm not in self._config.algorithms:
                raise InvalidCredentialsError("Token signing algorithm is not allowed")
            key = await self._resolve_key(kid, refresh=False, algorithm=algorithm)
            try:
                claims = jwt.decode(
                    token,
                    key=key,
                    algorithms=list(self._config.algorithms),
                    issuer=self._config.issuer,
                    audience=self._config.audience,
                    options={"require": ["exp", "iss", "sub", "aud"]},
                )
            except jwt.PyJWTError as exc:
                # One bounded refresh handles normal signing-key rotation.
                if "key" not in str(exc).lower() and "signature" not in str(exc).lower():
                    raise
                key = await self._resolve_key(kid, refresh=True, algorithm=algorithm)
                claims = jwt.decode(
                    token,
                    key=key,
                    algorithms=list(self._config.algorithms),
                    issuer=self._config.issuer,
                    audience=self._config.audience,
                    options={"require": ["exp", "iss", "sub", "aud"]},
                )
            token_audience = claims.get("aud")
            audience_values = {token_audience} if isinstance(token_audience, str) else set(token_audience or [])
            if self._config.client_id in audience_values:
                raise InvalidCredentialsError("OIDC ID tokens are not accepted as API bearer tokens")
            if self._config.access_token_claim is not None:
                claim_value = claims.get(self._config.access_token_claim)
                if claim_value is None or (
                    self._config.access_token_claim_value is not None
                    and claim_value != self._config.access_token_claim_value
                ):
                    raise InvalidCredentialsError("Token is not an accepted API access token")
            subject = claims.get("sub")
            if not isinstance(subject, str) or not subject.strip():
                raise InvalidCredentialsError("Token subject is missing")
            return AuthenticatedPrincipal(
                issuer=self._config.issuer,
                subject=subject,
                email=(
                    claims.get(self._config.email_claim)
                    if self._config.email_claim and isinstance(claims.get(self._config.email_claim), str)
                    else None
                ),
                display_name=(
                    claims.get(self._config.display_name_claim)
                    if self._config.display_name_claim and isinstance(claims.get(self._config.display_name_claim), str)
                    else None
                ),
                roles=frozenset(
                    self._string_values(claims.get(self._config.roles_claim))
                    if self._config.roles_claim else set()
                ),
                permissions=frozenset(
                    self._string_values(claims.get(self._config.permissions_claim), split_string=True)
                    if self._config.permissions_claim else set()
                ),
                authentication_method="oidc-bearer",
            )
        except InvalidCredentialsError:
            raise
        except (httpx.TimeoutException, httpx.NetworkError, httpx.HTTPStatusError) as exc:
            raise AuthenticationUnavailableError("OIDC metadata service unavailable") from exc
        except (jwt.PyJWTError, KeyError, TypeError, ValueError) as exc:
            raise InvalidCredentialsError("Bearer token is invalid") from exc

    async def get_metadata(self) -> dict[str, object]:
        """Return trusted OIDC metadata after bounded discovery refresh."""
        async with self._lock:
            if self._discovery is None or time.monotonic() >= self._cache_expiry:
                await self._refresh_metadata()
            assert self._discovery is not None
            return dict(self._discovery)

    async def validate_interactive_id_token(
        self, token: str, expected_nonce: str
    ) -> dict[str, object]:
        """Validate an OIDC ID token for the configured interactive client."""
        try:
            header = jwt.get_unverified_header(token)
            kid = header.get("kid")
            algorithm = header.get("alg")
            if not isinstance(kid, str) or not kid:
                raise InvalidCredentialsError("ID token signing key identifier is missing")
            if header.get("crit"):
                raise InvalidCredentialsError("Critical JWT headers are not supported")
            if algorithm not in self._config.algorithms:
                raise InvalidCredentialsError("ID token signing algorithm is not allowed")
            key = await self._resolve_key(kid, refresh=False, algorithm=algorithm)
            try:
                claims = jwt.decode(
                    token,
                    key=key,
                    algorithms=list(self._config.algorithms),
                    issuer=self._config.issuer,
                    audience=self._config.client_id,
                    options={"require": ["exp", "iss", "sub", "aud"]},
                )
            except jwt.PyJWTError as exc:
                if "key" not in str(exc).lower() and "signature" not in str(exc).lower():
                    raise
                key = await self._resolve_key(kid, refresh=True, algorithm=algorithm)
                claims = jwt.decode(
                    token,
                    key=key,
                    algorithms=list(self._config.algorithms),
                    issuer=self._config.issuer,
                    audience=self._config.client_id,
                    options={"require": ["exp", "iss", "sub", "aud"]},
                )
            nonce = claims.get("nonce")
            if not isinstance(nonce, str) or not hmac.compare_digest(nonce, expected_nonce):
                raise InvalidCredentialsError("OIDC nonce validation failed")
            audience = claims.get("aud")
            audience_values = [audience] if isinstance(audience, str) else audience
            if isinstance(audience_values, list) and len(audience_values) > 1:
                if claims.get("azp") != self._config.client_id:
                    raise InvalidCredentialsError("OIDC authorized-party validation failed")
            authorized_party = claims.get("azp")
            if authorized_party is not None and authorized_party != self._config.client_id:
                raise InvalidCredentialsError("OIDC authorized-party validation failed")
            subject = claims.get("sub")
            if not isinstance(subject, str) or not subject.strip():
                raise InvalidCredentialsError("OIDC ID token subject is missing")
            return claims
        except InvalidCredentialsError:
            raise
        except (httpx.TimeoutException, httpx.NetworkError, httpx.HTTPStatusError) as exc:
            raise AuthenticationUnavailableError("OIDC metadata service unavailable") from exc
        except (jwt.PyJWTError, KeyError, TypeError, ValueError) as exc:
            raise InvalidCredentialsError("OIDC ID token is invalid") from exc

    @staticmethod
    def _string_values(value: object, *, split_string: bool = False) -> set[str]:
        if isinstance(value, str):
            return set(value.split()) if split_string else {value}
        if isinstance(value, list):
            return {item for item in value if isinstance(item, str)}
        return set()

    async def _resolve_key(
        self, kid: str, *, refresh: bool, algorithm: str | None = None
    ) -> object:
        async with self._lock:
            if refresh or self._jwks is None or time.monotonic() >= self._cache_expiry:
                await self._refresh_metadata()
            assert self._jwks is not None
            keys = self._jwks.get("keys")
            if not isinstance(keys, list):
                raise AuthenticationUnavailableError("OIDC JWKS response is malformed")
            matching_keys = [
                item for item in keys if isinstance(item, dict) and item.get("kid") == kid
            ]
            if len(matching_keys) > 1:
                raise AuthenticationUnavailableError("OIDC JWKS contains duplicate key identifiers")
            for item in matching_keys:
                if item.get("use", "sig") != "sig" or item.get("alg") not in (None, algorithm):
                    continue
                key_ops = item.get("key_ops")
                if key_ops is not None and (
                    not isinstance(key_ops, list) or "verify" not in key_ops
                ):
                    continue
                try:
                    return jwt.PyJWK.from_dict(item).key
                except (jwt.PyJWTError, ValueError, TypeError) as exc:
                    raise AuthenticationUnavailableError("OIDC signing key is unusable") from exc
            if not refresh:
                await self._refresh_metadata()
                assert self._jwks is not None
                refreshed_keys = self._jwks.get("keys")
                if isinstance(refreshed_keys, list):
                    refreshed_matches = [
                        item
                        for item in refreshed_keys
                        if isinstance(item, dict) and item.get("kid") == kid
                    ]
                    if len(refreshed_matches) > 1:
                        raise AuthenticationUnavailableError(
                            "OIDC JWKS contains duplicate key identifiers"
                        )
                    for item in refreshed_matches:
                        key_ops = item.get("key_ops")
                        if item.get("use", "sig") != "sig" or item.get("alg") not in (None, algorithm):
                            continue
                        if key_ops is not None and (
                            not isinstance(key_ops, list) or "verify" not in key_ops
                        ):
                            continue
                        try:
                            return jwt.PyJWK.from_dict(item).key
                        except (jwt.PyJWTError, ValueError, TypeError) as exc:
                            raise AuthenticationUnavailableError("OIDC signing key is unusable") from exc
            raise InvalidCredentialsError("Token signing key is unknown")

    async def _refresh_metadata(self) -> None:
        try:
            discovery_response = await self._client.get(self._config.discovery_url)
            discovery_response.raise_for_status()
            try:
                discovery = discovery_response.json()
            except ValueError as exc:
                raise AuthenticationUnavailableError("OIDC discovery response is malformed") from exc
            if not isinstance(discovery, dict) or discovery.get("issuer") != self._config.issuer:
                raise AuthenticationUnavailableError("OIDC discovery issuer mismatch")
            jwks_uri = discovery.get("jwks_uri")
            if not isinstance(jwks_uri, str):
                raise AuthenticationUnavailableError("OIDC discovery has no JWKS URI")
            parsed = urlparse(jwks_uri)
            allowed_hosts = self._config.trusted_endpoint_hosts or frozenset(
                {urlparse(self._config.issuer).hostname or ""}
            )
            if (
                parsed.scheme != "https"
                or parsed.hostname not in allowed_hosts
                or parsed.username
                or parsed.password
                or parsed.fragment
                or parsed.port not in (None, 443)
            ):
                raise AuthenticationUnavailableError("OIDC JWKS host is not trusted")
            jwks_response = await self._client.get(jwks_uri)
            jwks_response.raise_for_status()
            try:
                jwks = jwks_response.json()
            except ValueError as exc:
                raise AuthenticationUnavailableError("OIDC JWKS response is malformed") from exc
            if not isinstance(jwks, dict) or not isinstance(jwks.get("keys"), list):
                raise AuthenticationUnavailableError("OIDC JWKS response is malformed")
            self._discovery = discovery
            self._jwks = jwks
            self._cache_expiry = time.monotonic() + self._config.cache_ttl_seconds
        except (httpx.TimeoutException, httpx.NetworkError, httpx.HTTPStatusError) as exc:
            raise AuthenticationUnavailableError("OIDC metadata service unavailable") from exc

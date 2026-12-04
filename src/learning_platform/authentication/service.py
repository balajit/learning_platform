"""Provider-neutral resolver implementations."""
from __future__ import annotations

from starlette.requests import Request

from learning_platform.authentication.exceptions import (
    AuthenticationConfigurationError,
    AuthenticationUnavailableError,
    InvalidCredentialsError,
)
from learning_platform.authentication.principal import AuthenticatedPrincipal
from learning_platform.authentication.registry import AuthenticationRegistry


class ConfiguredProviderResolver:
    """Dispatch requests to one explicitly configured provider.

    The provider name is fixed at construction and is never selected from a
    request header, query parameter, or token claim.
    """
    def __init__(self, registry: AuthenticationRegistry, provider_name: str) -> None:
        self._provider = registry.get(provider_name)

    async def __call__(self, request: Request) -> AuthenticatedPrincipal:
        try:
            return await self._provider.authenticate_api(request)
        except (
            InvalidCredentialsError,
            AuthenticationUnavailableError,
            AuthenticationConfigurationError,
        ):
            raise
        except Exception as exc:
            raise AuthenticationConfigurationError(
                "authentication provider failed unexpectedly"
            ) from exc

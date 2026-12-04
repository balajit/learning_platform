"""Generic callback adapter for deployment-owned authentication authorities."""
from __future__ import annotations

from collections.abc import Awaitable, Callable

from starlette.requests import Request

from learning_platform.authentication.exceptions import AuthenticationConfigurationError
from learning_platform.authentication.principal import AuthenticatedPrincipal


class CallbackAuthenticationProvider:
    """Adapt a trusted async deployment callback to the LP provider contract.

    The callback is supplied by the application composition root. It may
    validate a proprietary token, query an authoritative active-session
    service, and map trusted claims. No callback or identity source is selected
    by request input.
    """

    def __init__(
        self,
        name: str,
        authenticate: Callable[[Request], Awaitable[AuthenticatedPrincipal]],
    ) -> None:
        normalized = name.strip().lower()
        if not normalized:
            raise ValueError("custom authentication provider name is required")
        self.name = normalized
        self._authenticate = authenticate

    async def authenticate_api(self, request: Request) -> AuthenticatedPrincipal:
        principal = await self._authenticate(request)
        if not isinstance(principal, AuthenticatedPrincipal):
            raise AuthenticationConfigurationError(
                "custom authentication callback returned an invalid principal"
            )
        return principal

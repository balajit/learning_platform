"""Provider-neutral authentication protocols."""
from __future__ import annotations

from typing import Protocol

from starlette.requests import Request

from learning_platform.authentication.principal import AuthenticatedPrincipal


class PrincipalResolver(Protocol):
    """Resolve the authenticated principal for one inbound API request."""
    async def __call__(self, request: Request) -> AuthenticatedPrincipal:
        """Validate configured credentials and return a trusted principal."""
        ...

class ApiAuthenticationProvider(Protocol):
    """Validate API credentials for a configured identity authority."""
    name: str
    async def authenticate_api(self, request: Request) -> AuthenticatedPrincipal:
        """Authenticate one API request."""
        ...

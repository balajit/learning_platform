"""FastAPI integration for provider-neutral principal resolution."""
from __future__ import annotations

import logging
from typing import cast

from fastapi import HTTPException, Request, status

from learning_platform.authentication.exceptions import (
    AuthenticationConfigurationError,
    AuthenticationUnavailableError,
    InvalidCredentialsError,
)
from learning_platform.authentication.principal import AuthenticatedPrincipal
from learning_platform.authentication.protocols import PrincipalResolver

_LOG = logging.getLogger(__name__)


async def resolve_current_principal(request: Request) -> AuthenticatedPrincipal:
    """Resolve the principal from this app instance's configured resolver.

    Resolver configuration is app-scoped; there is deliberately no global
    default, local JWT decoder, identity header, or request-selected provider.
    """
    resolver = getattr(request.app.state, "principal_resolver", None)
    if resolver is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Authentication is not configured",
        )
    try:
        principal = await cast("PrincipalResolver", resolver)(request)
    except InvalidCredentialsError as exc:
        headers = (
            {"WWW-Authenticate": "Bearer"}
            if request.headers.get("authorization", "").lower().startswith("bearer ")
            else {}
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
            headers=headers,
        ) from exc
    except AuthenticationUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication authority is unavailable",
        ) from exc
    except AuthenticationConfigurationError as exc:
        _LOG.error("Authentication configuration failure: %s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Authentication is not configured",
        ) from exc
    if not isinstance(principal, AuthenticatedPrincipal):
        _LOG.error("Principal resolver returned an invalid principal type")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication is not configured",
        )
    return principal

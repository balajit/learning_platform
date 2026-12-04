"""Request-level enforcement of current LP organization permissions."""
from __future__ import annotations

import logging
from collections.abc import Callable
from uuid import UUID

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.api.deps import get_session
from learning_platform.authentication.dependencies import resolve_current_principal
from learning_platform.authentication.principal import AuthenticatedPrincipal
from learning_platform.services.organization_authorization_service import (
    OrganizationAuthorizationService,
    OrganizationPermissionDenied,
)

_LOG = logging.getLogger(__name__)


def require_organization_permission(permission: str) -> Callable[..., object]:
    """Build a dependency for a route with an organization_id path parameter.

    The path identifier selects the authorization scope; it never proves
    membership. Every request resolves the verified external identity to an
    LP principal and reads current membership and grants from persistence.
    """
    normalized_permission = permission.strip()
    if not normalized_permission:
        raise ValueError("permission must not be empty")

    async def dependency(
        request: Request,
        session: AsyncSession = Depends(get_session),
        principal: AuthenticatedPrincipal = Depends(resolve_current_principal),
    ) -> UUID:
        raw_organization_id = request.path_params.get("organization_id")
        try:
            organization_id = UUID(str(raw_organization_id))
        except (TypeError, ValueError) as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A valid organization_id path parameter is required",
            ) from exc

        try:
            return await OrganizationAuthorizationService(session).require_permission(
                issuer=principal.issuer,
                subject=principal.subject,
                organization_id=organization_id,
                permission=normalized_permission,
            )
        except OrganizationPermissionDenied as exc:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Forbidden",
            ) from exc
        except SQLAlchemyError as exc:
            _LOG.exception("LP authorization persistence unavailable")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Authorization authority is unavailable",
            ) from exc

    return dependency

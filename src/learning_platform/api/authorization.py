"""FastAPI dependencies for live organization-scoped authorization."""
from __future__ import annotations

from collections.abc import Callable
from uuid import UUID

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.api.deps import get_session
from learning_platform.authentication.dependencies import resolve_current_principal
from learning_platform.authentication.principal import AuthenticatedPrincipal
from learning_platform.authorization.service import (
    AuthorizationContext,
    OrganizationAuthorizationService,
)


def require_permissions(*permissions: str) -> Callable[..., object]:
    """Require active organization membership and every persisted permission."""

    if not permissions or any(not permission.strip() for permission in permissions):
        raise ValueError("at least one non-empty permission is required")

    async def dependency(
        principal: AuthenticatedPrincipal = Depends(resolve_current_principal),
        organization_id: UUID = Header(..., alias="X-Organization-ID"),
        session: AsyncSession = Depends(get_session),
    ) -> AuthorizationContext:
        try:
            context = await OrganizationAuthorizationService(session).resolve(
                principal, organization_id
            )
        except SQLAlchemyError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Authorization authority is unavailable",
            ) from exc
        if context is None or not set(permissions).issubset(context.permissions):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")
        return context

    return dependency


def require_permission(permission: str) -> Callable[..., object]:
    """Require one permission from the selected organization."""

    return require_permissions(permission)

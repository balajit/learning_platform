"""FastAPI dependencies for live organization-scoped authorization."""
from __future__ import annotations

from collections.abc import Callable
from uuid import UUID

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.authentication.dependencies import resolve_current_principal
from learning_platform.authentication.principal import AuthenticatedPrincipal
from learning_platform.authorization.service import (
    AuthorizationContext,
    OrganizationAuthorizationService,
)
from learning_platform.api.deps import get_session


def require_permission(permission: str) -> Callable[..., object]:
    """Require active organization membership and a persisted effective permission."""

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
        if context is None or permission not in context.permissions:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")
        return context

    return dependency

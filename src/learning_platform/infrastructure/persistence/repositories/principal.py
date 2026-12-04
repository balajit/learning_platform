"""Repository for canonical principals and external identity mappings."""
from __future__ import annotations

from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.infrastructure.persistence.models.principal import (
    ExternalIdentityRow,
    PrincipalRow,
)
from learning_platform.infrastructure.persistence.repositories.base import BaseRepository


class PrincipalIdentityRepository(BaseRepository[PrincipalRow]):
    """Resolve exact issuer/subject identities; never merge by profile attributes."""

    model_class = PrincipalRow

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)

    async def create_principal(self, *, status: str = "active") -> PrincipalRow:
        """Create a canonical principal without implicitly granting membership."""
        normalized_status = status.strip().lower()
        if normalized_status not in {"active", "suspended", "disabled"}:
            raise ValueError("principal status must be active, suspended, or disabled")
        row = PrincipalRow(id=uuid4(), status=normalized_status)
        self._session.add(row)
        await self._session.flush()
        return row

    async def bind_external_identity(
        self, principal_id: UUID, *, issuer: str, subject: str
    ) -> ExternalIdentityRow:
        """Explicitly bind a verified external identity to an existing principal.

        The unique database constraint on (issuer, subject) is the concurrency
        authority. IntegrityError is intentionally allowed to propagate.
        """
        normalized_issuer = issuer.strip()
        normalized_subject = subject.strip()
        if not normalized_issuer or not normalized_subject:
            raise ValueError("issuer and subject must not be empty")
        principal = await self._session.get(PrincipalRow, principal_id)
        if principal is None:
            raise LookupError("LP principal not found")
        row = ExternalIdentityRow(
            id=uuid4(),
            principal_id=principal_id,
            issuer=normalized_issuer,
            subject=normalized_subject,
        )
        self._session.add(row)
        await self._session.flush()
        return row

    async def find_by_identity(self, *, issuer: str, subject: str) -> PrincipalRow | None:
        """Return the principal for an exact issuer/subject pair, if provisioned."""
        normalized_issuer = issuer.strip()
        normalized_subject = subject.strip()
        if not normalized_issuer or not normalized_subject:
            return None
        result = await self._session.execute(
            select(PrincipalRow)
            .join(ExternalIdentityRow, ExternalIdentityRow.principal_id == PrincipalRow.id)
            .where(
                ExternalIdentityRow.issuer == normalized_issuer,
                ExternalIdentityRow.subject == normalized_subject,
            )
        )
        return result.scalar_one_or_none()

    async def list_external_identities(self, principal_id: UUID) -> list[ExternalIdentityRow]:
        """List explicitly linked external identities for a canonical principal."""
        result = await self._session.execute(
            select(ExternalIdentityRow)
            .where(ExternalIdentityRow.principal_id == principal_id)
            .order_by(ExternalIdentityRow.issuer, ExternalIdentityRow.subject)
        )
        return list(result.scalars().all())

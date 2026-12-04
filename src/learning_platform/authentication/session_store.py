"""Contracts and SQLAlchemy implementation for durable LP auth state."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Protocol
from uuid import UUID

from sqlalchemy import case, delete, select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from learning_platform.authentication.exceptions import AuthenticationUnavailableError
from learning_platform.authentication.principal import AuthenticatedPrincipal
from learning_platform.infrastructure.persistence.models.authentication import (
    AuthenticationSessionRow,
    OIDCLoginStateRow,
)


@dataclass(frozen=True, slots=True)
class StoredSession:
    id: UUID
    principal: AuthenticatedPrincipal
    csrf_token_hash: str
    created_at: datetime
    last_seen_at: datetime
    expires_at: datetime


class AuthenticationSessionStore(Protocol):
    async def create_session(
        self,
        token_hash: str,
        csrf_token_hash: str,
        principal: AuthenticatedPrincipal,
        expires_at: datetime,
    ) -> UUID: ...

    async def load_session(
        self, token_hash: str, now: datetime, idle_timeout_seconds: int
    ) -> StoredSession | None: ...

    async def revoke_session(self, token_hash: str, now: datetime) -> None: ...

    async def purge_expired_login_states(self, now: datetime) -> None: ...

    async def create_login_state(self, state_hash: str, expires_at: datetime) -> None: ...

    async def consume_login_state(self, state_hash: str, now: datetime) -> bool: ...


class SqlAlchemyAuthenticationSessionStore:
    """Durable multi-instance session and one-time login-state storage."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def create_session(
        self,
        token_hash: str,
        csrf_token_hash: str,
        principal: AuthenticatedPrincipal,
        expires_at: datetime,
    ) -> UUID:
        try:
            async with self._session_factory() as session:
                row = AuthenticationSessionRow(
                    token_hash=token_hash,
                    csrf_token_hash=csrf_token_hash,
                    issuer=principal.issuer,
                    subject=principal.subject,
                    email=principal.email,
                    display_name=principal.display_name,
                    roles=sorted(principal.roles),
                    permissions=sorted(principal.permissions),
                    expires_at=expires_at,
                )
                session.add(row)
                await session.commit()
                return row.id
        except SQLAlchemyError as exc:
            raise AuthenticationUnavailableError(
                "LP authentication store is unavailable"
            ) from exc

    async def load_session(
        self, token_hash: str, now: datetime, idle_timeout_seconds: int
    ) -> StoredSession | None:
        try:
            async with self._session_factory() as session:
                row = await session.scalar(
                    select(AuthenticationSessionRow).where(
                        AuthenticationSessionRow.token_hash == token_hash,
                        AuthenticationSessionRow.revoked_at.is_(None),
                        AuthenticationSessionRow.expires_at > now,
                        AuthenticationSessionRow.last_seen_at
                        > now - timedelta(seconds=idle_timeout_seconds),
                    )
                )
                if row is None:
                    return None
                touch_result = await session.execute(
                    update(AuthenticationSessionRow)
                    .where(
                        AuthenticationSessionRow.id == row.id,
                        AuthenticationSessionRow.revoked_at.is_(None),
                        AuthenticationSessionRow.expires_at > now,
                        AuthenticationSessionRow.last_seen_at
                        > now - timedelta(seconds=idle_timeout_seconds),
                    )
                    .values(
                        last_seen_at=case(
                            (AuthenticationSessionRow.last_seen_at < now, now),
                            else_=AuthenticationSessionRow.last_seen_at,
                        )
                    )
                    .returning(AuthenticationSessionRow.id)
                    .execution_options(synchronize_session=False)
                )
                if touch_result.scalar_one_or_none() is None:
                    await session.rollback()
                    return None
                await session.commit()
                await session.refresh(row)
                principal = AuthenticatedPrincipal(
                    issuer=row.issuer,
                    subject=row.subject,
                    email=row.email,
                    display_name=row.display_name,
                    roles=frozenset(row.roles or []),
                    permissions=frozenset(row.permissions or []),
                    session_id=str(row.id),
                    authentication_method="oidc-session",
                )
                return StoredSession(
                    id=row.id,
                    principal=principal,
                    csrf_token_hash=row.csrf_token_hash,
                    created_at=row.created_at,
                    last_seen_at=row.last_seen_at,
                    expires_at=row.expires_at,
                )
        except SQLAlchemyError as exc:
            raise AuthenticationUnavailableError(
                "LP authentication store is unavailable"
            ) from exc

    async def revoke_session(self, token_hash: str, now: datetime) -> None:
        try:
            async with self._session_factory() as session:
                await session.execute(
                    update(AuthenticationSessionRow)
                    .where(
                        AuthenticationSessionRow.token_hash == token_hash,
                        AuthenticationSessionRow.revoked_at.is_(None),
                    )
                    .values(revoked_at=now)
                )
                await session.commit()
        except SQLAlchemyError as exc:
            raise AuthenticationUnavailableError(
                "LP authentication store is unavailable"
            ) from exc

    async def purge_expired_login_states(self, now: datetime) -> None:
        try:
            async with self._session_factory() as session:
                await session.execute(
                    delete(OIDCLoginStateRow).where(OIDCLoginStateRow.expires_at <= now)
                )
                await session.commit()
        except SQLAlchemyError as exc:
            raise AuthenticationUnavailableError(
                "LP authentication store is unavailable"
            ) from exc

    async def create_login_state(self, state_hash: str, expires_at: datetime) -> None:
        try:
            async with self._session_factory() as session:
                session.add(OIDCLoginStateRow(state_hash=state_hash, expires_at=expires_at))
                await session.commit()
        except SQLAlchemyError as exc:
            raise AuthenticationUnavailableError(
                "LP authentication store is unavailable"
            ) from exc

    async def consume_login_state(self, state_hash: str, now: datetime) -> bool:
        try:
            async with self._session_factory() as session:
                result = await session.execute(
                    delete(OIDCLoginStateRow).where(
                        OIDCLoginStateRow.state_hash == state_hash,
                        OIDCLoginStateRow.expires_at > now,
                    )
                    .returning(OIDCLoginStateRow.state_hash)
                    .execution_options(synchronize_session=False)
                )
                await session.commit()
                return result.scalar_one_or_none() is not None
        except SQLAlchemyError as exc:
            raise AuthenticationUnavailableError(
                "LP authentication store is unavailable"
            ) from exc

"""Persistence tests for canonical LP principals and external identities."""
from __future__ import annotations

from uuid import uuid4

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from learning_platform.infrastructure.persistence.models.principal import (
    ExternalIdentityRow,
    PrincipalRow,
)
from learning_platform.infrastructure.persistence.repositories.principal import (
    PrincipalIdentityRepository,
)


@pytest.mark.asyncio
async def test_external_identity_is_issuer_scoped_and_explicitly_linkable() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(PrincipalRow.__table__.create)
        await connection.run_sync(ExternalIdentityRow.__table__.create)
    factory = async_sessionmaker(engine, expire_on_commit=False)

    try:
        async with factory() as session:
            repository = PrincipalIdentityRepository(session)
            principal = await repository.create_principal()
            await repository.bind_external_identity(
                principal.id, issuer="https://issuer-a.example", subject="same-subject"
            )
            await repository.bind_external_identity(
                principal.id, issuer="https://issuer-b.example", subject="same-subject"
            )
            await session.commit()

        async with factory() as session:
            repository = PrincipalIdentityRepository(session)
            issuer_a = await repository.find_by_identity(
                issuer="https://issuer-a.example", subject="same-subject"
            )
            issuer_b = await repository.find_by_identity(
                issuer="https://issuer-b.example", subject="same-subject"
            )
            assert issuer_a is not None and issuer_b is not None
            assert issuer_a.id == issuer_b.id
            assert len(await repository.list_external_identities(issuer_a.id)) == 2
            assert await repository.find_by_identity(
                issuer="https://issuer-c.example", subject="same-subject"
            ) is None
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_same_issuer_subject_cannot_map_to_two_principals() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(PrincipalRow.__table__.create)
        await connection.run_sync(ExternalIdentityRow.__table__.create)
    factory = async_sessionmaker(engine, expire_on_commit=False)

    try:
        async with factory() as session:
            repository = PrincipalIdentityRepository(session)
            first = await repository.create_principal()
            second = await repository.create_principal()
            await repository.bind_external_identity(
                first.id, issuer="https://issuer.example", subject="subject"
            )
            await session.commit()

        async with factory() as session:
            repository = PrincipalIdentityRepository(session)
            with pytest.raises(IntegrityError):
                await repository.bind_external_identity(
                    second.id, issuer="https://issuer.example", subject="subject"
                )
            await session.rollback()
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_distinct_external_identities_are_not_automatically_linked_and_blank_identity_is_rejected() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(PrincipalRow.__table__.create)
        await connection.run_sync(ExternalIdentityRow.__table__.create)
    factory = async_sessionmaker(engine, expire_on_commit=False)

    try:
        async with factory() as session:
            repository = PrincipalIdentityRepository(session)
            first = await repository.create_principal()
            second = await repository.create_principal()
            await repository.bind_external_identity(
                first.id, issuer="https://issuer-a.example", subject="a"
            )
            await repository.bind_external_identity(
                second.id, issuer="https://issuer-b.example", subject="b"
            )
            with pytest.raises(ValueError):
                await repository.bind_external_identity(
                    first.id, issuer="  ", subject="valid"
                )
            await session.commit()

        async with factory() as session:
            repository = PrincipalIdentityRepository(session)
            a = await repository.find_by_identity(
                issuer="https://issuer-a.example", subject="a"
            )
            b = await repository.find_by_identity(
                issuer="https://issuer-b.example", subject="b"
            )
            assert a is not None and b is not None and a.id != b.id
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_external_identity_requires_existing_principal() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(PrincipalRow.__table__.create)
        await connection.run_sync(ExternalIdentityRow.__table__.create)
    factory = async_sessionmaker(engine, expire_on_commit=False)

    try:
        async with factory() as session:
            repository = PrincipalIdentityRepository(session)
            with pytest.raises(LookupError):
                await repository.bind_external_identity(
                    uuid4(),
                    issuer="https://issuer.example",
                    subject="subject",
                )
    finally:
        await engine.dispose()

"""Organization administration endpoints; all operations require LP permissions."""
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.api.authorization import require_permission
from learning_platform.api.deps import get_session
from learning_platform.authorization.provisioning import OrganizationAdministrationService
from learning_platform.authorization.service import AuthorizationContext
from learning_platform.infrastructure.persistence.models.organization import (
    AuthorizationRoleRow, ExternalIdentityRow, OrganizationGroupRow,
    OrganizationMembershipRow,
)

router = APIRouter()


class MemberCreateRequest(BaseModel):
    issuer: str = Field(min_length=1, max_length=512)
    subject: str = Field(min_length=1, max_length=255)
    email: str | None = Field(default=None, max_length=320)
    display_name: str | None = Field(default=None, max_length=512)


class GroupCreateRequest(BaseModel):
    slug: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=1, max_length=255)


class IdResponse(BaseModel):
    id: UUID


def _assert_selected_org(path_org_id: UUID, context: AuthorizationContext) -> None:
    if path_org_id != context.organization_id:
        raise HTTPException(status_code=403, detail="Forbidden")



class GroupResponse(BaseModel):
    id: UUID
    slug: str
    name: str
    is_system: bool


class MemberResponse(BaseModel):
    membership_id: UUID
    issuer: str
    subject: str
    email: str | None
    display_name: str | None
    status: str


class RoleResponse(BaseModel):
    key: str
    name: str
    description: str | None


@router.get("/{organization_id}/groups", response_model=list[GroupResponse])
async def list_groups(
    organization_id: UUID,
    session: AsyncSession = Depends(get_session),  # type: ignore[assignment]
    context: AuthorizationContext = Depends(require_permission("organization.manage_groups")),
) -> list[GroupResponse]:
    _assert_selected_org(organization_id, context)
    rows = (await session.scalars(select(OrganizationGroupRow).where(
        OrganizationGroupRow.organization_id == organization_id
    ).order_by(OrganizationGroupRow.slug))).all()
    return [GroupResponse(id=row.id, slug=row.slug, name=row.name, is_system=row.is_system) for row in rows]


@router.get("/{organization_id}/members", response_model=list[MemberResponse])
async def list_members(
    organization_id: UUID,
    session: AsyncSession = Depends(get_session),  # type: ignore[assignment]
    context: AuthorizationContext = Depends(require_permission("organization.manage_members")),
) -> list[MemberResponse]:
    _assert_selected_org(organization_id, context)
    rows = (await session.execute(
        select(OrganizationMembershipRow, ExternalIdentityRow)
        .join(ExternalIdentityRow, ExternalIdentityRow.principal_id == OrganizationMembershipRow.principal_id)
        .where(OrganizationMembershipRow.organization_id == organization_id)
        .order_by(ExternalIdentityRow.issuer, ExternalIdentityRow.subject)
    )).all()
    return [
        MemberResponse(
            membership_id=member.id, issuer=identity.issuer, subject=identity.subject,
            email=identity.email, display_name=identity.display_name, status=member.status,
        )
        for member, identity in rows
    ]


@router.get("/{organization_id}/roles", response_model=list[RoleResponse])
async def list_roles(
    organization_id: UUID,
    session: AsyncSession = Depends(get_session),  # type: ignore[assignment]
    context: AuthorizationContext = Depends(require_permission("organization.manage_roles")),
) -> list[RoleResponse]:
    _assert_selected_org(organization_id, context)
    rows = (await session.scalars(select(AuthorizationRoleRow).order_by(
        AuthorizationRoleRow.key
    ))).all()
    return [RoleResponse(key=row.key, name=row.name, description=row.description) for row in rows]


@router.post("/{organization_id}/members", response_model=IdResponse, status_code=201)
async def add_member(
    organization_id: UUID,
    payload: MemberCreateRequest,
    session: AsyncSession = Depends(get_session),  # type: ignore[assignment]
    context: AuthorizationContext = Depends(require_permission("organization.manage_members")),
) -> IdResponse:
    _assert_selected_org(organization_id, context)
    try:
        member = await OrganizationAdministrationService(session).add_member(
            organization_id, issuer=payload.issuer, subject=payload.subject,
            email=payload.email, display_name=payload.display_name,
        )
        await session.commit()
    except (ValueError, IntegrityError) as exc:
        await session.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return IdResponse(id=member.id)


@router.post("/{organization_id}/groups", response_model=IdResponse, status_code=201)
async def create_group(
    organization_id: UUID,
    payload: GroupCreateRequest,
    session: AsyncSession = Depends(get_session),  # type: ignore[assignment]
    context: AuthorizationContext = Depends(require_permission("organization.manage_groups")),
) -> IdResponse:
    _assert_selected_org(organization_id, context)
    try:
        group = await OrganizationAdministrationService(session).create_group(
            organization_id, slug=payload.slug, name=payload.name
        )
        await session.commit()
    except (ValueError, IntegrityError) as exc:
        await session.rollback()
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return IdResponse(id=group.id)


@router.put("/{organization_id}/groups/{group_id}/members/{membership_id}", status_code=204)
async def add_member_to_group(
    organization_id: UUID,
    group_id: UUID,
    membership_id: UUID,
    session: AsyncSession = Depends(get_session),  # type: ignore[assignment]
    context: AuthorizationContext = Depends(require_permission("organization.manage_groups")),
) -> None:
    _assert_selected_org(organization_id, context)
    try:
        await OrganizationAdministrationService(session).add_member_to_group(
            organization_id, group_id, membership_id
        )
        await session.commit()
    except LookupError as exc:
        await session.rollback()
        raise HTTPException(status_code=404, detail="Group or membership not found") from exc


@router.put("/{organization_id}/groups/{group_id}/roles/{role_key}", status_code=204)
async def assign_role_to_group(
    organization_id: UUID,
    group_id: UUID,
    role_key: str,
    session: AsyncSession = Depends(get_session),  # type: ignore[assignment]
    context: AuthorizationContext = Depends(require_permission("organization.manage_roles")),
) -> None:
    _assert_selected_org(organization_id, context)
    try:
        await OrganizationAdministrationService(session).assign_role_to_group(
            organization_id, group_id, role_key
        )
        await session.commit()
    except LookupError as exc:
        await session.rollback()
        raise HTTPException(status_code=404, detail="Group or platform role not found") from exc


@router.put("/{organization_id}/members/{membership_id}/roles/{role_key}", status_code=204)
async def assign_role_to_member(
    organization_id: UUID,
    membership_id: UUID,
    role_key: str,
    session: AsyncSession = Depends(get_session),  # type: ignore[assignment]
    context: AuthorizationContext = Depends(require_permission("organization.manage_roles")),
) -> None:
    _assert_selected_org(organization_id, context)
    try:
        await OrganizationAdministrationService(session).assign_role_to_member(
            organization_id, membership_id, role_key
        )
        await session.commit()
    except LookupError as exc:
        await session.rollback()
        raise HTTPException(status_code=404, detail="Membership or platform role not found") from exc


@router.delete("/{organization_id}/groups/{group_id}/members/{membership_id}", status_code=204)
async def remove_member_from_group(
    organization_id: UUID,
    group_id: UUID,
    membership_id: UUID,
    session: AsyncSession = Depends(get_session),  # type: ignore[assignment]
    context: AuthorizationContext = Depends(require_permission("organization.manage_groups")),
) -> None:
    _assert_selected_org(organization_id, context)
    try:
        removed = await OrganizationAdministrationService(session).remove_member_from_group(
            organization_id, group_id, membership_id
        )
        if not removed:
            await session.rollback()
            raise HTTPException(status_code=404, detail="Group membership not found")
        await session.commit()
    except ValueError as exc:
        await session.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.delete("/{organization_id}/groups/{group_id}/roles/{role_key}", status_code=204)
async def remove_role_from_group(
    organization_id: UUID,
    group_id: UUID,
    role_key: str,
    session: AsyncSession = Depends(get_session),  # type: ignore[assignment]
    context: AuthorizationContext = Depends(require_permission("organization.manage_roles")),
) -> None:
    _assert_selected_org(organization_id, context)
    try:
        removed = await OrganizationAdministrationService(session).remove_role_from_group(
            organization_id, group_id, role_key
        )
        if not removed:
            await session.rollback()
            raise HTTPException(status_code=404, detail="Group role assignment not found")
        await session.commit()
    except ValueError as exc:
        await session.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.delete("/{organization_id}/members/{membership_id}/roles/{role_key}", status_code=204)
async def remove_role_from_member(
    organization_id: UUID,
    membership_id: UUID,
    role_key: str,
    session: AsyncSession = Depends(get_session),  # type: ignore[assignment]
    context: AuthorizationContext = Depends(require_permission("organization.manage_roles")),
) -> None:
    _assert_selected_org(organization_id, context)
    try:
        removed = await OrganizationAdministrationService(session).remove_role_from_member(
            organization_id, membership_id, role_key
        )
        if not removed:
            await session.rollback()
            raise HTTPException(status_code=404, detail="Member role assignment not found")
        await session.commit()
    except ValueError as exc:
        await session.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/{organization_id}/members/{membership_id}/reactivate", status_code=204)
async def reactivate_member(
    organization_id: UUID,
    membership_id: UUID,
    session: AsyncSession = Depends(get_session),  # type: ignore[assignment]
    context: AuthorizationContext = Depends(require_permission("organization.manage_members")),
) -> None:
    _assert_selected_org(organization_id, context)
    reactivated = await OrganizationAdministrationService(session).reactivate_member(
        organization_id, membership_id
    )
    if not reactivated:
        await session.rollback()
        raise HTTPException(status_code=404, detail="Membership not found")
    await session.commit()


@router.delete("/{organization_id}/members/{membership_id}", status_code=204)
async def deactivate_member(
    organization_id: UUID,
    membership_id: UUID,
    session: AsyncSession = Depends(get_session),  # type: ignore[assignment]
    context: AuthorizationContext = Depends(require_permission("organization.manage_members")),
) -> None:
    _assert_selected_org(organization_id, context)
    try:
        removed = await OrganizationAdministrationService(session).deactivate_member(
            organization_id, membership_id
        )
    except ValueError as exc:
        await session.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if not removed:
        await session.rollback()
        raise HTTPException(status_code=404, detail="Membership not found")
    await session.commit()

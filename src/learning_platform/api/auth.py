"""Compatibility dependency backed by the configured LP principal resolver.

This module intentionally contains no JWT decoder, shared secret, issuer
selection, or provider-specific authentication logic.
"""
from __future__ import annotations

from typing import Any

from fastapi import Request

from learning_platform.authentication.dependencies import resolve_current_principal


async def get_current_user(request: Request) -> dict[str, Any]:
    """Return a compatibility mapping derived only from a verified principal.

    Existing document routes still consume a mapping while they are migrated
    to typed principals. Identity always comes from the principal's issuer and
    subject; no host integer-ID fallback is provided.
    """
    principal = await resolve_current_principal(request)
    return {
        "iss": principal.issuer,
        "sub": principal.subject,
        "email": principal.email,
        "name": principal.display_name,
        "roles": sorted(principal.roles),
        "permissions": sorted(principal.permissions),
        "sid": principal.session_id,
        "authentication_method": principal.authentication_method,
    }

"""Immutable identity model shared by all authentication providers."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class AuthenticatedPrincipal:
    """A verified identity, independent of the credential/provider used.

    Issuer and subject are the sole stable identity key. Optional profile and
    authorization attributes are trusted adapter output, never caller-provided
    request fields.
    """
    issuer: str
    subject: str
    email: str | None = None
    display_name: str | None = None
    roles: frozenset[str] = field(default_factory=frozenset)
    permissions: frozenset[str] = field(default_factory=frozenset)
    session_id: str | None = None
    authentication_method: str | None = None

    def __post_init__(self) -> None:
        issuer = self.issuer.strip()
        subject = self.subject.strip()
        if not issuer:
            raise ValueError("principal issuer must not be empty")
        if not subject:
            raise ValueError("principal subject must not be empty")
        object.__setattr__(self, "issuer", issuer)
        object.__setattr__(self, "subject", subject)
        object.__setattr__(self, "roles", frozenset(self.roles))
        object.__setattr__(self, "permissions", frozenset(self.permissions))

    @property
    def identity_key(self) -> tuple[str, str]:
        """Return the collision-safe identity namespace and subject."""
        return (self.issuer, self.subject)

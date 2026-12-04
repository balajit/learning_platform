"""Registry of explicitly configured authentication providers."""
from __future__ import annotations

from collections.abc import Mapping

from learning_platform.authentication.exceptions import UnknownProviderError
from learning_platform.authentication.protocols import ApiAuthenticationProvider


class AuthenticationRegistry:
    """Resolve provider names from deployment-supplied configuration only."""
    def __init__(self, providers: Mapping[str, ApiAuthenticationProvider]) -> None:
        normalized: dict[str, ApiAuthenticationProvider] = {}
        for name, provider in providers.items():
            key = name.strip().lower()
            if not key:
                raise ValueError("authentication provider name must not be empty")
            if key in normalized:
                raise ValueError(f"duplicate authentication provider: {key}")
            if provider.name.strip().lower() != key:
                raise ValueError(f"provider registration name does not match provider.name: {key}")
            normalized[key] = provider
        self._providers = normalized

    def get(self, name: str) -> ApiAuthenticationProvider:
        """Return a configured provider or fail closed."""
        key = name.strip().lower()
        try:
            return self._providers[key]
        except KeyError as exc:
            raise UnknownProviderError(f"authentication provider is not configured: {key}") from exc

    @property
    def names(self) -> frozenset[str]:
        """Return configured provider names without exposing mutable state."""
        return frozenset(self._providers)

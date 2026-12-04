"""Standards-based OIDC provider implementations."""
from learning_platform.authentication.providers.oidc.api_bearer import (
    OIDCJWTBearerProvider,
    OIDCProviderConfig,
)
from learning_platform.authentication.providers.oidc.interactive import (
    InteractiveOIDCConfig,
    InteractiveOIDCService,
    LoginResult,
)

__all__ = [
    "InteractiveOIDCConfig",
    "InteractiveOIDCService",
    "LoginResult",
    "OIDCJWTBearerProvider",
    "OIDCProviderConfig",
]

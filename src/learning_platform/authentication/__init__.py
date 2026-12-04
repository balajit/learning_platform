"""Provider-neutral authentication contracts for Learning Platform."""
from learning_platform.authentication.principal import AuthenticatedPrincipal
from learning_platform.authentication.protocols import PrincipalResolver
from learning_platform.authentication.registry import AuthenticationRegistry

__all__ = ["AuthenticatedPrincipal", "AuthenticationRegistry", "PrincipalResolver"]

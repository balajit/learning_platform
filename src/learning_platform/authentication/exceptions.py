"""Typed authentication failures used across provider adapters."""
from __future__ import annotations


class AuthenticationError(Exception):
    """Base class for expected authentication failures."""

class InvalidCredentialsError(AuthenticationError):
    """Credentials are missing, malformed, invalid, expired, or revoked."""

class AuthenticationUnavailableError(AuthenticationError):
    """A trusted identity authority or required validation service is unavailable."""

class AuthenticationConfigurationError(AuthenticationError):
    """Authentication is not safely configured for this application."""

class UnknownProviderError(AuthenticationConfigurationError):
    """A requested provider is not present in trusted application configuration."""

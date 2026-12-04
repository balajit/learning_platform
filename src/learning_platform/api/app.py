"""FastAPI application factory."""

from __future__ import annotations

import logging

from fastapi import FastAPI

from learning_platform.config import Settings, get_settings
from learning_platform.authentication.protocols import PrincipalResolver
from learning_platform.authentication.registry import AuthenticationRegistry
from learning_platform.authentication.service import ConfiguredProviderResolver
from learning_platform.authentication.providers.oidc import (
    OIDCJWTBearerProvider,
    OIDCProviderConfig,
)
from learning_platform.core.logging_setup import init_logging
from learning_platform.poller import AgentProcessPoller, BookProcessPoller, FilePoller

_app_instance: FastAPI | None = None
_poller: FilePoller | None = None
_book_poller: BookProcessPoller | None = None
_agent_poller: AgentProcessPoller | None = None

# 1. Run logging setup ONCE at startup before importing/running app routes
init_logging()

# 2. Initialize FastAPI or app runner
logger = logging.getLogger(__name__)
logger.info("Application starting up...")


async def start_poller() -> None:
    """Start the file poller if not already running."""
    global _poller
    if _poller is not None:
        return
    from learning_platform.api.deps import get_session_factory

    settings = get_settings()
    factory = get_session_factory()
    _poller = FilePoller(upload_path=settings.upload_path, session_factory=factory)
    await _poller.start()


async def stop_poller() -> None:
    """Stop the file poller if running."""
    global _poller
    if _poller is not None:
        await _poller.stop()
        _poller = None


def get_poller_instance() -> FilePoller | None:
    """Return the poller singleton, or ``None`` if not started."""
    return _poller


async def start_book_poller() -> None:
    """Start the book process poller if not already running."""
    global _book_poller
    if _book_poller is not None:
        return
    from learning_platform.api.deps import get_session_factory

    factory = get_session_factory()
    _book_poller = BookProcessPoller(session_factory=factory)
    await _book_poller.start()


async def stop_book_poller() -> None:
    """Stop the book process poller if running."""
    global _book_poller
    if _book_poller is not None:
        await _book_poller.stop()
        _book_poller = None


def get_book_poller_instance() -> BookProcessPoller | None:
    """Return the book poller singleton, or ``None`` if not started."""
    return _book_poller


async def start_agent_poller() -> None:
    """Start the agent process poller if not already running."""
    global _agent_poller
    if _agent_poller is not None:
        return
    from learning_platform.api.deps import get_session_factory

    factory = get_session_factory()
    _agent_poller = AgentProcessPoller(session_factory=factory)
    await _agent_poller.start()


async def stop_agent_poller() -> None:
    """Stop the agent process poller if running."""
    global _agent_poller
    if _agent_poller is not None:
        await _agent_poller.stop()
        _agent_poller = None


def get_agent_poller_instance() -> AgentProcessPoller | None:
    """Return the agent poller singleton, or ``None`` if not started."""
    return _agent_poller


def create_app(
    settings: Settings | None = None,
    *,
    principal_resolver: PrincipalResolver | None = None,
) -> FastAPI:
    """Create an LP app with an explicitly injected authentication resolver.

    Resolver ownership is per application instance. No global resolver or
    implicit local JWT fallback is installed here.
    """
    settings = settings or get_settings()

    app = FastAPI(
        title="Learning Platform API",
        description=(
            "Document processing, knowledge graph construction, and adaptive learning pipeline."
        ),
        version="0.1.0",
        debug=settings.debug,
        docs_url="/lp/docs",
        redoc_url="/lp/redoc",
        openapi_url="/lp/openapi.json",
    )
    app.state.settings = settings
    configured_provider: OIDCJWTBearerProvider | None = None
    if principal_resolver is None and settings.auth_provider.strip().lower() == "oidc-jwt":
        if not settings.oidc_issuer.strip() or not settings.oidc_audience.strip() or not settings.oidc_client_id.strip() or not settings.oidc_discovery_url.strip():
            raise ValueError(
                "OIDC_ISSUER, OIDC_AUDIENCE, OIDC_CLIENT_ID, and OIDC_DISCOVERY_URL are required"
            )
        oidc_config = OIDCProviderConfig(
            name="oidc-jwt",
            issuer=settings.oidc_issuer,
            audience=settings.oidc_audience,
            client_id=settings.oidc_client_id,
            discovery_url=settings.oidc_discovery_url,
            algorithms=tuple(
                item.strip()
                for item in settings.oidc_algorithms.split(",")
                if item.strip()
            ),
            cache_ttl_seconds=settings.oidc_cache_ttl_seconds,
            request_timeout_seconds=settings.oidc_request_timeout_seconds,
            jwks_allowed_hosts=frozenset(
                item.strip()
                for item in settings.oidc_jwks_allowed_hosts.split(",")
                if item.strip()
            ),
            roles_claim=settings.oidc_roles_claim.strip() or None,
            permissions_claim=settings.oidc_permissions_claim.strip() or None,
            email_claim=settings.oidc_email_claim.strip() or None,
            display_name_claim=settings.oidc_display_name_claim.strip() or None,
        )
        configured_provider = OIDCJWTBearerProvider(oidc_config)
        registry = AuthenticationRegistry({"oidc-jwt": configured_provider})
        principal_resolver = ConfiguredProviderResolver(registry, "oidc-jwt")
        app.add_event_handler("shutdown", configured_provider.aclose)
    elif principal_resolver is None and settings.auth_provider.strip():
        raise ValueError(f"Unsupported AUTH_PROVIDER: {settings.auth_provider}")
    app.state.principal_resolver = principal_resolver

    from learning_platform.api.routes import courses, documents, health

    app.include_router(health.router)
    app.include_router(
        documents.router,
        prefix="/lp/api/documents",
        tags=["documents"],
    )
    app.include_router(
        courses.router,
        prefix="/lp/api/courses",
        tags=["courses"],
    )

    return app


def get_lp_app() -> FastAPI:
    """Return the LP FastAPI app singleton.

    Always returns the same instance so that the shared ``pipeline_cache``
    is never split across multiple app objects — regardless of whether the
    caller is ``src/main.py`` (mounting) or any other integration point.
    """
    global _app_instance
    if _app_instance is None:
        _app_instance = create_app()
    return _app_instance


app = get_lp_app()

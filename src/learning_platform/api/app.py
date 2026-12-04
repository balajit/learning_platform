"""FastAPI application factory."""

from __future__ import annotations

import logging

from fastapi import FastAPI

from learning_platform.authentication.protocols import PrincipalResolver
from learning_platform.authentication.providers.oidc import (
    OIDCJWTBearerProvider,
    OIDCProviderConfig,
)
from learning_platform.authentication.providers.oidc.interactive import (
    InteractiveOIDCConfig,
    InteractiveOIDCService,
)
from learning_platform.authentication.registry import AuthenticationRegistry
from learning_platform.authentication.service import ConfiguredProviderResolver
from learning_platform.authentication.session_resolver import (
    CompositePrincipalResolver,
    SessionPrincipalResolver,
)
from learning_platform.authentication.session_store import (
    AuthenticationSessionStore,
    SqlAlchemyAuthenticationSessionStore,
)
from learning_platform.config import Settings, get_settings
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
    authentication_session_store: AuthenticationSessionStore | None = None,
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
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )
    app.state.settings = settings
    auth_provider_name = settings.auth_provider.strip().lower()
    if auth_provider_name not in {"", "oidc-jwt"}:
        raise ValueError(f"Unsupported AUTH_PROVIDER: {settings.auth_provider}")
    if (
        not settings.is_test_environment
        and principal_resolver is None
        and not auth_provider_name
        and not settings.auth_interactive_enabled
    ):
        raise ValueError(
            "Authentication must be configured through AUTH_PROVIDER or an injected principal_resolver"
        )

    oidc_provider: OIDCJWTBearerProvider | None = None
    oidc_config: OIDCProviderConfig | None = None
    bearer_resolver = principal_resolver
    if auth_provider_name == "oidc-jwt" or settings.auth_interactive_enabled:
        if (
            not settings.oidc_issuer.strip()
            or not settings.oidc_client_id.strip()
            or not settings.oidc_discovery_url.strip()
        ):
            raise ValueError(
                "OIDC_ISSUER, OIDC_CLIENT_ID, and OIDC_DISCOVERY_URL are required"
            )
        if auth_provider_name == "oidc-jwt" and not settings.oidc_audience.strip():
            raise ValueError("OIDC_AUDIENCE is required when AUTH_PROVIDER=oidc-jwt")
        oidc_config = OIDCProviderConfig(
            name="oidc-jwt",
            issuer=settings.oidc_issuer,
            audience=settings.oidc_audience.strip() or None,
            client_id=settings.oidc_client_id,
            discovery_url=settings.oidc_discovery_url,
            algorithms=tuple(
                item.strip()
                for item in settings.oidc_algorithms.split(",")
                if item.strip()
            ),
            cache_ttl_seconds=settings.oidc_cache_ttl_seconds,
            request_timeout_seconds=settings.oidc_request_timeout_seconds,
            trusted_endpoint_hosts=frozenset(
                item.strip()
                for item in settings.oidc_trusted_endpoint_hosts.split(",")
                if item.strip()
            ),
            roles_claim=settings.oidc_roles_claim.strip() or None,
            access_token_claim=settings.oidc_access_token_claim.strip() or None,
            access_token_claim_value=settings.oidc_access_token_claim_value.strip() or None,
            permissions_claim=settings.oidc_permissions_claim.strip() or None,
            email_claim=settings.oidc_email_claim.strip() or None,
            display_name_claim=settings.oidc_display_name_claim.strip() or None,
        )
        oidc_provider = OIDCJWTBearerProvider(oidc_config)
        if auth_provider_name == "oidc-jwt" and principal_resolver is None:
            registry = AuthenticationRegistry({"oidc-jwt": oidc_provider})
            bearer_resolver = ConfiguredProviderResolver(registry, "oidc-jwt")
        app.router.on_shutdown.append(oidc_provider.aclose)

    if settings.auth_interactive_enabled:
        from learning_platform.api.deps import get_session_factory

        if oidc_provider is None or oidc_config is None:
            raise ValueError("Interactive OIDC requires a configured OIDC provider")
        store = authentication_session_store or SqlAlchemyAuthenticationSessionStore(
            get_session_factory(settings)
        )
        session_resolver = SessionPrincipalResolver(
            store,
            idle_timeout_seconds=settings.oidc_session_idle_ttl_seconds,
        )
        interactive_service = InteractiveOIDCService(
            InteractiveOIDCConfig(
                provider=oidc_config,
                redirect_uri=settings.oidc_redirect_uri,
                transaction_encryption_key=settings.oidc_transaction_encryption_key,
                client_secret=settings.oidc_client_secret,
                login_state_ttl_seconds=settings.oidc_login_state_ttl_seconds,
                session_absolute_ttl_seconds=settings.oidc_session_absolute_ttl_seconds,
            ),
            oidc_provider,
            store,
        )
        app.state.session_resolver = session_resolver
        app.state.interactive_oidc_service = interactive_service
        app.router.on_shutdown.append(interactive_service.aclose)
        principal_resolver = CompositePrincipalResolver(
            bearer_resolver=bearer_resolver,
            session_resolver=session_resolver,
        )
    else:
        app.state.session_resolver = None
        app.state.interactive_oidc_service = None
        principal_resolver = bearer_resolver

    app.state.principal_resolver = principal_resolver

    from learning_platform.api.routes import (
        authentication, course_learning_resources, courses, documents, health,
        learning_resources, organizations,
    )

    app.include_router(health.router)
    if settings.auth_interactive_enabled:
        app.include_router(authentication.router)
    app.include_router(
        documents.router,
        prefix="/api/documents",
        tags=["documents"],
    )
    app.include_router(
        courses.router,
        prefix="/api/courses",
        tags=["courses"],
    )
    app.include_router(
        course_learning_resources.router,
        prefix="/api/courses",
        tags=["course-learning-resources"],
    )
    app.include_router(
        learning_resources.router,
        prefix="/api/learning-resources",
        tags=["learning-resources"],
    )
    app.include_router(
        organizations.router,
        prefix="/api/organizations",
        tags=["organizations"],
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


# Standalone deployments configure AUTH_PROVIDER or interactive OIDC. Host
# integrations with a custom resolver import create_app and compose their own
# app instance; do not create an unconfigured module-global app first.
_module_settings = get_settings()
app = (
    get_lp_app()
    if (
        _module_settings.is_test_environment
        or _module_settings.auth_provider.strip()
        or _module_settings.auth_interactive_enabled
    )
    else None
)

"""Application configuration — single source of truth for all settings."""

from __future__ import annotations

from pydantic import AliasChoices, Field, model_validator
from pydantic_settings import BaseSettings

_INSECURE_DB_MARKERS: frozenset[str] = frozenset({"secure_password_here"})
_INSECURE_S3_VALUES: frozenset[str] = frozenset({"", "minioadmin"})


class Settings(BaseSettings):
    """All settings are loaded from environment variables (or .env file)."""

    # --- Application ---
    app_name: str = "learning-platform"
    environment: str = "integration"
    db_env: str = Field(default="", validation_alias="DB_ENV")
    debug: bool = False
    log_dir: str = "logs"

    # --- Database ---
    database_url: str = ""

    # --- File paths ---
    upload_path: str = "uploads"
    max_upload_size_bytes: int = Field(default=100 * 1024 * 1024, gt=0)

    # --- Parser backend ---
    parser_backend: str = "parser2"

    # --- Figure image delivery ---
    figure_image_inline: bool = False
    # When False (default): tree endpoint returns image_url per figure node (lazy fetch).
    # When True: tree endpoint embeds base64 image_data inline.
    # Toggle via env var: FIGURE_IMAGE_INLINE=true

    # --- LLM ---
    llm_provider: str = "ollama"  # ollama | openai | anthropic
    llm_model: str = "llama3.1"
    llm_base_url: str = "http://localhost:11435/v1"
    llm_temperature: float = 0.0
    llm_max_tokens: int = 4096
    openai_api_key: str = ""
    anthropic_api_key: str = Field(
        default="",
        validation_alias=AliasChoices("ANTHROPIC_API_KEY", "MUSE_API_KEY"),
    )

    # --- Storage ---
    s3_endpoint: str = "http://localhost:9000"
    s3_access_key: str = ""
    s3_secret_key: str = ""
    s3_bucket: str = "learning-platform"

    # --- Authentication ---
    # Explicit provider selection. Empty means no protected-route resolver is installed.
    auth_provider: str = ""
    oidc_issuer: str = ""
    oidc_audience: str = ""
    oidc_client_id: str = ""
    oidc_discovery_url: str = ""
    oidc_algorithms: str = "RS256"
    oidc_roles_claim: str = ""
    oidc_access_token_claim: str = ""
    oidc_access_token_claim_value: str = ""
    oidc_permissions_claim: str = ""
    oidc_email_claim: str = "email"
    oidc_display_name_claim: str = "name"
    oidc_trusted_endpoint_hosts: str = ""
    oidc_cache_ttl_seconds: int = 300
    oidc_request_timeout_seconds: float = 3.0
    auth_interactive_enabled: bool = False
    oidc_client_secret: str = ""
    oidc_redirect_uri: str = ""
    oidc_transaction_encryption_key: str = ""
    oidc_cookie_secure: bool = True
    oidc_login_state_ttl_seconds: int = 300
    oidc_session_absolute_ttl_seconds: int = 28800
    oidc_session_idle_ttl_seconds: int = 1800

    model_config = {
        "env_prefix": "",
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "extra": "ignore",
    }

    @property
    def is_test_environment(self) -> bool:
        """Return ``True`` when running in a test environment."""
        env = self.environment.strip().lower()
        if env in {"test", "testing", "ci"}:
            return True
        db_env = self.db_env.strip().lower() if isinstance(self.db_env, str) else ""
        return db_env in {"test", "testing", "ci"}

    @model_validator(mode="after")
    def _validate_required_secrets(self) -> Settings:
        """Fail fast on missing or insecure secrets for non-test environments."""
        if self.is_test_environment:
            return self

        errors: list[str] = []

        db_url = self.database_url.strip()
        if not db_url:
            errors.append("DATABASE_URL is required")
        elif any(marker in db_url for marker in _INSECURE_DB_MARKERS):
            errors.append("DATABASE_URL contains insecure placeholder values")

        if self.s3_access_key.strip() in _INSECURE_S3_VALUES:
            errors.append("S3_ACCESS_KEY must be provided and cannot use default insecure values")

        if self.s3_secret_key.strip() in _INSECURE_S3_VALUES:
            errors.append("S3_SECRET_KEY must be provided and cannot use default insecure values")

        auth_provider = self.auth_provider.strip().lower()
        if auth_provider not in {"", "oidc-jwt"}:
            errors.append("AUTH_PROVIDER must be empty or oidc-jwt")
        if auth_provider == "oidc-jwt" or self.auth_interactive_enabled:
            if not self.oidc_issuer.strip() or not self.oidc_client_id.strip() or not self.oidc_discovery_url.strip():
                errors.append("OIDC_ISSUER, OIDC_CLIENT_ID, and OIDC_DISCOVERY_URL are required when OIDC authentication is enabled")
        if auth_provider == "oidc-jwt" and not self.oidc_audience.strip():
            errors.append("OIDC_AUDIENCE is required when AUTH_PROVIDER=oidc-jwt")
        if self.auth_interactive_enabled:
            if not self.oidc_cookie_secure:
                errors.append("OIDC_COOKIE_SECURE must be true outside test environments")
            if not self.oidc_redirect_uri.strip() or not self.oidc_transaction_encryption_key.strip():
                errors.append("OIDC_REDIRECT_URI and OIDC_TRANSACTION_ENCRYPTION_KEY are required when interactive login is enabled")
            if self.oidc_login_state_ttl_seconds <= 0 or self.oidc_session_absolute_ttl_seconds <= 0 or self.oidc_session_idle_ttl_seconds <= 0:
                errors.append("OIDC login-state and session TTL values must be positive")

        provider = self.llm_provider.strip().lower()
        if provider == "openai" and not (
            self.openai_api_key.strip() or self.anthropic_api_key.strip()
        ):
            errors.append(
                "OPENAI_API_KEY (or MUSE_API_KEY for OpenAI-compatible "
                "endpoints) is required when LLM_PROVIDER=openai"
            )
        if provider == "anthropic" and not self.anthropic_api_key.strip():
            errors.append(
                "ANTHROPIC_API_KEY (or MUSE_API_KEY) is required when LLM_PROVIDER=anthropic"
            )

        if errors:
            joined = "; ".join(errors)
            raise ValueError(f"Invalid non-test configuration: {joined}")

        return self


def get_settings() -> Settings:
    """Factory function for dependency injection."""
    return Settings()

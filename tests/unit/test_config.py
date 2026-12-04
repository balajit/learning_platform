"""Unit tests for learning_platform configuration validation."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from learning_platform.config import Settings


def _valid_non_test_kwargs() -> dict[str, object]:
    return {
        # Disable .env loading so DB_ENV=testing from the project .env
        # cannot mark these Settings as a test environment.
        "_env_file": None,
        "environment": "production",
        "database_url": "postgresql+asyncpg://lp_user:strongpass@localhost:5433/lp_prod",
        "s3_access_key": "lp-access",
        "s3_secret_key": "lp-secret",
    }


def test_non_test_requires_database_url() -> None:
    kwargs = _valid_non_test_kwargs()
    kwargs["database_url"] = ""

    with pytest.raises(ValidationError, match="DATABASE_URL is required"):
        Settings(**kwargs)


def test_non_test_rejects_placeholder_database_url() -> None:
    kwargs = _valid_non_test_kwargs()
    kwargs["database_url"] = (
        "postgresql+asyncpg://postgres_user:secure_password_here@localhost:5433/learning_platform_testing"
    )

    with pytest.raises(ValidationError, match="DATABASE_URL contains insecure placeholder values"):
        Settings(**kwargs)


def test_non_test_requires_s3_secrets() -> None:
    kwargs = _valid_non_test_kwargs()
    kwargs["s3_access_key"] = ""
    kwargs["s3_secret_key"] = ""

    with pytest.raises(ValidationError, match="S3_ACCESS_KEY"):
        Settings(**kwargs)


def test_non_test_openai_requires_api_key() -> None:
    kwargs = _valid_non_test_kwargs()
    kwargs["llm_provider"] = "openai"
    kwargs["openai_api_key"] = ""

    with pytest.raises(ValidationError, match="OPENAI_API_KEY"):
        Settings(**kwargs)


def test_openai_compatible_accepts_muse_key(monkeypatch: pytest.MonkeyPatch) -> None:
    kwargs = _valid_non_test_kwargs()
    kwargs["llm_provider"] = "openai"
    kwargs["llm_model"] = "muse-spark-1.3"
    kwargs["llm_base_url"] = "https://api.meta.ai/v1"
    kwargs["openai_api_key"] = ""
    monkeypatch.setenv("MUSE_API_KEY", "sk-muse-test-key")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    settings = Settings(**kwargs)
    assert settings.anthropic_api_key == "sk-muse-test-key"

    from learning_platform.agents.llm.adapter import LLMFactory

    llm = LLMFactory.create(settings)
    assert type(llm).__name__ == "ChatOpenAI"
    assert llm.openai_api_key.get_secret_value() == "sk-muse-test-key"


def test_openai_provider_fails_fast_without_key(monkeypatch: pytest.MonkeyPatch) -> None:
    kwargs = _valid_non_test_kwargs()
    kwargs["llm_provider"] = "openai"
    kwargs["openai_api_key"] = ""
    monkeypatch.delenv("MUSE_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    with pytest.raises(ValidationError, match="MUSE_API_KEY"):
        Settings(**kwargs)


def test_anthropic_provider_fails_fast_without_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    kwargs = _valid_non_test_kwargs()
    kwargs["llm_provider"] = "anthropic"
    kwargs["anthropic_api_key"] = ""
    monkeypatch.delenv("MUSE_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    with pytest.raises(ValidationError, match="MUSE_API_KEY"):
        Settings(**kwargs)


def test_factory_fails_fast_without_key_in_test_env(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """In test envs the Settings validator is skipped, so the factory itself
    must reject an empty key with an actionable message (not the SDK's)."""
    monkeypatch.delenv("MUSE_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    from learning_platform.agents.llm.adapter import LLMFactory
    from learning_platform.config import Settings as LPSettings

    settings = LPSettings(
        _env_file=None,
        environment="test",
        llm_provider="openai",
        llm_model="muse-spark-1.3",
        llm_base_url="https://api.meta.ai/v1",
        openai_api_key="",
        anthropic_api_key="",
    )
    with pytest.raises(ValueError, match="MUSE_API_KEY or OPENAI_API_KEY"):
        LLMFactory.create(settings)


def test_non_test_anthropic_requires_api_key() -> None:
    kwargs = _valid_non_test_kwargs()
    kwargs["llm_provider"] = "anthropic"
    kwargs["anthropic_api_key"] = ""

    with pytest.raises(ValidationError, match="ANTHROPIC_API_KEY"):
        Settings(**kwargs)


def test_muse_api_key_alias_accepted(monkeypatch: pytest.MonkeyPatch) -> None:
    kwargs = _valid_non_test_kwargs()
    kwargs["llm_provider"] = "anthropic"
    monkeypatch.setenv("MUSE_API_KEY", "sk-ant-test-key")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    settings = Settings(**kwargs)
    assert settings.anthropic_api_key == "sk-ant-test-key"


def test_anthropic_api_key_name_still_accepted(monkeypatch: pytest.MonkeyPatch) -> None:
    kwargs = _valid_non_test_kwargs()
    kwargs["llm_provider"] = "anthropic"
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-key")
    monkeypatch.delenv("MUSE_API_KEY", raising=False)

    settings = Settings(**kwargs)
    assert settings.anthropic_api_key == "sk-ant-test-key"


def test_test_environment_allows_insecure_defaults() -> None:
    settings = Settings(
        environment="test",
        database_url="postgresql+asyncpg://postgres_user:secure_password_here@localhost:5433/learning_platform_testing",
        s3_access_key="minioadmin",
        s3_secret_key="minioadmin",
    )

    assert settings.is_test_environment is True


def test_non_test_oidc_provider_requires_trusted_configuration() -> None:
    kwargs = _valid_non_test_kwargs()
    kwargs["auth_provider"] = "oidc-jwt"

    with pytest.raises(ValidationError, match="OIDC_ISSUER"):
        Settings(**kwargs)


def test_non_test_accepts_configured_oidc_provider() -> None:
    kwargs = _valid_non_test_kwargs()
    kwargs.update(
        {
            "auth_provider": "oidc-jwt",
            "oidc_issuer": "https://identity.example.test",
            "oidc_audience": "https://lp-api.example.test",
            "oidc_client_id": "lp-web-client",
            "oidc_discovery_url": "https://identity.example.test/.well-known/openid-configuration",
        }
    )

    settings = Settings(**kwargs)
    assert settings.auth_provider == "oidc-jwt"


def test_non_test_interactive_oidc_requires_encrypted_transaction_key() -> None:
    kwargs = _valid_non_test_kwargs()
    kwargs.update(
        {
            "auth_interactive_enabled": True,
            "oidc_issuer": "https://identity.example.test",
            "oidc_audience": "https://lp-api.example.test",
            "oidc_client_id": "lp-web-client",
            "oidc_discovery_url": "https://identity.example.test/.well-known/openid-configuration",
            "oidc_redirect_uri": "https://lp.example.test/auth/callback",
        }
    )

    with pytest.raises(ValidationError, match="OIDC_REDIRECT_URI"):
        Settings(**kwargs)



def test_non_test_interactive_oidc_rejects_insecure_session_cookies() -> None:
    kwargs = _valid_non_test_kwargs()
    kwargs.update(
        {
            "auth_interactive_enabled": True,
            "oidc_issuer": "https://identity.example.test",
            "oidc_client_id": "lp-web-client",
            "oidc_discovery_url": "https://identity.example.test/.well-known/openid-configuration",
            "oidc_redirect_uri": "https://lp.example.test/auth/callback",
            "oidc_transaction_encryption_key": "MDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDA=",
            "oidc_cookie_secure": False,
        }
    )

    with pytest.raises(ValidationError, match="OIDC_COOKIE_SECURE"):
        Settings(**kwargs)

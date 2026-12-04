# Authentication Stage 1 Implementation Review

**Date:** 2026-12-04  
**Repository:** `balajit/learning_platform`  
**Branch:** `feat/learning_resource_design`  
**Status:** IMPLEMENTED — NOT CERTIFIED  
**Scope:** LP authentication Stages 1A–1D only. No host repository changes, Learning Resource authorization/persistence changes beyond the authentication session tables, Book integration, or later Phase 2 work.

## 1. Implementation summary

The approved sequence has been implemented in the LP branch:

1. **1A — Provider-neutral core**
   - Frozen `AuthenticatedPrincipal`, with collision-safe `(issuer, subject)` identity.
   - `PrincipalResolver` and `ApiAuthenticationProvider` protocols.
   - Typed invalid-credential, unavailable-authority, and configuration failures.
   - Explicit provider registry and fixed configured-provider resolver.
   - Per-app resolver injection and fail-closed FastAPI dependency.
   - Existing document route dependency retained as a compatibility mapping, now sourced only from the verified principal.
   - Removed the LP HS256 shared-secret decoder and `JWT_SECRET` setting.

2. **1B — Default OIDC API bearer adapter**
   - Configured discovery URL, exact issuer, API audience, client ID, asymmetric algorithm allow-list, and trusted HTTPS endpoint host allow-list.
   - JWKS cache, unknown-key refresh, signing-key algorithm/use checks, and duplicate-kid rejection.
   - Signature, issuer, audience, expiry, not-before, required subject, and API/client audience separation checks.
   - Explicit provider claim mapping. Space-delimited scope claims are split into individual permissions.
   - Bounded network timeout and metadata cache.
   - No discovery or key URL is selected from untrusted token claims.

3. **1C — Interactive OIDC and LP sessions**
   - Authorization Code Flow with PKCE S256, state, and nonce.
   - Fernet-encrypted short-lived transaction cookie; one-time state hash persisted server-side.
   - ID-token signature, issuer, client audience, nonce, authorized-party, expiry, and subject validation.
   - Opaque LP session and CSRF tokens; only SHA-256 hashes persisted.
   - Additive Alembic revision `lp018` adds `lp_auth_session` and `lp_oidc_login_state`.
   - Absolute and idle expiry, server-side revocation, session rotation on login, and double-submit CSRF for unsafe cookie-authenticated requests.
   - Bearer and cookie credentials are explicitly mutually exclusive.

4. **1D — Custom provider extension**
   - Generic `CallbackAuthenticationProvider` adapts a deployment-owned validator/session lookup to the same principal contract.
   - Host-specific code remains at the embedding application's composition boundary; no host modules or host repository changes were introduced.

## 2. Architecture and implementation artifacts

Canonical design and plan updated:
- `docs/chatgpt/designs/learning_platform_authentication_architecture.md`
- `docs/chatgpt/designs/learning_resource_phase2_auth_integration_design.md`
- `docs/chatgpt/implementation/learning_resource_phase2_staged_implementation_plan.md`
- `docs/chatgpt/samplecode/learning_platform_authentication_configuration.md`

Implementation:
- `src/learning_platform/authentication/`
- `src/learning_platform/api/auth.py`
- `src/learning_platform/api/app.py`
- `src/learning_platform/api/routes/authentication.py`
- `src/learning_platform/config.py`
- `src/learning_platform/infrastructure/persistence/models/authentication.py`
- `alembic.lp/versions/lp018_authentication_sessions.py`

Dependency and fixtures:
- `pyproject.toml` and `uv.lock` now include PyJWT's cryptography extra.
- `conftest.py` and `tests/unit/test_config.py` no longer require the obsolete JWT secret.

Focused tests added/updated:
- `tests/unit/test_auth.py`
- `tests/unit/test_authentication_core.py`
- `tests/unit/test_oidc_bearer_provider.py`
- `tests/unit/test_oidc_interactive.py`
- `tests/unit/test_authentication_sessions.py`
- `tests/unit/test_config.py`
- `tests/unit/test_lp017_migration_rehearsal.py` now rehearses the full chain through lp018.

## 3. Static review findings and boundaries

### Resolved in this implementation

- No local LP shared-secret JWT validation remains in `api/auth.py`.
- Missing resolver is a server configuration failure, not anonymous access.
- Invalid credentials map to 401; identity authority/store unavailability maps to 503; configuration defects map to 500.
- Provider selection is fixed by trusted application composition, not request headers, query parameters, or token issuer claims.
- API access-token validation is distinct from interactive ID-token validation.
- Interactive state is one-time and replay-resistant; PKCE verifier is carried only inside an encrypted HttpOnly transaction cookie and is not persisted in plaintext in the LP database.
- Raw session and CSRF tokens are not stored in the LP database.
- Host-specific authentication/session code is not imported into LP.

### Explicit limitations

1. **Google API bearer tokens:** Standard Google OAuth access tokens are opaque and are not accepted by the built-in JWT/JWKS API bearer adapter. Google OIDC interactive login is supported and produces an LP session usable by the API. A Google API bearer deployment needs a separately reviewed validator with resource/audience binding or a trusted authority that issues JWT access tokens for LP. Google ID tokens are not accepted as API bearer tokens.
2. **Entra tenancy:** The default OIDC configuration is issuer-specific. Multi-tenant Entra requires explicit configured issuer/tenant trust; it is not implicitly enabled.
3. **Host adapter:** The LP extension point and sample are implemented. The actual host token/session adapter is intentionally not implemented in this LP-only branch.
4. **Authorization remains separate:** Existing document ownership helpers and Learning Resource issuer-scoped persistence/authorization gaps are not fixed by this authentication work. Those remain Stage 2 work and must not be treated as discharged.
5. **Role freshness:** Interactive session roles/permissions are snapshots from the ID token at login. LP authorization for sensitive Resource/Course operations should use LP-owned policy data. Deployments that require immediate external role revocation need shorter sessions or a revalidation adapter.
6. **Session retention:** Expired/revoked session-row retention and operational cleanup policy still need an explicit deployment decision. Expired login-state rows are purged on login initiation.
7. **Runtime integration:** Actual Entra/Google tenant registration, reverse-proxy callback behavior, cookie behavior in deployment, and multi-instance session-store behavior have not been exercised.

### Final static-review hardening

After the initial review was written, two small security corrections were applied:

- The interactive token exchange now rejects every non-2xx response, including redirects. A 3xx response is not treated as a successful token response.
- Non-test deployments with interactive login enabled must keep `OIDC_COOKIE_SECURE=true`; insecure cookies remain available only in test environments.
- Focused regression tests were added for both conditions.

These changes are included in the current branch head. They have not been executed locally or by CI and therefore remain subject to Luna's test run.

## 4. Validation status

**ChatGPT did not execute tests, migrations, Ruff, mypy, or an application runtime.** Changes were made through the GitHub repository connector; no local checkout or test runtime was available. The test files are authored, not evidence of passing tests.

No production database was accessed. The lp018 migration is additive, but it still requires verification on disposable SQLite and PostgreSQL databases before use.

### Required Luna certification and test run

Run from the repository root on `feat/learning_resource_design`:

```bash
uv sync --all-groups
uv run ruff check src/learning_platform/authentication src/learning_platform/api/auth.py src/learning_platform/api/app.py src/learning_platform/api/routes/authentication.py src/learning_platform/config.py src/learning_platform/infrastructure/persistence/models/authentication.py tests/unit/test_auth.py tests/unit/test_authentication_core.py tests/unit/test_oidc_bearer_provider.py tests/unit/test_oidc_interactive.py tests/unit/test_authentication_sessions.py tests/unit/test_config.py tests/unit/test_lp017_migration_rehearsal.py conftest.py
uv run mypy src/learning_platform/authentication src/learning_platform/api/auth.py src/learning_platform/api/app.py src/learning_platform/api/routes/authentication.py
uv run pytest tests/unit/test_auth.py tests/unit/test_authentication_core.py tests/unit/test_oidc_bearer_provider.py tests/unit/test_oidc_interactive.py tests/unit/test_authentication_sessions.py tests/unit/test_config.py
uv run pytest tests/unit/test_lp017_migration_rehearsal.py
```

The migration rehearsal must establish lp018 upgrade, downgrade to lp013, and re-upgrade on disposable SQLite. Also run the LP Alembic upgrade/downgrade on a disposable PostgreSQL database. Do not use a shared development database until its inventory and isolation are confirmed.

Luna must additionally inspect:
- App import and factory behavior for standalone OIDC and injected custom resolver deployments.
- API routes and OpenAPI bearer scheme behavior for bearer and cookie sessions.
- CSRF, logout, callback replay, token endpoint failures, idle/absolute expiry, and session revocation.
- Entra v2 access-token claims/audience and Google interactive OIDC interoperability with real test registrations.
- Whether any repository test or code still references `jwt_secret` or the removed `decode_token`.

## 5. Acceptance state

Implementation work for Stages 1A–1D is present, but **Stage 1 is not certified** until Luna reports exact commands, test counts/results, migration results, and any findings. Do not proceed to Stage 2 ownership/authorization changes on the basis of this report alone.

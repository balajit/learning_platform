# Learning Platform Authentication Configuration and Adapter Examples

**Status:** Implementation guide for the approved authentication architecture  
**Scope:** Learning Platform only; host-specific code remains in the embedding application.

## 1. Provider-neutral contract

Every configured API provider and interactive login flow produces the same immutable principal:

```python
AuthenticatedPrincipal(
    issuer="https://identity.example",
    subject="stable-provider-subject",
    roles=frozenset(),
    permissions=frozenset(),
)
```

The identity key is `(issuer, subject)`. Email and display name are profile attributes, not identity keys. Provider choice is fixed by trusted application configuration; request data never selects an issuer or adapter.

## 2. Microsoft Entra ID — API bearer tokens

Configure a tenant-specific v2 issuer and the API audience registered for Learning Platform. The OIDC client ID is the interactive client application and must differ from the API audience.

```dotenv
AUTH_PROVIDER=oidc-jwt
AUTH_INTERACTIVE_ENABLED=false
OIDC_ISSUER=https://login.microsoftonline.com/<tenant-id>/v2.0
OIDC_DISCOVERY_URL=https://login.microsoftonline.com/<tenant-id>/v2.0/.well-known/openid-configuration
OIDC_AUDIENCE=api://<learning-platform-api-app-id>
OIDC_CLIENT_ID=<learning-platform-oidc-client-id>
OIDC_ALGORITHMS=RS256
OIDC_TRUSTED_ENDPOINT_HOSTS=login.microsoftonline.com
OIDC_PERMISSIONS_CLAIM=scp
OIDC_ROLES_CLAIM=roles
```

The audience must match the access token's LP API audience. Do not set it to the frontend OIDC client ID. For Entra multi-tenant deployments, configure and test each allowed tenant/issuer explicitly; do not use an unbounded common issuer.

## 3. Google — interactive OIDC

Google's standard OAuth access tokens are opaque. They are not accepted by the built-in JWT/JWKS API bearer adapter. Google OIDC interactive login is supported; API bearer authentication requires a separate trusted validator that can establish a resource/audience binding, or an authority that issues JWT access tokens specifically for the LP API. Do not send Google ID tokens to the API bearer endpoint and do not use Google's tokeninfo debugging endpoint as production authentication.

```dotenv
AUTH_PROVIDER=
AUTH_INTERACTIVE_ENABLED=true
OIDC_ISSUER=https://accounts.google.com
OIDC_DISCOVERY_URL=https://accounts.google.com/.well-known/openid-configuration
OIDC_CLIENT_ID=<google-oauth-client-id>
OIDC_CLIENT_SECRET=<secret-from-secret-manager>
OIDC_REDIRECT_URI=https://learning-platform.example.test/auth/callback
OIDC_TRUSTED_ENDPOINT_HOSTS=accounts.google.com,www.googleapis.com,oauth2.googleapis.com
OIDC_COOKIE_SECURE=true
OIDC_LOGIN_STATE_TTL_SECONDS=300
OIDC_SESSION_ABSOLUTE_TTL_SECONDS=28800
OIDC_SESSION_IDLE_TTL_SECONDS=1800
OIDC_TRANSACTION_ENCRYPTION_KEY=<fernet-key-from-secret-manager>
```

Generate a Fernet key once and store it in the deployment secret manager:

```bash
python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'
```

Do not commit secrets or place them in source-controlled configuration. Register the exact callback URI with the identity provider. Keep `OIDC_COOKIE_SECURE=true` outside test environments. The LP settings validator rejects insecure interactive-session cookies in non-test deployments.

## 4. Microsoft Entra ID — interactive login

Set `AUTH_INTERACTIVE_ENABLED=true`, configure the same tenant-specific issuer/discovery URL, the registered web client ID, exact HTTPS redirect URI, client secret if the client is confidential, and a Fernet transaction-encryption key. The LP API audience remains a distinct resource audience.

## 5. Custom host adapter

The host repository owns its token validation and active-session lookup. It injects a callback adapter into the LP app; LP does not import host modules or query host persistence.

```python
from learning_platform.authentication.exceptions import InvalidCredentialsError
from learning_platform.authentication.principal import AuthenticatedPrincipal
from learning_platform.authentication.providers.custom import CallbackAuthenticationProvider
from learning_platform.authentication.registry import AuthenticationRegistry
from learning_platform.authentication.service import ConfiguredProviderResolver


async def authenticate_host_request(request):
    token = extract_bearer_token(request)  # host-owned extraction/validation
    identity = await host_authentication.validate_token(token)
    active_session = await host_sessions.get_active(identity.session_id)
    if active_session is None or active_session.subject != identity.subject:
        raise InvalidCredentialsError("host session is not active")

    return AuthenticatedPrincipal(
        issuer="https://identity.host.example",
        subject=identity.stable_subject,
        roles=frozenset(identity.current_roles),
        permissions=frozenset(identity.current_permissions),
        session_id=identity.session_id,
        authentication_method="host-active-session",
    )


provider = CallbackAuthenticationProvider("host", authenticate_host_request)
resolver = ConfiguredProviderResolver(
    AuthenticationRegistry({"host": provider}),
    "host",
)
lp_app = create_app(settings, principal_resolver=resolver)
```

The names in this example are host-owned integration placeholders. The callback must verify the token, resolve current active-session state, reject revocation/expiry and token/session identity mismatch, and source current roles/permissions from trusted host state. Never trust caller-supplied identity headers or role fields.

## 6. LP interactive session behavior

When interactive login is enabled:

- `GET /auth/login` starts OIDC Authorization Code Flow with PKCE S256, state, and nonce.
- `GET /auth/callback` consumes one-time state, exchanges the code using the verifier, validates the ID token signature/issuer/client audience/expiry/nonce, and creates an LP-owned session.
- `POST /auth/logout` requires the session cookie plus double-submit CSRF token and revokes the server-side session.
- Session cookies are opaque, high-entropy, HttpOnly, Secure (configurable only for local development), and SameSite=Lax.
- The database stores only hashes of session and CSRF tokens. OIDC transaction data, including the PKCE verifier, is encrypted in a short-lived HttpOnly cookie; only the state hash is stored server-side.
- The session table enforces absolute expiry; request resolution enforces idle expiry and revocation.
- No external refresh token is persisted. Federated provider logout is separate from LP session revocation.

The LP Alembic chain adds `lp_auth_session` and `lp_oidc_login_state` additively at revision `lp018`. Apply the LP migration chain before enabling interactive login.

## 7. Current implementation limits

- The default API bearer adapter accepts signed JWT access tokens only. It validates configured issuer, LP API audience, asymmetric algorithm allow-list, exp/nbf, subject, signature, and key rotation.
- OIDC discovery and JWKS endpoints are fixed by trusted configuration; discovered JWKS and token endpoints are restricted to configured trusted HTTPS hosts.
- Provider claim mapping is explicit. No provider roles or permissions are inferred unless the corresponding claim is configured.
- Multi-tenant Entra is not implicitly enabled. Configure explicit tenant/issuer trust.
- The generic callback adapter is the LP extension point; the current host-specific adapter remains an embedding-application responsibility.
- Full migration upgrade/downgrade, runtime OIDC interoperability, cookie behavior behind the production proxy, and multi-instance database behavior must be verified before certification.

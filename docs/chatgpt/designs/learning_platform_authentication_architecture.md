# Learning Platform Authentication Architecture

**Status:** Approved architecture; staged implementation in progress  
**Date:** 2026-12-04  
**Repository:** balajit/learning_platform  
**Branch:** feat/learning_resource_design  
**Related design:** docs/chatgpt/designs/learning_resource_phase2_auth_integration_design.md  
**Scope:** Authentication architecture for the independently operable Learning Platform (LP)

---

## 1. Executive summary

Learning Platform is independently operable and owns a **generic authentication model and integration contract**, not a particular identity provider or host application's user schema.

LP supports both API bearer-token authentication and interactive OIDC login. Both produce the same immutable, provider-neutral `AuthenticatedPrincipal`. Authorization and domain services do not know whether a principal originated from an API token, an interactive session, Microsoft Entra ID, Google, a custom provider, or an embedded host adapter.

The default external-provider implementation is standards-based OIDC. Entra ID and Google are configured instances of that generic implementation, not special cases in Learning Resource code. Deployments may register custom adapters for additional authority semantics, such as host-issued JWT plus active-session validation.

Provider selection is explicit trusted configuration. API and interactive flows converge on the same principal and authorization boundary. Optional LP application sessions support browser login without making LP an identity provider.

LP does not own external credentials, passwords, MFA, account recovery, or external identity lifecycle. It must not import host user/session/ORM modules or depend on a host database.

## 2. Goals

1. Provide one stable, provider-neutral principal and authentication contract.
2. Support API bearer-token authentication and interactive OIDC login.
3. Provide a default standards-based OIDC provider implementation.
4. Support Entra ID and Google through configuration of the default OIDC implementation.
5. Allow custom adapters for host-specific or proprietary identity systems.
6. Keep provider selection explicit, trusted, and deployment-configured.
7. Normalize identities using (issuer, subject).
8. Separate authentication, LP authorization, and domain behavior.
9. Support optional LP-owned interactive sessions without owning external credentials.
10. Fail closed on invalid configuration, credentials, session state, or authority outages.
11. Allow the same LP API/domain services to operate embedded or standalone.
12. Make authentication deterministic, testable, observable, and replaceable.

## 3. Non-goals

- Becoming an identity provider or issuing tokens for other applications.
- Owning passwords, MFA, registration, password reset, account recovery, or external account lifecycle.
- Replacing an embedding host's authentication/session authority.
- Requiring LP to use a host database, ORM, user model, or session repository.
- Importing host user, session, Course, repository, or authorization modules.
- Treating token claims, email addresses, or provider role names as authorization decisions.
- Making a specific provider mandatory for every deployment.
- Requiring interactive login or LP sessions for API-only deployments.
- Allowing anonymous access to protected Resource operations.

## 4. Core concepts and contracts

### 4.1 Authenticated principal

LP consumes a normalized principal. It identifies who authenticated; it does not itself authorize an operation.

```python
@dataclass(frozen=True, slots=True)
class AuthenticatedPrincipal:
    issuer: str
    subject: str
    email: str | None = None
    display_name: str | None = None
    roles: frozenset[str] = frozenset()
    permissions: frozenset[str] = frozenset()
    session_id: str | None = None
    authentication_method: str | None = None
```

The identity key is (issuer, subject). Email/display name are mutable attributes, not identity keys. Roles/permissions are trusted mapped context, not arbitrary claims. Session identifiers are sensitive and must not be logged. The principal is immutable for the request lifetime and must never be constructed from caller-controlled values.

### 4.2 Provider and resolver contracts

Conceptually:

```python
class PrincipalResolver(Protocol):
    async def __call__(self, request: Request) -> AuthenticatedPrincipal: ...

class AuthenticationProvider(Protocol):
    name: str
    async def authenticate_api(self, request: Request) -> AuthenticatedPrincipal: ...

class InteractiveAuthenticationProvider(Protocol):
    name: str
    async def create_authorization_request(self, request: Request) -> AuthorizationRedirect: ...
    async def complete_authorization(self, request: Request) -> AuthenticatedPrincipal: ...
```

Exact protocol decomposition may follow repository conventions. The separation is normative:
- Provider adapter validates provider-specific credentials/protocol and maps trusted identity.
- Principal resolver resolves a principal for protected API requests from an accepted bearer token or validated LP session.
- Interactive flow initiates OIDC, validates callback, and establishes/clears the optional LP session.
- Provider registry contains only explicitly configured providers.
- Authentication dependency obtains the principal and maps typed failures.
- Authorization policy decides whether that principal may perform an LP operation.

Routes and domain services must not call provider SDKs directly.

### 4.3 Default OIDC provider

The default external-provider implementation is a reusable OIDC adapter. Entra ID and Google are configured instances for OIDC discovery and interactive login; API bearer support is limited to JWT access tokens whose audience is the LP API. Provider-specific claim mapping remains inside the adapter.

For API bearer authentication the initial built-in adapter validates JWT access tokens against a configured issuer, intended LP API audience, signature with an explicit asymmetric algorithm allow-list, expiry, not-before, required subject, and trusted key rotation. Discovery/JWKS caching and network timeouts are bounded. Provider claim mapping is explicit configuration; roles and permissions are not inferred from arbitrary claim names. The API audience must identify LP, not the OIDC client. ID tokens are not API access tokens.

OIDC itself does not require OAuth access tokens to be JWTs. The built-in JWT/JWKS adapter therefore accepts only authorities that issue JWT access tokens intended for the LP API. Standard Google OAuth access tokens are opaque and are not accepted by this JWT adapter; Google interactive OIDC remains supported by the later login capability. A Google API deployment must supply an independently reviewed access-token validation strategy with a trustworthy resource/audience binding, or a configured authority that issues JWT access tokens for LP. Do not substitute Google ID tokens or use the tokeninfo debugging endpoint as production API authentication.

Never select discovery/JWKS URLs from an untrusted token issuer or request parameter. Do not accept arbitrary issuers/audiences. Do not accept an OIDC ID token as an API bearer token: ID tokens are intended for the OIDC client, while API access tokens must be intended for LP.

Entra configuration must constrain the intended tenant/authority and audience. Multi-tenant validation must check tenant and issuer/signing-key issuer relationships. Google configuration must validate expected issuer and audience. These are adapter responsibilities, not Learning Resource/domain concerns.

### 4.4 Interactive OIDC and LP application session

Interactive login uses OIDC Authorization Code Flow with PKCE. Validate cryptographically random state and nonce bound to the browser transaction, PKCE verifier, exact registered redirect URI, callback replay, ID-token signature/issuer/client audience/expiry/nonce, and safe allow-listed post-login destinations.

After successful authentication, LP may establish an opaque LP-owned application session. It is not an identity-provider account or external credential store. Session identifiers must be high entropy, rotated after login, revocable, stored/validated server-side or through an equivalently reviewed mechanism, and bounded by idle and absolute expiry. Use secure HttpOnly cookies and CSRF protection for cookie-authenticated state-changing requests. Logout invalidates the LP session; federated provider logout is separate.

Interactive login/session persistence is optional. API-only deployments need not expose login routes or session storage. Bearer tokens and session cookies must not be ambiguously substituted; accepted credential mode is explicit per route/application profile.

### 4.5 Custom provider adapters and host integration

A deployment may supply a custom adapter for host-issued JWT plus active-session lookup, proprietary identity, or trusted service identity. It returns the same principal and typed outcomes without requiring LP domain packages to import host code.

For the current host:
1. Host validates its token using its canonical authentication service.
2. Adapter resolves the token session identifier against authoritative active-session state.
3. Missing, deleted, expired, revoked sessions and token/session identity mismatch are rejected.
4. Current identity and roles/permissions come from trusted host state.
5. Adapter returns configured issuer + stable subject.
6. LP never treats signature and expiry alone as proof of an active host session.

The host composition root supplies this adapter when embedding LP. Service-to-service integration requires an authenticated trusted boundary; unsigned identity headers are insufficient.

### 4.6 Provider registry and application composition

The application composition root configures provider instances, issuer/audience allow-lists, enabled modes, API resolver, optional interactive session services, and authorization adapters.

- No global mutable resolver singleton.
- No request-time dynamic import or adapter discovery.
- No provider selection from user-controlled request fields.
- Validate configuration at startup.
- Inject deterministic fake providers/resolvers in tests.
- Separate LP app instances may use different provider registries.
- Mounted and standalone deployments use the same principal contract.
- Missing resolver/provider configuration fails closed for protected routes.

## 5. Credential and session semantics

### 5.1 API bearer tokens

API bearer tokens must be issued by a configured authority and intended for the LP API. Validate signature/algorithm, issuer, audience, expiry, not-before, subject, token purpose, key rotation, and revocation/session validity where required. Offline JWT validation has a revocation window and must not be represented as immediate revocation.

### 5.2 Interactive sessions

LP sessions are optional and used only when interactive login is enabled. They reference normalized identity (issuer, subject), use opaque high-entropy identifiers, rotate after authentication, support revocation, and enforce idle/absolute expiry. Session persistence is LP-owned and must not depend on host session tables. Refresh-token storage/rotation is not required unless separately designed.

### 5.3 Background and service identity

Background jobs use an explicit service identity or typed system execution context; they do not fabricate a human principal. Record initiating principal and service execution identity separately where audit requires both.

## 6. Authentication versus authorization

Authentication answers: which principal made this request, and was that identity authenticated by a trusted authority?

Authorization answers: may that principal perform this operation on this LP object?

Principal roles/permissions may be inputs to policy, but authentication success does not imply blanket access.

- Resource ownership and access are enforced by LP.
- LP Course access/management for standalone operation is governed by LP-owned policy or a configured policy adapter.
- Host Course ownership, enrollment, and management are host concerns. The host authorizes host-Course-scoped actions before invoking LP using its host-managed Course-to-LP-Course mapping.
- LP does not query host Course or enrollment tables.
- A host integration must not send caller-controlled is_admin, is_course_manager, or owner_id flags. Any delegated capability must be supplied over a trusted authenticated integration channel, scoped to target LP Course and operation, and validated by the configured adapter.
- No cross-owner Resource sharing is implied by authentication or Course association.

Authorization denial is 403 when target existence may be disclosed; APIs may deliberately return 404 to conceal existence. This is an API policy decision, not an authentication result.

## 7. Ownership and persistence identity

LP domain persistence must not depend on host integer IDs or host user foreign keys.

For owner/creator fields, persist identity namespace and subject, for example:
- owner_issuer + owner_sub;
- created_by_issuer + created_by_sub.

Equivalent normalized names are acceptable if consistent across LearningResource, ResourceRevision provenance, CanonicalDocument ownership, and upload markers.

Requirements:
1. Assign ownership only from the authenticated principal.
2. Make owner identity non-null for user-owned protected resources.
3. Define explicit system/service ownership separately; do not use NULL to mean system.
4. Ensure lookup predicates and uniqueness constraints include issuer where needed.
5. Never infer ownership from Course mapping, filename, path, document content, or caller-supplied value.
6. Correct subject-only schema where necessary; do not preserve collision-prone behavior solely for compatibility.
7. Inspect all development databases and fixtures before destructive cleanup or non-null migrations. One empty isolated test database does not prove all development data is disposable.
8. If system-generated resources are valid, model a distinct owner kind and service principal with explicit policy; do not overload user identity fields with sentinel values.

Email/display name must not be used as a foreign key or ownership key.

## 8. Error handling and observability

| Condition | HTTP behavior |
|---|---|
| Missing credentials on protected route | 401 |
| Malformed, invalid, expired, or wrong-audience token | 401 |
| Revoked, deleted, or expired host/LP session | 401 |
| Token/session identity mismatch | 401 |
| Authenticated but operation denied | 403 or deliberate 404 concealment |
| Resolver/provider not configured | Startup failure or 500 configuration error; never allow |
| Identity authority, discovery/JWKS, or session store unavailable | 503 where distinguishable |
| Unexpected resolver defect | 500 with sanitized client response |

Never log bearer tokens, cookies, raw JWTs, session IDs, authorization headers, or secrets. Safe diagnostics may include request correlation ID, adapter name/version, issuer identifier, outcome category, and latency. Avoid logging subject unless a documented audit requirement exists.

## 9. Security and failure considerations

- Resolver absent: protected routes fail closed; startup validation should catch it before serving traffic.
- Session store unavailable: do not downgrade to JWT-only acceptance; fail unavailable.
- Issuer/audience confusion: use configured allow-lists; never trust arbitrary token-provided issuers or discovery URLs.
- Token substitution: do not accept OIDC ID tokens as API access tokens.
- Interactive CSRF/open redirect/replay: validate state, nonce, PKCE, callback replay, and allow-listed return destinations; enforce CSRF for cookie-authenticated writes.
- Multi-instance sessions: use durable shared session storage, not process-local state.
- Role changes: use current trusted role/permission state where the authority supports it.
- Session revocation race: authentication is evaluated when the resolver confirms the session. Long-running work must re-check or carry an explicit bounded authorization snapshot where revocation during execution matters.
- Key rotation: support the provider's rotation model and fail closed on unverifiable credentials.
- Multiple issuers: issuer must be allow-listed/configured; do not accept arbitrary token-provided issuers.
- Confused deputy: delegated operations must be scoped and must not turn host authentication into unrestricted LP administration.
- Background execution: service identity and initiating-user provenance are distinct.
- Multi-instance deployments: revocation must not rely on process-local state.

## 10. Test strategy and acceptance criteria

### 10.1 Core contract tests

- principal identity pair equality and immutability;
- provider registry rejects duplicate/unknown configuration;
- separate app instances can use separate provider configurations;
- resolver success and typed authentication failures;
- missing resolver configuration;
- no fallback to local JWT decoding;
- same subject under different issuers remains distinct;
- no owner identity from request data.

### 10.2 API bearer/OIDC provider tests

- valid API access token for configured issuer and LP audience accepted;
- wrong issuer/audience/signature/algorithm/expiry/not-before/token purpose rejected;
- ID token presented to API endpoint rejected;
- unconfigured issuer rejected without arbitrary discovery;
- JWKS rotation and outage behavior fail closed;
- Entra tenant/issuer and Google issuer/audience validation covered;
- missing/deleted/expired/revoked session rejected;
- token subject and session user mismatch rejected;
- current roles/permissions sourced from trusted provider mapping or host session state;
- host auth authority outage does not fall back to token-only validation;
- no host ORM imports in LP package;
- host-to-LP app composition passes the intended resolver.

### 10.3 Interactive OIDC tests

- authorization request uses state, nonce, and PKCE;
- callback rejects state/nonce mismatch, replay, wrong issuer/audience, invalid signature, and expired ID token;
- exact redirect URI and safe post-login destination validation;
- successful callback creates/rotates LP session for normalized principal;
- cookie flags, CSRF, logout, and session revocation are tested;
- interactive mode can be disabled without affecting API bearer mode.
- issuer/audience/signature/algorithm/expiry/not-before/token-purpose failures are rejected;
- ID tokens presented to API endpoints are rejected;
- unconfigured issuers are rejected without arbitrary discovery;
- Entra tenant/issuer and Google issuer/audience validation are covered;
- JWKS rotation and outage behavior fail closed;
- resolver configuration is instance-scoped;
- protected endpoints fail closed without adapter configuration.

### 10.4 API and security tests

- missing, malformed, expired, and revoked credentials return defined status;
- authenticated unauthorized principal is denied separately;
- public endpoints, if any, are explicitly allow-listed;
- credentials, authorization codes, PKCE verifiers, and session identifiers are absent from logs and error responses;
- cookie-authenticated state-changing requests without valid CSRF protection are rejected;
- forged identity/role headers and request-body fields have no effect.

### 10.5 Acceptance criteria

- [ ] LP authentication core contains no host-specific imports.
- [ ] Every protected route uses the configured resolver.
- [ ] Host adapter preserves active-session revocation semantics.
- [ ] Principal identity is issuer + subject.
- [ ] LP does not own external credentials or act as an identity provider.
- [ ] Interactive login, when enabled, uses external OIDC and an optional LP application session.
- [ ] Default OIDC adapter supports configured Entra ID and Google OIDC; JWT API bearer mode is enabled only where the provider issues audience-bound JWT access tokens for LP.
- [ ] Custom provider adapters can be installed through trusted application configuration.
- [ ] API bearer and interactive login flows converge on the same immutable principal.
- [ ] Interactive sessions, when enabled, are LP-owned, revocable, secure, and optional.
- [ ] Standalone LP can configure a different trusted resolver without domain-service changes.
- [ ] Missing resolver and identity-authority failure fail closed.
- [ ] Authentication and authorization tests cover positive and negative paths.
- [ ] No credential/session secrets are logged.
- [ ] Implementation is verified against exact committed source and test report.

## 11. Implementation boundary and sequence

Implementation is approved in the following strict order. Each increment is independently reviewed and tested before the next begins:

1. Stage 1A — provider-neutral core: immutable principal, typed errors, provider/resolver protocols, explicit registry, app-scoped resolver injection, fail-closed dependency, and fake-provider tests. **Implemented in part** on the current branch; see the implementation ledger below.
2. Stage 1B — default OIDC API adapter: configured discovery/JWKS, issuer/audience/token-purpose checks, key rotation, Entra/Google configuration tests.
3. Stage 1C — interactive OIDC: Authorization Code + PKCE, state/nonce, callback validation, optional LP session lifecycle, CSRF/logout tests.
4. Stage 1D — custom host adapter: adapt the host's canonical token and active-session authority to the same principal contract. Keep host-specific implementation outside LP; LP may contain only generic extension interfaces and test doubles.
5. Stage 2 — LP authorization and issuer-scoped ownership persistence correction after actual data inventory.

The API bearer and interactive flows must converge on the same principal. No provider-specific behavior may enter Learning Resource domain services. Do not mix host Course mapping, document lifecycle, publication hooks, or legacy route removal into Stages 1A–1D.

### 11.1 Implementation progress

- [x] Immutable issuer+subject principal and typed authentication failures.
- [x] Provider and resolver protocols plus explicit configured-provider registry.
- [x] App-instance-scoped resolver injection; no process-global resolver.
- [x] Fail-closed FastAPI principal dependency and compatibility dependency for existing routes.
- [x] Removed LP's local shared-secret JWT decoder and JWT_SECRET configuration dependency.
- [x] Default OIDC JWT API bearer adapter with configured discovery, issuer/API audience, asymmetric algorithm allow-list, JWKS host allow-list, key rotation, exp/nbf checks, and explicit claim mapping.
- [x] Interactive OIDC Authorization Code + PKCE service with state, nonce, encrypted transaction cookie, one-time state persistence, ID-token validation, and local-only return destinations.
- [x] LP-owned opaque sessions with hashed token/CSRF storage, absolute and idle expiry, revocation, and double-submit CSRF enforcement.
- [x] Additive LP migration lp018 for authentication session and login-state tables.
- [x] Generic callback provider adapter for custom/host authentication authorities.
- [x] Initial unit tests for core, OIDC API validation, interactive flow, persistence, revocation, and CSRF (execution pending).
- [ ] Luna test execution and independent certification of Stages 1A–1D.
- [ ] Host-specific adapter implementation in the embedding application; explicitly outside this LP-only change.
- [ ] Runtime validation against actual Entra and Google tenant/client registrations.


## 12. Remaining implementation decisions

1. Single-issuer versus explicitly configured multi-issuer deployment cardinality.
2. Whether token refresh is needed for interactive session duration; default is not to persist external refresh tokens.
3. Provider role/permission mapping into LP policy capabilities. Interactive session role/permission claims are snapshots at login; deployments requiring immediate role revocation must use short sessions or revalidate against the authority.
4. Host adapter composition point and reusable host active-session service.
5. Public versus protected route inventory; default is protected for Resource/Course APIs.
6. Whether system-owned Resources/documents exist; if so, define explicit service principal/owner-kind.
7. In-process versus service-to-service host integration and trust mechanism.

## 13. Source and design references

- docs/chatgpt/designs/learning_resource_phase2_auth_integration_design.md
- Host authentication source reviewed in balajit/master-it-backend: src/auth.py, src/database/session.py, and host composition/auth wiring.
- LP authentication and composition surfaces reviewed: src/learning_platform/api/auth.py and src/learning_platform/api/app.py.
- The host's current JWT/session implementation is an adapter input, not an LP architectural dependency.


---

## Organization authorization boundary (2026-12-04)

**Normative correction:** Authentication and organization authorization are separate authorities. The immutable authenticated principal identifies an external identity by exact `(issuer, subject)`; it does not itself grant organization access. LP resolves that identity to a canonical LP principal and evaluates active organization membership, group membership, direct/group role assignments, and LP-defined permissions from authoritative LP persistence on every protected request.

Any roles/permissions carried in `AuthenticatedPrincipal` or serialized in `lp_auth_session` are not authoritative for Phase A authorization. They may remain as compatibility or diagnostic context only and must not be used to grant access. Membership/role revocation takes effect on the next authorization check; authorization-store failure denies access.

The organization authorization model, default groups/roles, permission catalog, organization-scoped Course/Resource ownership, legacy quarantine, and Phase A/Phase B boundary are defined normatively in `docs/chatgpt/designs/learning_platform_organization_authorization_design.md`. This supersedes any earlier wording in this document that could be read as treating provider-mapped principal roles/permissions as LP authorization authority.

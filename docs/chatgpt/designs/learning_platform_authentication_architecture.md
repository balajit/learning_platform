# Learning Platform Authentication Architecture

**Status:** Design baseline for Phase 2; implementation not authorized by this document alone  
**Date:** 2026-12-04  
**Repository:** balajit/learning_platform  
**Branch:** feat/learning_resource_design  
**Related design:** docs/chatgpt/designs/learning_resource_phase2_auth_integration_design.md  
**Scope:** Authentication architecture for the independently operable Learning Platform (LP)

---

## 1. Executive summary

Learning Platform is an independent module. It must not become dependent on the authentication implementation, database schema, user ORM, session repository, or Course model of any particular host application.

LP therefore owns an **authentication integration contract**, not a new identity provider or a second user/session system.

A deployment configures a trusted PrincipalResolver implementation at the LP application composition boundary. The resolver authenticates the request using that deployment's identity authority and returns a normalized, immutable principal. The same LP API and domain services can operate with:
- the current host application's authentication/session authority when LP is embedded;
- another trusted identity provider when LP is deployed independently;
- a future service-to-service identity adapter where a non-interactive integration requires it.

The current host adapter must validate the host token and resolve the active host session. Signature and expiry validation alone are insufficient because the host supports server-side session revocation.

LP owns principal normalization, authentication dependency behavior, authorization policy interfaces, and Resource ownership semantics. The host owns its own users, credentials, sessions, roles, permissions, and host Course policy. LP does not query those host tables.

## 2. Goals

1. Authenticate protected LP requests through a configured, trusted identity adapter.
2. Make active-session and revocation semantics explicit.
3. Normalize identities into a provider-neutral principal.
4. Preserve issuer namespace so two providers with the same subject cannot collide.
5. Keep authentication separate from authorization.
6. Fail closed when authentication configuration is missing or credentials are invalid.
7. Allow LP to run independently of a host application.
8. Keep host-specific code at the integration/composition boundary.
9. Make authentication behavior deterministic and testable.
10. Avoid introducing a second login, password, JWT-issuance, or session-management subsystem in LP.

## 3. Non-goals

- Replacing or redesigning host login, registration, OAuth, password reset, JWT issuance, or session persistence.
- Making LP the identity provider for the host.
- Adding LP-local passwords, login sessions, or a second user table.
- Requiring LP to use the host's database or ORM.
- Importing host user, session, Course, repository, or authorization modules into LP.
- Treating JWT claims as authorization decisions.
- Defining the complete Learning Resource or Course authorization policy; those are specified in the Phase 2 integration design and implemented in a separate stage.
- Supporting anonymous access to protected Resource operations.
- Trusting identity or role data supplied in request bodies or arbitrary headers.

## 4. Core concepts and contracts

### 4.1 Authenticated principal

LP consumes a normalized principal. The principal describes who authenticated; it does not by itself authorize every operation.

Conceptual contract:

\`\`\`python
from dataclasses import dataclass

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
\`\`\`

Normative identity key is the pair (issuer, subject):
- issuer identifies the trusted identity authority;
- subject is stable only within that issuer;
- email and display name are mutable attributes, not identity keys;
- roles and permissions are trusted context returned by the adapter, not unvalidated JWT claims;
- session ID is sensitive operational context and must not be logged.

The principal is immutable for the request lifetime. LP must not accept a principal constructed from caller-controlled values.

### 4.2 Principal resolver

The application composition root configures a resolver:

\`\`\`python
class PrincipalResolver(Protocol):
    async def __call__(self, request: Request) -> AuthenticatedPrincipal: ...
\`\`\`

The resolver is trusted deployment configuration. It must not be chosen by request parameters or user-controlled headers.

LP's authentication dependency:
1. Reads the configured resolver from application state or an equivalent immutable dependency container.
2. Fails as a server configuration error if no resolver is configured for a protected deployment.
3. Invokes the resolver within the request dependency scope.
4. Returns the immutable principal to the endpoint/application boundary.
5. Does not decode tokens, query provider databases, or apply operation-specific authorization itself.

Invalid/missing credentials, invalid tokens, inactive sessions, and expired credentials map to HTTP 401. Resolver misconfiguration is a server configuration failure. Temporary identity-authority outages must fail closed and surface as 503 where distinguishable.

### 4.3 Adapter boundary

The resolver adapter is the only component that knows provider-specific token/session details.

**Host adapter (current integration):**
- Extracts the Bearer token.
- Calls or reuses the host's canonical token validation.
- Resolves the token's session identifier through the host's active-session store.
- Rejects missing, expired, or revoked sessions.
- Obtains authoritative host identity and current roles/permissions from trusted host state.
- Returns a configured host issuer and the validated stable subject.
- Does not make LP import host auth/session modules. The host composition root supplies the adapter.

**Standalone deployment adapter:**
- Is selected/configured by the LP operator.
- Validates credentials against the chosen identity authority (for example, an OIDC/JWT provider or trusted reverse-proxy/service identity integration).
- Enforces issuer, audience, signature/algorithm allow-list, expiry, not-before, and required claims according to the provider contract.
- Returns the same LP principal type.
- Does not require changes to LP domain services when the provider changes.

No particular standalone identity provider is selected by this design. Provider selection and configuration are deployment decisions.

### 4.4 Application composition and lifecycle

The LP application factory accepts explicit resolver configuration. It stores the resolver in application state or an equivalent immutable dependency container before serving requests.

Requirements:
- no global mutable resolver singleton;
- no request-time dynamic import or adapter discovery;
- no fallback from missing resolver to local JWT decoding;
- validate resolver configuration at startup where possible;
- test applications can inject deterministic fake resolvers;
- separate LP app instances may use different trusted resolvers;
- mounted and standalone application modes use the same LP dependency contract.

If a deployment intentionally exposes public endpoints, they must be explicitly classified as public. Protected endpoints must never become public because resolver configuration is absent.

## 5. Credential validation and session semantics

### 5.1 General validation contract

Provider-specific adapters validate all credential properties required by their authority. For JWT-based adapters this includes:
- cryptographic signature using an explicit algorithm allow-list;
- expected issuer and audience;
- expiry and not-before;
- required subject and provider-specific session/token claims;
- token type/purpose where the provider distinguishes access tokens from other JWTs;
- key rotation and key retrieval failure behavior;
- revocation/session validity according to provider capabilities.

Do not accept an algorithm selected solely by an untrusted token header. Do not log the token or include it in exceptions.

### 5.2 Current host session contract

The host currently issues HS256 JWTs containing sub, sid, iat, and exp. Its canonical request authentication path resolves sid against persistent session state and derives the authoritative user from that session. Roles/permissions are loaded from trusted host state.

The LP host adapter must preserve that behavior:
1. Validate the token using the host's canonical validation rules.
2. Resolve sid against the host session repository.
3. Reject missing, deleted, expired, or revoked sessions.
4. Confirm the session's user matches the identity represented by the validated token; mismatch is an authentication failure.
5. Use the session-derived user as the principal subject and source of current roles/permissions.
6. Return the normalized principal.

The LP adapter must not independently validate a shared signing secret and stop at JWT expiry. The host's current implementation is the authority for session state.

The exact callable/repository integration may follow host conventions, but the security semantics above are mandatory. Avoid duplicating token-validation logic if the host exposes a reusable canonical authentication service.

### 5.3 Request and service identity propagation

- HTTP requests authenticate through the configured resolver.
- Background jobs do not fabricate a human principal. They use an explicit service identity or typed system execution context with narrowly scoped capabilities.
- A job initiated by a user records initiating principal and service execution identity separately where audit requires both.
- Internal host-to-LP calls use an authenticated integration mechanism. They must not trust unsigned X-User-ID, X-Roles, or similar headers.
- If a reverse proxy injects identity headers, deployment must establish a mutually authenticated/trusted proxy boundary, strip externally supplied copies, and validate the proxy-to-LP channel. This is a deployment-specific adapter, not a default trust rule.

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
| Malformed, invalid, or expired token | 401 |
| Revoked, deleted, or expired host session | 401 |
| Token/session identity mismatch | 401 |
| Authenticated but operation denied | 403 or deliberate 404 concealment |
| Resolver not configured | Startup failure or 500 configuration error; never allow |
| Identity authority temporarily unavailable | 503 where distinguishable |
| Unexpected resolver defect | 500 with sanitized client response |

Never log bearer tokens, cookies, raw JWTs, session IDs, authorization headers, or secrets. Safe diagnostics may include request correlation ID, adapter name/version, issuer identifier, outcome category, and latency. Avoid logging subject unless a documented audit requirement exists.

## 9. Security and failure considerations

- Resolver absent: protected routes fail closed; startup validation should catch it before serving traffic.
- Session store unavailable: do not downgrade to JWT-only acceptance; fail unavailable.
- Role changes: use current trusted role/permission state where the authority supports it.
- Session revocation race: authentication is evaluated when the resolver confirms the session. Long-running work must re-check or carry an explicit bounded authorization snapshot where revocation during execution matters.
- Key rotation: support the provider's rotation model and fail closed on unverifiable credentials.
- Multiple issuers: issuer must be allow-listed/configured; do not accept arbitrary token-provided issuers.
- Confused deputy: delegated operations must be scoped and must not turn host authentication into unrestricted LP administration.
- Background execution: service identity and initiating-user provenance are distinct.
- Multi-instance deployments: revocation must not rely on process-local state.

## 10. Test strategy and acceptance criteria

### 10.1 Unit tests

- principal identity pair equality and immutability;
- resolver success and typed authentication failures;
- missing resolver configuration;
- no fallback to local JWT decoding;
- same subject under different issuers remains distinct;
- no owner identity from request data.

### 10.2 Host adapter integration tests

- valid token + active session accepted;
- missing/deleted/expired/revoked session rejected;
- token subject and session user mismatch rejected;
- current roles/permissions sourced from host state;
- host auth authority outage does not fall back to token-only validation;
- no host ORM imports in LP package;
- host-to-LP app composition passes the intended resolver.

### 10.3 Standalone adapter tests

- a fake/test OIDC adapter authenticates without host modules;
- issuer/audience/signature/expiry/not-before failures are rejected;
- resolver configuration is instance-scoped;
- protected endpoints fail closed without adapter configuration.

### 10.4 API and security tests

- missing, malformed, expired, and revoked credentials return defined status;
- authenticated unauthorized principal is denied separately;
- public endpoints, if any, are explicitly allow-listed;
- credentials and session identifiers are absent from logs and error responses;
- forged identity/role headers and request-body fields have no effect.

### 10.5 Acceptance criteria

- [ ] LP authentication core contains no host-specific imports.
- [ ] Every protected route uses the configured resolver.
- [ ] Host adapter preserves active-session revocation semantics.
- [ ] Principal identity is issuer + subject.
- [ ] LP has no local password, login, or token-issuance subsystem.
- [ ] Standalone LP can configure a different trusted resolver without domain-service changes.
- [ ] Missing resolver and identity-authority failure fail closed.
- [ ] Authentication and authorization tests cover positive and negative paths.
- [ ] No credential/session secrets are logged.
- [ ] Implementation is verified against exact committed source and test report.

## 11. Implementation boundary and sequence

This design defines the target contract; it does not authorize implementation.

1. Stage 0 delta certification: verify app composition points, host active-session behavior, LP route protection inventory, ownership persistence surfaces, and development-data assumptions.
2. Stage 1A — LP auth core: principal type, resolver protocol, app configuration, dependency, error mapping, fake-resolver tests.
3. Stage 1B — host adapter: host integration/composition code, active-session lookup, role/permission normalization, cross-repository contract tests.
4. Stage 1C — standalone configuration: document and test how another trusted resolver is installed; no specific provider selection or local login implementation.
5. Stage 2 — authorization: implement LP Resource and LP Course policies independently from authentication.
6. Stage 2 persistence correction: migrate owner/creator identity to issuer + subject after data inventory and schema review.

Keep each increment bounded. Do not mix host Course mapping, document lifecycle, publication hooks, or legacy route removal into the authentication-core increment.

## 12. Open design points

1. Exact issuer identifier for the current host deployment and how it remains stable across host environments.
2. Whether the host exposes a reusable authentication service callable from the LP mount or a thin adapter must invoke the existing session repository.
3. Which LP routes are public versus protected; default is protected for user/Resource/Course APIs.
4. Whether valid system-owned Resources/documents exist; if yes, define an explicit service principal/owner-kind model.
5. Whether host integration calls LP in-process through ASGI or over an internal HTTP/service boundary; adapter transport and trust mechanism follow that decision.
6. Which roles/permissions LP needs in principal context, avoiding unnecessary propagation of host-specific role names into LP domain policy.

## 13. Source and design references

- docs/chatgpt/designs/learning_resource_phase2_auth_integration_design.md
- Host authentication source reviewed in balajit/master-it-backend: src/auth.py, src/database/session.py, and host composition/auth wiring.
- LP authentication and composition surfaces reviewed: src/learning_platform/api/auth.py and src/learning_platform/api/app.py.
- The host's current JWT/session implementation is an adapter input, not an LP architectural dependency.

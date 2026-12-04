# Phase B3 — Resource source upload and attachment design

**Status:** OWNER APPROVED; IMPLEMENTATION COMMITTED at `8fef14a3eb2e68782447b8d3a94e60273dfb64aa`; validation and qualification are pending.  
**Repository:** `balajit/learning_platform` only  
**Branch:** `feat/learning_resource_design`  
**Source baseline inspected:** `d8f7e9647456e9662e4301c3262eea3288f061a9`  
**Design date:** 2026-12-04

## 1. Executive decision

Implement one authorized, PDF-only, idempotent Resource source-upload operation that attaches exactly one canonical document to a Learning Resource in v1.

The current branch already contains the first version of the endpoint and service. B3 is therefore a **completion and hardening slice**, not a greenfield upload implementation. The current implementation is not B3-complete because it has no idempotency contract or durable upload receipt, has no Resource-specific API test suite, and does not establish the required retry behavior after an ambiguous commit.

**Recommendation:** retain the existing Resource route, service, canonical document identity, immutable one-document attachment rule, organization authorization, and storage layout conventions. Add a small durable upload receipt, strict bounded PDF validation, deterministic retry identity, and API/service tests. Do not redesign generic document upload or processing.

## 2. Authoritative sequence and scope

The operative Phase B pilot sequence is in `docs/chatgpt/implementation/engineering_delivery_playbook.md` §7.2:

- B0 readiness and baseline
- B1 lifecycle contract
- B2 persistence boundary
- **B3 upload and attachment**
- B4 processing orchestration
- B5 snapshot publication
- B6 adversarial acceptance

B3 exit evidence is API/service tests for authorization, validation, duplicate requests, storage failure, and transaction recovery.

The earlier staged plan's Stage 4/Stage 5 terminology is historical and is not the authoritative B0–B6 pilot numbering. B2 code already includes some B3/B4/B5 behavior; this design does not reopen or re-sequence those approved contracts.

**In scope**
- The existing Resource-specific upload endpoint and its application/persistence seams.
- Current persisted organization authorization.
- One PDF source per Resource, immutable after attachment in v1.
- Idempotency and duplicate-request behavior.
- File size, filename, declared media type, PDF signature, and safe storage validation.
- Database/storage failure handling and retry behavior.
- Focused API, service, repository, failure-injection, and concurrency tests.

**Out of scope**
- Generic/legacy document upload route changes.
- Processing enqueue/status/retry semantics (B4); upload must not enqueue processing as part of this slice.
- ResourceRevision publication (B5); upload alone must not create a ResourceRevision.
- Book/BookProcess/BookRevision behavior or host integration.
- Object-storage migration, outbox, event bus, cleanup worker, generalized retry framework, or unrelated storage refactoring.
- Multiple documents per Resource, replacement, or source versioning by re-upload.
- Merge, deployment, or production migration.

## 3. Current implementation inspected

At the source baseline, the following files were inspected:

| File | Current responsibility |
|---|---|
| `src/learning_platform/api/routes/learning_resources.py` | Resource source POST route; auth preflight; filename/size checks; upload directory creation; owner marker; file copy; service call; commit/rollback and upload cleanup |
| `src/learning_platform/services/learning_resource_service.py` | `require_source_upload` and `attach_uploaded_source`; checks `document.upload` plus `learning_resource.update`; creates canonical document identity and attaches it |
| `src/learning_platform/infrastructure/persistence/repositories/learning_resource.py` | Organization-scoped Resource row lock and immutable document attachment |
| `src/learning_platform/infrastructure/persistence/models/learning_resource.py` | Resource has nullable `document_id`, unique document attachment and composite owner FK; no upload receipt/idempotency persistence |
| `src/learning_platform/api/routes/documents_common.py` | Existing filename/path and owner-marker helpers; generic upload file copy and safe path resolution |
| `src/learning_platform/security.py` | Filename sanitization and path containment |
| `src/learning_platform/config.py` | `max_upload_size_bytes`, default 100 MiB |
| `src/learning_platform/pipeline/document/runner.py` and `pipeline/document/extraction/capture.py` | PDF processing uses PyMuPDF |
| `tests/unit/test_learning_resource_upload_cleanup.py` | Three upload cleanup failure-injection cases; no route-level API contract coverage |
| `tests/unit/test_resource_processing_acceptance.py` | Service-level source attachment exercised as setup for processing acceptance |

The current route is `POST /organizations/{organization_id}/{resource_id}/source`. It returns `resource_id`, `document_id`, `upload_id`, and sanitized `filename`. The service derives the canonical document ID from the resolved source path. The upload-directory ID and canonical document ID are correctly distinct.

## 4. Gaps against B3 exit criteria

### B3-01 — No idempotency key or durable replay result (High)

Every request creates a new random `upload_id`. If the server commits the Resource/document attachment but the response is lost, a retry sees an already-attached Resource and returns conflict instead of the original successful result. The caller cannot safely distinguish “first request committed but response was lost” from “first request did not commit.”

The current Resource row and document row do not persist an upload idempotency key, content digest, or upload receipt. There is no idempotency-key search result in the repository.

### B3-02 — Concurrent duplicate semantics are only conflict prevention (Medium)

The repository locks the Resource and rejects a different second document. This protects the immutable attachment invariant, but it does not make a duplicate request idempotent: a semantically identical retry is not returned as the original result.

### B3-03 — File validation is incomplete (High)

The route checks non-empty size, configured maximum size, and filename sanitization. It does not check the declared media type, file extension against the processing contract, or PDF signature. The inspected processing path uses PyMuPDF; accepting arbitrary bytes can attach a document that cannot be processed as a PDF.

The upload copy helper uses `shutil.copyfileobj`; the route trusts `UploadFile.size` when populated and does not independently enforce the limit while copying. B3 should enforce the byte limit during the actual copy as well.

### B3-04 — No Resource upload API tests (High)

The branch has a cleanup unit test but no dedicated `tests/api` Resource upload suite. The playbook requires API/service evidence for authorization, validation, duplicate requests, storage failure, and transaction recovery.

### B3-05 — Ambiguous commit preserves bytes but does not make the operation recoverable (High)

The B2-R1 fix correctly preserves bytes when commit outcome is ambiguous. However, there is no durable upload operation record to correlate a retry with those bytes or the potentially committed Resource attachment. Preservation avoids deleting possibly referenced bytes; it does not itself provide idempotent recovery.

### B3-06 — Storage failure and filesystem containment need explicit contract tests (Medium)

Current helpers provide path containment and filename sanitization, but B3 lacks tests proving that traversal, symlink/path escape, partial copy, rename failure, and storage permission failures leave no attached document and do not leak internal paths.

## 5. Target contract

### 5.1 Authorization

- Resolve the authenticated LP principal through the existing principal dependency.
- Require both `document.upload` and `learning_resource.update` in the selected organization.
- The organization ID in the URL is a scope selector, not proof of access.
- Check current persisted permissions before writing bytes and again inside the transaction that attaches the source.
- The Resource must be found within the selected organization; preserve the non-disclosing not-found behavior for cross-organization IDs.
- The authenticated principal is the actor provenance. The Resource's legacy `owner_sub` may be copied to the document only for the existing compatibility FK/marker; it is not an authorization key.
- An idempotent replay is still a protected request and must pass current authorization before returning the stored receipt.

### 5.2 Input and file validation

- Require an `Idempotency-Key` header; accept a bounded opaque value (1–128 printable ASCII characters after trimming; reject control characters).
- Accept PDF only, matching the current PyMuPDF document-processing contract. Require a `.pdf` filename suffix, case-insensitive.
- Accept declared `application/pdf`; optionally accept `application/octet-stream` for clients that do not supply a useful media type. Reject other declared media types. The actual file signature, not the declared MIME type, is authoritative.
- Require the PDF header marker `%PDF-` within the first 1,024 bytes. Reject empty, non-PDF, or malformed-header uploads before database attachment.
- Enforce `max_upload_size_bytes` while copying chunks and computing SHA-256. Do not rely solely on multipart metadata or `UploadFile.size`.
- Sanitize the filename and reject both POSIX and Windows path separators, NUL/control characters, empty names, and path components.
- Do not perform full document extraction or OCR in the upload request. Deep PDF parsing and content-quality failure belong to processing (B4).
- Do not return filesystem paths, storage tokens, or internal exception details.

### 5.3 Idempotency and receipt

Add one small append-only receipt per Resource source attachment. Proposed table: `lp_resource_source_upload`.

Suggested fields:
- `id` (UUID primary key)
- `resource_id` (unique; one receipt per Resource in v1)
- `organization_id`
- `document_id`
- `upload_id`
- `idempotency_key_sha256` (never persist the raw key)
- `content_sha256`
- `filename`
- `media_type` (canonical value `application/pdf`)
- `created_by_principal_id`
- `created_at`

Constraints:
- Composite FK `(resource_id, organization_id)` to the Resource organization identity.
- Composite FK `(resource_id, document_id)` to the Resource/document identity.
- Unique `resource_id`, enforcing at most one accepted source-upload receipt.
- Keep the receipt immutable after insert; no update/delete API.

Idempotency semantics:
1. First accepted request creates the canonical document identity, attaches it to the Resource, and inserts the receipt in the same database transaction.
2. Same Resource + same key digest + same content fingerprint returns the original response (`upload_id`, `document_id`, filename); it does not create a new document or rewrite the stored source.
3. Same Resource + same key but different content/filename returns 409.
4. Same Resource + different key after attachment returns 409.
5. A Resource attached through a legacy/internal path without a matching receipt remains non-replaceable; do not synthesize a receipt from incomplete evidence.
6. Idempotency replay is authorized against current organization permissions before receipt details are returned.

The request fingerprint should include the server-computed content SHA-256, normalized filename, and canonical media type. The raw idempotency key must never be logged or persisted.

### 5.4 Storage and transaction protocol

Use a unique temporary staging directory for each incoming request. Compute the byte count and content digest while copying. Do not expose the staging path.

After staging and validation:
1. Re-check current authorization and acquire the Resource row lock.
2. Read the Resource upload receipt while holding the lock.
3. If a receipt exists, compare key digest and request fingerprint. Return the original result for an exact replay; otherwise return 409. Clean this request's temporary staging directory.
4. If no receipt exists but the Resource already has a document, return 409. Clean this request's staging directory.
5. Derive a stable `upload_id` from the Resource ID and idempotency-key digest (UUIDv5 or equivalent deterministic, server-side derivation). It is a storage correlation identifier, not a security credential.
6. Atomically move the staged directory to the stable final upload directory. If a previous attempt with the same key left bytes after an ambiguous commit, the retry may safely replace/reuse that same deterministic location only after the receipt lookup confirms no committed receipt exists.
7. Derive `document_id` from the final resolved source path using the existing `document_id_for_path` contract.
8. In the same SQLAlchemy transaction, persist the canonical document identity, attach it to the Resource, and insert the immutable upload receipt.
9. Commit once. Return the persisted receipt values.

Failure handling:
- Failure before final storage promotion: remove only this request's staging directory best-effort.
- Deterministic database rejection with successful rollback: remove the final directory best-effort.
- Commit/connection outcome ambiguous, or rollback itself fails: preserve the final directory. A retry with the same idempotency key checks the durable receipt; if committed, return it; if not committed, it may reuse the deterministic upload location.
- Never delete bytes when a committed document reference may exist.
- No background cleanup worker or new general retry subsystem is introduced in B3. A permanently abandoned ambiguous failure may leave orphan bytes; record this as an operational residual risk rather than deleting potentially committed data.

The Resource row lock serializes different idempotency keys racing to attach. The unique receipt constraint is the database backstop. The exact same-key concurrent request either observes the committed receipt and replays it or proceeds after a failed first transaction. The route must not return success until the Resource attachment and receipt commit.

### 5.5 HTTP behavior

| Condition | Response |
|---|---|
| First successful attachment | 201 with stable Resource/document/upload IDs and filename |
| Exact authorized replay | 201 with the original response values |
| Missing/invalid idempotency key | 400 |
| Missing filename, invalid filename, empty body, invalid PDF signature | 400 |
| Unsupported declared media type or non-PDF extension | 415 |
| Actual bytes exceed configured limit | 413 |
| Resource absent or outside selected organization | 404 |
| Missing current permission | 403 |
| Resource already attached by a different operation | 409 |
| Idempotency key reused with a different request fingerprint | 409 |
| Authorization/database authority unavailable | 503 |
| Storage failure | 503 with non-sensitive detail |

Do not expose whether a Resource exists outside the caller's organization.

## 6. Adversarial design review

| Threat / race | Required defense |
|---|---|
| Client retries after response loss | Durable receipt and exact idempotent replay |
| Same key reused with different bytes or filename | Server-computed request fingerprint; 409 |
| Two identical uploads race | Resource row lock; one receipt/attachment; loser returns original result |
| Two different uploads race | Resource row lock; one attachment wins; other receives 409 |
| Permission revoked during upload | Second persisted authorization check in attachment transaction |
| Forged MIME type | PDF signature and extension validation; MIME is only a compatibility check |
| Oversized body with false/missing size metadata | Count actual bytes during copy and abort above configured limit |
| Path traversal or symlink substitution | Filename rejection, controlled server-generated directories, safe path resolution, atomic promotion, no client paths |
| DB commit succeeds but response is lost | Retry reads receipt and returns original response |
| DB commit fails but connection outcome is ambiguous | Preserve stable bytes; same-key retry resolves receipt or reuses deterministic path |
| Document identity insert succeeds but Resource attach fails | One DB transaction; rollback removes both |
| Receipt insert fails after attachment flush | One DB transaction; rollback removes both |
| Legacy Resource attachment has no receipt | Fail closed with 409; never invent idempotency evidence |
| Book processing accidentally triggered | B3 route performs only source registration/attachment; no process enqueue or Book service calls |
| Upload accidentally creates ResourceRevision | Assert zero ResourceRevision rows after upload; publication belongs to B5 |

**Design challenge conclusion:** A unique constraint on `LearningResource.document_id` alone is insufficient for idempotency. A random upload ID per HTTP request cannot recover a lost response. Preserving bytes on ambiguous commit is necessary but not sufficient. The receipt and stable storage correlation are the minimum durable evidence needed to make a retry deterministic without adding an outbox or background worker.

## 7. Implementation boundary (proposed)

Expected files:
- `alembic.lp/versions/lp031_resource_source_upload_receipt.py` — additive receipt table; exact revision parent must be confirmed against migration heads before implementation.
- `src/learning_platform/infrastructure/persistence/models/learning_resource.py` — receipt ORM mapping.
- `src/learning_platform/infrastructure/persistence/repositories/learning_resource.py` — lock/read/insert receipt and immutable attach transaction.
- `src/learning_platform/services/learning_resource_service.py` — authorized upload orchestration and idempotent replay contract.
- `src/learning_platform/api/routes/learning_resources.py` — required header, authorization recheck, replay comparison, and transaction/error mapping.
- `src/learning_platform/api/resource_upload_storage.py` — PDF validation, actual-byte counting, SHA-256 fingerprinting, private staging, deterministic upload identity, and atomic promotion.
- `src/learning_platform/infrastructure/persistence/models/learning_resource.py` and `models/__init__.py` — immutable receipt mapping and export.
- `src/learning_platform/infrastructure/persistence/repositories/learning_resource.py` — Resource row lock and receipt read/insert.
- `src/learning_platform/services/learning_resource_service.py` — preflight, locked re-authorization, attachment, and receipt orchestration.
- `alembic.lp/versions/lp031_resource_source_upload_receipt.py` — additive receipt table; parent `lp030`.
- `tests/api/test_learning_resource_source_upload_api.py` — endpoint authorization, PDF validation, idempotent replay, cross-organization isolation, and ambiguous-commit recovery.
- `tests/unit/test_resource_upload_storage.py` and `tests/unit/test_learning_resource_upload_cleanup.py` — storage validation, staging/promotion, and rollback cleanup.
- `tests/server/test_learning_resource_source_upload_concurrency.py` — PostgreSQL same-key/different-key Resource-lock races.
- Update only relevant B3 design/implementation/validation records.

No B4 processing, B5 publication, B6 acceptance, generic document upload, Book, host, or unrelated files are in scope.

## 8. Validation evidence required

- API authorization: authorized collaborator succeeds; missing permission denied; cross-organization Resource is indistinguishable from missing; revocation before final transaction denies.
- Validation: missing/invalid key, empty body, unsupported media type, non-PDF extension, bad signature, malformed filename, traversal/backslash/NUL/control chars, exact size limit, one byte over limit, false/missing `UploadFile.size`.
- Idempotency: exact replay returns byte-for-byte equivalent response values; same key/different bytes fails; same key/different filename fails; different key after attach fails; replay by currently authorized collaborator behaves according to the resource-scoped key contract.
- Concurrency against PostgreSQL: two same-key/same-payload requests produce one document and one receipt and both receive same IDs; two different keys racing produce exactly one attachment and one conflict; no duplicate document or orphaned DB rows.
- Storage failure injection: staging create/write failure, byte-limit abort, final promotion failure, cleanup failure; no successful DB attachment on pre-commit storage failure.
- Transaction failure injection: document insert/attachment/receipt flush failure; deterministic commit rejection + successful rollback; ambiguous commit; rollback failure; replay after simulated commit success with lost response; retry after confirmed non-commit.
- Verify upload does not enqueue a ProcessingRun/DocumentProcess and does not create ResourceRevision.
- Existing Resource focused suite, Book/document regression suite, Ruff, and isolated PostgreSQL migration upgrade/downgrade/re-upgrade.
- Record exact HEAD, environment, commands, test counts, warnings, and executor. Luna is validation-only; ChatGPT owns implementation/remediation.

## 9. Owner-approved decisions

The owner approved all four decisions on 2026-12-04T12:26-05:00:

1. **PDF-only source uploads.** Require a `.pdf` suffix, accept only declared `application/pdf` or `application/octet-stream`, canonicalize the stored media type to `application/pdf`, and require the PDF header marker within the first 1,024 bytes. PyMuPDF deep parsing/extraction remains in B4 processing.
2. **One-to-one durable upload receipt.** Add `lp_resource_source_upload`, with a unique Resource FK, exact Resource/organization/document binding, deterministic upload ID, idempotency-key digest, content digest, filename, canonical media type, actor principal, and creation time. The receipt is append-only through the application API.
3. **Resource-scoped idempotency.** Keys are scoped to one Resource, not globally unique or actor-specific. Persist only SHA-256 of the normalized key. Replay requires the same key digest and request fingerprint (content digest, normalized filename, canonical media type). Current organization permissions are rechecked on every replay; the original actor remains receipt provenance.
4. **No B3 background cleanup worker.** Accept the residual risk that abandoned ambiguous final directories and process-interrupted staging directories may remain. A same-key retry can reuse its deterministic final directory after the locked receipt lookup confirms no committed receipt. Do not delete bytes when a committed reference may exist.

## 10. Adversarial refinement and implementation status

The approved contract is implemented with the following transaction ordering:

1. Preflight current `document.upload` and `learning_resource.update` permissions before accepting bytes. Preflight deliberately does not reject an already-attached Resource because that may be a replay.
2. Validate key, filename, declared media type, and extension. Stage the UploadFile stream under the configured upload root, count actual bytes while copying, compute SHA-256, and validate the PDF signature. The multipart parser may already have spooled the request before endpoint execution.
3. Acquire the Resource row lock, re-check both current permissions after any lock wait, and read its receipt. The Resource lock is held through replay decision, final-directory promotion, canonical document creation, Resource attachment, receipt insert, and commit.
4. Exact authorized replay returns the persisted receipt values. A key or fingerprint mismatch returns 409. A Resource attached through a legacy/internal path without a receipt remains non-replaceable and returns 409.
5. On first acceptance, derive a stable upload ID from Resource ID + key digest, atomically promote the staged directory, derive the canonical document ID from its final path, then persist document identity, Resource attachment, and receipt in the same caller-owned database transaction.
6. Deterministic transaction rejection plus successful rollback permits best-effort final-directory cleanup. Non-integrity commit errors or rollback failure preserve final bytes. A retry resolves an ambiguous outcome through the durable receipt.
7. Upload does not enqueue a DocumentProcess/ProcessingRun and does not create a ResourceRevision. Those remain B4 and B5 responsibilities.

**Implementation refinements:** On POSIX, the owner marker and staged file are fsynced, the staging directory is fsynced before promotion, and the upload root is fsynced after atomic rename and before DB commit. This prevents a durable receipt from getting ahead of the promoted directory entry after a crash. Windows has no portable directory-fsync operation in Python's `os` API; file contents are still fsynced. The preflight transaction is rolled back before file staging so a database connection is not held while a potentially large file is copied. The Resource row lock precedes the final permission check, receipt lookup, and canonical document creation (not merely the final attachment update); preflight accepts attached Resources so a receipt can be checked; Windows/POSIX path separators and Unicode control characters are rejected; the actual byte count copied from the UploadFile spool is authoritative rather than multipart size metadata; staging and final directories share the configured filesystem for atomic rename.

**Migration:** `lp031_resource_source_upload_receipt.py`, parent `lp030`.

**Residual risk:** Without a cleanup worker, a process crash during staging can leave a private `.resource-source-stage-*` directory; an ambiguous uncommitted attempt can leave its deterministic final directory. Same-key retry can replace/reuse that final directory only after a locked database lookup confirms there is no receipt. Permanently abandoned bytes require future operational cleanup outside B3. The endpoint enforces the configured limit while copying from Starlette's UploadFile spool; it does not impose a transport-level limit before multipart parsing/spooling. Request-ingress and temporary-spool capacity controls remain operational concerns outside this B3 slice.

**Current status:** Source, model, repository, service, route, migration, API/unit/server tests, and cleanup tests are committed at `8fef14a3eb2e68782447b8d3a94e60273dfb64aa` on `feat/learning_resource_design`. ChatGPT has not run Ruff, pytest, migrations, or PostgreSQL concurrency qualification; Luna validation is pending. No merge, deployment, or production migration is authorized.

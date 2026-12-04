# B3 Resource Source Upload and Attachment — Validation Record

**Status:** VALIDATION PENDING — implementation is committed, not yet qualified.  
**Repository:** `balajit/learning_platform` only  
**Branch:** `feat/learning_resource_design`  
**Implementation commit:** `8fef14a3eb2e68782447b8d3a94e60273dfb64aa`  
**Owner approval:** 2026-12-04T12:26-05:00  
**Migration:** `lp031`, parent `lp030`

## 1. Scope and approved decisions

B3 implements the existing Resource-specific source-upload path as a bounded hardening slice. Owner-approved decisions:

1. PDF-only uploads.
2. One-to-one durable upload receipt per Resource.
3. Resource-scoped idempotency key; current persisted organization permissions are checked on every replay.
4. No B3 background cleanup worker; orphan-storage residual risk is accepted and documented.

B3 does not enqueue processing, create ResourceRevision rows, change generic document upload, alter Book behavior, or add an outbox/retry/reconciliation subsystem.

## 2. Implementation files

- `alembic.lp/versions/lp031_resource_source_upload_receipt.py`
- `src/learning_platform/infrastructure/persistence/models/learning_resource.py`
- `src/learning_platform/infrastructure/persistence/models/__init__.py`
- `src/learning_platform/infrastructure/persistence/repositories/learning_resource.py`
- `src/learning_platform/services/learning_resource_service.py`
- `src/learning_platform/api/resource_upload_storage.py`
- `src/learning_platform/api/routes/learning_resources.py`
- `tests/api/test_learning_resource_source_upload_api.py`
- `tests/unit/test_resource_upload_storage.py`
- `tests/unit/test_learning_resource_upload_cleanup.py`
- `tests/server/test_learning_resource_source_upload_concurrency.py`

## 3. Required exact-checkout verification

Luna must check out the implementation commit exactly, verify the working tree is clean, and report:

```bash
git rev-parse HEAD
git status --short --branch
```

Expected implementation SHA: `8fef14a3eb2e68782447b8d3a94e60273dfb64aa`.

The branch may contain documentation-only commits after this implementation commit. If validating the current branch head instead, first verify that all commits after the implementation SHA change only B3 documentation records; report both SHAs and the diff.

## 4. Ruff

Production source and migration:

```bash
ruff check \
  src/learning_platform/api/routes/learning_resources.py \
  src/learning_platform/api/resource_upload_storage.py \
  src/learning_platform/services/learning_resource_service.py \
  src/learning_platform/infrastructure/persistence/repositories/learning_resource.py \
  src/learning_platform/infrastructure/persistence/models/learning_resource.py \
  src/learning_platform/infrastructure/persistence/models/__init__.py \
  alembic.lp/versions/lp031_resource_source_upload_receipt.py
```

Changed tests:

```bash
ruff check \
  tests/api/test_learning_resource_source_upload_api.py \
  tests/unit/test_resource_upload_storage.py \
  tests/unit/test_learning_resource_upload_cleanup.py \
  tests/server/test_learning_resource_source_upload_concurrency.py
```

Report violations, warnings, exact command, and exit code. Do not silently auto-fix without reporting the exact diff and obtaining a bounded remediation authorization if the fix changes source behavior.

## 5. Focused Resource tests

```bash
pytest -q \
  tests/api/test_learning_resource_source_upload_api.py \
  tests/unit/test_resource_upload_storage.py \
  tests/unit/test_learning_resource_upload_cleanup.py \
  tests/unit/test_learning_resource_negative_paths.py \
  tests/unit/test_resource_processing_acceptance.py \
  tests/unit/test_resource_snapshot_publication.py \
  tests/unit/test_learning_resource_persistence.py \
  tests/unit/test_learning_resource_authorized_reads.py \
  tests/unit/test_document_persister_append_only.py \
  tests/unit/test_processing_run_repository.py \
  tests/unit/test_document_ownership_authorization.py
```

Required assertions/evidence include:

- Both `document.upload` and `learning_resource.update` are required.
- Cross-organization Resource IDs remain non-disclosing (404 after authorization in the selected organization).
- Current permission is rechecked on exact replay; revoked access is denied.
- Another currently authorized organization collaborator can replay the Resource-scoped key; original actor provenance remains unchanged.
- Exact same key + content + filename returns the same Resource/document/upload IDs.
- Same key with different bytes or filename returns 409; a different key after attachment returns 409.
- Missing/invalid key, unsupported media type/extension, invalid PDF signature, malformed filename, empty content, and actual streamed byte overflow are rejected.
- Multipart size metadata is not trusted as the authoritative size.
- Upload creates exactly one canonical document and one receipt; it does not create a DocumentProcess, ProcessingRun, or ResourceRevision.
- Ambiguous commit acknowledgement loss returns 503, preserves bytes, and the same-key retry resolves the committed receipt.
- Confirmed transaction rejection and successful rollback clean final bytes; rollback failure preserves them.
- Staging and atomic promotion failure paths do not create a database attachment.
- On POSIX, the owner marker and staged file are fsynced, the staging directory is fsynced before promotion, and the upload root is fsynced after atomic rename but before the database commit. A focused unit test asserts directory-fsync ordering. Windows does not expose a portable directory-fsync operation through Python's `os` API; file contents are still fsynced.
- The preflight DB transaction is released before staging; the final permission check occurs after acquiring the Resource row lock.

Record exact test counts, warnings, durations, environment, and exit codes.

## 6. Book/document regression

```bash
pytest -q \
  tests/unit/test_book_revision_repository.py \
  tests/unit/test_book_revision_persistence_models.py \
  tests/unit/test_book_revision_readiness.py \
  tests/unit/test_book_assembler_boundaries.py \
  tests/unit/test_book_revision_pipeline.py \
  tests/server/test_poller_db_state.py
```

B3 must not change Book behavior. Report exact results.

## 7. Migration rehearsal

On a fresh disposable PostgreSQL database, use the repository's established LP Alembic configuration/command (the LP chain uses `alembic.lp/env.py` and version table `alembic_version_lp`):

1. Upgrade from `lp030` to `lp031`.
2. Inspect the new table, primary key, unique Resource and upload IDs, composite Resource/organization and Resource/document foreign keys, principal FK, checks, and index.
3. Downgrade to `lp030`.
4. Re-upgrade to `lp031`.
5. Verify no unrelated migration heads or schema changes.

Do not guess or invent a migration command if the repository's configured invocation differs; report the exact command actually used. Drop the disposable database after the rehearsal and verify its absence.

## 8. PostgreSQL concurrency

Use the established dedicated disposable database guard and PostgreSQL environment:

```bash
DATABASE_URL=postgresql+asyncpg://<redacted>@localhost:5433/book_redesign_agent_test \
  pytest -m server \
  tests/server/test_learning_resource_source_upload_concurrency.py \
  tests/server/test_processing_run_concurrency.py
```

The B3 tests must establish:

- Two same-key/same-payload transactions serialize on the Resource row, create one canonical document and one receipt, and observe identical IDs.
- Two different keys racing for one Resource produce exactly one attachment/receipt winner and one conflict.
- No duplicate receipt or document rows.
- Clean engine disposal and external disposable database cleanup even on failure.

If the database guard or setup rejects the command, report that as blocked; do not count it as a test result.

## 9. Residual risks and explicit limits

- No cleanup worker is included. A process crash during staging can leave a private staging directory; an ambiguous uncommitted attempt can leave its deterministic final directory. A same-key retry can reuse that final location only after a locked receipt lookup confirms no committed receipt.
- The upload request performs signature validation, not full PDF parsing/extraction. Deep parse/content-quality failures belong to B4.
- POSIX directory-entry durability is strengthened before database commit; Windows directory-entry durability remains platform-limited as documented in the storage helper.
- The configured byte limit is enforced while copying from Starlette's UploadFile spool. Multipart parsing may already have spooled the incoming request; this B3 slice does not impose a transport-level pre-parser limit, so ingress and temporary-spool capacity controls remain operational concerns.
- No full upload → processing → publication end-to-end workflow is part of B3 qualification.
- No merge, deployment, production migration, or host-repository work is authorized.

## 10. Validation provenance

**No Ruff, pytest, migration, or PostgreSQL concurrency command has been executed by ChatGPT for this B3 implementation.** This record remains pending until Luna reports exact-checkout results and ChatGPT independently reviews the evidence and source diffs.


## 11. ChatGPT source-level review checkpoint (2026-12-04)

Reviewed the current branch source at the implementation commit and confirmed the four documentation commits preceding the storage-durability refinement did not change production source or tests. The current implementation includes a POSIX durability refinement:

- fsync the owner marker and PDF file;
- fsync the staging directory before promotion;
- atomically rename the staging directory;
- fsync the upload root before the caller can commit the database receipt.

A local OS-level primitive check executed in the ChatGPT container confirmed that the current POSIX runtime accepts fsync on a writable file descriptor and on an opened directory descriptor. This was **not** a project test and does not replace running the Resource test suite. Windows has no portable directory-fsync operation through Python's `os` API; file fsync remains enabled there.

### Remaining test-coverage items to adjudicate during validation

The design's §8 validation evidence list is broader than the currently added tests. Static inspection indicates these cases are not yet directly covered by dedicated tests:

- staging directory creation failure and destination-file write failure;
- cleanup failure behavior;
- symlink substitution / upload-root containment at the filesystem boundary (filename traversal rejection and atomic promotion failure are covered, but are not equivalent to symlink-race tests);
- a route-level request whose `UploadFile.size` is false or absent, proving actual copied bytes remain authoritative;
- promotion failure through the API route, proving no canonical document or receipt is committed.

These are coverage gaps, not confirmed production defects. Luna should report them explicitly; do not claim the broader §8 storage-failure matrix is covered unless tests are added and run. Migration rehearsal and PostgreSQL concurrency qualification also remain pending.
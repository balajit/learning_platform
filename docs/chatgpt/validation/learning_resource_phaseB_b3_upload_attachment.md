# B3 Resource Source Upload and Attachment — Validation Record

**Status:** B3 IMPLEMENTATION AND REMEDIATION REVIEWED; QUALIFICATION NOT GRANTED. Luna-reported exact-head validation passed, and ChatGPT reviewed the final staging-cleanup diff. Race-level symlink/TOCTOU and Windows filesystem behavior remain OPEN/UNVERIFIED.
**Repository:** `balajit/learning_platform` only  
**Branch:** `feat/learning_resource_design`  
**Implementation commit:** `8fef14a3eb2e68782447b8d3a94e60273dfb64aa`  
**Latest remediation commit (pushed):** `b61e4807e91bb67fed8dde4cf65bbe6a43d74fa9`  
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

Validation was executed by Luna at branch HEAD `70a7a3ad236b1c68726f3a146ec0d519cf677f59`, which includes implementation commit `8fef14a3eb2e68782447b8d3a94e60273dfb64aa`. The working tree was clean before validation. No production migration was run; all PostgreSQL databases used below were disposable and removed after use.

### 10.1 Exact commands and results

Production Ruff command:

```bash
ruff check src/learning_platform/api/routes/learning_resources.py src/learning_platform/api/resource_upload_storage.py src/learning_platform/services/learning_resource_service.py src/learning_platform/infrastructure/persistence/repositories/learning_resource.py src/learning_platform/infrastructure/persistence/models/learning_resource.py src/learning_platform/infrastructure/persistence/models/__init__.py alembic.lp/versions/lp031_resource_source_upload_receipt.py
```

Exit code `1`. Violations: `N818` for the existing `ResourceUploadUnsupportedType` exception name and `I001` in the existing model re-export import block. No warnings were emitted.

Changed-test Ruff command:

```bash
ruff check tests/api/test_learning_resource_source_upload_api.py tests/unit/test_resource_upload_storage.py tests/unit/test_learning_resource_upload_cleanup.py tests/server/test_learning_resource_source_upload_concurrency.py
```

Exit code `0`: all checks passed, no warnings.

Complete focused Resource command:

```bash
pytest -q tests/api/test_learning_resource_source_upload_api.py tests/unit/test_resource_upload_storage.py tests/unit/test_learning_resource_upload_cleanup.py tests/unit/test_learning_resource_negative_paths.py tests/unit/test_resource_processing_acceptance.py tests/unit/test_resource_snapshot_publication.py tests/unit/test_learning_resource_persistence.py tests/unit/test_learning_resource_authorized_reads.py tests/unit/test_document_persister_append_only.py tests/unit/test_processing_run_repository.py tests/unit/test_document_ownership_authorization.py
```

Exit code `1`: `94 passed, 3 failed, 1 warning in 20.42s`. The failures were `test_first_upload_and_exact_replay_return_the_same_durable_receipt` (SQLite UUID compared with a JSON string), `test_current_permission_is_rechecked_on_receipt_replay` (test writes invalid assignment status `inactive`; the model permits `active`/`revoked`), and the existing B2 `test_accepted_resource_job_survives_later_permission_revocation` (expected `ValueError` was not raised). The existing FastMCP import fallback warning was emitted. The B3 storage tests otherwise passed when isolated: `34 passed, 2 failed, 1 warning in 5.99s`, with the same two API test failures.

Book/document regression command:

```bash
pytest -q tests/unit/test_book_revision_repository.py tests/unit/test_book_revision_persistence_models.py tests/unit/test_book_revision_readiness.py tests/unit/test_book_assembler_boundaries.py tests/unit/test_book_revision_pipeline.py tests/server/test_poller_db_state.py
```

Exit code `0`: `66 passed, 13 deselected, 1 warning in 3.80s`. The warning was the existing FastMCP import fallback warning.

PostgreSQL concurrency command, after creating a fresh `book_redesign_agent_test` database, creating the minimal `users` and `sections` dependency tables, and applying `alembic.lp.ini upgrade lp031`:

```bash
DATABASE_URL=postgresql+asyncpg://<redacted>@localhost:5433/book_redesign_agent_test pytest -m server -q tests/server/test_learning_resource_source_upload_concurrency.py tests/server/test_processing_run_concurrency.py
```

Exit code `0`: `4 passed in 0.88s`, no warnings. The database was dropped by an external cleanup trap and verified absent.

Migration rehearsal used a fresh `lp_b3_migration_20261204` database with the same minimal legacy dependency tables. The exact commands were `DATABASE_URL=... .venv/bin/alembic -c alembic.lp.ini upgrade lp030`, then `upgrade lp031`, then `downgrade lp030`, then `upgrade lp031`. All exited `0`. At `lp031`, `alembic_version_lp` reported `lp031`; the new table had 11 non-null columns, primary key `pk_lp_resource_source_upload`, unique constraints on `resource_id` and `upload_id`, the composite Resource/document and Resource/organization foreign keys, the principal foreign key, four checks, and organization index `ix_lp_resource_source_upload_organization`. The database was dropped and verified absent.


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

These remain coverage gaps, not confirmed production defects. Existing tests cover actual streamed-byte enforcement through the API, confirmed/ambiguous/rollback-failure cleanup, direct atomic-promotion failure, filename traversal rejection, and directory-fsync ordering. They do not directly cover staging-directory creation failure, destination-file write failure, cleanup-helper failure semantics, symlink substitution/race containment, an explicitly false or absent route `UploadFile.size`, or API-level promotion failure with database-state assertions. No focused tests were added because the required baseline suite already fails and no production behavior was authorized for remediation.

### 12. Runtime durability evidence

Runtime: macOS `27.2.1` (`BuildVersion 26B131`), Python `3.13.15`, project `.venv`, local temporary upload storage under `/var/folders/.../T`. The filesystem type was not exposed by the available macOS `stat` output, so no filesystem-type claim is made. An actual opened-directory descriptor accepted `os.fsync` successfully. The existing unit test also verifies staging-directory and upload-root fsync ordering. No unsupported-directory-fsync path was encountered on this POSIX runtime; the Windows branch remains untested.

### 13. Qualification decision

**QUALIFICATION READY FOR INDEPENDENT REVIEW.** The authorized Ruff and test-only corrections below were validated successfully. This record does not declare B3 qualified; independent review remains required.

### 14. Authorized remediation and final validation

Starting HEAD: `70a7a3ad236b1c68726f3a146ec0d519cf677f59`. Ending HEAD remains the same because no commit was authorized. The working tree contains the prior validation-record edits plus the authorized source/test corrections; no migration files were changed.

Ruff remediation:

- Renamed `ResourceUploadUnsupportedType` to `ResourceUploadUnsupportedTypeError` in the storage helper, route handlers, and storage tests. This is a behavior-preserving exception-name correction for `N818`; messages, inheritance, and HTTP behavior are unchanged.
- Applied Ruff's import-order correction only to `src/learning_platform/infrastructure/persistence/models/__init__.py` for `I001`.
- Production/migration Ruff command exited `0`: `All checks passed!`, no warnings.
- B3 changed-test Ruff command exited `0`: `All checks passed!`, no warnings.

Test-failure dispositions:

- Failure A was an incorrect SQLite test assertion. SQLAlchemy stores a UUID while the JSON response serializes it as a string. The test now compares `str(resource.document_id)` and `str(receipts[0].upload_id)` to the response values; it still verifies exact durable identity and one receipt/document.
- Failure B was an invalid fixture value. The model constraint permits `active` and `revoked`, not `inactive`; the fixture now uses `revoked` and still verifies replay authorization is denied.
- Failure C was an outdated test call. `require_source_upload()` is a preflight method that intentionally defers immutable-attachment enforcement to the locked/final operation. The test now calls `attach_uploaded_source()` for the immutable-source negative assertion and retains the approved queued-work-after-revocation assertions. No production authorization or queue behavior changed.

Final complete focused Resource command:

```bash
pytest -q tests/api/test_learning_resource_source_upload_api.py tests/unit/test_resource_upload_storage.py tests/unit/test_learning_resource_upload_cleanup.py tests/unit/test_learning_resource_negative_paths.py tests/unit/test_resource_processing_acceptance.py tests/unit/test_resource_snapshot_publication.py tests/unit/test_learning_resource_persistence.py tests/unit/test_learning_resource_authorized_reads.py tests/unit/test_document_persister_append_only.py tests/unit/test_processing_run_repository.py tests/unit/test_document_ownership_authorization.py
```

Exit code `0`: `97 passed, 1 warning in 19.02s`. The warning was the existing FastMCP import fallback warning.

Final B3-specific subset:

```bash
pytest -q tests/api/test_learning_resource_source_upload_api.py tests/unit/test_resource_upload_storage.py tests/unit/test_learning_resource_upload_cleanup.py
```

Exit code `0`: `36 passed, 1 warning in 6.47s`. The warning was the existing FastMCP import fallback warning.

Book/document regression command exited `0`: `66 passed, 13 deselected, 1 warning in 3.85s`.

PostgreSQL concurrency command exited `0`: `4 passed in 0.82s`, no warnings, using a fresh `book_redesign_agent_test` database migrated through `lp031`; the database was dropped and verified absent.

### 15. Outstanding storage and failure-path validation

This section supersedes the earlier coverage-gap statement in §11 for the five requested areas. The narrowly authorized production correction is limited to cleanup-helper exception handling in `resource_upload_storage.py`. The final staging-cleanup correction and its regression test are included in pushed commit `b61e4807e91bb67fed8dde4cf65bbe6a43d74fa9`.

#### 15.1 Staging-directory creation and destination-file write failures

- `test_staging_directory_creation_failure_does_not_touch_sibling_paths` — **TESTED AND PASSED** at unit level. `tempfile.mkdtemp` raises before a staging directory is returned; the original `OSError` is preserved, the upload root contains only an unrelated sentinel, and no sibling path is removed.
- `test_destination_write_failure_cleans_partial_staging_data` — **TESTED AND PASSED** at unit level. The destination file writes a partial prefix and then raises; `stage_resource_pdf` removes the staging directory, leaves the upload root empty, and propagates the write failure.
- `test_destination_write_failure_preserves_original_when_cleanup_also_fails` — **TESTED AND PASSED** at unit level. The destination write raises `OSError("destination write failed")`, cleanup is attempted only for the generated staging directory and raises `OSError("cleanup unavailable")`, the original destination-write exception remains observable, the cleanup warning is logged, and an unrelated sibling remains unchanged.
- `test_promotion_failure_leaves_database_without_committed_upload_state` — **TESTED AND PASSED** at API level. Promotion is forced to raise before `complete_source_upload`; an independent session observes no canonical document, receipt, Resource attachment, processing run, DocumentProcess, or ResourceRevision, and the upload root is empty.

#### 15.2 Cleanup-helper failure behavior

- `test_cleanup_helper_swallows_rmtree_failure_and_never_follows_symlink` — **TESTED AND PASSED** at unit level after the bounded remediation. Injected `shutil.rmtree` failure is logged and suppressed; the helper does not follow the symlink, and the outside sentinel remains unchanged.
- `test_upload_bytes_are_cleaned_only_after_confirmed_rollback[confirmed-rollback-cleanup-failure-preserves-original-error]` — **TESTED AND PASSED**. A confirmed `IntegrityError` remains the authoritative HTTP 409 outcome when cleanup also raises; cleanup is attempted, the cleanup warning is observable through captured logging, and the final bytes remain because the injected cleanup operation failed.
- Existing ambiguous-commit and rollback-failure cases remain **TESTED AND PASSED** and preserve potentially referenced bytes. Cleanup is not attempted when `preserve_final_dir` is set for an ambiguous outcome.

#### 15.3 Symlink substitution and filesystem-boundary containment

- `test_promotion_rejects_symlinked_storage_component_without_touching_target` — **TESTED AND PASSED** at unit level for both symlinked staging and pre-existing symlinked final destination. Promotion raises `ResourceUploadStorageError`, preserves the staged directory, and leaves the outside sentinel unchanged.
- Existing filename tests cover POSIX separators, Windows separators, traversal, NUL, newline, and other control characters; they passed in the focused run.
- Static inspection confirms `promote_resource_upload` resolves the configured root and staging path, requires the staging directory's parent to equal the root, rejects symlinked staging/final paths, and uses server-derived final names. **Race-level substitution between validation and filesystem access was not reliably tested** on this macOS runtime; no race-protection claim is made. Windows path/filesystem behavior and Windows directory fsync remain untested.

#### 15.4 False or absent `UploadFile.size`

- `test_false_or_absent_upload_size_does_not_bypass_actual_byte_limit` — **TESTED AND PASSED** at API level for `size == 0` and `size is None`. A non-empty body over the 64-byte configured limit returns 413; independent DB queries observe no receipt/document and an unattached Resource; the upload root is empty.
- `test_actual_bytes_at_limit_are_accepted_despite_false_size_metadata` — **TESTED AND PASSED** at API level. Exactly 64 actual bytes with `size == 0` returns 201, demonstrating actual streamed bytes—not metadata—control the boundary.
- The existing one-byte-over-limit route case also passed. Multipart transport pre-spooling remains outside this endpoint-level test and is an operational limitation.

#### 15.5 API promotion failure and committed database state

- `test_promotion_failure_leaves_database_without_committed_upload_state` — **TESTED AND PASSED** at API level using the real route/service/session boundary and a separate verification session. The response is 503; no canonical document identity, Resource attachment, upload receipt, processing run, DocumentProcess, or ResourceRevision is committed; staging/final storage is absent and no unrelated path is removed.
- The test injects failure at the actual route promotion seam before DB completion; it does not claim coverage of a lower-level `os.replace` race or post-rename fsync failure.

#### 15.6 Validation commands and current disposition

Required B3-focused command:

```bash
pytest -q tests/api/test_learning_resource_source_upload_api.py tests/unit/test_resource_upload_storage.py tests/unit/test_learning_resource_upload_cleanup.py
```

Exit code `0`: `46 passed, 1 warning in 7.19s` for the B3 API/storage/cleanup subset.

Cleanup and storage targeted command:

The independent storage/cleanup command exited `0`: `32 passed, 1 warning in 0.63s`. The B3 API/storage/cleanup command above includes the cleanup-helper failure, confirmed-rollback-plus-cleanup-failure, symlink, size-metadata, and API promotion tests.

Ruff across every changed Python file passed with exit code `0` and `All checks passed!`:

```bash
ruff check src/learning_platform/api/resource_upload_storage.py tests/api/test_learning_resource_source_upload_api.py tests/unit/test_resource_upload_storage.py tests/unit/test_learning_resource_upload_cleanup.py
```

The complete focused Resource suite was rerun after this staging-cleanup correction and exited `0`: `108 passed, 1 warning in 21.01s` using the repository's existing `tests/unit/test_learning_resource_authorized_reads.py` path (the alternate `test_resource_authorized_reads.py` filename in the task command does not exist). No migration or PostgreSQL-specific test was required by the unchanged persistence and transaction boundaries.

**Validation-run repository state:** The validation run itself made no commit or push. After validation and independent diff review, the correction was committed and pushed as `b61e4807e91bb67fed8dde4cf65bbe6a43d74fa9`, whose parent is `20945f1c4827f106dbfa2a11b63fec87048d3031`. The remote branch `feat/learning_resource_design` points to `b61e4807e91bb67fed8dde4cf65bbe6a43d74fa9`.

**REMEDIATION COMPLETE — INDEPENDENT DIFF REVIEW PASSED.** The authorized cleanup defect is corrected and Luna-reported executable evidence passes. This closes the specific cleanup finding; it does not grant B3 qualification. Race-level symlink substitution/TOCTOU behavior and Windows filesystem, cleanup, path, and directory-fsync behavior remain explicitly OPEN/UNVERIFIED and are not resolved by this remediation.

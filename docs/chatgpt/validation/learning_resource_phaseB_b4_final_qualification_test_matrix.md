# B4 final qualification — E1–E7 test matrix

**Status:** QUALIFIED WITH OWNER-ACCEPTED LOW-SEVERITY FOLLOW-UPS  
**Baseline:** `6c09ab0e9983ecd24f1e402838ce0d9220086f9f`  
**Branch:** `feat/learning_resource_design`  
**Scope:** Test-only qualification additions and this validation record. No production code, persistence model, or migration changes are included.

## Qualification boundary

This phase adds executable tests and a reproducible validation sequence for the seven residual areas recorded in B4 qualification item E. It does not declare B4 qualified. Luna must execute the tests on the final exact HEAD and report the commands, environment, counts, warnings, and database cleanup. ChatGPT has not executed these tests.

If any new test exposes a production defect, stop before changing production code. Record the failing invariant, exact source path, reproduction, and smallest proposed correction for owner review.

## E1 — Processing status non-disclosure

**Test file:** `tests/api/test_resource_processing_status_api.py`

**Cases:** `test_processing_status_mismatch_matrix_has_identical_not_found_response`

The parameterized matrix covers:
- nonexistent Resource with a real process ID;
- Resource belonging to another organization;
- nonexistent process under a real Resource;
- process belonging to a sibling Resource in the same organization;
- process belonging to a Resource in another organization;
- Resource requested under a mismatched organization ID.

Every case calls the actual status route and actual processing service against persisted SQLite rows. The request principal is authorized for the requested organization, isolating identifier-scope behavior from authorization denial.

**Required assertion:** every mismatch returns the same HTTP 404 and exact generic detail, with no Resource/process identifier or foreign state in the response.

**Still worth extending if a defect is exposed:** response timing equivalence is not asserted; this suite asserts externally visible status/body non-disclosure, not constant-time behavior.

## E2 — Acceptance transaction failures and ambiguous commit

**Test file:** `tests/api/test_resource_processing_transaction_failures.py`

Cases:
- `test_flush_failure_rolls_back_entire_resource_acceptance[processing_run_flush]`
- `test_flush_failure_rolls_back_entire_resource_acceptance[document_process_flush]`
- `test_commit_failure_before_database_commit_leaves_no_partial_acceptance`
- `test_ambiguous_commit_is_resolved_by_exact_idempotent_api_replay`

The tests use the actual Resource processing service and API route with a real SQLite database. Failure injection occurs before the ProcessingRun flush, before the DocumentProcess flush, and before database commit. The ambiguous-commit test commits successfully and then simulates loss of the acknowledgement; the subsequent same-key API request must return the original process/run IDs.

**Required assertions:**
- rollback leaves neither a process nor its associated run;
- a committed operation remains discoverable after acknowledgement loss;
- replay does not create a second process/run pair;
- the API reports persistence uncertainty rather than falsely claiming acceptance.

The duplicate-key and concurrent request race is covered separately by the existing PostgreSQL concurrency suite.

## E3 — Worker restart/recovery malformed provenance matrix

**Test file:** `tests/unit/test_resource_processing_poller.py`

Case: `test_resource_recovery_rejects_malformed_provenance_permutation`

The parameterized cases corrupt:
- operation type;
- Resource ID;
- organization ID;
- Resource operation;
- initiating principal UUID;
- initiating issuer;
- initiating subject;
- missing source-integrity provenance;
- unsupported integrity policy;
- malformed receipt UUID;
- receipt digest mismatch;
- retry-parent provenance without a typed retry parent;
- retry provenance naming the wrong parent;
- missing retry-parent provenance;
- retry row with missing root-process linkage;
- retry parent no longer in terminal failed state;
- retry parent run no longer in terminal failed state.

The retry-lineage cases create a real failed Resource attempt, accept an explicit retry through the processing service, then corrupt one durable lineage element before invoking recovery.

Each case invokes the actual Resource reconciliation boundary and asserts that the row/run remain in their prior durable state after rejection.

Existing poller tests continue to cover queue/run correlation mismatch, receipt bound to another Resource, lifecycle mismatch, missing Resource run marker, terminal failure, published-without-revision, restart isolation, and pending-batch isolation.

**Required assertion:** malformed provenance fails closed and does not silently requeue, complete, publish, or prevent unrelated rows from progressing.

## E4 — Verified source integrity across reader paths

**Primary integration test:** `tests/unit/test_resource_source_integrity_integration.py::test_resource_pipeline_extracts_and_attaches_only_verified_pdf_bytes`

The integration test uses:
- actual PyMuPDF document creation and parsing;
- actual SQLite persistence;
- actual Resource processing runner;
- actual pagewise extraction;
- actual archive binding/source digest;
- actual figure-image persistence;
- mutation of the logical source after verification/prescan;
- instrumentation of PyMuPDF opens and Python-level PDF reads.

It asserts that the logical source is read exactly once for verification, all downstream PDF reads use the private verified execution copy, and persisted text, image, archive digest, snapshot, and ResourceRevision correspond to the verified bytes.

It also asserts that Resource processing does not enter these alternate/legacy reader paths:
- `runner.extract_page_layout`;
- `deep_capture_unit` and `deep_capture._run_batch`;
- legacy `scan_unit_pages`;
- legacy `_extract_unit_nodes`.

Supporting focused tests are in `tests/unit/test_resource_source_integrity.py`, including direct archive binding, figure-image reader, attachment path requirements, and cleanup/failure behavior.

**Required assertion:** no Resource-owned extraction or attachment reader opens the mutable logical source after the initial integrity copy. The logical canonical source path and CanonicalDocument ID remain unchanged.

**Audit limitation:** the integration test proves the production Resource runner/attachment path and asserts that identified alternate paths are not entered. It does not certify arbitrary external callers that directly invoke low-level non-Resource helpers outside the Resource orchestration contract.

## E5 — PostgreSQL negative persistence constraint tests

**Test file:** `tests/server/test_resource_processing_concurrency.py`

Cases:
- `test_postgresql_rejects_invalid_resource_typed_field_combinations` (parameterized)
- `test_postgresql_rejects_resource_organization_composite_fk_mismatch`
- `test_postgresql_rejects_resource_document_composite_fk_mismatch`
- `test_postgresql_rejects_duplicate_resource_scoped_idempotency_digest`

The invalid typed-field vectors cover:
- each required typed field absent while the remaining Resource identity is populated;
- unsupported Resource operation;
- malformed key digest length;
- malformed request fingerprint digest length;
- nonexistent Resource identity in the Resource/organization composite FK.

The separate tests assert rejection by the named composite foreign keys and Resource-scoped idempotency unique constraint.

**Execution requirement:** run against a disposable PostgreSQL database upgraded through lp032, not SQLite. The server fixture now reads `alembic_version_lp` and refuses to run unless the current revision is exactly `lp032`; `Base.metadata.create_all` is not accepted as a substitute for the migration. Preserve the migration-created schema; do not use SQLite as a substitute for these tests.

## E6 — Complete repository regression

No source change is needed to represent a full-repository test run. Execute the repository's configured default suite after E1–E5:

```bash
git rev-parse HEAD
git status --short
ruff check .
pytest -q
git rev-parse HEAD
git status --short
```

The repository's pytest configuration excludes tests marked `server` and `slow` from the default run. Therefore this is the complete configured default suite, not a claim that every server/slow test ran.

Also run the bounded regression suites required for B4:
```bash
pytest -q \
  tests/unit/test_resource_processing_poller.py \
  tests/unit/test_resource_processing_acceptance.py \
  tests/unit/test_resource_snapshot_publication.py \
  tests/unit/test_resource_source_integrity.py \
  tests/unit/test_resource_source_integrity_integration.py

pytest -q \
  tests/unit/test_learning_resource_authorized_reads.py \
  tests/unit/test_learning_resource_negative_paths.py \
  tests/unit/test_learning_resource_persistence.py \
  tests/unit/test_learning_resource_upload_cleanup.py \
  tests/unit/test_document_ownership_authorization.py \
  tests/unit/test_document_extraction.py \
  tests/unit/test_pipeline_document.py
```

Report collection errors separately from test failures. Do not characterize a focused pass as a full repository regression pass.

## E7 — Warning classification and fallback behavior

**Fallback test:** `tests/unit/test_mcp_server.py::test_mcp_reporting_fallback_remains_callable_without_fastmcp`

This explicitly forces the documented MCPServer fallback even when FastMCP is installed and invokes the reporting tool through the MCP client. It proves that the fallback remains callable; it does not claim that the FastMCP import warning is resolved.

The existing PyMuPDF/RapidOCR environment warnings require exact warning text and originating stack locations before a meaningful warning-specific assertion can be authored. The production integration test in E4 exercises real PyMuPDF reads and figure rendering, but it must not be used to suppress or normalize unrelated dependency warnings.

Capture warning evidence without suppressing it:
```bash
pytest -q -W default tests/unit/test_mcp_server.py
pytest -q -W default \
  tests/unit/test_resource_source_integrity.py \
  tests/unit/test_resource_source_integrity_integration.py \
  tests/unit/test_document_extraction.py
```

For each warning, report category, exact text, originating module/file/line, whether it is emitted by application or dependency code, whether the affected fallback is actually used, and whether extraction output or persisted evidence is degraded. Do not add blanket warning filters or convert unknown warnings to expected warnings.

## PostgreSQL execution sequence

Use a fresh disposable database with the repository-required prerequisite tables, apply lp032, and then run:
```bash
pytest -m server -q tests/server/test_resource_processing_concurrency.py
```

This includes the existing nine concurrency cases plus the new negative constraint tests. Record:
- exact database name and PostgreSQL version;
- exact migration revision before and after;
- test command and complete result;
- whether the schema came from Alembic migrations;
- database drop and absence verification.

Never run these tests against a production or shared non-disposable database.

## Completion criteria

E1–E7 are complete only when:
1. every new test collects and passes on the exact final HEAD;
2. the PostgreSQL tests pass against the lp032 migration-created schema;
3. the complete configured default suite and required regressions pass;
4. warning origins and behavior are classified from actual warning output;
5. the final report distinguishes executed tests from source inspection and unexecuted assumptions.

**B4 qualification remains NOT QUALIFIED until the evidence is reviewed and the full matrix is reconciled with the approved B4 design.**


## Final qualification disposition — 2026-12-05

**Reviewed branch HEAD:** `bf3c86d015ec015cc4653e091490a795b628ad44`

### Evidence adjudication

- **E1 — Status non-disclosure:** passed in Luna's targeted API suite.
- **E2 — Transaction failures and ambiguous commit:** passed in Luna's targeted API suite.
- **E3 — Worker/recovery provenance:** passed in Luna's targeted suite, including the poller provenance expectation correction committed at the reviewed HEAD.
- **E4 — Verified source integrity:** passed. Luna reported 44 passing source-integrity/document-extraction tests in the warning-focused run; the combined targeted run also passed.
- **E5 — PostgreSQL negative persistence constraints:** owner reports passed against the lp032 migration-created disposable PostgreSQL schema. The prior nine PostgreSQL concurrency cases also passed. These are Luna/user-reported execution results, not independently executed by ChatGPT.
- **E6 — Repository regression:** the configured full-suite run has failures attributed by the owner to the new Book Redesign workstream, outside B4's approved implementation scope. These failures are not classified as B4 regressions. The full repository suite is explicitly **not clean**; the B4-scoped regression evidence is accepted for this slice.
- **E7 — Warnings/fallback:** MCP fallback behavior passed its explicit test. The owner accepts the remaining non-blocking dependency/environment warnings as **LOW** follow-ups. No blanket warning filters are authorized. Run-level warning counts overlap and must not be summed as unique warnings. Exact warning strings/origins were not retained in the final evidence summary; this is an accepted low-severity documentation limitation, not a blocker to B4 closure.

### Validation reported

- Ruff: all checks passed for the seven listed changed test files.
- Targeted suite: 76 passed, 6 warnings in 10.35s, after the poller test had been modified twice; the tested version was subsequently committed as `bf3c86d015ec015cc4653e091490a795b628ad44`.
- MCP suite: 11 passed, 1 warning.
- Source-integrity/document-extraction suite: 44 passed, 4 warnings.
- PostgreSQL migration upgrade/downgrade/re-upgrade, schema constraints, and concurrency: passed as reported by the owner/Luna. Disposable database was dropped and verified absent.

### Closure decision

**B4 — Processing orchestration: QUALIFIED WITH ACCEPTED LOW-SEVERITY FOLLOW-UPS.**

This qualification is bounded to the approved B4 contract and the evidence above. It does not claim that the complete repository regression suite is clean, does not close Book Redesign failures, and does not authorize merge, deployment, or production migration. The low-severity warning follow-ups are recorded in `docs/learning_platform_Arch_Eng_Recommendations.md`.

### Next pilot slice

The next planned slice is **B5 — Snapshot publication**, per §7.2 of `docs/chatgpt/implementation/engineering_delivery_playbook.md`. B5 begins with Understand/Design/Challenge against the exact current source and the approved B1 lifecycle contract. This B4 closeout does not authorize B5 implementation; a separate bounded B5 design and owner approval are required.

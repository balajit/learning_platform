# P0 Completeness Certification — Interim Evidence

## Status

**PARTIAL — implementation started, P0 gate not closed.**

This is an interim evidence record for the owner-approved implementation handoff. It does not claim end-to-end certification or readiness.

## Baseline evidence

- Revision: `37f8d74c9da8c1eccde6601a41d67f09bebf2ddc`
- Approved historical artifact: `verification/fixtures/phase4/full_suite_after.txt`
- Preserved artifact SHA-256: `38e472336bc7c05122cc4551cca0c52de23cee9ce898c634cabf457106b3a497`
- New command: `.venv/bin/pytest -q --tb=short -r fE`
- Initial result: 24 failed, 1,622 passed, 15 skipped, 12 deselected, 14 warnings; exit code 1; duration 214.47 seconds.
- Classification artifact: `verification/fixtures/phase4/full_suite_closure_20261129_classification.md`
- Post-fix classification artifact: `verification/fixtures/phase4/full_suite_post_p0_20261129_classification.md`
- Post-fix result: 23 failed, 1,636 passed, 15 skipped, 12 deselected, 14 warnings; exit code 1; duration 211.00 seconds.
- Classification: all 23 current failures match the approved drift set; the previously outside-set tree-miss node now passes.

The approved historical artifact was not modified. The current 24-node result is not substituted for the approved 38-node exception set.

## Certification boundary inventory

`verify_completeness()` has one direct production caller in `src/learning_platform/pipeline/document/structure.py`, where `_archive_binding()` builds/reloads the archive and the completeness report is bound into `ExtractionBinding`. Unit tests call `verify_completeness()` directly as the contract boundary. The report remains a document-level reconciliation of native evidence, archive evidence, normalized layouts, semantic nodes, provenance, assets, OCR, topology, and failures.

## Implemented P0 changes

Modified:

- `src/learning_platform/pipeline/document/completeness.py`
- `tests/unit/test_completeness.py`
- `src/learning_platform/pipeline/document/emit.py`
- `tests/unit/test_pipeline_document.py`

The implementation now:

1. Fails closed when `verify_completeness()` is called without an `ExtractionArchive`; the missing archive creates a failed finding and prevents complete status.
2. Uses `archive.assets` by default when explicit `archive_assets` are not supplied.
3. Compares declared evidence asset references against retained archive assets and records missing assets as failures.
4. Verifies the archive manifest evidence digest against the archive evidence digest in addition to comparing archive evidence with verifier evidence.
5. Rejects canonical source references that resolve to a different page than the emitted node.
6. Preserves existing document, extraction, reference-index, transformation, page, and asset digest checks.
7. Records every non-renderable equation result in the tree-miss ledger, including empty/unsupported results, so source misses are not silently discarded.

## Focused evidence

```text
.venv/bin/pytest -q tests/unit/test_completeness.py
18 passed, 1 warning in 0.16s

.venv/bin/pytest -q tests/unit/test_completeness.py tests/unit/test_pipeline_document.py::test_attach_book_saves_document_before_book
21 passed, 1 warning in 0.19s

.venv/bin/ruff check src/learning_platform/pipeline/document/completeness.py tests/unit/test_completeness.py
All checks passed!
```

The focused tests include the newly added missing-archive, manifest-digest-mismatch, missing/corrupt/duplicate/conflicting-archive-asset, wrong-page/reference-extraction-identity, native-capture-failure, failed-coverage, OCR-failure, transformation-reference, canonical-validation-failure, serialized page-row archive binding, and production `attach_book()` binding cases. No test was altered to accept the approved drift set.

## Remaining P0 work

- Add focused coverage for normalization/structural failure and production emission integration.
- Verify all canonical source-reference element types against the archive index; document/page and extraction-identity checks are now focused-tested.
- Exercise the production `structure.py` certification caller with real persisted page rows and a source-backed archive.
- Produce a final P0 evidence record with before/after status matrix and end-to-end results.

## Gate classification

| Criterion | Status |
| --- | --- |
| Historical approved drift preserved | Implemented/documented |
| Exact current node-ID classification | Classified; all current failures are within the approved set |
| Missing archive fail-closed | Focused-tested |
| Archive manifest/evidence identity | Focused-tested |
| Archive asset completeness | Focused-tested for missing, corrupt, duplicate, and conflicting declared assets |
| Canonical reference document/page/extraction validation | Focused-tested for page and extraction identity; broader element-type coverage pending |
| Capture/OCR/canonical validation paths | Focused-tested; normalization/structural/emission integration paths pending |
| Production attach/certification seam | Focused-tested with serialized page-row binding and fail-closed status propagation; database-backed path pending |
| P0 gate | **OPEN** — production/integration evidence remains |

Readiness remains `NOT READY`. P1 topology and mathematical implementation must not be declared complete from this interim record.

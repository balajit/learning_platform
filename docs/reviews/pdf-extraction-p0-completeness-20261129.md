# P0 Completeness Certification — Interim Evidence

## Status

**CERTIFIED — owner-approved final P0 evidence.** See `docs/reviews/pdf-extraction-p0-final-20261129.md`.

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
25 passed, 6 warnings in 0.43s

.venv/bin/pytest -q tests/unit/test_pipeline_document.py::test_runner_segments_and_marks_stubs_degraded
1 passed, 6 warnings in 0.36s

Combined current P0 focused set: `27 passed, 6 warnings in 0.40s`.

.venv/bin/ruff check src/learning_platform/pipeline/document/completeness.py tests/unit/test_completeness.py
All checks passed!
```

The focused tests include the newly added missing-archive, manifest-digest-mismatch, missing/corrupt/duplicate/conflicting-archive-asset, wrong-page/reference-extraction-identity/type, native-capture-failure, normalization/failed-coverage, OCR-failure, transformation-reference, canonical-validation-failure, unresolved-topology accounting, serialized/source-backed page-row archive binding, repository-backed page evidence, and production `attach_book()` binding cases. No test was altered to accept the approved drift set.

## Before/after P0 status matrix

| Certification invariant | Before P0 slice | After P0 slice | Evidence |
| --- | --- | --- | --- |
| Missing archive cannot certify complete | Missing archive was recorded only as unresolved accounting and could be insufficiently fail-closed | Failed finding and partial status | Focused missing-archive test |
| Archive manifest/evidence identity | Archive evidence was compared, but manifest evidence digest was not independently checked | Manifest and archive/verifier evidence digests are checked | Digest-mismatch test |
| Declared archive assets are complete and valid | Supplied assets were checked, but omitted expected assets were not | Missing, corrupt, duplicate, and conflicting records fail certification | Asset fixture set |
| Canonical reference document/page/extraction/type integrity | Document/index checks existed; page qualification was implicit | Page, extraction, and unknown-type references are explicit unresolved outcomes | Reference fixture set |
| Capture/OCR/normalization/coverage/topology/canonical failures | Existing paths were partially covered | Focused failure accounting and topology disposition findings are exercised | Failure and topology fixtures |
| Production archive binding and attach status | Existing attach path had no completeness assertion | Serialized/source-backed and repository-backed binding plus fail-closed attach status are asserted | Binding and attach tests |
| Full-suite drift classification | Initial run had one outside-set tree-miss candidate | Tree-miss fixed; post-fix 23 failures all match approved drift | Two immutable classification artifacts |

The P0 code/tests now have focused evidence for the listed invariants, including native word/image/drawing/table/link/annotation/widget reference families and an in-memory SQLite runner/page-repository round trip. A broader real-document native-element corpus remains qualification evidence, not silently assumed success.

## Remaining P0 work

- Owner certification of the final P0 evidence record is complete.

## Gate classification

| Criterion | Status |
| --- | --- |
| Historical approved drift preserved | Implemented/documented |
| Exact current node-ID classification | Classified; all current failures are within the approved set |
| Missing archive fail-closed | Focused-tested |
| Archive manifest/evidence identity | Focused-tested |
| Archive asset completeness | Focused-tested for missing, corrupt, duplicate, and conflicting declared assets |
| Canonical reference document/page/extraction/type validation | Focused-tested across native element families; broader real-document corpus pending |
| Capture/OCR/normalization/topology/canonical validation paths | Focused-tested |
| Production attach/certification seam | Focused-tested with serialized/source-backed binding, in-memory SQLite page repository, and fail-closed status propagation |
| P0 gate | **CERTIFIED** |

Readiness remains `NOT READY`. P1 topology and mathematical implementation must not be declared complete from this interim record.

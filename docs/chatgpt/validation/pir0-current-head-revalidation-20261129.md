# Gate 0 — PIR-01–PIR-13 Current-Head Revalidation

**Date:** 2026-11-29
**Branch:** `feat/pdf-extraction-integrity-post-implementation`
**HEAD:** `8c0db9e2a5138266eca3f774e46455bc4fdeba85`
**Authority:** `docs/chatgpt/reviews/pdf-extraction-integrity-certification-remediation-prompt-20261129.md` and the post-implementation review/design documents.

## 1. Gate 0 disposition

**Status: COMPLETE for Gate 0 revalidation; Gate A implementation remains unauthorized.**

The current branch contains the merged source-atom/canonical-row and test-qualification work. Gate 0 confirms the current test populations and identifies which PIR findings remain reproduced, changed, or bounded. It does not claim PIR closure or certification readiness.

No production implementation, commit, or push was performed during Gate 0. The working-tree changes are limited to this evidence, the Gate 0 plan reconciliation, and the recommendations-ledger update.

## 2. Current repository and environment

| Item | Result |
|---|---|
| Branch | `feat/pdf-extraction-integrity-post-implementation` |
| HEAD | `8c0db9e2a5138266eca3f774e46455bc4fdeba85` |
| Python | 3.13.15 |
| Pytest | 9.1.1 |
| pytest-asyncio | 1.4.0 |
| pytest-xdist | 3.8.0 |
| Git | 2.54.0 (Apple Git-157) |
| Dependency lock | `uv.lock`, SHA-256 `580ea2925fd9e3a2e66edbdf3603194843619b3c56a932aeb001749b1b53ba15` |
| PostgreSQL | Local PostgreSQL 16 container on `localhost:5433` |
| Working tree at start | Documentation-only changes on the branch; no source changes introduced by Gate 0 |

## 3. Test population and evidence

### Collection populations

| Tier | Command expression | Selected | Deselected |
|---|---|---:|---:|
| All non-server | `pytest -o addopts='' --collect-only -q -m 'not server'` | 1,797 | 12 |
| Server | `pytest -o addopts='' --collect-only -q -m server` | 12 | 1,797 |
| Combined collected population | Both marker populations | 1,809 | — |

Collection manifests:

- `verification/fixtures/phase4/pir0_20261129/all_nonserver_nodes.txt`, SHA-256 `0d73693febe97019afec9beaae07295d072cf0897895bf514e0485471e617d79`.
- `verification/fixtures/phase4/pir0_20261129/server_nodes.txt`, SHA-256 `c8f59caa28647190c09857a40bdc9488c0fee82bbe06c459ad56168ec73e52e7`.
- `verification/fixtures/phase4/pir0_20261129/focused_nodes.txt`, SHA-256 `3fe3bc52a2ac759b3f43438ee4252594d94eeff8339b5554a135e6c25545dbf1`.

### Focused baseline

Command:

```text
DATABASE_URL=postgresql+asyncpg://postgres_user:<local-test-password>@localhost:5433/learning_platform_testing pytest -o addopts='' -q tests/unit/test_completeness.py tests/unit/test_document_extraction.py tests/unit/test_pipeline_document.py tests/unit/test_table_contracts.py tests/unit/test_table_row_ownership_rv08_rv10.py tests/unit/test_extraction_resource_limits.py tests/server/test_poller_db_state.py
```

Result: **233 passed, 1 skipped, 6 warnings**.
Raw output: `verification/fixtures/phase4/pir0_20261129/focused_current.txt`
SHA-256: `f4f244ddf766358371507238873a1960f39abd81d1e519a9daa3f4e312da50cb`

### Complete current-head run

Command:

```text
DATABASE_URL=postgresql+asyncpg://postgres_user:<local-test-password>@localhost:5433/learning_platform_testing pytest -o addopts='' -q
```

Result: **1,800 passed, 9 skipped, 14 warnings, 0 failed** in 312.89 seconds.
Raw output: `verification/fixtures/phase4/pir0_20261129/full_current.txt`
SHA-256: `b2c7e25028e9ff2bbb15534b61e5486234b42f17744de97b1f92bc93b1a3adbd`

This is a current-head qualification baseline, not proof that PIR-01–PIR-12 are closed. The exact collection outputs and environment metadata are persisted under `verification/fixtures/phase4/pir0_20261129/`.

## 4. PIR reproduction matrix

| PIR | Current status | Current-tree evidence | Gate 0 conclusion |
|---|---|---|---|
| PIR-01 | `REPRODUCED` | `verify_completeness()` records native/archive/layout/semantic inventories, but native census is primarily an availability gate and no category/identity reconciliation result feeds certification. | Gate A required. |
| PIR-02 | `CHANGED — PARTIAL` | Synthetic ordinary-flow fallback is removed; production uses terminal `text_run_inventory_from_document_extraction()`. Parent/child/alternate mappings, target existence, and production source-deletion certification proof remain incomplete. | Gate A required. |
| PIR-03 | `REPRODUCED` | Table capture can retain `extraction_failed` cells while table coverage is observed in the normal table-return path; dedicated malformed/short-grid and certification mutation proof is absent. | Gate A required. |
| PIR-04 | `REPRODUCED — PARTIAL PROPAGATION` | Image placement aggregate failures are recorded, but occurrence-level resource/placement failures require explicit reconciliation and certification mutation coverage. | Gate A required. |
| PIR-05 | `REPRODUCED` | `_figure_image_identity()` still selects the first page image xref rather than uniquely matching the figure to a captured image occurrence. | Gate B required. |
| PIR-06 | `REPRODUCED` | OCR-derived spans have no stable OCR region/source reference in the canonical lineage; OCR outcomes are not fully represented in the extraction reference index. | Gate B required. |
| PIR-07 | `REPRODUCED` | Unresolved text mapping status and destructive glyph-loss limitations are preserved in evidence but are not fully consumed as certification blockers. | Gate A required. |
| PIR-08 | `REPRODUCED` | `ocr_empty` is counted as empty and can retain `ocr_only` reconciliation semantics instead of becoming unresolved without independent non-text evidence. | Gate A required. |
| PIR-09 | `REPRODUCED` | Several text/image/drawing/table limits are evaluated after provider collection/materialization; OCR region admission is not a complete pixel/byte guard. | Gate C required. |
| PIR-10 | `REPRODUCED` | `attach_book()` returns when no canonical units are built before archive binding/completeness persistence. | Gate C required. |
| PIR-11 | `REPRODUCED` | Archive manifest supports an `extraction_configuration` field, but current binding does not yet prove that effective limits, strategies, provider/model, and algorithm versions are populated and identity-affecting. | Gate D required. |
| PIR-12 | `BOUNDED SCOPE` | Nested/cross-page/shaded/scanned/mixed native-OCR cases remain explicit non-success or unqualified scope. Broader malformed/encrypted/tagged/signed/XFA/object-graph coverage is not established by this Gate 0 run. | Gate D scope matrix required. |
| PIR-13 | `CURRENT-HEAD BASELINE CAPTURED` | Current-head focused and complete runs are green with persisted raw hashes, exact collection manifests, and environment metadata. Approved-baseline comparison, serial/xdist equivalence, and status-record evidence remain outstanding. | Gate E required. |

## 5. Existing implementation preserved

Gate 0 confirms and preserves:

- Provider-neutral `TextRunAtom` as the terminal text-content atom.
- Separate source and canonical identity domains.
- No initial structural-row deletion/promotion policy.
- No synthetic ordinary-flow fallback.
- Explicit disposition vocabulary and fail-closed accounting updates.
- Existing table unsupported scope and RV-01–RV-10 evidence.
- Current full-suite and server qualification results as current evidence, without relabeling historical reports.

## 6. Gate decision and next action

Gate 0 revalidation is complete enough to define the next implementation boundary, but the gate is not a PIR closure gate. The next authorized decision required is:

> **Owner authorization for Gate A implementation: PIR-01, PIR-02, PIR-03, PIR-04, PIR-07, and PIR-08.**

Gate A must begin with the focused mutation matrix and must stop for owner review before Gate B. No source implementation is authorized by this report alone.

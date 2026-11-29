# PDF Extraction Integrity — P1 Consolidated Evidence

## Decision status

**P1 APPROVED WITH BOUNDED LIMITATIONS — owner approval recorded 2026-11-29.** This report consolidates the P1-T and P1-M implementation and qualification evidence. Overall release readiness remains `NOT READY` pending P2 disposition.

## Owner approval

The owner approved P1. The approval accepts explicit `unsupported` outcomes for nested and multi-page topology and accepts that Docling adapter normalization is deferred from the active P1 scope. No heuristic flattening, legacy fallback, or threshold weakening is authorized by this approval.

## Evidence boundary

The implementation preserves the approved 38-failure drift baseline. No commit or push was performed for this work. Existing pre-existing review files were not modified.

## P1-T — Table topology authority

Implemented and focused-tested:

- Topology-owned logical-cell content and spans take precedence over conflicting legacy fields.
- Compatibility, matrixed, lined-field, and row-only adapters attach shared topology records.
- Compatibility adapters preserve optional source references and cell bboxes when supplied, without fabricating evidence when absent.
- Invalid or unresolved attached topology emits `preserved_unresolved` instead of falling back to legacy grid content.
- Nested and multi-page topology payloads emit explicit `unsupported` outcomes.
- Invalid topology status propagates into completeness accounting even when dispositions are absent.
- Equal native geometry matches remain unresolved and cannot produce successful legacy emission.
- Compatibility attachments carry available line-level source references and unioned cell geometry into logical and physical topology records.
- The public and compatibility topology attachment entry points produce equivalent topology payloads.

Focused topology coverage includes partial and combined spans, rowspans, empty coordinates, native observations, conflicting content/span authority, row-only attachment, ambiguous native matching, unsupported topology scope, and completeness propagation.

## P1-M — Mathematical structure and integration

Implemented and focused-tested:

- Structural matrix and determinant nodes with rectangular validation.
- Bounded integral, summation, product, and limit nodes.
- Explicit matrix literal parsing with separator-token conservation.
- Explicit cases/piecewise parsing with condition-to-expression pairs.
- Explicit system-of-equations parsing with relation ownership.
- Grid-row multiline parsing with preserved alignment operators.
- Grid-row multiline parsing with preserved alignment operators.
- Nested bounded operators containing matrix bodies.
- Structural child validation and preserved-unresolved malformed outcomes.
- Token ownership, source references, bboxes, and nested provenance traversal.
- Shared reconstruction reuse through standalone, inline, and table-cell emission.
- Deterministic LaTeX projection with explicit unsupported and unresolved outcomes.

## Focused validation

```text
.venv/bin/pytest -q tests/unit/test_table_topology.py tests/unit/test_completeness.py tests/unit/test_math_helper.py
103 passed, 6 warnings
```

```text
.venv/bin/ruff check \
  src/learning_platform/pipeline/document/table_topology.py \
  src/learning_platform/pipeline/document/completeness.py \
  src/learning_platform/pipeline/document/math_helper.py \
  src/learning_platform/pipeline/document/math_reconstruction.py \
  tests/unit/test_table_topology.py \
  tests/unit/test_completeness.py \
  tests/unit/test_math_helper.py
All checks passed!
```

`git diff --check` passes. The large emitter module still has pre-existing unrelated `F841`/line-length findings; its import-order check passes.

## Broader regression evidence

The focused P1 and table-contract suite reports 111 passed. After adding six anonymized source fixtures, the full configured suite reports `1675 passed, 21 failed, 15 skipped, 12 deselected`; all 21 failures are members of the approved Phase 4 38-failure exception set. The table-contract cluster now passes with **113 discovered tables**, exceeding its unchanged `>100` requirement. Fixture identity and hashes are recorded in `tests/unit/fixtures/pdfs/source_table_manifest_20261129.md`. The post-fixture classification is preserved in `verification/fixtures/phase4/full_suite_p1_tables_20261129_classification.md`.

## Remaining qualification gaps

- Full source-linked normalization across active lattice, inferred-grid, alignment-proposal, and native paths remains incomplete; the current attachment path now carries available line evidence. Docling adapter normalization is explicitly deferred to a later work package by owner direction.
- The verification page runner now uses the production `extract_page_layout` seam and has deterministic output-equivalence coverage.
- Native math geometry is qualified on the equation fixture with 8/8 root bboxes and source-reference lineage; broader native-corpus coverage remains open.
- Nested and multi-page topology support remains explicitly unsupported by owner-approved limitation; the emitter preserves an auditable unsupported outcome rather than flattening or falling back.

## Gate decision

P1 is **approved and complete within the approved scope**, with owner acceptance of the nested/multi-page unsupported limitation and Docling deferral. Overall release readiness remains **`NOT READY`** because the P2 owner decision is still outstanding.

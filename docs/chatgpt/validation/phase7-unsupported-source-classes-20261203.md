# Phase 7 Unsupported Source Classes and Degraded Behavior — 2026-12-03

This inventory documents the current repository contract. It is not evidence of coverage for every possible source format, and it does not establish authentic source fidelity.

| Source class or condition | Book outcome | Readiness/publication behavior | Evidence |
|---|---|---|---|
| Paragraph, text item, heading, definition, note, callout, reference, exercise, question | Typed `BookContentBlock` | Eligible only when ownership, mapping, and all readiness criteria are valid | Phase 3 mapping matrix; fixture and domain suites |
| Table, equation, code block, list, form area, link | Typed payload with explicit topology/relationship fields | Unsupported or unresolved substructure remains visible and cannot silently authorize readiness | Phase 3 mapping matrix; structural and persistence suites |
| Worked example | `WorkedExampleContent` | Treated as a distinct typed semantic payload | `tests/unit/test_book_qualification_fixtures.py` and content round-trip tests |
| Figure | `BookFigureContent` plus digest-addressed `BookAssetReference` | Missing, corrupt, unverified, or failed hydration is degraded/incomplete and blocks publication/readiness | Asset boundary and pipeline hydration tests |
| `metadata_block`, `lined_field_group` | `UnknownBookContent` with `UNSUPPORTED_PRESERVED` when structurally owned; otherwise unresolved ownership | Original discriminator/payload and source lineage remain inspectable; readiness reports unsupported source fidelity | Phase 3 mapping matrix; unknown-content persistence/consumer tests |
| Page break/header/footer | `NON_CONTENT` source disposition | Accounted for in source inventory but not rendered as teaching content | Phase 3 mapping matrix and source-disposition tests |
| Table of contents | `NON_CONTENT` disposition with structural evidence | Available for candidate analysis; not duplicated as content | Phase 3 mapping matrix and structure tests |
| Future unknown discriminator | Before-validation unknown preservation, then `UnknownBookContent` | Explicit `UNKNOWN_CONTENT_UNSUPPORTED` finding; no silent drop or success fallback | Unknown-content contract and hydration tests |
| Missing or unreliable heading evidence | Unresolved/degraded structure or inferred presentation only | Cannot establish authoritative hierarchy or learning readiness | P2-04/P2-08 tests and plan criteria |
| Ambiguous or unsupported LearningUnit mapping | Explicit ambiguous/unsupported mapping | Not authoritative and cannot satisfy readiness | Mapping and readiness fixture tests |
| Missing source references, duplicate ownership, unexplained exclusion, or unresolved residual | Explicit reconciliation finding/disposition | Assembly/publication fails closed; source evidence is retained | P2-12 reconciliation tests |

## Qualification boundary

The inventory is qualified against synthetic and repository-authored cases only. It does not cover all external source classes, prove that a particular authentic textbook is faithfully represented, or replace independent human review.

## Focused evidence

```text
PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_book_assembler_boundaries.py -k 'unsupported or missing or corrupt or unknown or asset'
5 passed, 15 deselected

PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_book_revision_pipeline.py -k 'hydration or blocked or unsupported or asset'
5 passed, 9 deselected

PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_book_revision_repository.py -k 'scale or hydration or tampered'
5 passed, 20 deselected
```

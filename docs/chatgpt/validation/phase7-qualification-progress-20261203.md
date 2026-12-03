# Phase 7 Qualification Progress — 2026-12-03

## Scope and disposition

Phase 7 — adversarial qualification and rollout — is **COMPLETE within repository-local qualification scope** from commit `568e1ce`. The owner explicitly deferred the remaining source-grounded, independent-outline, human-review, broader rollout, and production-capacity items on 2026-12-03. This closure does not claim authentic source fidelity, pedagogical suitability, human educational review, production capacity, or aggregate B1–B6 qualification.

## Completion inventory

| Criterion | Status | Evidence or blocker |
|---|---|---|
| Deterministic fixture corpus and expected hierarchy | IMPLEMENTED / VERIFIED within synthetic scope | `tests/unit/test_book_qualification_fixtures.py`: 44 passed. The fixture corpus is synthetic and its hierarchy oracle is implementation-adjacent test data. |
| Structural, content, mapping, asset, revision, persistence, and consumer behavior | IMPLEMENTED / VERIFIED within repository scope | Structural/navigation selection: 58 passed. Persistence/readiness/pipeline selection: 67 passed. |
| Large-book performance and memory | VERIFIED within synthetic/local SQLite scope | Three scale cases persisted 2/519/1519 content rows and 2/519/1519 structure rows; max pending ORM rows were 8/250/250; elapsed times were 0.0387/0.2467/0.6625 seconds; traced peaks were 683,168/1,577,054/1,902,270 bytes. This is not a production-capacity claim. |
| Round-trip and reassembly determinism | VERIFIED within synthetic scope | Included in the fixture corpus and persistence selections above; no authentic source comparison is implied. |
| Human-authored expected-outline comparison | DEFERRED (owner-approved) | No independently authored outlines are present in the repository. The automated fixture hierarchy oracle is not independent evidence. |
| Authentic source-grounded qualification | DEFERRED (owner-approved) | Original source artifacts and immutable source digests for representative books are not available in the authorized workspace. |
| Unsupported source-class inventory and degraded behavior | VERIFIED within repository contract scope | Consolidated inventory: `phase7-unsupported-source-classes-20261203.md`; focused negative/degraded selections passed 5 + 5 tests. |
| Final qualification report and residual-risk ledger | VERIFIED / DEFERRED boundary recorded | This record and the unsupported-source inventory provide the repository-local final disposition; source-grounded residual risks are explicitly deferred by owner. |

## Executed evidence

The following commands were run from the working tree at commit `568e1ce` before this documentation-only progress update:

```text
PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_book_qualification_fixtures.py
44 passed, 1 warning

PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_book_assembler_boundaries.py tests/unit/test_book_structure_phase2.py tests/unit/test_book_navigation_projection.py
58 passed, 1 warning

PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_book_revision_repository.py tests/unit/test_book_revision_readiness.py tests/unit/test_book_studyplan_integrity.py tests/unit/test_book_revision_pipeline.py
67 passed, 1 warning
```

An attempted broader combined qualification command was interrupted before completion and is not treated as evidence.

## Owner-approved deferrals

- Authentic source artifacts, immutable source digests, and source-grounded comparisons.
- Independently authored expected outlines and pedagogical/human educational review.
- Broader production-capacity, rollout, and external-consumer qualification.
- Exact-candidate evidence manifest for the deferred source-grounded and rollout claims.

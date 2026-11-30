# PDF Extraction Integrity — P0 Final Evidence

## Status

**P0 CERTIFIED — owner approval recorded.** Overall release readiness remains `NOT READY` pending P2 qualification.

## Qualified evidence

- Archive identity, manifest digest, asset completeness, source-reference integrity, transformation references, capture/OCR/normalization/coverage failures, topology accounting, canonical validation, and production archive binding are fail-closed and focused-tested.
- Legitimate one-to-many and many-to-one source mappings are preserved. Three canonical nodes sharing one archived source and one canonical node referencing two archived sources all resolve as represented.
- Native-context equation qualification passes with 8/8 equation roots carrying non-empty geometry and source-reference lineage.
- The expanded table fixture corpus contains 113 emitted tables and passes the existing `>100` contract threshold without changing expectations.
- The full-suite post-fixture run reports `1675 passed, 21 failed, 15 skipped, 12 deselected`; all 21 failures are within the approved immutable 38-failure drift set.
- A read-only native-corpus inventory captured all 246 documents and 2,873 pages with zero capture failures. The aggregate corpus identity digest is `80bdb866b7cffc32cb861b3ee59729dc16918f32d770c6f16a6fc306582e48cc`.

## Native corpus inventory

```text
documents: 246
pages: 2873
pages_captured: 2873
text_blocks: 50772
words: 724704
drawings: 131990
images: 7247
image_occurrences: 10740
image_resources: 7247
tables: 404
links: 2398
transformations: 13021
annotations: 0
widgets: 0
ocr_regions: 0
extraction_failures: 0
```

Captured source-reference element types were `drawing`, `image`, `image_occurrence`, `image_resource`, `link`, `span`, `table`, `text_block`, and `word`. Each page records the expected capture-local positional-identifier warning; this is an identity limitation, not a capture failure.

## Focused validation

```text
.venv/bin/pytest -q tests/unit/test_completeness.py
26 passed, 6 warnings

.venv/bin/pytest -q tests/unit/test_fixture_equations.py tests/unit/test_verification.py
14 passed, 7 warnings

.venv/bin/pytest -q tests/unit/test_table_contract.py tests/unit/test_table_topology.py tests/unit/test_completeness.py tests/unit/test_math_helper.py
107 passed, 7 warnings
```

The mapping, native geometry, table-contract, and P1 focused tests preserve their existing assertions. `git diff --check` passes.

## Gate decision

P0 is implementation-complete, evidence-qualified across the inventoried native corpus, and owner-certified. Overall readiness remains `NOT READY` pending the independent P2 qualification gates.

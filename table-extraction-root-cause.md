# PyMuPDF Table Extraction Root-Cause Analysis

## Scope

This investigation covers the first-row merge and last-row duplication reported for `tests/unit/fixtures/pdfs/a2_p16.pdf`, page 1, at revision `034eac9d716ccf017ed090ee87cc839ce936a932`. The investigation follows the shared segment, matrixed-group, resolve, emit, and table-driver paths; no page- or filename-specific behavior is proposed.

## Baseline reproduction

The required command completed successfully:

```text
uv run python pdfs/scripts/table_driver.py tests/unit/fixtures/pdfs/a2_p16.pdf output/a2_p16_view.html
tables: 3
table 0 [lattice] ... 3x3
table 1 [matrixed] ... 7x3
table 2 [matrixed] ... 6x2
wrote output/a2_p16_view.html
```

The raw matrixed cells already show the source values in the expected row counts, but the fenced-line mapping is inconsistent. DD has seven matrixed cells and FF has six, while their post-segment group row IDs are one-based and their line stamps are zero-based. The retained baseline artifact records the complete geometry, text, row IDs, and canonical output: `verification/fixtures/phase4/table_row_defect_20261129/a2_p16_baseline.json`.

## Intermediate evidence

For DD, `_rebuild_inferred_grid()` produces the following correct intermediate structure:

```text
grid rows: 0, 1, 2, 3, 4, 5, 6, 7
rows:      title, header, alpha, beta, gamma, neutron, proton, positron
line rows: 0, 1, 2, 3, 4, 5, 6, 7
```

The segment cleanup then removes the title row and decrements every remaining line’s `grid_row`. It leaves `MatrixedGroup.grid_rows` as `1, 2, 3, 4, 5, 6, 7`, while the remaining line stamps are `0, 1, 2, 3, 4, 5, 6`. FF exhibits the same transformation with title, header, and five data rows.

The source row geometry is independently separated by horizontal rule bands. In the DD regression fixture, the first source row occupies approximately `y=82.43–91.43`, the next source row occupies `y=96.35–105.985`, and the final source row occupies `y=168.515–180.985`. The FF regression fixture has corresponding independently separated source-row bands. These coordinates are fixture evidence only; they do not assign title, header, or data semantics to any row. PyMuPDF text extraction and row-band construction therefore preserve the distinct source rows; the defect is not in native text extraction, line construction, or source geometry.

## Defect A: first-row merge

The canonical helper `_typed_table_rows()` in `src/learning_platform/pipeline/document/emit.py` builds `row_idx` from the stale group IDs. It also contains a `pre_row` mapping rule: a line whose row ID is immediately before the first stored group row is mapped to canonical row zero. In this regression fixture, the actual first source row has row ID `0`, so it is treated as a synthetic preceding row; the next source row has row ID `1`, which is the first stored group row and is also mapped to canonical row zero. The two distinct source rows are consequently combined. This describes the observed mapping failure only; it does not assign title/header semantics to either source row.

The observed defect is the mismatch between the group's row IDs and the line-stamp coordinate system. `_typed_table_rows()` contains a `pre_row` mapping rule, but the existence of that rule does not establish that it represents a legitimate two-tier-header feature. The reviewed synthetic mapping test is not source-backed evidence of such a table structure. Do not remove or preserve the rule on that assumption; establish its intended contract with source-backed fixtures and row-identity assertions.

## Defect B: last-row duplication

The same stale mapping leaves the final group row ID (`7` for DD, `6` for FF) without a source line after cleanup. The last real source line maps to the preceding canonical row. The canonical table still iterates the cached `MatrixedGroup.cells`, so the empty final line-backed row receives the cached final cell values. This creates a second visible copy of the final source row with no corresponding source-line ownership.

This is a distinct manifestation from the first-row merge: the first defect is an incorrect row-zero mapping involving `pre_row`; the second is an orphaned final group row whose cached cell text survives without line ownership. Both originate at the earlier metadata inconsistency in segment cleanup, not in HTML rendering or a second emission pass. The fixture labels used in this diagnosis identify regression inputs only; they must not be encoded as platform behavior.

## Root-cause boundary

The earliest incorrect representation is the post-cleanup `MatrixedGroup`: `grid_rows` and line `grid_row` stamps no longer describe the same row coordinate system. Matrixed-group formation and source geometry are correct for these tables. HTML merely exposes the already-invalid matrixed/canonical mapping.

## Baseline tests

Before remediation, the relevant existing tests executed successfully but did not assert this invariant: the table-driver command completed, `test_two_column_ruled_table_identifies` passed, and the focused table reconstruction tests passed. The defect was therefore an unqualified data-integrity gap rather than a failing existing assertion.

## Evidence boundary

The diagnostic artifact intentionally records the baseline source geometry and intermediate structures. Generated HTML remains an inspection output and is not a committed regression fixture.

## Follow-up review findings (2026-11-30)

The reproduced root cause remains the post-cleanup mismatch between `MatrixedGroup.grid_rows` and line `grid_row` stamps. The committed fix addresses that defect in the recorded regression fixtures. A subsequent source review identified broader risks that are separate from the original mismatch:

- **RV-08 (P1):** `segment.py` still contains a first-row deletion rule based on one populated cell in the first row and at least two in the next. This can misclassify legitimate sparse data, section/grouping rows, or ordinary one-cell rows. Cell occupancy is not structural evidence, and title/header roles must not be presumed.
- **RV-09 (P1):** the vertical-extent constraint in `table_builder.py` limits recovery but does not prove source ownership, particularly for unframed tables, captions, and annotations.
- **RV-10 (P1):** uniqueness among retained matrixed lines does not prove that every original source line has exactly one final canonical/flow/unresolved/failure disposition.

These findings do not change the reproduced diagnosis or negate the fixture-specific correction. They define the additional adversarial conditions required before generalizing the fix to arbitrary table shapes. Full acceptance criteria are in `docs/chatgpt/designs/table-structure-reconstruction-gap-review-20261129.md` §12 and `table-extraction-remediation.md`.

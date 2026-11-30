# PyMuPDF Table Extraction Remediation

## Objective

Restore one consistent row coordinate system without presuming that a table contains a title or header, or assigning semantic roles from row position or cell occupancy. Preserve source rows and source geometry, canonical contracts, and source-backed row structure.

## Implemented correction

`table_builder._rebuild_inferred_grid()` now treats the existing matrixed group extent as authoritative. It may recover compatible prose lines only when their centers are already inside the group’s original vertical extent. It no longer pulls arbitrary preceding prose and therefore does not need to infer whether that prose is a title, a header, or an adjacent row. The existing segment cleanup remains available only when a row's structural role is independently established. The regression fixtures demonstrate a particular coordinate-integrity correction; their row labels and apparent layout must not be generalized into title/header assumptions.

For any explicit structural-row cleanup that does occur, the retained `MatrixedGroup.grid_rows` values are decremented together with line stamps. This preserves the row-coordinate invariant at the transformation boundary. `_typed_table_rows()` retains an existing `pre_row` mapping behavior. Its intended semantic contract is not established merely by the helper or a synthetic mapping test. Do not describe it as two-tier-header support unless source-backed fixtures prove that interpretation. Every source line must resolve consistently to its source-backed row identity or an explicit non-success disposition.

## Row semantics and `pre_row` contract

The platform must not require or presume a title row or header row. Valid source tables may be headerless/data-only, may have a title without a header, may have a conventional header followed by data, or may contain section/grouping rows. Multiple header levels are a possible source structure, not a default assumption or a capability established by a synthetic test.

`pre_row` is currently an emission mapping mechanism. Its presence does not prove that the source contains a second header level. Before retaining or changing it, Luna must trace its producer and consumer, identify the exact row-identity invariant it is intended to maintain, and validate that behavior against source-backed fixtures. If it only compensates for inconsistent group/line coordinates, correct the underlying coordinate representation instead of preserving a semantic fiction. Do not remove it merely because its semantics are unproven; establish the contract first and make ambiguous mappings explicit non-success outcomes.

## Integrity invariants to qualify

The regression tests will verify that:

1. Retained matrixed line stamps and `grid_rows` are aligned after title removal.
2. Each source line resolves to one canonical row and one canonical cell.
3. DD has seven rows and three columns; FF has six rows and two columns.
4. Distinct source rows remain distinct unless source-backed structural evidence justifies a documented transformation.
5. Final rows have source-line ownership and occur exactly once.
6. Table EE and the graph remain unchanged.
7. Tables on the same page remain independent.

Duplicate detection will use stable source-line keys composed from source text, bbox, grid row, and grid column in the diagnostic path, and canonical provenance/source-coordinate metadata in emitted nodes where available. It will not compare row text alone.

## Potential collateral impact

The production changes are limited to inferred-grid source-line admission and synchronized row-ID cleanup. They do not change page-specific behavior, candidate limits, row-band construction, column assignment, ink audits, or unsupported-scope outcomes. The focused table suite passes; the document/completeness suite passes; the fast non-server residual failures remain within the approved baseline set with three existing merged-assembly failures resolved.

## Follow-up improvements required by adversarial review (RV-08–RV-10)

The reproduced row-coordinate correction is accepted for the regression fixtures and reported test scope. The fixture identifiers are test-only labels, not platform concepts. The following P1 requirements remain OPEN before the implementation can be treated as a general row-classification and source-ownership solution.

### RV-08 — Eliminate occupancy-only row deletion

The post-inferred-grid cleanup still removes the first row when it contains exactly one populated cell and the next row contains at least two. This can delete a legitimate sparse row, section/grouping row, or ordinary one-cell row. No title/header semantics can be inferred from this shape.

Required:
- Do not delete a row based only on populated-cell counts, position, or density of the next row.
- Require explicit structural evidence produced independently of that heuristic.
- Preserve ambiguous rows as content or emit an explicit unresolved diagnostic.
- Apply removal atomically across cells, grid row IDs, row bands, spans, cell bars, line row IDs, and bbox; validate alignment before accepting the transformed group.
- Add sparse-first-data-row, explicitly classified one-cell section-row, and ordinary one-cell-data-row fixtures.
- Preserve existing regression fixtures (including DD/FF and EE identifiers), graph behavior, and multi-table independence. Fixture names are test identifiers only and must not drive production behavior.
- Add generic source-backed coverage for headerless/data-only tables, title-without-header tables, conventional header-plus-data tables, sparse first rows, and section/grouping rows. Test multi-level headers only when supported by actual source fixtures.

### RV-09 — Make source admission ownership-aware

The original-group extent check is necessary but geometric containment alone does not establish that a prose line belongs to a table.

Required:
- Use original source-block/source-line identity and ownership as primary evidence.
- Require compatible table region and row-band membership.
- Reject lines already owned by another group/table and refuse ambiguous ownership.
- Deduplicate by stable source identity, not text.
- Add unframed side-by-side-table and caption/annotation-inside-bbox fixtures.
- Prove rejected lines remain in ordinary flow or receive an explicit unresolved disposition.

### RV-10 — Prove source-to-canonical exactly-once ownership

The current retained-line uniqueness assertion does not prove that all original source lines survive exactly once.

Required:
- Capture source-line inventory before segment cleanup.
- Trace identity through segment, matrixed group, topology, canonical cell, archive serialization/reload, and completeness.
- Require exactly one terminal disposition per source: canonical cell, ordinary flow, unresolved/unsupported, or typed failure.
- Reject dropped lines, duplicate assignment, foreign-line admission, orphan cached-cell text, and archive identity drift.
- Verify ownership/disposition equality after archive reload and completeness/certification.

### Permanent invariants and compatibility

Structural-row removal requires explicit source-backed evidence; title/header roles are optional and must not be presumed. Geometry constrains but does not prove ownership. Cached cells cannot create canonical content without source provenance. Every source atom has exactly one terminal disposition. Ambiguity is non-success. Establish the `pre_row` mapping contract from source-backed evidence; do not claim two-tier-header support from a synthetic test, and do not remove the mapping without understanding its contract.

The full atomic criteria and test expectations are in `docs/chatgpt/designs/table-structure-reconstruction-gap-review-20261129.md` §12. Luna's bounded follow-up is RV-08–RV-10 only; no unrelated refactoring, new dependencies, nested/cross-page support, or R5 expansion.

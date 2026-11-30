# PyMuPDF Table Extraction Remediation

## Objective

Restore one consistent row coordinate system without treating a leading row as a title or a header merely because of its position or cell occupancy. Preserve table detection, source geometry, canonical contracts, and legitimate two-tier-header behavior.

## Implemented correction

`table_builder._rebuild_inferred_grid()` now treats the existing matrixed group extent as authoritative. It may recover compatible prose lines only when their centers are already inside the group’s original vertical extent. It no longer pulls arbitrary preceding prose and therefore does not need to infer whether that prose is a title, a header, or an adjacent row. The existing segment cleanup remains available for an explicitly reconstructed one-cell structural row, but it is not activated by the ordinary DD/FF header rows.

For any explicit structural-row cleanup that does occur, the retained `MatrixedGroup.grid_rows` values are decremented together with line stamps. This preserves the row-coordinate invariant at the transformation boundary. `_typed_table_rows()` retains its existing `pre_row` behavior for genuine two-tier headers, while ordinary lines now resolve to exactly one retained group row.

## Two-tier header compatibility

The existing formation logic and emission compatibility rule remain in place. A genuine split header continues to use a line row immediately preceding the first stored group row and is intentionally merged only when the matrixed-group formation has recorded that header shape. The remediation does not remove or weaken that behavior. Tests exercise both a normal one-row header followed by data and a synthetic split-header mapping through `_typed_table_rows()`.

## Integrity invariants to qualify

The regression tests will verify that:

1. Retained matrixed line stamps and `grid_rows` are aligned after title removal.
2. Each source line resolves to one canonical row and one canonical cell.
3. DD has seven rows and three columns; FF has six rows and two columns.
4. Header and first data rows remain separate.
5. Final rows have source-line ownership and occur exactly once.
6. Table EE and the graph remain unchanged.
7. Tables on the same page remain independent.

Duplicate detection will use stable source-line keys composed from source text, bbox, grid row, and grid column in the diagnostic path, and canonical provenance/source-coordinate metadata in emitted nodes where available. It will not compare row text alone.

## Potential collateral impact

The production changes are limited to inferred-grid source-line admission and synchronized row-ID cleanup. They do not change page-specific behavior, candidate limits, row-band construction, column assignment, ink audits, or unsupported-scope outcomes. The focused table suite passes; the document/completeness suite passes; the fast non-server residual failures remain within the approved baseline set with three existing merged-assembly failures resolved.

## Follow-up improvements required by adversarial review (RV-08–RV-10)

The DD/FF correction is accepted for the reproduced fixture and reported test scope. The following P1 requirements remain OPEN before the implementation can be treated as a general row-classification and source-ownership solution.

### RV-08 — Eliminate occupancy-only title inference

The post-inferred-grid cleanup still removes the first row when it contains exactly one populated cell and the next row contains at least two. This can delete a legitimate sparse first data row or one-cell section/data row.

Required:
- Do not delete a row based only on populated-cell counts, position, or density of the next row.
- Require explicit structural evidence produced independently of that heuristic.
- Preserve ambiguous rows as content or emit an explicit unresolved diagnostic.
- Apply removal atomically across cells, grid row IDs, row bands, spans, cell bars, line row IDs, and bbox; validate alignment before accepting the transformed group.
- Add sparse-first-data-row, explicitly classified one-cell section-row, and ordinary one-cell-data-row fixtures.
- Preserve DD/FF, EE, graph, multi-table, and two-tier-header tests.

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

Structural-row removal requires explicit evidence. Geometry constrains but does not prove ownership. Cached cells cannot create canonical content without source provenance. Every source atom has exactly one terminal disposition. Ambiguity is non-success. Genuine two-tier headers must continue to work; do not remove `pre_row` as a shortcut.

The full atomic criteria and test expectations are in `docs/chatgpt/designs/table-structure-reconstruction-gap-review-20261129.md` §12. Luna's bounded follow-up is RV-08–RV-10 only; no unrelated refactoring, new dependencies, nested/cross-page support, or R5 expansion.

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

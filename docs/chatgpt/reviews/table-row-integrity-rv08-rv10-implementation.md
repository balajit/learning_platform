# RV-08–RV-10 Table Row Integrity Implementation

## Scope and owner decision

This document records the bounded implementation of RV-08, RV-09, RV-10, and the mandatory `pre_row` investigation on `feat/pdf-extraction-integrity-reconstruction`. The owner explicitly confirmed that no legacy behavior is required during development. Accordingly, the former geometry-only inferred-grid recovery fallback is not preserved as a compatibility contract.

The implementation does not add page, filename, fixture, row-count, or grid-row production conditionals. RV-01–RV-07 and the previously corrected row-coordinate defect remain in scope and are not reopened.

## RV-08 — row preservation

The occupancy-only cleanup in `segment.py` was removed. A first row is no longer deleted because it has one populated cell while the next row has more populated cells. No title, header, data, or section role is required by the matrixed-group contract.

Rows that cannot be independently classified remain source content or remain in ordinary flow. The inferred-grid builder validates row/cell/band vector shape before committing rebuilt state. The existing row-coordinate synchronization remains only for transformations that are explicitly established elsewhere; the removed heuristic no longer performs a transformation at all.

The source-backed `t_quantities.pdf` qualification demonstrates the intended boundary: a title-like sparse line is not inserted into the matrixed table merely from geometry and occupancy; it remains in ordinary flow, while the supported table rows remain intact.

## RV-09 — ownership-aware inferred-grid admission

Every segmented line now carries a deterministic source identity. Captured pages use the immutable extraction line reference; direct provider-only paths use the deterministic page/block/line native position. `PageLayout.source_line_inventory` records the identities before segmentation cleanup.

External prose recovery is admitted only when all of the following hold:

1. The source identity is present.
2. The line is not already owned by another matrixed or lattice table.
3. The identity has not already been admitted to the candidate group.
4. The line falls inside an observed row band and the candidate table geometry.
5. At least two distinct source lines support the same observed row band, avoiding ambiguous single-line captions, annotations, and sparse external content.

Ambiguous lines remain in their original ordinary-flow block. Repeated text is never used as the deduplication key; source identity is authoritative.

## RV-10 — exactly-once source disposition

The authoritative source inventory is captured before segmentation in the immutable page extraction and copied into the layout. Canonical line provenance now includes the stable native line identity in addition to span provenance.

`_production_document_flow()` no longer uses `setdefault()` to hide multiple owners. It emits one `FlowAssignment` for every observed owner and preserves foreign node references as assignments so `validate_document_flow()` reports them. The validator therefore rejects:

- Missing source dispositions.
- Multiple final dispositions.
- Foreign source identities.
- Document mismatches.
- Archive identity drift.

Orphan cached matrix-cell text without source-line evidence becomes an explicit unresolved emission in captured production paths rather than successful canonical content.

The valid path is verified through archive serialization/reload and completeness flow validation. Mutation tests cover duplicate owners, foreign owners, missing dispositions, and archive reload identity.

## Compatibility and limitations

The owner decision intentionally removes the former legacy recovery behavior. Existing no-capture fixture tests now exercise deterministic native source identities rather than an untracked fallback. No new dependency, public canonical schema migration, nested-table support, cross-page support, shaded/no-stroke success path, scanned-image-only success path, or R5 behavior was added.

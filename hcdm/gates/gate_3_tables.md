# Gate 3 — Tables and structural ambiguity

Generic canonical table nodes: Table -> TableRow -> TableCell -> recursively nested block content.
Adapter-specific table evidence remains adapter-owned.

Invariants derived from existing row-integrity decisions:
- No row deletion from occupancy-only heuristics.
- No title/header/data semantics inferred from row position or sparsity alone.
- Every source line/cell has stable identity.
- Geometry is not ownership proof.
- Repeated text is not a deduplication key; source identity is authoritative.
- Ambiguous candidate ownership remains unresolved.
- No synthetic ordinary-flow assignment to conceal unowned evidence.
- `pre_row` is not a generic two-tier-header rule. Retain only as a narrowly formation-qualified
  mapping when explicit matrixed formation evidence exists.
- Nested/cross-page/shaded/no-stroke/scanned-image-only success requires independent qualification.

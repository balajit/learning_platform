# P1-T Table Topology Authority — Interim Evidence

## Status

**COMPLETE WITH ACCEPTED LIMITATIONS — owner-approved residual unsupported scope.**

## Scope of this slice

The canonical projection boundary now treats topology-owned logical-cell content as authoritative when the topology payload provides it. Legacy `table_cells` content remains a compatibility fallback only for older topology payloads without the additive `content` field. Topology-derived spans continue to control covered-cell suppression and emitted span metadata.

Modified source contracts:

- `src/learning_platform/pipeline/document/table_topology.py`
- `src/learning_platform/pipeline/document/emit.py`

The topology constructors now preserve logical-cell content from legacy-grid and native physical observations. The emitter consumes that topology content before consulting legacy cell text, while retaining legacy line structures for the current math/text rendering compatibility path.

When an attached topology is explicitly unresolved or invalid, canonical emission no longer falls back to legacy grid content; it emits an empty table body with `topology_outcome=preserved_unresolved` and preserves topology findings in metadata.

Nested and multi-page topology payloads now emit explicit `unsupported` outcomes rather than using legacy rows, including the matrixed/lined field-group path. Invalid topology status is also propagated into completeness accounting.

Synthetic row-only and lined-field groups now receive compatibility topology attachments through the same segment-stage adapter used by matrixed groups.

## Focused evidence

```text
.venv/bin/pytest -q tests/unit/test_table_topology.py tests/unit/test_math_helper.py
103 passed, 6 warnings
```

The focused topology tests cover partial spans, empty header coordinates, topology span authority against legacy span disagreement, topology content authority against legacy text disagreement, rowspans, native observations, compatibility span findings, optional line source-reference/bbox propagation, bounds, overlaps, disposition validation, invalid-topology legacy-fallback injection, row-only attachment, ambiguous native-match failure injection, nested/multi-page unsupported outcomes, completeness propagation, and public/compatibility attacher equivalence.

## Remaining P1-T work

- Normalize lattice, inferred-grid, matrixed, row-only, alignment-proposal, and native evidence into the full source-linked envelope. Docling normalization is explicitly deferred to a later work package.
- Preserve source references, geometry, empty/missing/failure distinctions, merge provenance, inference method/version, and ambiguity through every adapter.
- Route canonical emission through the validated outcome gate rather than only topology metadata/projection.
- Extend failure injection to native/inferred-grid runner seams and completeness propagation.
- Qualify partial colspan, rowspan, combined spans, adjacent merges, multi-level headers, empty merged cells, and conflicting geometry. Nested and multi-page cases have explicit unsupported outcomes accepted by the owner.
- Run both document runner paths and compare topology, ownership, flow accounting, emission, and completeness.

P1-T is complete within the approved scope. P0 and P2 remain separate release-readiness gates.

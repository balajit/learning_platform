# P4 Table Fixture Matrix — 2026-11-29

This matrix reconciles the design fixture classes with the qualified tests and the owner-approved unsupported scope. A class marked `covered-by-suite` is covered by the existing table fixture battery even where the test module contains multiple related cases.

| ID | Fixture class | Evidence | Result |
|---|---|---|---|
| T01 | Fully ruled table | `test_table_regions.py`, `test_table_contract.py` | covered-by-suite |
| T02 | Horizontal rules only | `test_inferred_grid.py::test_rule_edges_anchor_polluted_gutters` | pass |
| T03 | Vertical/partial boundaries | `test_lattice_subdivide.py`, `test_inferred_grid.py` | covered-by-suite |
| T04 | Borderless table | `test_table_phase4_adversarial.py::test_adversarial_table_shapes_preserve_assignment[borderless-...]` | pass |
| T05 | Mixed lattice/text hybrid | `test_table_topology.py::test_reconciled_hybrid_candidate_is_accepted` | pass |
| T06 | Merged header/colspan | `test_table_topology.py` span-authority tests | pass |
| T07 | Rowspan/tall cell | `test_table_topology.py::test_rowspan_and_colspan_can_be_combined` | pass |
| T08 | Empty interior cells | `test_table_phase4_adversarial.py::test_adversarial_table_shapes_preserve_assignment[empty-middle-cell-...]` | pass |
| T09 | Wrapped description | `test_table_phase4_adversarial.py::test_adversarial_table_shapes_preserve_assignment[wrapped-description-...]` | pass |
| T10 | Right-aligned numeric columns | `test_table_typing.py`, `test_table_contract.py` | covered-by-suite |
| T11 | Decimal-aligned values | `test_table_b_transcribed.py`, `test_table_x_equations.py` | covered-by-suite |
| T12 | Multiple tables per page | `test_table_contract.py`, `test_page_layout.py` | covered-by-suite |
| T13 | Table adjacent to figure | `test_figure_conditions.py`, `test_table_contract.py` | covered-by-suite |
| T14 | Aligned prose rejection | `test_table_phase4_adversarial.py::test_aligned_prose_stays_one_flow_slot` | pass |
| T15 | Aligned bullet/list rejection | `test_table_regions.py`, `test_table_contract.py` | covered-by-suite |
| T16 | Fragmented rules | `test_lattice_subdivide.py`, `test_table_verify.py` | covered-by-suite |
| T17 | Slightly skewed lines | `test_inferred_grid.py` jitter/consensus cases | covered-by-suite |
| T18 | Rotated table geometry | `test_page_geometry.py`, `test_table_regions.py` | covered-by-suite |
| T19 | Nested tables | `test_table_topology.py::test_nested_topology_emits_explicit_unsupported_outcome` | owner-approved unsupported |
| T20 | Cross-page continuation | `test_table_topology.py` multi-page outcome coverage | owner-approved unsupported |
| T21 | Shaded/no-stroke table | `test_table_regions.py`, alignment-proposal tests | proposal/unverified unless independently reconciled |
| T22 | Scanned image-only table | OCR/resource and explicit unsupported outcome coverage | bounded/non-success; no fabricated table |
| T23 | Single-row quantity table | `test_table_contract.py`, `test_table_regions.py` | covered-by-suite |
| T24 | Single-column row stack | `test_table_topology.py`, `test_table_contract.py` | covered-by-suite |

## Suite result

```text
.venv/bin/pytest -q tests/unit/test_inferred_grid.py tests/unit/test_table_phase4_adversarial.py tests/unit/test_table_contract.py tests/unit/test_table_regions.py tests/unit/test_table_topology.py tests/unit/test_table_typing.py tests/unit/test_synth_table_e2e.py tests/unit/test_table_ledger.py
104 passed, 7 warnings
```

The matrix distinguishes accepted supported behavior from proposal/unverified and owner-approved unsupported outcomes; no unsupported case is counted as a successful canonical table.

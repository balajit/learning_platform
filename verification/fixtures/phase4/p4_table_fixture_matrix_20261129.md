# P4 Table Fixture Matrix — 2026-11-29

This matrix reconciles the design fixture classes with exact qualified test nodes and the owner-approved unsupported scope. Each supported row names the node and the assertions that establish the result; no module-only reference is treated as verification.

| ID | Fixture class | Evidence | Result |
|---|---|---|---|
| T01 | Fully ruled table | `tests/unit/test_synth_table_e2e.py::test_lattice_e2e_single_table_conserves`; asserts one table node, headers/data, native text conservation | pass |
| T02 | Horizontal rules only | `tests/unit/test_inferred_grid.py::test_rule_edges_anchor_polluted_gutters`; asserts rule-edge column consensus | pass |
| T03 | Vertical/partial boundaries | `tests/unit/test_lattice_subdivide.py::test_geometry_cell_splits_into_four_evidenced_columns` plus `tests/unit/test_table_regions.py::test_assign_cells_keeps_stacked_baselines_separate`; asserts vertical subdivision and independently separated row bands | pass |
| T04 | Borderless table | `tests/unit/test_table_reconstruction_tdr.py::test_real_pdf_borderless_wrapped_table_pipeline`; asserts no drawings, independent row/column evidence, one canonical table, and exact content | pass |
| T05 | Mixed lattice/text hybrid | `tests/unit/test_table_topology.py::test_reconciled_hybrid_candidate_is_accepted`; asserts shared evidence and accepted topology | pass |
| T06 | Merged header/colspan | `tests/unit/test_table_topology.py::test_topology_span_authority_survives_legacy_span_disagreement`; asserts span authority and covered-cell omission | pass |
| T07 | Rowspan/tall cell | `tests/unit/test_table_topology.py::test_rowspan_and_colspan_can_be_combined`; asserts physical/logical span coverage | pass |
| T08 | Empty interior cells | `test_table_phase4_adversarial.py::test_adversarial_table_shapes_preserve_assignment[empty-middle-cell-...]` | pass |
| T09 | Wrapped description | `tests/unit/test_table_reconstruction_tdr.py::test_real_pdf_borderless_wrapped_table_pipeline`; asserts distinct header, two logical body rows, `continuation_origins` body cell `[1,0]`, concatenated description cell with quantity/price on row 1, archive round-trip, and no duplicate output | pass |
| T10 | Right-aligned numeric columns | `tests/unit/test_table_typing.py::test_table_cell_runs_restores_print_order`; asserts cell text ordering and typed emission | pass |
| T11 | Decimal-aligned values | `tests/unit/test_table_contract.py::test_all_fixture_tables_validate`; asserts fixture topology contract validation | pass |
| T12 | Multiple tables per page | `tests/unit/test_page_layout.py::test_zones_separate_side_by_side_tables`; asserts separate table zones | pass |
| T13 | Table adjacent to figure | `tests/unit/test_figure_conditions.py::test_ruled_table_not_swallowed`; asserts table remains separate from figure art | pass |
| T14 | Aligned prose rejection | `test_table_phase4_adversarial.py::test_aligned_prose_stays_one_flow_slot` | pass |
| T15 | Aligned bullet/list rejection | `tests/unit/test_table_reconstruction_tdr.py::test_unsupported_nested_cross_page_and_scanned_scope_never_emits_success` plus `tests/unit/test_table_phase4_adversarial.py::test_aligned_prose_stays_one_flow_slot`; explicit non-success/no false table | pass |
| T16 | Fragmented rules | `tests/unit/test_lattice_subdivide.py::test_synth_separator_splits_around_run`; asserts fragmented rule subdivision | pass |
| T17 | Slightly skewed lines | `tests/unit/test_inferred_grid.py::test_consensus_finds_five_columns`; asserts deterministic tolerance consensus | pass |
| T18 | Rotated table geometry | `tests/unit/test_table_reconstruction_tdr.py::test_rotated_table_preserves_page_identity_and_explicit_geometry_outcome`; runs capture → segment → detect → resolve → emit, asserts rotation 90, normalized coordinate system, original page identity, and either canonical topology/source references or an explicit non-success observation | pass or explicit non-success |
| T19 | Nested tables | `test_table_topology.py::test_nested_topology_emits_explicit_unsupported_outcome` | owner-approved unsupported |
| T20 | Cross-page continuation | `tests/unit/test_table_reconstruction_tdr.py::test_source_level_unsupported_fixtures_are_not_successful_tables`; real two-page source is processed page-wise with no fabricated canonical table | owner-approved unsupported |
| T21 | Shaded/no-stroke table | `tests/unit/test_synth_table_e2e.py::test_banner_e2e_no_phantom_table` | explicit non-success/no phantom table |
| T22 | Scanned image-only table | `tests/unit/test_table_reconstruction_tdr.py::test_source_level_unsupported_fixtures_are_not_successful_tables`; image-only capture remains available, source classification is rejected/scanned-image-only, and no canonical table is emitted | bounded unverified; no fabricated table |
| T23 | Single-row quantity table | `tests/unit/test_table_regions.py::test_single_row_lattice_kept`; asserts one-row three-column lattice retention | pass |
| T24 | Single-column row stack | `tests/unit/test_table_contract.py::test_rowonly_matrixed_disjoint`; asserts row-only ownership separation | pass |

## Suite result

## TDR follow-up evidence

| Requirement | Exact node | Evidence |
|---|---|---|
| TDR-01 production fusion | `tests/unit/test_table_reconstruction_tdr.py::test_real_pdf_production_path_fuses_distinct_detector_observations` | actual native text-provider and alignment detector outputs retain independent boundaries, methods, and candidate IDs through segment → detect → resolve; direct agreement/hybrid/conflict vectors remain in `test_same_region_agreement_and_hybrid_fusion_are_order_independent` |
| TDR-02/TDR-03 real borderless and logical row | `tests/unit/test_table_reconstruction_tdr.py::test_real_pdf_borderless_wrapped_table_pipeline` | capture → segment → detect → resolve → topology → emit → source accounting → archive-backed completeness; no drawings, exact body-row continuation `[1,0]`, quantity/price ownership, and certification |
| TDR-04 document flow | `tests/unit/test_table_reconstruction_tdr.py::test_real_pdf_borderless_wrapped_table_pipeline` | typed inventory from captured extraction, production-derived flow, omission/duplication/foreign-atom certification failures, and archive reload identity preservation |
| TDR-05 confidence | `tests/unit/test_table_reconstruction_tdr.py::test_confidence_vector_is_dimension_specific_and_serializable` | row/column values derive from boundary evidence; count-only candidates report unavailable, while occupancy/span remain explicitly unavailable through JSON |
| TDR-06 admission | `tests/unit/test_table_reconstruction_tdr.py::test_candidate_admission_bounds_application_retention_and_distinguishes_provider_failure` | bounded application retention, provider-internal limitation, distinct failure classifications |
| TDR-08/TDR-09 decision and scope | `tests/unit/test_table_reconstruction_tdr.py::test_source_level_unsupported_fixtures_are_not_successful_tables` plus `tests/unit/test_table_reconstruction_tdr.py::test_unsupported_nested_cross_page_and_scanned_scope_never_emits_success` | deterministic source fixtures classify nested, cross-page, shaded, and scanned inputs as rejected/unverified/non-success; synthetic emitter guards remain supplementary |
| TDR-10 scaling/memory | `verification/fixtures/phase4/tdr_20261129/tdr_scaling_manifest.json` | perf-counter timings, tracemalloc peak allocation, bounded refusal, and prior equivalence reference |

```text
.venv/bin/pytest -q tests/unit/test_inferred_grid.py tests/unit/test_table_phase4_adversarial.py tests/unit/test_table_contract.py tests/unit/test_table_regions.py tests/unit/test_table_topology.py tests/unit/test_table_typing.py tests/unit/test_synth_table_e2e.py tests/unit/test_table_ledger.py
104 passed, 7 warnings (historical P4 suite; TDR follow-up selection is separately recorded)
```

The matrix distinguishes accepted supported behavior from proposal/unverified and owner-approved unsupported outcomes; no unsupported case is counted as a successful canonical table.

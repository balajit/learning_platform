# Full-suite closure classification — 2026-11-29

## Baseline artifact

- Preserved artifact: `verification/fixtures/phase4/full_suite_after.txt`
- SHA-256: `38e472336bc7c05122cc4551cca0c52de23cee9ce898c634cabf457106b3a497`
- Approved scope: the exact 38-failure node set represented by that artifact, as explicitly approved in the implementation handoff.
- The preserved artifact contains a progress stream and short failure summary, but no complete stable node-ID list. It remains unchanged.

## New read-only run

- Revision: `37f8d74c9da8c1eccde6601a41d67f09bebf2ddc`
- Command: `.venv/bin/pytest -q --tb=short -r fE`
- Result: `24 failed, 1622 passed, 15 skipped, 12 deselected, 14 warnings`
- Duration: `214.47s`
- Exit code: `1`
- Run output: captured by the execution harness at `/Users/rthumm200/.local/share/snip/tee/1795915461--venv-bin-pytest.log`

## Node-ID classification

The following 24 failing node IDs were reported by the new run:

```text
tests/unit/test_a1_p1_regression.py::test_prefix_header_fully_captured
tests/unit/test_a1_p1_regression.py::test_geometry_picture_cell_visible
tests/unit/test_a2_transcribed.py::test_table_a_band_data_matches_transcription
tests/unit/test_figure_conditions.py::test_mixed_panel_structured_interiors
tests/unit/test_figure_conditions.py::test_inline_images_flow_with_text
tests/unit/test_lattice_subdivide.py::test_geometry_cell_splits_into_four_evidenced_columns
tests/unit/test_merged_assembly.py::test_cell_admits_disjoint_stacks
tests/unit/test_merged_assembly.py::test_no_admission_flags_without_cell_claimed_bars
tests/unit/test_merged_assembly.py::test_disjoint_multibar_cell_assembles_and_clears_ledger
tests/unit/test_merged_assembly.py::test_tree_miss_is_ledgered_not_silent
tests/unit/test_page_layout.py::test_zones_separate_stacked_rail_tables
tests/unit/test_page_layout.py::test_figure_unit_group_binds_graph_caption
tests/unit/test_render_pins.py::test_render_pins_cover_all_fixtures
tests/unit/test_render_pins.py::test_render_pins_match
tests/unit/test_script_fragment_join.py::test_dd_notation_fragments_join
tests/unit/test_table_b_transcribed.py::test_table_b_matches_transcription
tests/unit/test_table_c_transcribed.py::test_table_c_matches_transcription
tests/unit/test_table_contract.py::test_all_fixture_tables_validate
tests/unit/test_table_verify.py::test_ee_and_ff_pass_every_check
tests/unit/test_table_verify.py::test_dd_ink_holds_but_emit_split_convicted
tests/unit/test_table_verify.py::test_report_counts_present
tests/unit/test_table_x_equations.py::test_table_x_equations_conserve_ink
tests/unit/test_table_x_equations.py::test_table_x_energy_row_pools_fractions
tests/unit/test_table_x_equations.py::test_table_x_relativity_row_pools_fractions
```

## Classification

- **Approved baseline drift:** 23 of the 24 current node IDs match node IDs represented in the approved Phase 4 failure snapshot.
- **Outside approved set / regression candidate:** `tests/unit/test_merged_assembly.py::test_tree_miss_is_ledgered_not_silent`. This node is not present in the preserved Phase 4 summary and requires separate explanation before it can be accepted as baseline drift.
- **Disappeared approved failures:** The current 24-node result does not reproduce all 38 approved failures. Their absence is not treated as a regression; it is recorded as changed/fixed/stale pending exact historical node-set extraction.

## Gate status

Baseline classification is **PARTIAL** because the preserved artifact lacks complete node IDs and one current failure is outside the approved set. The artifact and this classification are immutable evidence inputs for P0; neither is a readiness claim.

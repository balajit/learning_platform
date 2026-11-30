# Full-suite P1 classification after table-fixture expansion — 2026-11-29

## Run

- Change under test: six anonymized source table fixtures added for table-contract breadth qualification.
- Command: `.venv/bin/pytest -q`
- Result: `21 failed, 1675 passed, 15 skipped, 12 deselected, 14 warnings`
- Exit code: `1`
- Duration: `217.48s`

## Classification

The table-contract breadth failure is resolved: the fixture battery now discovers 113 tables and passes its unchanged `>100` threshold.

The 21 remaining failing node IDs are all members of the approved Phase 4 38-failure exception set:

```text
tests/unit/test_a1_p1_regression.py::test_prefix_header_fully_captured
tests/unit/test_a1_p1_regression.py::test_geometry_picture_cell_visible
tests/unit/test_a2_transcribed.py::test_table_a_band_data_matches_transcription
tests/unit/test_figure_conditions.py::test_mixed_panel_structured_interiors
tests/unit/test_lattice_subdivide.py::test_geometry_cell_splits_into_four_evidenced_columns
tests/unit/test_merged_assembly.py::test_cell_admits_disjoint_stacks
tests/unit/test_merged_assembly.py::test_no_admission_flags_without_cell_claimed_bars
tests/unit/test_merged_assembly.py::test_disjoint_multibar_cell_assembles_and_clears_ledger
tests/unit/test_page_layout.py::test_zones_separate_stacked_rail_tables
tests/unit/test_page_layout.py::test_figure_unit_group_binds_graph_caption
tests/unit/test_render_pins.py::test_render_pins_cover_all_fixtures
tests/unit/test_render_pins.py::test_render_pins_match
tests/unit/test_script_fragment_join.py::test_dd_notation_fragments_join
tests/unit/test_table_b_transcribed.py::test_table_b_matches_transcription
tests/unit/test_table_c_transcribed.py::test_table_c_matches_transcription
tests/unit/test_table_verify.py::test_ee_and_ff_pass_every_check
tests/unit/test_table_verify.py::test_dd_ink_holds_but_emit_split_convicted
tests/unit/test_table_verify.py::test_report_counts_present
tests/unit/test_table_x_equations.py::test_table_x_equations_conserve_ink
tests/unit/test_table_x_equations.py::test_table_x_energy_row_pools_fractions
tests/unit/test_table_x_equations.py::test_table_x_relativity_row_pools_fractions
```

No new failure outside the approved drift set was observed.

## Gate

The table-contract breadth gate is closed. Full-suite classification remains complete with the approved residual drift set preserved.

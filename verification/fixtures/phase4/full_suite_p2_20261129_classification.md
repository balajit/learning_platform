# Full-suite P2 Classification — 2026-11-29

## Run

- Revision under test: `c2f8caddd351b0bd0b87248c5618d390c84763cd`.
- Command: `.venv/bin/pytest -q`.
- Result: `21 failed, 1684 passed, 15 skipped, 12 deselected, 14 warnings`.
- Duration: `221.20s`.
- Immutable baseline: `verification/fixtures/phase4/full_suite_after.txt`.
- Baseline SHA-256: `38e472336bc7c05122cc4551cca0c52de23cee9ce898c634cabf457106b3a497`.

## Classification

All 21 current failures are members of the approved immutable 38-failure exception set:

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

No new out-of-set failure was observed. The approved residual failures remain unchanged from the prior P1 classification.

## Gate decision

The regression-classification gate passes. The suite is not green, but every current failure is within the explicitly approved immutable drift set; this does not by itself authorize readiness.

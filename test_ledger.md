# Test Failure Ledger

## Baseline

- Branch: `feat/pdf-extraction-integrity-reconstruction`
- Revision: `aaffae131ee97fffa38949e55674bced17d423b8`
- Baseline command: `PYTHONDONTWRITEBYTECODE=1 uv run --frozen pytest -q --tb=no -p no:cacheprovider`
- Baseline result: `38 failed, 1591 passed, 15 skipped, 12 deselected, 14 warnings`
- Baseline duration: approximately 164 seconds
- Baseline date: 2026-11-28
- Focused integrity command: `PYTHONDONTWRITEBYTECODE=1 uv run --frozen pytest -q --tb=line -p no:cacheprovider tests/unit/test_document_extraction.py tests/unit/test_extraction_resource_limits.py tests/unit/test_completeness.py tests/unit/test_table_topology.py tests/unit/test_math_helper.py`
- Focused integrity result: `60 passed`
- Classification status: failures are observed and reproducible; branch causality and root cause remain pending focused investigation and merge-base comparison.

## Phase 0.1 Audit Feedback

- Constants audit: `docs/reviews/pdf-extraction-constants-audit.md`
- Adversarial findings: `docs/reviews/pdf-extraction-adversarial-findings.md`
- Pipeline data flow: `docs/reviews/pdf-extraction-pipeline-data-flow.md`
- Geometry provenance selection: `PYTHONDONTWRITEBYTECODE=1 uv run --frozen pytest -q --tb=line -p no:cacheprovider tests/unit/test_pipeline_document.py::test_segment_page_accepts_doc_units tests/unit/test_document_extraction.py tests/unit/test_table_topology.py`
- Latest result: `23 passed`
- Phase 0.1 status: partial; geometry provenance is implemented, while adaptive table/frame, furniture, figure, math, OCR, and calibration changes remain open.
- Phase 0.1 candidate layer: `inspect_table_regions()` now retains accepted, rejected, and proposed strategy evidence; compatibility `find_table_regions()` still returns accepted ruled regions only.
- Phase 0.1 isolated classifications: F029 and F031 reproduce independently of the candidate-observation tests and remain pre-existing baseline failures.
- Phase 0.1 proposal/calibration selection: `28 passed`; PyMuPDF `text` candidates are proposal-only and calibration observations retain method/sample/fallback state.
- Phase 1 native topology selection: `9 passed`; geometry-matched captured `RawTable` observations now build physical/source-backed topology, while unsupported compatibility spans remain unresolved.
- Phase 1 topology lifecycle selection: `45 passed`; native and compatibility topology observation statuses are explicit.
- AP Physics corpus evidence: `verification/fixtures/phase4/ap_physics_corpus_match.txt`; compare against commit `4b5c3f5`, not the stale local `main` ref.
- AP fixture match result: 5 exact byte matches, 4 normalized page-signature matches, 3 unresolved replacement fixtures (`F-AP-0072`, `F-AP-0075`, `F-AP-0087`).
- AP fixture copy: 9 verified corpus pages copied into existing fixture filenames; destination hashes match corpus commit `4b5c3f5`; 3 unresolved replacement fixtures unchanged.
- Post-copy AP focused result: `6 failed, 4 passed, 7 warnings`; failures are source-sensitive extraction/transcription differences and remain open for Phase 2/5 remediation. No expectations were weakened.
- Phase 2 emitter contract result: topology/header projection tests pass; the existing A2 header assertion still expects the unlabeled source `Power` column to be filtered (`Factor, Prefix, Symbol`), while source-faithful emission now preserves it (`Factor, "", Prefix, Symbol`). This is intentional contract drift pending source-comparison reconciliation.
- Phase 2 emitter increment: `32 passed` across topology, row-only, lattice, and matrixed-grid projection tests. `_table_node()` and topology-backed matrixed emission now preserve source coordinates, empty cells, covered-cell ownership, and topology spans; title/header shell splitting remaps selected source rows.
- Phase 3 math provenance increment: `42 passed` across math helper, table math ownership, and prose-math tests. `MathNode` parser output now receives deterministic token indexes, source-reference unions, bbox unions, inference classification, token dispositions, and accounting partitions; `Line` caches the serialized result so emitter LaTeX and metadata use one reconstruction attempt.
- Phase 3 integration gate: `68 passed` across math, extraction, resource-limit, completeness, and topology tests, including direct proof that emitter LaTeX and math metadata reuse one cached reconstruction result. The merged-assembly cluster remains independently red and is carried into Phase 4; no expected output was changed.
- Phase 4 investigation: merged-assembly failures include source-selector misses after verified AP fixture replacement (`force numerator`, `fused kgm`, `angular`, padded script selectors) and a reproducible `_is_fraction_bar()` false negative for the resistance stack; no expected output was changed.
- Phase 4 focused result: `13 failed, 52 passed, 7 warnings` for merged assembly, script-fragment joining, and math helper. The added controlled fraction geometry and unsupported-glyph tests pass; the 13 failures are retained as source-selector or source-sensitive assembly findings, not masked.
- Phase 5 investigation: existing `verification.harness.run_document()` is page-check oriented and does not provide a typed document-level source/canonical report with table, math, content, source-availability, and separate visual dimensions. New comparison coverage is being added outside production reconstruction.
- Phase 5 comparison increment: `23 passed` across verification, completeness, extraction-loop, and PDF verifier tests. Added deterministic `verification.fidelity.compare_document()` and `write_report()` with typed page/table/math/content dimensions, stage-classified discrepancies, and explicit visual `blocked` status when no independent rendered comparison exists.

## Failure Entries

| ID | Test | Area | Status | Next focused probe |
| --- | --- | --- | --- | --- |
| F001 | `tests/unit/test_a1_p1_regression.py::test_prefix_header_fully_captured` | table extraction | observed; unclassified | A1 table regression |
| F002 | `tests/unit/test_a1_p1_regression.py::test_geometry_picture_cell_visible` | table/image ownership | observed; unclassified | A1 table regression |
| F003 | `tests/unit/test_a2_transcribed.py::test_table_a_band_data_matches_transcription` | table transcription | observed; unclassified | A2 transcription |
| F004 | `tests/unit/test_figure_conditions.py::test_mixed_panel_structured_interiors` | figure classification | observed; unclassified | figure conditions |
| F005 | `tests/unit/test_figure_conditions.py::test_inline_images_flow_with_text` | figure/text ownership | observed; unclassified | figure conditions |
| F006 | `tests/unit/test_frame_fence.py::test_two_column_ruled_table_identifies` | table detection | observed; unclassified | frame fence |
| F007 | `tests/unit/test_lattice_subdivide.py::test_geometry_cell_splits_into_four_evidenced_columns` | table subdivision | observed; unclassified | lattice subdivision |
| F008 | `tests/unit/test_merged_assembly.py::test_page_line_dedupes_overlapped_space_middot` | math assembly | observed; unclassified | merged assembly |
| F009 | `tests/unit/test_merged_assembly.py::test_page_line_seats_fused_unit_middot` | math assembly | observed; unclassified | merged assembly |
| F010 | `tests/unit/test_merged_assembly.py::test_page_line_assembles_disjoint_stacks` | math assembly | observed; unclassified | merged assembly |
| F011 | `tests/unit/test_merged_assembly.py::test_cell_admits_disjoint_stacks` | table-cell math | observed; unclassified | merged assembly |
| F012 | `tests/unit/test_merged_assembly.py::test_page_line_strips_script_padding` | script assembly | observed; unclassified | merged assembly |
| F013 | `tests/unit/test_merged_assembly.py::test_page_line_keeps_pooled_halves_ordered` | fraction ordering | observed; unclassified | merged assembly |
| F014 | `tests/unit/test_merged_assembly.py::test_page_line_covers_all_ink` | math accounting | observed; unclassified | merged assembly |
| F015 | `tests/unit/test_merged_assembly.py::test_merged_cell_line_covers_all_ink` | table-cell math accounting | observed; unclassified | merged assembly |
| F016 | `tests/unit/test_merged_assembly.py::test_resistance_stack_assembles_fraction` | fraction reconstruction | observed; unclassified | merged assembly |
| F017 | `tests/unit/test_merged_assembly.py::test_no_admission_flags_without_cell_claimed_bars` | math admission | observed; unclassified | merged assembly |
| F018 | `tests/unit/test_merged_assembly.py::test_disjoint_multibar_cell_assembles_and_clears_ledger` | table-cell fraction | observed; unclassified | merged assembly |
| F019 | `tests/unit/test_page_data_exact.py::test_page_carries_exact_table_data` | page/table fidelity | observed; unclassified | page data exact |
| F020 | `tests/unit/test_page_layout.py::test_zones_separate_stacked_rail_tables` | page layout | observed; unclassified | page layout |
| F021 | `tests/unit/test_page_layout.py::test_figure_unit_group_binds_graph_caption` | figure/caption association | observed; unclassified | page layout |
| F022 | `tests/unit/test_render_pins.py::test_render_pins_cover_all_fixtures` | render coverage | observed; unclassified | render pins |
| F023 | `tests/unit/test_render_pins.py::test_render_pins_match` | render determinism | observed; unclassified | render pins |
| F024 | `tests/unit/test_script_fragment_join.py::test_dd_notation_fragments_join` | script joining | observed; unclassified | script fragment join |
| F025 | `tests/unit/test_synth_table_e2e.py::test_lattice_e2e_single_table_conserves` | table end-to-end | pre-existing baseline; isolated | synthetic table E2E |
| F026 | `tests/unit/test_synth_table_e2e.py::test_synth_render_pin_kinds_match[synth_lattice_three_col]` | table render pin | pre-existing baseline; isolated | synthetic table E2E |
| F027 | `tests/unit/test_table_b_transcribed.py::test_table_b_matches_transcription` | table transcription | observed; unclassified | Table B transcription |
| F028 | `tests/unit/test_table_c_transcribed.py::test_table_c_matches_transcription` | table transcription | observed; unclassified | Table C transcription |
| F029 | `tests/unit/test_table_contract.py::test_all_fixture_tables_validate` | table contract | pre-existing baseline; isolated | table contract |
| F030 | `tests/unit/test_table_ledger.py::test_fold_audit_present_and_clean_on_synth_lattice` | table accounting | pre-existing baseline; isolated | table ledger |
| F031 | `tests/unit/test_table_typing.py::test_a2_p3_inferred_grid_shape` | inferred grid | pre-existing baseline; isolated | table typing |
| F032 | `tests/unit/test_table_verify.py::test_ee_and_ff_pass_every_check` | table verification | observed; unclassified | table verification |
| F033 | `tests/unit/test_table_verify.py::test_dd_ink_holds_but_emit_split_convicted` | table verification | observed; unclassified | table verification |
| F034 | `tests/unit/test_table_verify.py::test_gg_figure_art_passes_caption_flagged` | figure/table verification | observed; unclassified | table verification |
| F035 | `tests/unit/test_table_verify.py::test_report_counts_present` | verification reporting | observed; unclassified | table verification |
| F036 | `tests/unit/test_table_x_equations.py::test_table_x_equations_conserve_ink` | table equations | observed; unclassified | Table X equations |
| F037 | `tests/unit/test_table_x_equations.py::test_table_x_energy_row_pools_fractions` | table fractions | observed; unclassified | Table X equations |
| F038 | `tests/unit/test_table_x_equations.py::test_table_x_relativity_row_pools_fractions` | table fractions | observed; unclassified | Table X equations |

## Cluster Summary

| Cluster | Entries | Current interpretation | Recommended feedback command |
| --- | ---: | --- | --- |
| Table extraction, topology, transcription, and verification | 17 | Source-fidelity risk; root causes span detection, folding, topology, emission, and verification | `uv run --frozen pytest -q --tb=short -p no:cacheprovider tests/unit/test_a1_p1_regression.py tests/unit/test_a2_transcribed.py tests/unit/test_table_b_transcribed.py tests/unit/test_table_c_transcribed.py tests/unit/test_frame_fence.py tests/unit/test_lattice_subdivide.py tests/unit/test_synth_table_e2e.py tests/unit/test_table_contract.py tests/unit/test_table_ledger.py tests/unit/test_table_typing.py tests/unit/test_table_verify.py tests/unit/test_table_x_equations.py` |
| Math assembly and table-cell equations | 12 | P1 risk; likely geometry, ownership, or duplicate reconstruction defects | `uv run --frozen pytest -q --tb=short -p no:cacheprovider tests/unit/test_merged_assembly.py tests/unit/test_script_fragment_join.py tests/unit/test_page_data_exact.py` |
| Figure and page layout | 4 | Separate ownership/layout investigation; not automatically a table or math defect | `uv run --frozen pytest -q --tb=short -p no:cacheprovider tests/unit/test_figure_conditions.py tests/unit/test_page_layout.py` |
| Render pins | 2 | Behavior drift evidence only; pins are not source truth | `uv run --frozen pytest -q --tb=short -p no:cacheprovider tests/unit/test_render_pins.py` |
| Total | 38 | Full-suite baseline | Use focused commands above; reserve the full suite for phase checkpoints |

## Phase 0.1 Issue Entries

| ID | Review source | Disposition | Status | Evidence |
| --- | --- | --- | --- | --- |
| C001-C006 | `review_112826_const_issues.md` items 1-6 | adaptive table candidate/frame/coverage/padding evidence | open | `pdf-extraction-constants-audit.md` |
| C007-C008 | items 7-8 | adaptive normalized geometry; no fabricated page scale | partially implemented | `PageLayout.geometry_status`; 23 focused tests pass |
| C009-C015 | items 9-15 | adaptive furniture/rail/census/plot/figure/art evidence | open | `pdf-extraction-constants-audit.md` |
| C016-C018 | items 16-18 | adaptive/local calibration; bounded marker fallback | open | `pdf-extraction-constants-audit.md` |
| C019-C022 | items 19-22 | adaptive math admission/grouping/stack evidence | open | `pdf-extraction-constants-audit.md` |
| C023-C024 | items 23-24 | adaptive OCR and visual-content evidence | open | `pdf-extraction-constants-audit.md` |
| C025-C027 | items 25-27 | adaptive matrixed/row/column evidence | open | `pdf-extraction-constants-audit.md` |
| C028-C029 | items 28-29 | adaptive cross-page geometry and bounded calibration fallback | open | `pdf-extraction-constants-audit.md` |
| C030 | item 30 | adaptive/defer semantic profile ratios | blocked/deferred | Representative corpus required |

## Feedback Policy

- Do not rerun the full suite after every change.
- Run the smallest ledger command covering the edited subsystem.
- Run the combined focused integrity suite after table/math contract changes.
- Run the full suite only at Phase 0, after each phase exit gate, and during final qualification.
- Update each entry with `fixed`, `regressed`, `pre-existing`, `environment`, `fixture`, or `blocked` only after evidence supports that status.
- Do not regenerate render pins to make `F022` or `F023` pass without independent source evidence.
- Do not mark a table or equation failure fixed solely because its assertion passes; record source-structure and provenance evidence.

## Open Blockers

- The historical 18-page comparison PDF is unavailable, so its visual-fidelity gate remains blocked.
- The current full-suite failures have not yet been compared against the merge base in an isolated revision.
- Native merge observations are incomplete; inferred merges must remain explicitly inferred or unresolved.
- Real parser-generated math-node provenance and complete token accounting remain unverified.
- Phase 4 remains open: verified source replacements invalidate several merged-assembly selectors, while supported-grammar behavior passes controlled tests; advanced glyphs now fail closed as unsupported.
- Phase 6 full-suite checkpoint: `40 failed, 1606 passed, 15 skipped, 12 deselected, 14 warnings` in approximately 192 seconds. Failures remain concentrated in the previously recorded table, figure, math, layout, render-pin, and verification clusters; no new failure classification is claimed from the aggregate run alone.
- Phase 6 source artifact: user supplied `tests/unit/fixtures/pdfs/AP_Physics_1_Review2.pdf`, verified as 18 pages with SHA-256 `a5499f0552217eba31e9182d59173cde0215895374d536bf65cee3ec6e053102`. Existing historical comparison artifacts are preserved; new production comparison output will use temporary or new evidence paths.
- Phase 6 qualification report: `docs/reviews/pdf-extraction-fidelity-verification.md`; final verdict remains `NOT READY`.
- Phase 6 determinism: initial repeated-run mismatch was traced to unscoped furniture cache state in `verification.dual_emit.run_pipeline_pages`; runner now clears/scopes the cache by document path and the regression passes.
- Phase 6 source comparison: 18/18 pages produced output from the supplied source; semantic comparison reports 17 discrepancies, visual status remains blocked.

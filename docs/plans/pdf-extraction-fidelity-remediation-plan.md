# PDF Extraction Fidelity Remediation Plan

## Purpose

This plan executes the requirements in `docs/reveiw_112826_v1.md` against the current branch `feat/pdf-extraction-integrity-reconstruction`. The objective is not merely to reduce test failures. The objective is to make the canonical document an auditable representation of the source PDF, with explicit uncertainty whenever the source evidence is insufficient.

The existing PyMuPDF extraction path remains the only canonical extraction path. The remediation will extend its contracts at existing boundaries instead of creating a parallel parser, table pipeline, or document model.

## Current Baseline

- Branch: `feat/pdf-extraction-integrity-reconstruction`.
- Current revision: `aaffae131ee97fffa38949e55674bced17d423b8`.
- Merge base with `main`: `b204d4150a3d8c15c3e46b65f4c58e0b06a91209`.
- Working tree: one user-supplied untracked review file, `docs/reveiw_112826_v1.md`; no implementation edits are part of this plan change.
- Environment: Python 3.13.15, PyMuPDF 1.28.2, pytest 9.1.1, locked dependencies through `uv.lock`.
- Recorded full suite: 1,591 passed, 38 failed, 15 skipped, 12 deselected.
- Reproduced full suite: 1,591 passed, 38 failed, 15 skipped, 12 deselected; runtime approximately 161 seconds.
- Focused integrity suite: 60 passed.
- Available source evidence: repository PDF fixtures, synthetic PDFs, hand-transcribed A2 table expectations, and render pins.
- Missing source evidence: the original 18-page PDF used by the historical AP comparison; render pins are behavior snapshots, not source truth.
- Readiness: `NOT READY` until the unresolved table/math failures and source-fidelity gates are addressed or explicitly blocked.

The current production path is:

```text
PDF page
  -> capture_page()
  -> segment_page()
  -> detect_page()
  -> resolve_page()
  -> verify_layout()
  -> emit_nodes()
  -> canonical assembly and persistence
  -> completeness verification
```

The most important confirmed architectural limitations are:

- `_attach_table_topologies()` is called at the end of `resolve_page()`, but it adapts legacy grids and stores topology as metadata while emission still constructs cells from legacy fields.
- Native `RawTableCell` observations are not the direct input to the topology adapter, so physical source identity and geometry are not fully preserved in the authoritative table representation.
- Parser-created `MathNode` objects generally do not populate token indexes, source references, bounding boxes, or inferred/observed classification.
- `_equation_latex()` and `_math_reconstruction_metadata()` reconstruct the same expression independently, and they do not always prepare the same span stream.
- Table-cell math does not consistently retain the complete math reconstruction result.
- The 38 failures cluster around table reconstruction, merged math assembly, figures/layout, render pins, and table verification. Their branch causality must be established against the merge base before final classification.

## Governing Rules

1. The original PDF or an independently trustworthy source artifact is authoritative.
2. No nonempty text, AST, table schema, serialization, or render pin is treated as proof of fidelity by itself.
3. Every source element receives an explicit disposition: represented, transformed, excluded, unsupported, failed, unresolved, or not applicable.
4. Physical table observations and inferred logical merges remain distinguishable.
5. Source-grid coordinates and emitted-grid coordinates are never mixed implicitly.
6. A non-null math AST is not success unless token accounting, provenance, and structural validation pass.
7. Unsupported or ambiguous structures remain visible as diagnostics and preserved fallback content where available.
8. Existing assertions and fixtures are not weakened or regenerated to hide defects.
9. Each phase must leave focused evidence, a test result, and a documented exit-gate decision.
10. Visual fidelity is claimed only for source PDFs that are actually available for comparison.

## Deliverables

The remediation produces or updates these artifacts:

- `docs/reviews/pdf-extraction-adversarial-findings.md`: stable findings with severity, evidence, root cause, branch status, remediation, and regression coverage.
- `docs/reviews/pdf-extraction-pipeline-data-flow.md`: current and corrected data-flow, ownership, provenance, coordinate, and failure contracts.
- `docs/plans/pdf-extraction-fidelity-remediation-plan.md`: this execution plan and phase decisions.
- `docs/reviews/pdf-extraction-fidelity-verification.md`: final revision, environment, commands, baseline/final comparison, source artifacts, fidelity evidence, blockers, and acceptance gates.
- `verification/fixtures/phase4/`: immutable baseline, focused results, source inventory, comparison results, failure-injection results, determinism results, and benchmark evidence. New results use new filenames rather than overwriting prior evidence.
- `docs/learning_platform_Arch_Eng_Recommendations.md`: open recommendations remain recorded until implementation evidence and documentation support marking them implemented.

## Phase 0: Reproduction and Evidence

### Objective

Establish a trustworthy baseline and classify every known issue before changing the implementation.

### Findings addressed

- Historical test results were recorded but required current reproduction.
- Branch-introduced versus pre-existing defects were not independently separated.
- The historical 18-page source PDF is unavailable.
- Existing tests mix standalone model contracts with direct and partial production-path tests.

### Files and artifacts

- `docs/reveiw_112826_v1.md`
- `docs/review_112826.md`
- `docs/plans/pdf-extraction-integrity-and-reconstruction-report.md`
- `tests/unit/fixtures/pdfs/README.md`
- `tests/unit/fixtures/pdfs/`
- `tests/unit/fixtures/render_pins/`
- `verification/fixtures/ap_physics_1_review/`
- `verification/fixtures/phase4/`
- `pyproject.toml`
- `uv.lock`
- `docs/reviews/pdf-extraction-adversarial-findings.md`

### Implementation and investigation tasks

1. Record branch, revision, merge base, worktree, environment, dependency lock identity, and test configuration.
2. Run the full configured suite with cache and bytecode side effects disabled.
3. Run focused table, math, extraction, completeness, topology, figure/layout, and verification clusters.
4. Run the relevant tests against the merge base using the same dependency environment and command configuration, without overwriting current worktree changes.
5. Build a test-node comparison that classifies each failure as branch-introduced, pre-existing, environment/dependency, test defect, fixture defect, newly exposed, or unresolved.
6. Inventory every repository PDF, expected transcription, render pin, and historical comparison artifact.
7. Verify whether the original 18-page PDF exists in the accessible project scope. If absent, record its exact missing identity and block claims that require it.
8. Trace each failing test to the production stage that owns the failure rather than assigning the failure to the nearest changed file.
9. Write the initial adversarial findings report before implementation changes.

### Dependencies

None. This phase is the prerequisite for all implementation phases.

### Risks

- Merge-base execution may be affected by current dependency or external model availability.
- Replacement-source fixtures may be structurally similar but not byte-equivalent to historical inputs.
- Render pins may identify drift without establishing which output is correct.

### Tests and evidence

```bash
PYTHONDONTWRITEBYTECODE=1 uv run --frozen pytest -q --tb=no -p no:cacheprovider
PYTHONDONTWRITEBYTECODE=1 uv run --frozen pytest --collect-only -q -p no:cacheprovider
PYTHONDONTWRITEBYTECODE=1 uv run --frozen pytest -q --tb=line -p no:cacheprovider tests/unit/test_document_extraction.py tests/unit/test_extraction_resource_limits.py tests/unit/test_completeness.py tests/unit/test_table_topology.py tests/unit/test_math_helper.py
```

The merge-base comparison must use an isolated checkout or equivalent read-only revision execution and must not overwrite user changes.

### Acceptance criteria

- Current full-suite and focused results are reproducible.
- Every recorded failure has a preliminary classification and evidence reference.
- The available source/reference corpus is enumerated.
- Missing source artifacts and resulting blocked claims are explicit.
- No implementation change is made based solely on a test expectation.

### Exit gate

Every known issue is classified as confirmed, not reproduced, partially confirmed, or blocked, with branch status and evidence recorded. Phase 1 does not begin until this report exists.

## Phase 0.1: Constants and Overfitting Audit

### Objective

Inventory and classify the page-specific constants and default assumptions identified in `docs/review_112826_const_issues.md` before changing table topology or downstream reconstruction. This phase establishes which heuristics are evidence-backed, which are safe bounded fallbacks, which must become adaptive, and which remain blocked until representative source fixtures exist.

This is an audit and contract phase first. It must not replace 30 heuristics with an untested generic classifier or remove a threshold without an equivalent source-evidence rule.

### Findings addressed

- Table detection assumes strictly ruled tables and uses fixed frame, prose, coverage, padding, and page-span thresholds.
- Geometry decisions use `page.rect`, Letter/A4-derived scales, and invented degenerate-page dimensions without consistently carrying normalized page geometry.
- Furniture, rails, and census roles assume fixed page positions, page dimensions, and short labels.
- Plot, figure, art, and panel decisions rely on fixed size, aspect-ratio, overlap, and area thresholds.
- Gap, font-size, row, column, and matrixed-group calibration assumes fixed sample counts, cluster counts, and page-relative ratios.
- Math tracking and equation grouping use fixed symbol inventories, atom lengths, line counts, width shares, and stacked-expression length limits.
- OCR uses fixed render scale and confidence cutoffs independent of source and model evidence.

### Architectural boundary

The audit boundary is `profile.py` and its direct consumers in `tables.py`, `detect.py`, `segment.py`, `resolve.py`, `markers.py`, and `ocr_provider.py`. The output is a typed calibration/evidence contract consumed by existing stages. It is not a second detection pipeline. Geometry-sensitive consumers must receive normalized page geometry and must be able to report unavailable or ambiguous calibration instead of using a fabricated scale.

### Files and artifacts

- `docs/review_112826_const_issues.md`
- `src/learning_platform/pipeline/document/profile.py`
- `src/learning_platform/pipeline/document/tables.py`
- `src/learning_platform/pipeline/document/detect.py`
- `src/learning_platform/pipeline/document/segment.py`
- `src/learning_platform/pipeline/document/resolve.py`
- `src/learning_platform/pipeline/document/markers.py`
- `src/learning_platform/pipeline/document/ocr_provider.py`
- `src/learning_platform/pipeline/document/extraction/models.py`
- Existing geometry, table, figure, math, OCR, and calibration tests.
- `test_ledger.md`
- New `verification/fixtures/phase4/` constants-audit evidence.

### Implementation and investigation tasks

1. Create a machine-readable inventory of all 30 reviewed issues with constant names, call sites, current fallback behavior, source evidence required, and proposed disposition.
2. Trace every listed constant to all consumers; identify duplicated inline thresholds and constants that have already been centralized but retain semantic assumptions.
3. Classify each item as `retain`, `adaptive`, `bounded_fallback`, or `defer` pending representative source fixtures or provider capability.
4. Establish one normalized geometry contract using MediaBox, CropBox, rotation, displayed bounds, and transformation matrices. Geometry consumers must not silently fall back to Letter dimensions when actual geometry is unavailable.
5. Replace the highest-risk table assumptions first: strict ruling as a prerequisite, three-row frame veto, half-page frame veto, prose/short-stub classification, fixed coverage thresholds, and page-relative padding.
6. Define multi-strategy table candidate evidence: ruled lines, partial rules, text alignment, whitespace/column clustering, fills, and geometry. Preserve competing candidates and confidence rather than selecting one strategy from a single threshold.
   - In PyMuPDF 1.28.2, keep `lines_strict` accepted-region behavior authoritative; `text` strategy output is proposal-only until Phase 1 reconciliation proves source ownership.
7. Replace furniture and census fixed-position semantics with repeated-content, local clustering, relative geometry, and document-template evidence. Keep positional ratios only as bounded fallbacks.
8. Replace fixed minimum figure/art size and aspect-ratio rejection with content-aware evidence while preserving explicit small/ambiguous candidates.
9. Make gap, font-size, row, and column calibration sample-size-aware and region-local, with explicit uncalibrated outcomes.
10. Replace math signal cutoffs with Unicode category, font, baseline, script, spatial, and grammar evidence. Preserve long or uncommon expressions for downstream reconstruction.
11. Make OCR scale and confidence decisions source/model-aware and retain low-confidence observations as uncertain evidence instead of dropping them.
12. Add adversarial synthetic PDFs and unit fixtures for landscape, rotated, cropped, mixed-size, borderless, shaded, full-page, sparse, multi-column, small-figure, long-label, long-equation, and low-confidence OCR cases.
13. Record performance and false-positive/false-negative observations before changing broad heuristics.

### Dependencies

- Phase 0 baseline and failure ledger.
- Existing `PageGeometry` and immutable extraction evidence.
- Source/reference fixture inventory.

### Risks

- Removing a threshold can increase false table, figure, or equation candidates and destabilize downstream ownership.
- Adaptive calibration can become another implicit overfit if it is not backed by explicit evidence and confidence.
- The available repository corpus may not cover right rails, mixed orientations, borderless tables, or shaded tables.
- OCR model availability can make validation environment-dependent.

### Tests and evidence

- Existing geometry tests: `tests/unit/test_page_geometry.py`, `tests/unit/test_page_layout.py`, and related real-geometry tests.
- Existing table tests: `tests/unit/test_table_regions.py`, `tests/unit/test_table_typing.py`, `tests/unit/test_table_contract.py`, and `tests/unit/test_synth_table_e2e.py`.
- Existing math tests: `tests/unit/test_math_helper.py`, `tests/unit/test_merged_assembly.py`, and `tests/unit/test_script_fragment_join.py`.
- Existing OCR and figure tests: `tests/unit/test_figure_conditions.py` and OCR provider tests where present.
- New constants audit inventory and adversarial fixture results under `verification/fixtures/phase4/`.
- Focused commands only; the full suite is reserved for the Phase 0.1 exit checkpoint.

### Acceptance criteria

- All 30 reviewed issues have a disposition, consumer list, evidence requirement, and test strategy.
- Every geometry consumer has a documented coordinate system and unavailable-geometry behavior.
- No table detector requires strict ruling as the only supported source of table evidence.
- No row count, page span, prose length, coverage, or padding threshold independently determines table/frame classification.
- Fixed page-position semantics are no longer treated as universal document roles.
- Long/uncommon math and small/irregular visual content are not silently excluded solely because they exceed a fixed length or size assumption.
- Fallback constants, where retained, are explicitly bounded and observable in diagnostics.

### Exit gate

The constants audit and evidence contract are documented, the highest-risk overfitting assumptions have focused regression coverage, and Phase 1 can consume normalized geometry and table-candidate evidence without relying on unexamined page-specific defaults. If representative fixtures are missing, the affected generalization remains explicitly `defer`/`BLOCKED`, not marked complete.

## Phase 1: Source-Backed Table Topology

### Objective

Make one validated topology representation authoritative at the boundary where table reconstruction is complete enough for downstream consumers, while retaining compatibility projections during migration.

### Findings addressed

- Topology is currently a validated projection over legacy grids.
- Native physical cell observations are not connected to topology construction.
- Lattice, matrixed, inferred-grid, and row-only paths do not share one source-backed lifecycle.
- Direct or early callers can bypass topology attachment.

### Architectural boundary

The authoritative construction point is the end of `resolve_page()`, after table folding and span proposals have completed, but before `verify_layout()` and `emit_nodes()` consume the layout. The topology builder must receive the immutable native table observation when available plus the resolved compatibility proposals. It must not infer a native merge from `None` geometry or missing cells alone.

### Files affected

- `src/learning_platform/pipeline/document/extraction/models.py`
- `src/learning_platform/pipeline/document/extraction/capture.py`
- `src/learning_platform/pipeline/document/models.py`
- `src/learning_platform/pipeline/document/segment.py`
- `src/learning_platform/pipeline/document/tables.py`
- `src/learning_platform/pipeline/document/table_builder.py`
- `src/learning_platform/pipeline/document/resolve.py`
- `src/learning_platform/pipeline/document/table_topology.py`
- `src/learning_platform/pipeline/document/runner.py`
- `src/learning_platform/pipeline/document/structure.py`
- `tests/unit/test_table_topology.py`
- `tests/unit/test_table_contract.py`
- `tests/unit/test_table_regions.py`
- `tests/unit/test_table_typing.py`
- `tests/unit/test_table_ledger.py`
- New production-path table topology tests where existing coverage cannot express the lifecycle.

### Implementation tasks

1. Define the table observation handoff: source table identity, physical row/column coordinates, cell status, geometry, text, and source references.
2. Preserve physical cells even when geometry is missing, extraction failed, or text is empty.
3. Adapt lattice, matrixed/inferred-grid, and row-only outputs into the common topology contract.
4. Keep inferred merge proposals separate from source-observed merge facts and attach method/evidence/confidence.
5. Represent ambiguous boundaries and insufficient merge evidence as uncertain or unresolved, not as asserted merges.
6. Validate dimensions, ownership, bounds, spans, merge-origin/continuation consistency, duplicate ownership, and source-observation retention before emission.
7. Ensure all eligible table blocks receive topology or an explicit diagnosed absence.
8. Ensure topology survives copying, normalization, header/title shell splitting, serialization, and reload.
9. Make bypass paths either call the authoritative lifecycle or explicitly declare that they expose pre-resolution layouts and cannot claim final topology.
10. Add a source-reference link from topology physical cells to immutable `RawTableCell` evidence where available.

### Dependencies

- Phase 0 source and failure classification.
- Existing immutable extraction and completeness models.

### Risks

- Existing table builders encode useful ownership rules that may be accidentally replaced.
- Native provider merge metadata may be unavailable; the implementation must not fabricate it.
- Header/title splitting can change coordinates and create a second topology if not remapped explicitly.

### Tests

- Production PDF path creates topology for every eligible lattice, matrixed, inferred-grid, and row-only table.
- Physical empty, missing, unresolved, extraction-failed, and merged-continuation states remain distinct.
- Horizontal, vertical, combined, adjacent, sparse, irregular, multi-level, repeated-text, and ambiguous tables validate correctly.
- Geometry-conflict cases remain uncertain rather than falsely merged.
- Topology survives `resolve_page()`, `verify_layout()`, emission, serialization, and canonical reload.
- Existing table ledger and ownership tests remain unchanged and pass.

### Acceptance criteria

- Topology is built from source observations plus explicit reconstruction proposals.
- No logical cell overlaps another logical cell.
- Every covered coordinate has one owner or an explicit unresolved state.
- Every physical observation has a disposition.
- Emission receives the same validated topology that verification sees.

### Exit gate

The real production PDF path produces and validates one source-backed topology for all supported table classes. Compatibility fields may remain, but they no longer define a competing table structure.

## Phase 2: Table Emission Fidelity

### Objective

Make canonical table rows and cells consume the validated topology without coordinate drift, header shifting, or silent empty-cell loss.

Current implementation note: `_table_node()` and topology-backed `_lined_field_group_node()` now have an explicit source-grid-to-canonical projection. They preserve empty header columns, translate header/body rows, derive spans from logical topology cells, omit covered logical coordinates, and record source coordinates/provenance on emitted cells. Title/header shell splitting remaps topology rows while retaining original source-row metadata. Broader topology-backed fixture reconciliation and complete native authority remain open.

### Findings addressed

- Header promotion can mix source-row and body-row indexes.
- Empty header filtering can shift columns.
- Span and covered-cell maps may use incompatible coordinate systems.
- Lattice and matrixed emission paths can reconstruct different structures.

### Architectural boundary

`emit.py` is the projection boundary. It must consume normalized source-grid topology and explicitly convert it to canonical emitted coordinates. `_table_node()` and `_lined_field_group_node()` may retain compatibility fields as inputs during migration, but their emitted cells and spans must be derived from the same validated topology.

### Files affected

- `src/learning_platform/pipeline/document/emit.py`
- `src/learning_platform/pipeline/document/structure.py`
- `src/learning_platform/pipeline/document/resolve.py`
- `src/learning_platform/pipeline/document/table_topology.py`
- `src/learning_platform/pipeline/document/tables.py`
- `src/learning_platform/pipeline/document/table_builder.py`
- `tests/unit/test_a1_p1_regression.py`
- `tests/unit/test_a2_transcribed.py`
- `tests/unit/test_table_b_transcribed.py`
- `tests/unit/test_table_c_transcribed.py`
- `tests/unit/test_page_data_exact.py`
- `tests/unit/test_frame_fence.py`
- `tests/unit/test_synth_table_e2e.py`
- New exact coordinate-contract tests.

### Implementation tasks

1. Define named source-grid, header-inclusive, body, and canonical emitted coordinate types or conversion helpers.
2. Keep header promotion as a coordinate transform; never restart body indexing without translating topology coordinates.
3. Preserve empty first, intermediate, and final headers based on cell existence/state rather than text truthiness.
4. Emit merged origins and continuations according to topology ownership.
5. Preserve source row/column coordinates and transformation metadata in canonical provenance.
6. Apply rowspans and colspans exactly once.
7. Ensure title/header shell splitting remaps the topology rather than rebuilding it from emitted text.
8. Route lattice, matrixed, inferred-grid, and row-only table emissions through the same contract with explicit type-specific validation where their source semantics differ.
9. Add source-to-canonical table comparison helpers for row/column counts, cells, spans, merges, text, ordering, and geometry.

### Dependencies

- Phase 1 authoritative topology.
- Hand-transcribed repository fixtures and synthetic geometry fixtures.

### Risks

- Existing expected outputs may encode accidental behavior rather than source truth.
- Some table fixtures contain artwork or geometry that cannot be represented as text cells.
- A canonical representation may need an explicit unresolved cell rather than a guessed value.

### Tests

- Header promotion with header spans and body rowspans.
- Merges beginning in headers and bodies.
- Empty and whitespace-only header cells.
- Multiple body rows with merged cells.
- Exact emitted positions and spans for synthetic tables.
- A2/B/C transcription tests and source geometry checks.
- Table contract, ledger, verification, and render-pin tests without regenerating pins.

### Acceptance criteria

- Source columns never shift because a header is empty.
- Row and column spans refer to the correct source and canonical cells.
- Logical and physical cell counts and dispositions are reported.
- All supported table emission paths consume one validated topology.
- No table failure is converted into a successful empty or structurally incomplete node.

### Exit gate

Available source-grounded table fixtures match canonical structure, cell placement, text, spans, merge relationships, and reading order. Any source limitation is explicit in the emitted diagnostics and the findings report.

## Phase 3: Mathematical Provenance and Token Accounting

### Objective

Make mathematical reconstruction auditable from source spans through tokens, AST nodes, LaTeX, canonical metadata, and fallback diagnostics.

### Findings addressed

- Real parser-created nodes lack complete provenance.
- Token transformations and duplicate suppression are not fully ledgered.
- Token ownership does not prove complete coverage.
- Synthetic spans and drawn bars lack explicit reconstruction disposition.
- Table-cell math lacks consistent reconstruction metadata.

### Architectural boundary

The reconstruction operation owns span preparation, tokenization, parser invocation, status derivation, AST provenance, token accounting, LaTeX rendering, and diagnostics. Emission requests one result and projects its fields; it does not independently reconstruct the same expression for display and metadata.

### Files affected

- `src/learning_platform/pipeline/document/math_helper.py`
- `src/learning_platform/pipeline/document/math_reconstruction.py`
- `src/learning_platform/pipeline/document/emit.py`
- `src/learning_platform/pipeline/document/detect.py`
- `src/learning_platform/pipeline/document/resolve.py`
- `src/learning_platform/pipeline/document/models.py`
- `src/learning_platform/pipeline/document/completeness.py`
- `tests/unit/test_math_helper.py`
- `tests/unit/test_merged_assembly.py`
- `tests/unit/test_script_fragment_join.py`
- `tests/unit/test_table_x_equations.py`
- `tests/unit/test_page_data_exact.py`
- New parser-generated provenance and accounting tests.

### Implementation tasks

1. Define a prepared-expression input and one `MathReconstructionResult` per reconstruction attempt.
2. Record split, fusion, normalization, deduplication, synthetic-token, whitespace, and drawn-bar lineage.
3. Populate every parser-created node with token indexes, source-reference unions, bounding-box unions where supported, and inference classification.
4. Assign stable node paths or IDs for token ownership.
5. Derive and validate the accounting partition: represented tokens plus explicit exclusions plus unresolved tokens equals input tokens.
6. Detect duplicate ownership, invalid references, unsupported token types, missing operators/operands, unattached scripts, incomplete fractions, unmatched delimiters, and ambiguous binding.
7. Distinguish native, transformed, inherited, synthetic, OCR, excluded, and unresolved provenance.
8. Integrate the complete result into standalone equations, inline math, lattice table cells, and matrixed/lined table cells.
9. Make fallback text carry an explicit status and diagnostics rather than appearing as successful reconstruction.
10. Preserve deterministic serialization and round-trip behavior.

### Dependencies

- Phase 0 parser and failure evidence.
- Existing source references and transformation records.
- Phase 1/2 table coordinates for table-cell equation ownership.

### Risks

- Parser internals use local mutable state that may not map cleanly to stable node ownership.
- Existing compatibility LaTeX behavior must remain stable while structural status becomes stricter.
- Some geometry-derived structure is inferred and must not be labeled as directly observed.

### Tests

- Real tokenizer/parser output for identifiers, numbers, operators, scripts, fractions, radicals, delimiters, nested expressions, vectors, cancellation, and multi-line expressions.
- Parser-generated nodes contain valid token ownership and source provenance.
- Parent provenance is consistent with child provenance.
- Every token has one explicit disposition.
- Synthetic tokens, duplicate tokens, whitespace, markers, and drawn bars are visible in accounting.
- Unsupported and ambiguous constructs do not receive `reconstructed` status.
- Table-cell math contains the same result fields as block and inline math.
- Repeated reconstruction produces identical serialized evidence.

### Acceptance criteria

- No source token silently disappears.
- No token has duplicate ownership.
- Every source-derived AST node is traceable to supporting tokens and source references where available.
- LaTeX, AST metadata, accounting, and diagnostics come from one result.
- Unsupported and failed reconstruction remains visible downstream.

### Exit gate

Every input token in the supported reconstruction scope has a validated disposition, and real parser output carries auditable node-level provenance. Expressions outside the supported grammar are explicitly unresolved or unsupported.

## Phase 4: Mathematical Reconstruction Fidelity

### Objective

Correct structural binding and canonical math rendering for supported constructs, while making unsupported or ambiguous constructs fail closed.

Current investigation note: the merged-assembly cluster mixes source-selector failures exposed by the verified AP fixture replacements with source-sensitive fraction/script output. Controlled geometry tests pass, and explicitly unsupported advanced glyphs now fail closed. Phase 4 must not broaden selector assumptions or rewrite expected output; it will repair grammar only where source spans and geometry evidence are present, retaining missing-source cases as explicit fixture limitations.

### Findings addressed

- Parser behavior must be audited beyond provenance.
- Operator precedence, associativity, unary/binary distinction, script attachment, fractions, radicals, grouping, and layout-derived relationships require source-grounded validation.
- LaTeX and metadata currently have duplicate reconstruction paths.
- Advanced constructs are not currently structurally supported.

### Files affected

- `src/learning_platform/pipeline/document/math_helper.py`
- `src/learning_platform/pipeline/document/math_reconstruction.py`
- `src/learning_platform/pipeline/document/emit.py`
- `src/learning_platform/pipeline/document/detect.py`
- `src/learning_platform/pipeline/document/resolve.py`
- `tests/unit/test_math_helper.py`
- `tests/unit/test_merged_assembly.py`
- `tests/unit/test_table_x_equations.py`
- `tests/unit/test_fixture_prose_math.py`
- `tests/unit/test_table_math_ownership.py`
- New source-grounded equation fixtures where originals are available.

### Implementation tasks

1. Use the Phase 3 reconstruction result as the only authority for equation LaTeX and metadata.
2. Verify and correct precedence, associativity, unary operators, implicit multiplication, script clusters, nested fractions, radicals, limits, and delimiters for supported constructs.
3. Preserve layout evidence for stacked, aligned, and multi-line expressions.
4. Make matrices, determinants, integrals, summations, piecewise expressions, systems, and numbering either structurally supported with tests or explicitly unsupported/unresolved.
5. Keep `MathNode.to_latex()` and compatibility wrappers aligned with the authoritative result.
6. Prevent admission trials from polluting final diagnostics when a later authoritative attempt succeeds.
7. Ensure presentation runs consume reconstructed structure rather than independently assigning mathematical relationships.

### Dependencies

- Phase 3 provenance and accounting.
- Source-grounded equation fixtures or explicit blocked status.

### Risks

- Geometry-only evidence may support more than one mathematical interpretation.
- Improving structure can expose previously hidden token or fixture defects.
- Advanced constructs may require a new explicit representation; they must not be smuggled into the existing grammar as atoms.

### Tests

- Operator precedence and associativity.
- Unary and binary operators.
- Superscript/subscript and combined scripts.
- Fractions, nested fractions, radicals and root indices where supported.
- Delimiter nesting, function application, implicit multiplication, and equation alignment.
- Structural comparisons that distinguish mathematically different but textually similar outputs.
- Negative tests for unsupported and ambiguous constructs.

### Acceptance criteria

- Supported equations preserve symbol identity, order, operator structure, grouping, scripts, fractions, radicals, and alignment.
- Displayed LaTeX and reconstruction metadata cannot disagree.
- Ambiguous cases retain source text and diagnostics without a confident invented AST.
- Advanced construct claims are limited to constructs with source-grounded tests.

### Exit gate

Source-grounded equation fixtures preserve mathematical meaning and structure for the declared supported grammar. Unsupported grammar remains explicit and does not count as successful reconstruction.

## Phase 5: End-to-End Canonical Fidelity

### Objective

Prove that the integrated extraction, table, math, layout, completeness, serialization, and downstream rendering path preserves available source documents.

Current implementation note: the existing verification harness provides independent page checks and scorecards, but Phase 5 requires a deterministic document-level report that keeps semantic/source comparison separate from visual comparison and classifies discrepancies by pipeline stage. The new comparison layer will consume production-emitted page nodes plus native PyMuPDF observations and will never manufacture expected output from the implementation.

### Findings addressed

- Existing tests frequently stop at direct segment/detect/resolve/emit calls.
- Aggregate counts and render pins do not prove source fidelity.
- The pipeline needs repeatable page, table, equation, and general-content comparisons.

### Architectural boundary

The comparison harness sits outside production reconstruction and consumes immutable source observations plus canonical output. It must classify defects as extraction, reconstruction, serialization, rendering, or comparison limitations without altering the source or manufacturing expected output from the implementation.

### Files affected

- `src/learning_platform/pipeline/document/runner.py`
- `src/learning_platform/pipeline/document/structure.py`
- `src/learning_platform/pipeline/document/completeness.py`
- Existing verification modules under `src/learning_platform/verification/`
- Existing fixture tests and source PDFs.
- `docs/reviews/pdf-extraction-pipeline-data-flow.md`
- New comparison helpers/tests in the established verification package.

### Implementation tasks

1. Run the complete production path from PDF ingestion through canonical attachment for available fixtures.
2. Compare page count, ordering, boundaries, text, reading order, and relevant geometry.
3. Compare tables by boundaries, dimensions, physical/logical cells, text, headers, spans, merges, ordering, and geometry.
4. Compare equations by location, token coverage, structure, LaTeX, and layout relationships.
5. Compare general content for loss, duplication, reordering, misclassification, and unexpected transformations.
6. Render source and canonical output where the supported renderer and original PDF are both available.
7. Keep visual and semantic comparison results separate.
8. Record missing-source and provider limitations as blocked gates rather than inferred passes.
9. Add end-to-end synthetic PDFs with known geometry for cases that cannot rely on unavailable external originals.

### Dependencies

- Phases 1 through 4.
- Available original PDFs or trustworthy hand-authored source expectations.

### Risks

- Synthetic PDFs prove controlled behavior but not broad real-world corpus fidelity.
- Vector artwork and scanned pages may require OCR or image-region evidence that is unavailable in the current environment.
- Renderer differences can create visual deltas unrelated to extraction correctness.

### Tests and evidence

- Simple and multi-page text PDFs.
- Merged and multi-level tables, empty cells, irregular geometry.
- Inline, displayed, complex, and mixed text/table/equation PDFs.
- Image-based and unsupported/ambiguous layouts where supported.
- Canonical serialization and reload comparison.
- Source versus rendered output comparison with recorded limitations.

### Acceptance criteria

- Available source fixtures meet documented page, table, math, and content comparison criteria.
- Every discrepancy has a typed stage classification.
- No unexplained loss, duplication, reordering, or structural substitution remains in the supported corpus.
- Missing original sources remain explicitly blocked.

### Exit gate

The available supported fixture corpus passes structural and semantic fidelity checks, and visual checks are complete wherever source PDFs are available. No visual claim is made for the missing 18-page source corpus.

## Phase 6: Full Regression and Qualification

### Objective

Close the remediation with reproducible regression, determinism, failure-injection, resource, and performance evidence.

### Findings addressed

- The current full suite has 38 failures.
- Component performance and memory qualification is absent.
- Failure-injection coverage is incomplete.
- Ruff and mypy have known repository-level limitations that must be separated from changed-code defects.

### Files and artifacts

- All changed implementation and test files from Phases 1 through 5.
- `verification/fixtures/phase4/` with new immutable result files.
- `docs/reviews/pdf-extraction-fidelity-verification.md`.
- `docs/learning_platform_Arch_Eng_Recommendations.md`.

### Implementation tasks

1. Run focused suites after each implementation phase.
2. Run relevant integration suites and the complete configured suite.
3. Compare final test nodes with the Phase 0 baseline and merge-base classification.
4. Run deterministic repeated extraction and compare canonical JSON, archive manifests, source references, topology, math metadata, and completeness IDs.
5. Inject failures at extraction, table, math, serialization, and validation boundaries and verify typed diagnostics.
6. Exercise explicit resource limits for pages, text, images, drawings, table cells, OCR regions, math depth, and any added token/depth budgets.
7. Measure per-stage runtime, parser invocation counts, representative memory usage, and fixture-size behavior.
8. Run Ruff and mypy; classify legacy repository failures separately from changed-code findings.
9. Produce the final verification report and update recommendations only when evidence supports implementation status.

### Dependencies

- Phases 0 through 5.
- Stable test environment and available optional OCR/model assets where required.

### Risks

- Full-suite failures may include unrelated pre-existing defects.
- Performance measurements can be noisy without a controlled environment.
- Passing tests without source comparison still cannot establish fidelity.

### Tests and commands

```bash
PYTHONDONTWRITEBYTECODE=1 uv run --frozen pytest -q --tb=no -p no:cacheprovider
PYTHONDONTWRITEBYTECODE=1 uv run --frozen pytest -q --tb=no -p no:cacheprovider -m integration
PYTHONDONTWRITEBYTECODE=1 uv run --frozen ruff check src tests
PYTHONDONTWRITEBYTECODE=1 uv run --frozen mypy src
PYTHONDONTWRITEBYTECODE=1 uv run --frozen python -m compileall -q src/learning_platform/pipeline/document
git diff --check
```

### Acceptance criteria

- No unresolved P0 or P1 defect remains in the supported scope.
- No unexplained new regression exists relative to the merge base.
- All 38 recorded failures are reproduced and classified, or explicitly marked not reproducible with evidence.
- Determinism, failure-injection, resource-limit, and performance evidence is recorded.
- Source-fidelity claims are limited to available source artifacts.

### Exit gate

The final verdict is `READY` only if all acceptance categories pass and no critical source-fidelity blocker remains. Otherwise the verdict is `NOT READY`, with every blocked gate and residual risk stated explicitly.

## Execution Order and Control Points

The phase order is intentionally unchanged from the review except that the work is split at the actual architecture boundaries:

```mermaid
flowchart TD
    P0[Phase 0: Reproduce and classify] --> P1[Phase 1: Source-backed topology]
    P1 --> P2[Phase 2: Table emission fidelity]
    P2 --> P3[Phase 3: Math provenance and accounting]
    P3 --> P4[Phase 4: Math structural fidelity]
    P4 --> P5[Phase 5: End-to-end canonical fidelity]
    P5 --> P6[Phase 6: Regression and qualification]
    P0 -. missing source PDF .-> B[Blocked visual-fidelity gates]
    P1 -. unresolved native merge evidence .-> U[Explicit uncertain topology]
    P3 -. unsupported grammar .-> S[Preserved fallback and diagnostic]
```

Control rules:

- Phase 0 findings are written before implementation.
- Each phase begins with a short defect/boundary/test statement and ends with files, behavior, results, remaining defects, and an exit-gate decision.
- A failed critical gate stops advancement until the issue is fixed or documented as a blocker.
- Existing failing tests are not converted to passes by changing assertions, regenerating pins, or suppressing diagnostics.
- The missing historical PDF remains a blocked evidence gate unless the user supplies the artifact or an independently trustworthy replacement is identified and verified.

## Initial Phase Decisions

### Phase 0 decision

The current branch baseline is reproducible and the focused integrity contracts pass. The 38 failures are real current behavior, but final branch-introduced classification requires controlled merge-base comparison. The original 18-page source is not available in the repository and therefore cannot support a visual-fidelity claim.

### Phase 1 decision

Proceed from `resolve_page()` as the topology authority. Do not add a call to `_attach_table_topologies()` in an earlier stage. Replace the legacy-grid-only adapter with a source-backed builder that accepts native observations and explicit compatibility proposals.

### Phase 2 decision

Treat `_table_node()` and `_lined_field_group_node()` as coordinate projection boundaries. Introduce explicit coordinate translation before changing header/body behavior. Preserve empty cells by state, never by nonempty text.

### Phase 3 decision

Treat `MathReconstructionResult` as the sole math reconstruction authority. First remove duplicate reconstruction and add accounting/provenance; only then expand or correct grammar behavior.

### Phase 4 decision

Prioritize supported construct correctness and explicit unsupported statuses. Do not add broad advanced grammar until source evidence and a stable ownership contract exist.

### Phase 5 decision

Use repository fixtures and hand-transcribed expectations for independently verifiable structural comparisons. Keep the historical 18-page visual comparison blocked until the source PDF is available.

### Phase 6 decision

Do not declare readiness from the test count alone. The final report must include source evidence, comparison limits, failure classifications, and acceptance status for every category.

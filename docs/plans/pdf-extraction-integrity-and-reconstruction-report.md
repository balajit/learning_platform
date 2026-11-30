# PDF Extraction Integrity and Reconstruction Report

## Executive Summary

The current review-driven implementation increment is present on the isolated branch `feat/pdf-extraction-integrity-reconstruction`. It preserves the existing PyMuPDF extraction architecture and adds source-reference resolution, element-accounting, archive identity checks, a shared table-topology foundation and validator, mathematical reconstruction metadata, resource-limit outcomes, and qualification artifacts.

**Owner decision (2026-11-29):** The user has explicitly approved the 38 failures recorded in `verification/fixtures/phase4/full_suite_after.txt` as known source-code drift. They are accepted baseline exceptions for this work and must not be treated as implementation regressions or as a readiness blocker. This approval does not authorize changing, weakening, skipping, or deleting those tests; it does not automatically extend to other failure snapshots or newly appearing failures. Preserve the original output and classify future test results by test node ID against this approved set.

**Current engineering status: NOT READY for final acceptance.** This is not because of the 38 approved source-drift failures. It is because substantive acceptance gaps remain in table reconstruction authority/fidelity, mathematical structure coverage and integration, universal completeness certification, enforcement of all declared resource limits, and end-to-end qualification evidence. Luna should proceed against the bounded implementation work packages in the handoff section below. Do not close the work based only on the existing focused test results or on the presence of the new models.

The existing 18-page fidelity report is a separate qualification snapshot (40 failures and 17 semantic discrepancies); it must not be merged with the approved 38-failure Phase 4 snapshot. Its source identity, reproducibility, and discrepancy classification require explicit reconciliation before it can support a final fidelity claim.

## Findings Revalidated

- Completeness previously accepted nonempty opaque references. It now parses stable IDs and resolves them against captured evidence.
- Completeness previously used aggregate inventories without cross-layer accounting. It now records deterministic accounting rows and archive identity findings.
- Unsupported coverage was previously treated like a failed source-preservation outcome. It is now recorded as `unsupported` separately.
- Workspace nodes previously looked like missing provenance. They now carry `provenance_status=synthetic`.
- Native PyMuPDF table capture still does not fabricate merge metadata. A `None` geometry remains an observation limitation.
- Lattice and inferred-grid outputs now receive one shared topology projection and validation contract, while compatibility fields remain intact.
- Existing mathematical parsing remains authoritative for compatibility LaTeX, while reconstruction result metadata records structure, source ownership, transformations, and explicit outcomes.
- Resource limits previously had no capture-level contract. Page, text, image, drawing, table-cell, and OCR-region limit fields now produce typed `RESOURCE_LIMIT_EXCEEDED` evidence where configured.

## Architecture and Contract Changes

The implementation is additive. `SourceReference.from_stable_id()` and `DocumentExtraction.reference_index()` establish a strict evidence lookup boundary. `CompletenessReport` schema version 2 includes `accounting` rows with explicit outcomes: represented, transformed, excluded, unsupported, failed, unresolved, and not applicable. `verify_completeness()` accepts an optional `ExtractionArchive` and validates archive evidence, manifest identity, schema, page count, asset digests, node references, and transformation IDs.

`table_topology.py` introduces immutable physical and logical cell records, cell states, merge provenance, deterministic topology serialization, and validation. Legacy lattice and inferred-grid fields remain available and are adapted after resolution so existing consumers continue to receive their prior representation.

`math_reconstruction.py` introduces `MathReconstructionStatus`, `MathReconstructionResult`, deterministic JSON serialization, and a result-producing wrapper around the existing parser. `MathToken` and `MathNode` preserve source references, transformation IDs, token indexes, and child structure. Equation nodes and inline math metadata retain this result without changing the existing LaTeX field.

## P0 Completeness Implementation

Implemented:

- Strict stable-reference parsing with document, page, element type, native position, and extraction identity.
- Native reference indexing for blocks, lines, spans, characters, words, images, drawings, tables, cells, links, annotations, widgets, and transformations.
- Archive evidence digest, manifest document identity, page count, and schema validation.
- Element accounting for archive collections, failures, unsupported facets, OCR outcomes, transformations, and canonical nodes.
- Canonical reference validation against archived evidence.
- Wrong-document, invalid, stale, and nonexistent reference outcomes.
- Explicit synthetic/not-applicable handling for workspace nodes.
- Expanded native census categories for text blocks, spans, characters, image resources/occurrences, table rows/cells, and other supported facets.

Focused evidence:

- `tests/unit/test_completeness.py`: 7 passed.
- `tests/unit/test_document_extraction.py`: 20 passed when run with completeness contracts.
- Combined focused integrity/resource/topology/math run: 60 passed.

Remaining P0 limitation: legacy callers that omit an `ExtractionArchive` receive an explicit unresolved archive accounting row and cannot support a complete certification. The attach path now passes the archive when available, but all independent callers must migrate before archive completeness can be claimed universally.

## P1 Table Topology Implementation

Implemented:

- `CellState` distinctions for content, physical empty, merged continuation, missing geometry, extraction failure, logical absence, uncertain geometry, and unresolved state.
- `ProvenanceKind` and `MergeProvenance` for native, inferred, compatibility, and unresolved merge authority.
- `TableTopology`, `PhysicalTableCell`, and `LogicalTableCell` records.
- Deterministic validation for dimensions, bounds, overlap, duplicate physical coordinates, duplicate ownership, merge origins, geometry, and unresolved findings.
- Compatibility adaptation from existing grid/span fields after structural resolution.
- Canonical table metadata containing topology payloads for lattice and matrixed-group paths.
- Tests for partial colspan, combined rowspan/colspan, empty/continuation/missing states, overlap, invalid origins, unresolved findings, and deterministic serialization.

Focused topology evidence:

- `tests/unit/test_table_topology.py`: 6 passed.
- Existing table-region and math/table focused selections executed; existing fixture failures remain visible.

Remaining table limitation: the topology adapter is not yet the sole authoritative builder for every lattice and inferred-grid reconstruction. Existing path-specific algorithms still produce the compatibility grids and span proposals; the new topology validates and projects those results. Existing table fixture failures remain unresolved and prevent a full table-readiness claim.

## P1 Mathematical Reconstruction Implementation

Implemented:

- Source references and transformation IDs on math tokens.
- Deterministic token serialization and ownership metadata.
- Deterministic math-node serialization with children, token indexes, source references, bounding boxes, and inference labels.
- Explicit reconstruction statuses including reconstructed, warning, partial, unresolved, unsupported, and extraction failure.
- Parser exceptions preserved as explicit extraction-failure outcomes.
- Equation-node and inline-math metadata integration while retaining the current LaTeX projection.

Focused evidence:

- `tests/unit/test_math_helper.py`: 29 passed in the focused math run.
- Combined completeness/resource/topology/math run: 60 passed.

Remaining math limitation: the existing parser does not yet implement all review-requested construct types such as matrices, determinants, integrals, summations, piecewise functions, systems, and equation numbering. Those constructs remain unsupported or unresolved rather than being represented as successful structures. Existing merged-assembly and table-equation failures remain open.

## Tests Added and Results

Added or extended:

- `tests/unit/test_completeness.py`
- `tests/unit/test_table_topology.py`
- `tests/unit/test_extraction_resource_limits.py`
- `tests/unit/test_math_helper.py`

Verified focused commands:

- `uv run --frozen pytest -q tests/unit/test_completeness.py tests/unit/test_document_extraction.py --tb=line`: 20 passed before later adversarial additions.
- `uv run --frozen pytest -q tests/unit/test_completeness.py`: 7 passed after adversarial additions.
- `uv run --frozen pytest -q tests/unit/test_extraction_resource_limits.py tests/unit/test_completeness.py tests/unit/test_table_topology.py tests/unit/test_math_helper.py --tb=line`: 41 passed.
- Final combined focused run including `test_document_extraction.py`: 60 passed.
- `uv run --frozen python -m compileall -q src/learning_platform/pipeline/document`: passed.
- `git diff --check`: passed.

## Full Regression Comparison

The current configured full suite was executed with `uv run pytest -q --tb=no`.

Observed Phase 4 result:

- 1,591 passed
- 38 failed
- 15 skipped
- 12 deselected
- 14 warnings
- 157.03 seconds

The exact output is preserved at `verification/fixtures/phase4/full_suite_after.txt`.

**Owner-approved classification:** The user explicitly confirmed on 2026-11-29 that these 38 failures are known source-code drift and approved. Treat this exact 38-failure snapshot as an accepted baseline exception set, not as a blocker or a new regression. Do not alter the tests or expected results to conceal them. Before claiming regression stability, Luna must extract/preserve the failing test node IDs from the artifact and compare subsequent runs against that exact set:

- Same approved failing node IDs: accepted baseline drift.
- A previously passing test becomes failing: new regression; investigate.
- An approved failing node ID changes behavior or disappears: report the change, but do not silently rewrite the approved baseline.
- A different historical snapshot (including the separate 40-failure Phase 6 report) is not covered by this approval unless the owner explicitly confirms it.

The historical Phase 0 (43 failures), fixture-repair (35 failures), and Phase 6 (40 failures) figures are distinct snapshots and are not interchangeable. Keep each artifact and its provenance intact. The full-suite count alone is not a readiness criterion after the owner's approval; correctness gates below remain mandatory.

## Performance and Resource Qualification

The current resource-limit model declares limits for pages, text characters, images, image bytes, drawings, table cells, OCR regions, and math depth. The report records capture-level enforcement for page count, text characters, images, drawings, table cells, and OCR-region accounting. This is not yet evidence that every declared limit is enforced at the correct admission boundary.

**Luna must verify and close each limit independently:**

- `max_pages`: verify refusal occurs before excess page work and records typed failure evidence.
- `max_text_characters`: verify the exact counting boundary, no silent truncation, and deterministic refusal evidence.
- `max_images` and `max_image_bytes`: verify both count and byte-budget enforcement, including shared resources versus page occurrences.
- `max_drawings`: verify drawing admission and failure accounting.
- `max_table_cells`: verify enforcement before unbounded table-cell processing, including inferred grids.
- `max_ocr_regions`: verify an actual admission/refusal limit, not merely an accounting field.
- `max_math_depth`: verify recursive parsing/reconstruction is bounded and the expression remains explicitly unresolved/failed rather than silently truncated.

For every configured limit, test below-limit, exact-limit, and over-limit behavior; verify that the outcome identifies the configured limit, observed quantity, affected page/element where available, and that no partial result is represented as complete.

The full configured test suite took 157.03 seconds in this environment. This is suite timing, not a component benchmark. No reproducible per-stage timing or memory benchmark was established. Qualification still requires measurements for PDF load, native extraction, archive serialization, table reconstruction, mathematical reconstruction, canonical emission, total processing, and memory where practical, using named repository fixtures and a reproducible environment. Do not infer performance acceptance from the suite duration.

Environment evidence is preserved at `verification/fixtures/phase4/environment.txt`; repository-state evidence is preserved at `verification/fixtures/phase4/repository_state.txt`.

## Outstanding Defects and Risks

The following are genuine open acceptance items. They are independent of the owner's approval of the 38 source-drift test failures.

### P0 — Completeness and source-reference certification

- `verify_completeness()` accepts an optional archive. Callers that omit it receive unresolved archive accounting and cannot support universal complete certification. Trace every production and test caller; make archive context mandatory at certification boundaries or explicitly prevent a COMPLETE result when it is absent.
- Verify that every required native/captured/archived/normalized/canonical layer and element-level failure is reconciled, including cell-level, OCR, asset, normalization, reconstruction, and emission failures.
- Verify deterministic COMPLETE / COMPLETE_WITH_WARNINGS / PARTIAL / FAILED transitions against the review contract. Do not let unresolved mandatory references, unexplained discrepancies, or unaccounted failures become warnings.
- Add/confirm positive many-to-one and one-to-many tests as well as adversarial corruption and missing-layer cases.

### P1 — Table topology and fidelity

- The current topology implementation is a validated projection/adapter; existing lattice and inferred-grid algorithms still produce compatibility grids and span proposals. It is not yet the sole authoritative logical reconstruction model.
- Integrate topology validation before canonical emission and make the topology the common authority consumed by emission. Keep compatibility fields as projections, not competing independent truth.
- Complete the path from native physical cell observations through logical topology to canonical table/cell metadata. Preserve source slots, geometry, merge evidence, provenance, and uncertainty.
- Implement or explicitly disposition the review's required arbitrary partial colspans, rowspans, combined spans, multi-level headers, empty merged cells, nested/multi-page tables where supported, and conflicting reconstruction cases.
- Resolve the existing table transcription/ownership/topology fixture discrepancies through source evidence. Do not "fix" them by updating expected output without proving the source interpretation.

### P1 — Mathematical reconstruction

- The current wrapper and metadata preserve structure/outcomes for constructs supported by the existing parser, but the required construct inventory is incomplete. Matrices, determinants, integrals, summations, piecewise functions, systems, and equation numbering remain unsupported or unresolved in the current report.
- Extend the expression model and parser for the required constructs with explicit child constraints and nested ownership. Preserve geometry, token/source ownership, transformation IDs, and inference diagnostics.
- Complete integration for block equations, inline math, and table-cell equations. Verify that canonical metadata carries the structural result and that LaTeX remains a deterministic projection rather than the authority.
- Ensure fallback text, partial parse, unsupported construct, and parser failure remain explicit and cannot be classified as successful reconstruction.

### P2 — End-to-end qualification

- Complete failure injection for the review-listed capture, table/cell, image, drawing, OCR, archive/asset, normalization, structural, math, and canonical-emission stages.
- Demonstrate repeated-run determinism for evidence, archive manifest, references, table topology, math trees, canonical output, and completeness reports.
- Complete all declared resource-limit enforcement (see preceding section).
- Establish reproducible per-stage timing and memory measurements.
- Reconcile the 18-page fidelity report with the available fixture corpus. The Phase 6 report names `tests/unit/fixtures/pdfs/AP_Physics_1_Review2.pdf` and records SHA-256 `a5499f0552217eba31e9182d59173cde0215895374d536bf65cee3ec6e053102`, while the Phase 4 report says the complete historical source PDF needed for the earlier comparison is unavailable. Verify whether these refer to the same source artifact and whether the exact digest is present in the current branch. Do not assume either report supersedes the other.
- Independently render the canonical representation and compare it with the source PDF before claiming visual fidelity. The existing Phase 6 report marks visual comparison blocked because no independent rendered canonical artifact was supplied.

### Qualification interpretation

The 38 approved source-drift failures are not blockers. The semantic comparison discrepancies, table/math gaps, missing independent visual comparison, incomplete universal archive certification, incomplete limit enforcement, and missing controlled benchmarks remain open until verified or explicitly dispositioned by the owner.

## Files Changed

- `docs/plans/pdf-extraction-integrity-and-reconstruction-design.md`
- `docs/plans/pdf-extraction-integrity-and-reconstruction-report.md`
- `docs/learning_platform_Arch_Eng_Recommendations.md`
- `src/learning_platform/pipeline/document/completeness.py`
- `src/learning_platform/pipeline/document/emit.py`
- `src/learning_platform/pipeline/document/extraction/__init__.py`
- `src/learning_platform/pipeline/document/extraction/capture.py`
- `src/learning_platform/pipeline/document/extraction/limits.py`
- `src/learning_platform/pipeline/document/extraction/models.py`
- `src/learning_platform/pipeline/document/math_helper.py`
- `src/learning_platform/pipeline/document/math_reconstruction.py`
- `src/learning_platform/pipeline/document/models.py`
- `src/learning_platform/pipeline/document/resolve.py`
- `src/learning_platform/pipeline/document/segment.py`
- `src/learning_platform/pipeline/document/structure.py`
- `src/learning_platform/pipeline/document/table_topology.py`
- `src/learning_platform/verification/census.py`
- `tests/unit/test_completeness.py`
- `tests/unit/test_document_extraction.py`
- `tests/unit/test_extraction_resource_limits.py`
- `tests/unit/test_math_helper.py`
- `tests/unit/test_table_topology.py`
- `verification/fixtures/phase4/environment.txt`
- `verification/fixtures/phase4/full_suite_after.txt`
- `verification/fixtures/phase4/repository_state.txt`

## Git State

<!-- BEGIN CHATGPT REVIEW REFINEMENT — verified against GitHub commit 427c122825bbdbf739a2cd704338a770ea105bc1 -->

- Branch: `feat/pdf-extraction-integrity-reconstruction`
- Reviewed commit: `427c122825bbdbf739a2cd704338a770ea105bc1`
- Parent implementation/documentation commit: `74301e1fcba1d285298499f9ed5bd6159ba93066`
- The reviewed commit is a metadata-only documentation update (one insertion and one deletion) to `docs/review_table_design_final_d904028_completion.md`.
- The implementation and substantive PDF extraction integrity documentation are present in the parent commit.
- The user reports that the branch is synchronized with `origin/feat/pdf-extraction-integrity-reconstruction`; the GitHub commit was readable at the reviewed SHA.
- This report describes the implementation snapshot and test evidence preserved in this branch. It is not a claim that all planned phases or qualification gates are complete.

<!-- END CHATGPT REVIEW REFINEMENT -->

## Readiness Decision

**NOT READY** — specifically because mandatory extraction-fidelity and reconstruction acceptance criteria remain unverified or incomplete: table topology is not yet the sole authoritative reconstruction path; required mathematical constructs and their canonical integration remain incomplete; archive-backed completeness is not universal; all declared resource limits are not proven enforced; and end-to-end failure-injection, determinism, visual fidelity, and controlled performance qualification are incomplete.

**The 38 failures in the Phase 4 full-suite artifact are excluded from this readiness decision** because the user explicitly approved them as known source-code drift on 2026-11-29. They remain preserved as an accepted baseline exception set and must not be silently modified. The separate 40-failure Phase 6 snapshot is not covered by that approval.

This readiness decision is based on the remaining acceptance criteria, not on the aggregate full-suite failure count. It must be revised only when Luna supplies executable evidence or the owner explicitly accepts a documented residual limitation.

<!-- BEGIN CHATGPT REVIEW REFINEMENT — Luna implementation handoff 2026-11-29 -->

## Owner Decision and Luna Implementation Handoff (2026-11-29)

### Owner-approved baseline

The user explicitly approved the 38 failures recorded in `verification/fixtures/phase4/full_suite_after.txt` as known source-code drift. Treat that exact set as accepted baseline drift, not as an implementation regression or a readiness blocker. Preserve the artifact and test assertions. This approval does not extend automatically to the distinct 40-failure Phase 6 snapshot, the 17 semantic discrepancies, or future/new failures.

Before further implementation, extract the exact failing test node IDs from the preserved Phase 4 output into a new, immutable classification artifact (do not overwrite `full_suite_after.txt`). Use that list for future full-suite comparisons and report only newly failing node IDs as regressions. If the output does not preserve node IDs, rerun the suite with a report format that does, and document that this is a new run.

### Required implementation sequence

Luna: use the existing design, review, and source code as the authority. Do not repeat broad discovery or recreate completed foundations. For each work package, trace the concrete callers and emit a compact before/after evidence record: files/functions changed, invariant established, focused tests executed, results, and remaining limitations.

1. **P0 — Close completeness certification.**
   - Inventory every `verify_completeness` caller and identify which are certification boundaries.
   - Ensure certification cannot return COMPLETE without the corresponding extraction archive and validated archive identity/evidence/assets.
   - Trace and account for failures at native capture, individual table cells, OCR regions, image/assets, normalization, structural reconstruction, and canonical emission.
   - Verify all canonical source and transformation references resolve to the correct document, page, type, extraction identity, and archive evidence.
   - Test the four status outcomes and fail-closed behavior for missing mandatory evidence, unresolved references, discrepancies, and element-level failures.
   - Preserve legitimate many-to-one and one-to-many mappings; do not compare unrelated aggregate counts.

2. **P1 — Make table topology authoritative.**
   - Trace both lattice and inferred-grid paths from capture through canonical emission.
   - Adapt each path into the shared topology before emission; validate it there.
   - Make canonical emission consume the validated logical topology. Existing grid/span fields may remain only as compatibility projections derived from topology.
   - Preserve physical cell observations, source references, geometry, empty/missing/failure distinctions, merge origins, provenance, inference method/version, and ambiguity.
   - Add focused cases for partial colspan, rowspan, combined spans, adjacent merges, multi-level headers, empty merged cells, and conflicting/uncertain geometry. For unsupported nested or multi-page cases, record an explicit unsupported/unresolved outcome rather than implying support.
   - Do not claim native merge facts unless PyMuPDF actually exposes them.

3. **P1 — Complete mathematical structure and integration.**
   - Inventory existing parser node kinds and map them against the required expression types in `docs/review_112826.md`.
   - Implement missing structural types in priority order: matrices/determinants; integrals/summations/products/limits; piecewise/cases/systems/multiline alignment/equation numbering.
   - Define and enforce node child constraints (for example, numerator/denominator, integrand/limits, matrix rows/cells, condition/expression pairs).
   - Preserve source token ownership, geometry, references, transformations, and inference diagnostics through splitting, fusion, synthetic tokens, and nested parsing.
   - Integrate the reconstruction result into block equations, inline math, and table-cell equations. LaTeX remains a deterministic projection; fallback text and unsupported/partial/error outcomes must remain explicit.
   - Add structure/provenance tests; a nonempty LaTeX assertion is insufficient.

4. **P2 — Close resource enforcement and qualification.**
   - Verify all eight declared limits at the correct admission boundary, especially image bytes, actual OCR-region refusal, and math recursion depth, which are not established by the current report.
   - Add below/exact/over-limit tests and assert typed evidence with observed/configured values.
   - Complete failure injection and repeated-run determinism across the full PDF-to-canonical chain.
   - Reconcile the Phase 4 historical source-PDF availability statement with the Phase 6 named fixture and SHA-256; record the exact artifact identity and reproducibility result.
   - Produce an independent canonical render for visual comparison.
   - Measure per-stage time and memory on named representative fixtures. Do not substitute full-suite runtime for component benchmarks.

### Acceptance and reporting rules

- Keep the approved 38-failure source-drift set immutable. No test weakening, deletion, skip additions, threshold changes, or expected-output updates to hide drift.
- New failures outside the approved node-ID set are regressions until explained and fixed.
- Do not mark a work package complete because a model, adapter, or wrapper exists. Completion requires source-path integration and tests of the behavior.
- Distinguish implemented, focused-tested, end-to-end verified, and not yet verified.
- Preserve historical qualification artifacts; append new dated artifacts rather than overwriting prior results.
- Update this report as each work package closes. Do not change the readiness decision to READY until all mandatory acceptance criteria have independently reproducible evidence or the owner explicitly approves a clearly bounded residual risk.
- Do not commit or push unless separately authorized by the user.

### Explicitly not requested

This handoff does not authorize a pipeline rewrite, replacement of PyMuPDF, a parallel canonical pipeline, fabricated native merge metadata, weakened tests, unrelated API changes, persistent schema migrations, or a broad refactor outside the identified acceptance gaps.

<!-- END CHATGPT REVIEW REFINEMENT — Luna implementation handoff 2026-11-29 -->

<!-- BEGIN CHATGPT REVIEW REFINEMENT — historical handoff retained below -->

## Review Refinements and Handoff (2026-11-29)

The following clarifications were added after reviewing the report against the committed source and qualification artifacts:

1. The executive summary now describes this as an implementation increment, not completion of the entire design or qualification program.
2. The Git state now identifies the reviewed commit and its parent implementation commit. The previous statements that no commit or push existed were stale.
3. The full-suite result remains `38 failed, 1591 passed, 15 skipped, 12 deselected`; it is corroborated by `verification/fixtures/phase4/full_suite_after.txt`.
4. The readiness decision remains **NOT READY**. Focused integrity tests do not override the full-suite failures, unresolved table/math fidelity, incomplete failure-injection coverage, or missing controlled performance benchmarks.
5. This documentation refinement does not claim a new test run, source-code change, or independent performance measurement.

**Luna action:** Treat this section as a documentation correction only. Do not remove the review markers until the corrected commit metadata and preserved qualification evidence have been checked. If new tests are run, append a new dated result and retain the existing historical output rather than overwriting it.

<!-- END CHATGPT REVIEW REFINEMENT -->

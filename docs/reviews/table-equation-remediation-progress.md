# Table and Equation Remediation Progress

## Scope

This report tracks the remediation requested by `docs/review_112826_v2.md`.
It is updated after each implementation gate and does not treat passing a
focused assertion as proof of source fidelity.

## Current checkpoint

- Current revision at start: `7b5587c4fcd7e9c7fd14a904997450f3f3a1fd40`.
- Current full suite: `36 failed, 1607 passed, 15 skipped, 12 deselected, 14 warnings`.
- Current focused table/math/extraction suite: `22 failed, 123 passed, 7 warnings`.
- Current readiness: `NOT READY`.
- Parent focused comparison: `39 failed, 50 passed, 6 warnings`; OCR model availability differed in the isolated parent worktree, so those results are causality evidence with an environment qualifier.

## Finding matrix

| ID | Verified status | Current correction | Tests | Remaining limitation |
| --- | --- | --- | --- | --- |
| T-01 | Partially reproduced | `resolve_page()` currently attaches topology; authoritative stage contract remains open. | Existing topology/lifecycle tests | Both runner paths need explicit integration proof. |
| T-02 | Reproduced limitation | Native merge facts are not fabricated. | Native topology tests | Provider merge coverage remains incomplete. |
| T-03 | Open | Existing validator distinguishes unresolved findings but not all completeness dimensions. | `test_table_topology.py` | Add extraction/content/confidence validation states. |
| T-04 | Open | Existing validator checks bounds/overlap/ownership references. | Topology invariant tests | Require exhaustive grid dispositions. |
| T-05 | Partially addressed | Candidate observations are retained by the existing detector. | Table-region tests | Borderless promotion and reconciliation remain open. |
| T-06 | Reproduced risk | Source coordinates are present in topology-backed emission. | Topology/emission tests | Header/body projection still needs complete mapping coverage. |
| T-07 | Open | Existing row remapping handles selected rows but needs span-interruption validation. | Emitter tests | Add removed-row rowspan cases. |
| T-08 | Reproduced and corrected locally | Native matching now ranks deterministic geometry/dimension evidence and leaves ties unresolved. | Topology/extraction focused suite | Add runner-level competing-candidate integration coverage. |
| E-01 | Reproduced and corrected locally | Tokenization reads `Span.provenance.source_reference` and transformation IDs. | New real-`Span` tokenizer test | Character-level references still require capture-path coverage. |
| E-02 | Partially addressed | Existing reconstruction annotates ownership deterministically. | Math reconstruction tests | Parser-native consumption must replace post-parse authority. |
| E-03 | Partially addressed | Unsupported advanced glyphs fail closed. | Unsupported math tests | Required construct inventory remains incomplete. |
| E-04 | Open | Existing classifications are distributed across helper/parser code. | Existing math tests | Central symbol registry remains to be implemented. |
| E-05 | Partially addressed | Reconstruction results expose statuses and token dispositions. | Completeness/math tests | Production miss-ledger coverage remains incomplete. |
| E-06 | Partially corrected | Tokens now serialize geometry authority for word/span paths. | New tokenizer test | Native character geometry path remains open. |
| C-01 | Partially addressed | Completeness and topology models exist. | Completeness/topology tests | Physical-cell dispositions are not yet authoritative for all paths. |
| C-02 | Open | Direct contract tests pass for several components. | Existing focused tests | Full production runner qualification remains required. |

## Implemented in this checkpoint

### Math provenance and geometry authority

Changed `math_helper.py` so that tokens created from real `Span` objects read:

- `Span.provenance.source_reference`.
- `Span.provenance.transformation_ids`.
- `Span.transformations[].transformation_id`.
- Native word-box presence as an explicit geometry-authority label.

Added a regression test using real `Span`, `SpanProvenance`, and
`TransformationRecord` models.

### Deterministic native-table reconciliation

Changed `_attach_table_topologies()` so native candidates are ranked by stable
geometry and row/column evidence rather than selected by first list match. Equal
evidence remains unresolved and falls back to a compatibility projection with
an explicit `ambiguous-native-table-match` finding.

## Gate status

| Gate | Status | Evidence |
| --- | --- | --- |
| G0 — Baseline | Pass with blockers | `table-equation-remediation-baseline.md`, current and parent-focused runs |
| G1 — Lifecycle | In progress | Current topology call exists in `resolve_page`; runner integration tests still required |
| G2 — Table topology | In progress | Existing topology contracts pass; exhaustive disposition contract remains open |
| G3 — Detection | Not started | Candidate strategy expansion and fixture coverage remain open |
| G4 — Table emission | Not started | Projection authority and row-span regression coverage remain open |
| G5 — Math provenance | Partial pass | Provenance/geometry focused tests pass; capture-path coverage remains open |
| G6 — Math semantics | Not started | Parser-native ownership and construct registry remain open |
| G7 — Completeness | Not started | Cell/token production-path accounting remains open |
| G8 — End-to-end fidelity | Blocked | Source comparison exists; visual canonical rendering evidence remains unavailable |
| G9 — Regression | Blocked | Full suite remains red and failure-level closure is incomplete |
| G10 — Release readiness | Blocked | Readiness remains `NOT READY` |

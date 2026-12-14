# Table and Equation Remediation Progress

## Scope

This report tracks the remediation requested by `docs/review_112826_v2.md`.
It is updated after each implementation gate and does not treat passing a
focused assertion as proof of source fidelity.

## Current checkpoint

- Current revision at start: `7b5587c4fcd7e9c7fd14a904997450f3f3a1fd40`.
- Current full suite: `36 failed, 1607 passed, 15 skipped, 12 deselected, 14 warnings`.
- Latest full suite: `27 failed, 1619 passed, 15 skipped, 12 deselected, 14 warnings` in approximately 207 seconds.
- Current focused table/math/extraction suite: `22 failed, 123 passed, 7 warnings`.
- Post-checkpoint focused topology/emission/math contracts: `48 passed, 1 warning` across the topology, ledger, synthetic E2E, math-helper, and extraction selections.
- Current readiness: `NOT READY`.
- Parent focused comparison: `39 failed, 50 passed, 6 warnings`; OCR model availability differed in the isolated parent worktree, so those results are causality evidence with an environment qualifier.

## Finding matrix

| ID | Verified status | Current correction | Tests | Remaining limitation |
| --- | --- | --- | --- | --- |
| T-01 | Partially corrected | `resolve_page()` now calls the named public `attach_table_topologies()` lifecycle stage; both runner paths converge through it. | `test_document_extraction.py`, `test_extraction_loop.py` plus focused contracts | Add explicit assertions that each runner path produced topology for an eligible native table. |
| T-02 | Reproduced limitation | Native merge facts are not fabricated. | Native topology tests | Provider merge coverage remains incomplete. |
| T-03 | Open | Existing validator distinguishes unresolved findings but not all completeness dimensions. | `test_table_topology.py` | Add extraction/content/confidence validation states. |
| T-04 | Partially corrected | Production-generated topologies now serialize exhaustive logical-coordinate and physical-observation dispositions. | `test_table_topology.py`, `test_table_ledger.py` | Add production runner assertions and explicit missing-disposition negative cases. |
| T-05 | Partially corrected | Text and alignment strategies are now evaluated even when ruled candidates are accepted; proposals remain separate from accepted regions. | `test_table_regions.py`, pipeline table-region selection | Promotion/reconciliation of borderless proposals remains open. |
| T-06 | Corrected for current header projection | Canonical projection preserves source columns and retains body rowspan origin after header promotion. | Topology emission regression and table typing selection | Multi-header projection cases remain. |
| T-07 | Partially corrected | Header-row removal now remaps cells, rowspans, cell bars, and line grid rows together. | `test_table_typing.py`, synthetic table/ledger selection | Arbitrary removed-row span interruption remains. |
| T-08 | Reproduced and corrected locally | Native matching now ranks deterministic geometry/dimension evidence and leaves ties unresolved. | Topology/extraction focused suite | Add runner-level competing-candidate integration coverage. |
| E-01 | Reproduced and corrected locally | Tokenization reads `Span.provenance.source_reference` and transformation IDs. | New real-`Span` tokenizer test | Character-level references still require capture-path coverage. |
| E-02 | Partially addressed | Existing reconstruction annotates ownership deterministically. | Math reconstruction tests | Parser-native consumption must replace post-parse authority. |
| E-03 | Partially addressed | Unsupported advanced glyphs fail closed. | Unsupported math tests | Required construct inventory remains incomplete. |
| E-04 | Partially corrected | A shared `MathSymbolSpec` registry now drives token classification and provides parser/rendering metadata for relations, operators, delimiters, set, and logic symbols. | `test_math_helper.py`, `test_table_operators.py` | Full parser precedence integration and complete symbol inventory remain. |
| E-05 | Partially corrected | Completeness now records cached equation token dispositions and non-success reconstruction statuses in the canonical accounting ledger. | `test_completeness.py`, `test_verification.py`, `test_math_helper.py` | End-to-end miss-ledger comparison remains. |
| E-06 | Partially corrected | Tokens now serialize geometry authority for word/span paths. | New tokenizer test | Native character geometry path remains open. |
| C-01 | Corrected for available layout topology | Completeness now accounts logical coordinates, physical observations, and unresolved topology dispositions separately from archive capture. | `test_completeness.py`, topology/ledger tests | Runner-level source-reference reconciliation remains. |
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

### Topology disposition accounting and span projection

Production topology constructors now serialize an explicit disposition for
every logical grid coordinate and every captured physical observation. The
canonical projection now intersects logical row spans with retained body rows
instead of retaining a source rowspan that crosses a promoted header boundary.
Regression coverage proves body source-row ownership and rowspan preservation.

### Lifecycle and candidate-strategy integration

The topology attachment stage now has a public lifecycle name and is invoked by
`resolve_page()` for both active runner paths. Table inspection evaluates text
and alignment proposals even when a ruled candidate is present, preventing one
accepted table from suppressing independent borderless-table evidence.

### Shared mathematical symbol registry

`math_helper.py` now exposes one registry-backed `MathSymbolSpec` contract for
token category, parser role, precedence, associativity, and LaTeX mapping. The
existing compatibility sets are projections of that registry, and token
classification plus relation/operator splitting recognize common set and logic
symbols without silently treating them as operands.

### Cell and token completeness accounting

`completeness.verify_completeness()` now consumes layout topology dispositions
and cached math reconstruction results. It emits deterministic accounting rows
for logical coordinates, physical cells, equation tokens, and non-success math
statuses, while adding unresolved findings instead of treating absent
canonical content as complete.

### Inferred-grid coordinate remapping

The inferred-grid header cleanup previously removed the first cell row while
leaving row spans, cell-bar keys, and line grid rows in their old coordinates.
The cleanup now remaps all related structures together. A conservation repair
also recovers observed text at the owning rowspan origin when line splitting
places it on an interior sub-row.

### Frame-scoped matrixed-group ownership

Matrixed groups with matching columns were previously merged whenever their
horizontal overlap and vertical gap looked compatible, even when separate
ruled frames occupied the same page column. Group reconciliation now requires
the same containing frame when frame evidence is available. The FF
two-column-table production-path test passes; DD/EE/figure verification remains
separate and unresolved.

## Latest remaining failure clusters

The latest full run leaves 27 failures:

- A1/A2 source-backed table extraction and transcription.
- Lattice subdivision ownership; frame-fence grouping is corrected for the FF
  two-column case.
- Figure/image and page-layout ownership.
- Table verification/report-count expectations.
- Render-pin behavior drift.
- Script-fragment joining.
- Table-cell math admission and conservation.

The resolved merged-assembly, synthetic-table, table-ledger, and inferred-grid
failures remain recorded as fixed in `test_ledger.md`; render pins and source
transcriptions were not regenerated or weakened.

## Gate status

| Gate | Status | Evidence |
| --- | --- | --- |
| G0 — Baseline | Pass with blockers | `table-equation-remediation-baseline.md`, current and parent-focused runs |
| G1 — Lifecycle | Partial pass | Named topology stage is shared by both runner paths; explicit eligible-table runner assertions remain |
| G2 — Table topology | Partial pass | Production constructors emit exhaustive dispositions; runner-level conservation proof remains |
| G3 — Detection | Partial pass | Independent text/alignment evaluation is active; reconciliation and borderless promotion remain open |
| G4 — Table emission | Partial pass | Header/body source mapping and inferred-grid remapping pass; arbitrary removed-row projection remains |
| G5 — Math provenance | Partial pass | Provenance/geometry focused tests pass; capture-path coverage remains open |
| G6 — Math semantics | Partial pass | Shared symbol registry and negative unsupported outcomes pass; parser-native ownership and advanced constructs remain |
| G7 — Completeness | Partial pass | Layout topology and cached math results are ledgered; full source-to-canonical integration remains |
| G8 — End-to-end fidelity | Blocked | Source comparison exists; visual canonical rendering evidence remains unavailable |
| G9 — Regression | Blocked | Full suite remains red and failure-level closure is incomplete |
| G10 — Release readiness | Blocked | Readiness remains `NOT READY` |


## 2026-12-14 — P0–P3 foundation implementation update

Implementation branch: `feat/dev_canonical_model_impl_p4`  
Code HEAD: `79f99626818cde86bcaa917b6a5d619246dbc7cc`

This update is an implementation delta, not a phase certification.

### Changes applied

- **P1 / topology validation:** Native table topology validation now distinguishes extraction failure, observed-content absence, physically-empty/content contradiction, invalid confidence, and missing native source references. Missing/uncertain geometry remains an explicit compatibility disposition; it is only promoted to an unresolved finding for native-observed evidence.
- **P2 / canonical table emission:** Table-cell math reconstruction metadata is retained with the canonical cell. The completeness pass now discovers and accounts for table-cell math results that do not already appear on ordinary layout lines.
- **P3 / character provenance:** Segmentation retains the original native span index after filtering empty spans. Captured RawCharacter text, geometry, and stable source references are carried on the resulting Span and mapped to token pieces only when the character sequence aligns exactly with the span text. When it does not align, the tokenizer abstains and retains span-level provenance rather than assigning glyph references by broad bounding-box overlap.
- **P3 / parser ownership:** Math tokens receive stable original-input indexes before recursive parsing. AST nodes distinguish directly owned token indexes from subtree token indexes, serialize stable node paths, and propagate source references and geometry from parser-owned tokens. Post-parse text matching is no longer used to assign token ownership. Duplicate direct owners are unresolved.
- **P3 / conservation:** Completeness requires every token to have exactly one parser-node owner or an explicit exclusion. Table-cell reconstruction results participate in the same ledger.

### Verification state

GitHub Actions run [49193715573](https://github.com/balajit/learning_platform/actions/runs/49193715573) is the current non-slow, non-integration unit-suite gate for this HEAD. The workflow command is:

`uv run --locked pytest --ignore=tests/integration -m "not integration and not slow and not server"`

No PASS is claimed until that run completes. The older 27-failure count recorded against commit `7b5f5b1` is historical and is not a result for this HEAD.

### Remaining gates before Stage 4

- **P0:** Current unit-suite result must complete; separately run and classify slow and integration suites rather than treating the default CI subset as full qualification.
- **P1:** Runner-level native-table lifecycle and competing-candidate reconciliation still need explicit end-to-end assertions. Borderless candidate promotion remains unqualified.
- **P2:** Multi-row/multi-level header projection and arbitrary removed-row interruption of row/column spans remain unqualified. Do not silently infer these cases.
- **P3:** The new ownership and capture contracts have focused unit coverage, but complete source-to-canonical reconciliation and miss-ledger verification across the full PDF pipeline still need a production-runner qualification test.

**Stage 4 math remains blocked** until these remaining gates are either implemented and tested or explicitly accepted as out-of-scope with a documented fail-closed behavior.

# PDF Extraction Pipeline Data Flow

## Current Production Flow

```mermaid
flowchart TD
    PDF[PDF page] --> CAP[capture_page]
    CAP --> EVID[Immutable PageExtraction evidence]
    CAP --> SEG[segment_page]
    EVID -. optional context .-> SEG
    SEG --> DET[detect_page]
    DET --> RES[resolve_page]
    RES --> TOPO[attach compatibility-derived topology]
    TOPO --> VERIFY[verify_layout]
    VERIFY --> EMIT[emit_nodes]
    EMIT --> CANON[Canonical document nodes]
    EVID --> COMPLETE[Completeness verification]
    CANON --> COMPLETE
    CANON --> PERSIST[Persistence / downstream rendering]
```

The normal runner path is `capture_page -> segment_page -> detect_page -> resolve_page -> verify_layout -> emit_nodes`, followed by canonical assembly and completeness verification. Many tests call `segment_page -> detect_page -> resolve_page -> emit_nodes` directly and therefore do not prove archive, persistence, repair-loop, or complete-canonical behavior.

## Ownership by Stage

| Stage | Owns | Must preserve | Failure semantics |
| --- | --- | --- | --- |
| Capture | Native PyMuPDF observations, geometry, text, words, images, drawings, tables, links, annotations, widgets | Raw identity, source references, coordinate systems, provider limitations, transformation evidence | Typed extraction failure or unavailable coverage; no fabricated merge facts. |
| Segment | Mutable lines, spans, columns, blocks, initial table/figure/math candidates | Source references and transformations from capture; geometry status; reading-order evidence | Explicit candidate/uncertain state; avoid silently dropping source ink. |
| Detect | Roles, table/figure/math signals, vector and OCR evidence | Candidate alternatives, evidence and confidence | Ambiguous candidates remain available for resolution. |
| Resolve | Text folding, row/column ownership, spans, script/fraction assembly, final block roles | Physical observations, compatibility proposals, provenance, diagnostics | Failed/ambiguous reconstruction remains visible; no empty-success substitution. |
| Topology | Physical/logical cell ownership, spans, merge origins/continuations, coordinate contract | Native cell observations plus explicit inferred proposals | Invalid or unsupported topology is unresolved/failed, not silently normalized. |
| Math reconstruction | Prepared tokens, AST, token lineage, node provenance, LaTeX, status | Token/source/transformation identity and geometry | Reconstructed only after accounting/validation; otherwise partial, unsupported, unresolved, or failed. |
| Emit | Canonical node projection | Validated topology/math result, source refs, diagnostics, coordinate transforms | Canonical output cannot silently discard failed source elements. |
| Completeness | Cross-layer reconciliation and accounting | Native/archive/normalized/canonical identities | Partial/unresolved status when evidence is missing; fail closed for contradictions. |
| Persistence/rendering | Serialized canonical document and downstream representation | Canonical structure and metadata | Serialization/rendering defects remain distinguishable from extraction defects. |

## Current Information-Loss Boundaries

1. `capture_page()` records `RawTableCell` observations, but `_attach_table_topologies()` currently adapts legacy `table_cells` and span fields rather than consuming those observations directly.
2. `None` or missing cell geometry is not sufficient evidence for a merge, but compatibility reconstruction can still turn sparse grids into logical spans without a complete physical-source relationship.
3. `emit.py` constructs table rows from compatibility fields while also emitting topology metadata, allowing two structures to disagree.
4. Header promotion can change the emitted row coordinate origin without an explicit source-grid to body-grid transform.
5. Parser-created `MathNode` objects generally default node-level provenance fields even when their children came from source-backed tokens.
6. Math token transformations, duplicate suppression, synthetic spans, whitespace exclusions, and drawn bars are not one exhaustive accounting ledger.
7. `_equation_latex()` and `_math_reconstruction_metadata()` reconstruct independently, and table-cell paths do not consistently retain the full result.
8. Strict ruled-table detection and fixed frame/prose/coverage thresholds can prevent valid table candidates from reaching topology.
9. Fixed page-relative furniture, art, and math thresholds can misclassify content before source-backed reconstruction.
10. Missing historical source PDFs prevent independent page-level visual claims even when JSON harness artifacts exist.

## Corrected Target Flow

```mermaid
flowchart TD
    PDF[PDF page] --> GEOM[Normalize MediaBox/CropBox/rotation geometry]
    GEOM --> CAP[Capture immutable native observations]
    CAP --> CAND[Evidence-weighted table/figure/math candidates]
    CAND --> RES[Resolve ownership and reconstruction]
    CAP --> RES
    RES --> TOPO[Build and validate source-backed table topology]
    RES --> MATH[Build and validate one math reconstruction result]
    TOPO --> EMIT[Canonical emission]
    MATH --> EMIT
    CAP --> LEDGER[Source disposition ledger]
    TOPO --> LEDGER
    MATH --> LEDGER
    EMIT --> LEDGER
    LEDGER --> OUT[Canonical document plus diagnostics]
    OUT --> CMP[Source-to-canonical comparison]
```

## Target Contracts

### Geometry

- All downstream geometry is in the documented normalized MuPDF coordinate system.
- MediaBox, CropBox, rotation, transformation matrices, displayed bounds, and source bounds remain available as evidence.
- `PageLayout.geometry_status` identifies `captured`, `provider`, or `unavailable` provenance.
- A bounded fallback cannot be represented as measured source geometry.

### Table

- Physical cells retain source coordinate, geometry, text, state, and source reference.
- Logical cells retain stable identity, origin, span, ownership, merge relationships, and provenance.
- Observed, inferred, compatibility, uncertain, and unresolved merge authority remain distinct.
- Emission consumes the validated topology and only projects to canonical coordinates through named transforms.

### Math

- One reconstruction result owns preparation, tokenization, parsing, accounting, provenance, status, diagnostics, and LaTeX.
- Every input token is represented, explicitly excluded, or unresolved.
- Every parser-created node derives token indexes, source references, geometry where available, and inference classification.
- Table-cell math receives the same result contract as block and inline math.

### Failure

- Extraction, candidate uncertainty, reconstruction failure, unsupported source structure, validation failure, serialization failure, and comparison limitation remain separate.
- A failure is never converted into successful empty content.
- Missing source artifacts block only the claims that require them and are recorded as blockers.

## Phase Boundaries

- Phase 0 establishes reproducible evidence and branch-status classifications.
- Phase 0.1 audits constants and establishes geometry/calibration provenance before topology changes.
- Phase 1 makes topology source-backed and authoritative at the end of resolution.
- Phase 2 makes table emission consume topology through explicit coordinate conversion.
- Phase 3 makes math provenance/accounting authoritative.
- Phase 4 validates supported mathematical structure and explicit unsupported states.
- Phase 5 compares complete production output to available source evidence.
- Phase 6 qualifies regression, determinism, failure injection, resources, and performance.

## Phase 5 Comparison Contract

`learning_platform.verification.fidelity.compare_document()` is the document-level comparison boundary. It consumes production page nodes and independent PyMuPDF page views, reports page/table/math/content dimensions, classifies discrepancies by stage, and keeps semantic status separate from visual status. Visual status is `blocked` unless an independent source-to-rendered-canonical comparison is supplied; semantic success never upgrades that blocked visual claim.

Phase 6 source identity: `tests/unit/fixtures/pdfs/AP_Physics_1_Review2.pdf` is the user-supplied 18-page source, SHA-256 `a5499f0552217eba31e9182d59173cde0215895374d536bf65cee3ec6e053102`. Historical scorecards are not overwritten when this source is requalified.

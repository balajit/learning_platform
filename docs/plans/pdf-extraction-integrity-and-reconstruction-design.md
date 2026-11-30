# Design: PDF Extraction Integrity and Reconstruction

## Context

The document pipeline uses PyMuPDF as the native extraction provider and already separates immutable extraction evidence from mutable layout, structural resolution, canonical emission, and archive serialization. The current reviewed commit contains page-native text, image, drawing, table, OCR, transformation, archive, and initial completeness contracts. The existing pipeline must remain the only canonical extraction path.

The review identified three classes of remaining gaps. Completeness currently reports aggregate counts and accepts nonempty source-reference strings without resolving them against captured evidence. Table reconstruction has separate lattice and inferred-grid paths with path-specific span fields and no common topology validator. Mathematical parsing produces a useful `MathNode` tree and deterministic LaTeX, but token ownership, source provenance, and parser outcomes are not retained in the emitted canonical representation.

This design extends those contracts additively. Existing serialized fields, compatibility grids, LaTeX output, and downstream document models remain available. New indexes, ledgers, topology records, math reconstruction metadata, failure outcomes, and qualification artifacts make uncertainty observable without replacing PyMuPDF or creating a second document pipeline.

No `docs/dev/architecture.md` exists in the project. The implementation therefore follows the existing boundaries in `pipeline/document`: extraction captures immutable provider facts, layout models hold derived geometry, emit projects canonical nodes, and completeness independently verifies the chain.

## References

- `docs/review_112826.md` - Required phased work packages, acceptance criteria, reporting format, and authorization boundary.
- `docs/plans/pdf-extraction-implementation-report.md` - Current baseline, known failures, and completed extraction foundation work.
- `docs/learning_platform_Arch_Eng_Recommendations.md` - Project recommendation ledger and prior extraction decisions.
- `src/learning_platform/pipeline/document/extraction/models.py` - Immutable native evidence and stable reference models.
- `src/learning_platform/pipeline/document/extraction/archive.py` - Versioned archive and asset digest contract.
- `src/learning_platform/pipeline/document/completeness.py` - Existing independent completeness report.
- `src/learning_platform/pipeline/document/tables.py` and `table_builder.py` - Existing lattice, inferred-grid, and ink-accounting behavior.
- `src/learning_platform/pipeline/document/math_helper.py` - Existing math tokenization, parsing, and LaTeX projection.
- `tests/unit/test_completeness.py`, `test_document_extraction.py`, `test_inferred_grid.py`, and `test_math_helper.py` - Existing focused contract coverage.

## Goals / Non-Goals

**Goals:**

- Resolve canonical source references against immutable page evidence and transformations.
- Reconcile native, archived, normalized, and canonical layers through explicit accounting outcomes.
- Keep unsupported, failed, excluded, unresolved, synthetic, and represented states distinct.
- Provide one validated logical table topology for lattice and inferred-grid reconstruction.
- Preserve physical table-cell evidence while representing rowspans, colspans, empty cells, continuations, and ambiguity.
- Preserve mathematical expression structure, token ownership, source references, transformations, and reconstruction status.
- Make failure injection, determinism, resource limits, and performance measurements reproducible and observable.
- Preserve current compatibility fields and existing rendering behavior unless a test demonstrates an integrity defect.

**Non-Goals:**

- Replacing PyMuPDF or adding a second PDF extraction pipeline.
- Fabricating native merge metadata that PyMuPDF does not expose.
- Treating LaTeX text as the authoritative mathematical representation.
- Migrating persisted application tables or changing unrelated public APIs.
- Updating render pins or expected transcriptions solely to make tests pass.
- Claiming full corpus readiness while known baseline failures or unavailable source fixtures remain.

## Decisions

### D1: Add a strict source-reference index to immutable evidence

**Decision:** Add strict parsing and indexing for `SourceReference.stable_id`, native element references, and transformation IDs. Completeness will resolve references by document, page, element type, native position, extraction ID, and transformation source. A nonempty string alone is not valid evidence.

```python
# src/learning_platform/pipeline/document/extraction/models.py
@classmethod
def from_stable_id(cls, value: str) -> "SourceReference":
    """Parse the canonical stable reference format without guessing."""
    prefix, extraction = value.rsplit("@", 1)
    document, page_marker, page, element_type, position = prefix.split("/", 4)
    if page_marker != "page" or not document or not extraction or not element_type:
        raise ValueError("invalid source reference")
    native_position = () if position == "root" else tuple(
        int(item) for item in position.split(".")
    )
    if any(item < 0 for item in native_position):
        raise ValueError("native position must be non-negative")
    return cls(
        document_id=document,
        page_number=int(page),
        element_type=element_type,
        native_position=native_position,
        extraction_id=extraction,
    )
```

**Alternative considered:** Continue treating `element_ref` as opaque. Rejected because wrong-document, stale, wrong-type, and nonexistent references remain undetectable.

**Rationale:** The existing stable ID already contains the identity components required for deterministic resolution. Parsing it creates a small, backward-compatible authority boundary.

**Trade-offs:** Older external parser references that do not use the stable format become explicit unresolved outcomes instead of being accepted. This is intentional and is reported in the completeness ledger.

---

### D2: Make completeness an element-accounting ledger

**Decision:** Extend `CompletenessReport` with a deterministic accounting ledger and layer reconciliation findings. Counts remain diagnostic; element-level outcomes determine status. The ledger uses these outcomes: `represented`, `transformed`, `excluded`, `unsupported`, `failed`, `unresolved`, and `not_applicable`.

```python
# src/learning_platform/pipeline/document/completeness.py
AccountingOutcome = Literal[
    "represented", "transformed", "excluded", "unsupported",
    "failed", "unresolved", "not_applicable",
]

accounting_row = {
    "layer": "archive",
    "category": "text_span",
    "source_id": "doc-1/page/1/span/0.0.0@page-1",
    "outcome": "represented",
    "reason": "canonical paragraph retains the span reference",
    "target_id": "node-id",
}
```

The verifier will accept an optional `ExtractionArchive` in addition to the evidence object. It will validate archive identity, evidence digest, manifest schema/document/page identity, assets, native census observations, normalized source references, canonical references, and supplied transformations. If a layer cannot be inspected, the result is `unresolved` or `partial`, never complete.

**Alternative considered:** Compare aggregate counts across all layers. Rejected because characters, spans, image resources, image occurrences, drawings, table cells, and canonical nodes have legitimate many-to-one and one-to-many mappings.

**Rationale:** A ledger can express both valid transformations and integrity failures while retaining the existing compact inventory summaries.

**Trade-offs:** Reports become larger and schema versioning is required. The report schema will move to version `2`; no database migration is needed because reports are embedded metadata and newly generated.

---

### D3: Add one internal table topology and preserve compatibility projections

**Decision:** Add `TableTopology`, `PhysicalTableCell`, `LogicalTableCell`, and topology validation as pure internal models. Lattice and inferred-grid paths will adapt into this model. Existing `Block.table_cells`, `table_cell_spans`, `table_cell_rowspans`, and `MatrixedGroup` fields remain derived compatibility projections during this implementation.

```python
# src/learning_platform/pipeline/document/table_topology.py
@dataclass(frozen=True, slots=True)
class LogicalTableCell:
    row: int
    column: int
    rowspan: int = 1
    colspan: int = 1
    state: str = "observed_content"
    merge_origin: tuple[int, int] | None = None
    physical_cells: tuple[tuple[int, int], ...] = ()
    source_references: tuple[str, ...] = ()
    provenance: str = "observed"
    confidence: float | None = None


@dataclass(frozen=True, slots=True)
class TableTopology:
    rows: int
    columns: int
    cells: tuple[LogicalTableCell, ...]
    status: str = "valid"
    findings: tuple[dict[str, object], ...] = ()
```

Physical slots are classified independently as `observed_content`, `physical_empty`, `merged_continuation`, `missing_geometry`, `extraction_failed`, `logical_absence`, `geometry_uncertain`, or `unresolved`. A blank or `None` PyMuPDF cell is never automatically a merged continuation. Inferred merges retain physical source slots, geometry, rule evidence, method, and confidence.

**Alternative considered:** Rewrite both table builders around a new model immediately. Rejected because existing repair, ledger, title/header, and fixture behavior depends on compatibility fields.

**Rationale:** An adapter and validator establish one contract without discarding useful existing heuristics.

**Trade-offs:** Some existing path-specific fields will temporarily duplicate topology information. They remain explicitly derived and can be removed only after downstream consumers migrate.

---

### D4: Make mathematical structure and outcome additive

**Decision:** Extend `MathToken` and `MathNode` with source ownership and add a `MathReconstructionResult` in the additive `math_reconstruction.py` module. Preserve `parse_equation() -> MathNode | None`, `MathNode.to_latex()`, and `_equation_latex() -> str` as compatibility wrappers. This foundation serializes the result for later emitter/completeness integration without editing those modules in this phase.

```python
# src/learning_platform/pipeline/document/math_reconstruction.py
@dataclass(frozen=True, slots=True)
class MathReconstructionResult:
    status: str
    node: MathNode | None
    latex: str
    fallback_text: str
    warnings: tuple[str, ...] = ()
    unsupported_constructs: tuple[str, ...] = ()
    diagnostics: tuple[str, ...] = ()
    source_references: tuple[str, ...] = ()
    transformation_ids: tuple[str, ...] = ()
```

`MathNode.to_dict()` will retain `kind`, `text`, children, token indexes, references, bounding box, and inference classification. Unsupported or failed parsing remains preserved as text with `preserved_unresolved`, `unsupported`, or `extraction_failure`; it is never reported as reconstructed merely because a nonempty LaTeX string exists.

**Alternative considered:** Replace the current math parser with a third-party symbolic parser. Rejected because the existing parser encodes geometry-specific PDF behavior and replacement would discard tested capabilities.

**Rationale:** The current parser already builds nested trees for supported constructs. Persisting its ownership and an explicit result is the smallest change that satisfies the review without changing output semantics.

**Trade-offs:** Unsupported constructs remain unresolved until a parser extension is implemented. Existing LaTeX pins remain authoritative for compatibility, while the structural metadata becomes the integrity authority.

---

### D5: Enforce observable resource limits at capture boundaries

**Decision:** Add a typed resource-limit configuration and enforce limits where page, text, image, drawing, table, OCR, and math work is admitted. Every limit refusal creates an extraction failure or coverage record with the configured and observed values.

```python
# src/learning_platform/pipeline/document/extraction/limits.py
@dataclass(frozen=True, slots=True)
class ExtractionLimits:
    max_pages: int | None = None
    max_text_characters: int | None = None
    max_images: int | None = None
    max_image_bytes: int | None = None
    max_drawings: int | None = None
    max_table_cells: int | None = None
    max_ocr_regions: int | None = None
    max_math_depth: int | None = None
```

**Alternative considered:** Rely only on process-level timeouts and memory limits. Rejected because they do not identify which source element was omitted or distinguish controlled refusal from corruption.

**Rationale:** Limits belong at the stage that observes the bounded quantity and can retain source identity.

**Trade-offs:** Defaults must remain permissive to avoid changing ordinary behavior. Qualification tests will exercise explicit low limits; production defaults remain unset unless the existing configuration contract supplies values.

## Data Storage

No relational or persistent schema migration is required. Extraction archives remain filesystem artifacts with `manifest.json`, `evidence.json`, and content-addressed assets. The following additive serialized fields are versioned through existing schema/version metadata:

- `CompletenessReport.schema_version = "2"` and `accounting` rows.
- Page/table evidence limitation and topology metadata in existing extraction/layout payloads.
- Canonical equation metadata under `math_reconstruction`.
- Canonical table metadata under `table_topology`.
- Qualification evidence under `verification/fixtures/phase4/`.

Existing fields remain readable. New fields have defaults so older in-memory layouts and archives can be inspected as partial when they do not contain the new evidence. No old archive is reinterpreted as having merge or math facts it did not capture.

## Data Structures

### Completeness accounting row

```text
layer: native | archive | normalized | canonical | transformation | asset
category: page | text_block | text_line | text_span | character | word | image_resource | image_occurrence | drawing | table | table_row | table_cell | link | annotation | widget | ocr_region | transformation | node | equation | topology
source_id: stable source identity or scoped census identity
target_id: optional normalized/canonical identity
outcome: represented | transformed | excluded | unsupported | failed | unresolved | not_applicable
reason: deterministic explanation
```

### Table topology states

`observed_content`, `physical_empty`, `merged_continuation`, `missing_geometry`, `extraction_failed`, `logical_absence`, `geometry_uncertain`, and `unresolved` are mutually meaningful states. `provenance` is `native`, `inferred`, `compatibility`, or `unresolved`; native merge provenance is only used when the provider explicitly exposes it.

### Math reconstruction result

The result contains a status, optional authoritative structural node, compatibility LaTeX, fallback text, warnings, unsupported constructs, diagnostics, source references, and transformation IDs. Structure serialization is deterministic JSON with sorted keys and ordered child lists.

## Interfaces

### Internal verification interface

`verify_completeness(evidence, layouts, nodes, *, archive=None, native_census=None, archive_assets=None, node_validation_failures=None)` returns a `CompletenessReport`. Existing callers may omit `archive` during migration; the report then records archive identity as unresolved rather than claiming complete certification.

### Internal table interface

`build_table_topology(...)` returns a `TableTopology` and `validate_table_topology(topology)` returns a deterministic validation report. Emitters consume the topology when available and otherwise retain the existing compatibility projection with an explicit compatibility limitation.

### Internal math interface

`reconstruct_equation(tokens, ...)` returns `MathReconstructionResult`. `parse_equation()` and `_equation_latex()` remain wrappers for current callers. Emitter and completeness attachment is intentionally deferred; the result can be integrated under metadata without changing the existing `latex` field.

## Implementation Detail

### Phase 0: baseline and design

Record branch, commit, worktree, environment, current configured test result, relevant focused tests, existing implementation report, and current known failures. This design document is written before implementation. Baseline artifacts are written under `verification/fixtures/phase4/` and are never overwritten by a later result without a new filename.

### Phase 1: completeness and source-reference integrity

1. Add strict stable-ID parsing and document/page reference indexes.
2. Expand native census normalization to preserve category-specific identity and coverage without forcing count equality.
3. Add archive identity/evidence/asset validation to completeness.
4. Build accounting rows for captured, transformed, unsupported, failed, excluded, unresolved, and not-applicable elements.
5. Resolve every canonical reference and transformation ID.
6. Classify synthetic nodes explicitly and keep ordinary missing references unresolved.
7. Fail closed for unresolved mandatory references, discrepancies, corrupt archives, and element-level failures.
8. Add adversarial and positive completeness tests.

### Phase 2: table topology

1. Preserve native cell slot identity and explicit `None` geometry limitations in capture.
2. Add topology data structures and validator.
3. Adapt lattice physical cells and existing span proposals to topology.
4. Adapt inferred-grid cells, rowspans, colspans, and audit evidence to topology.
5. Validate before canonical emission.
6. Remap topology coordinates when title/header shells are split.
7. Project topology metadata into canonical table/cell metadata while retaining current spans.
8. Add synthetic topology cases and preserve existing real-fixture tests.

### Phase 3: mathematical reconstruction

1. Extend token ownership through token splitting, fusion, synthetic tokens, and deduplication.
2. Extend parser nodes with token/source ownership and deterministic serialization.
3. Add reconstruction result statuses and diagnostics.
4. Keep current parser and LaTeX wrappers unchanged for compatibility.
5. Attach result metadata to block equations, inline math, and table-cell equations.
6. Add tests for structure, provenance, nested ownership, fallback status, unsupported constructs, and deterministic rendering.

### Phase 4: qualification

Add focused evidence-producing tests for failure injection, determinism, archive round trips, resource limits, and performance. Run the existing configured full suite, relevant fixture suites, Ruff, mypy, and `git diff --check`. Compare results against the current baseline and report environment-dependent limitations explicitly.

## Migrations

No database migration is required. Implementation order is:

1. Add design and baseline artifacts.
2. Add source-reference parser/index and completeness ledger with backward-compatible defaults.
3. Update completeness callers to pass archive context.
4. Add table topology and validator without changing compatibility fields.
5. Add math result/provenance metadata without changing LaTeX or canonical required fields.
6. Add resource-limit and qualification artifacts.
7. Update implementation and qualification reports.

Archive schema changes must use optional/defaulted fields and explicit schema versions. Existing archives that lack topology or math metadata remain valid evidence for the facts they contain but cannot receive a stronger completeness claim than their available coverage supports.

## Testing Philosophy

### Completeness and reference integrity

Tests must construct small immutable evidence objects and deliberately remove or corrupt one layer at a time. Assertions must inspect accounting outcomes, reference diagnostics, status transitions, and report determinism. Positive tests must prove that characters-to-span-to-paragraph and resource-to-occurrence mappings are valid many-to-one and one-to-many transformations.

### Table topology

Tests must assert logical coordinates, physical ownership, state distinctions, merge origin, provenance, and validator findings. Rendered Markdown or HTML is insufficient. Existing ink-ledger and real-fixture tests remain regression coverage rather than being replaced.

### Mathematical reconstruction

Tests must inspect serialized node kinds, child relationships, token ownership, source references, geometry, status, and deterministic LaTeX. A nonempty LaTeX string is not success. Nested structures and fallback/unsupported outcomes must be explicit.

### Qualification and failure injection

Each injected failure must retain a typed failure or coverage record and produce the expected completeness status. Tests must verify that failures are not swallowed by broad exception handling or converted into empty content.

### Determinism

Repeated runs compare canonical JSON, evidence digests, archive manifests, source references, topology serialization, math structure, and completeness report IDs. Operational timestamps and host-specific diagnostics are excluded only where documented.

## Documentation Plan

### `docs/plans/pdf-extraction-integrity-and-reconstruction-design.md`

**Audience:** Maintainers and implementers. This document records the current architecture, additive contracts, migration order, interfaces, testing strategy, and risks.

### `docs/plans/pdf-extraction-integrity-and-reconstruction-report.md`

**Audience:** Reviewers and release owners. The implementation report will list modified files/functions/models, executed commands, observed results, known limitations, and the final readiness decision. It will distinguish implemented, unit-tested, independently verified, and unverified behavior.

### `verification/fixtures/phase4/`

**Audience:** Automated qualification and reviewers. JSON and text artifacts will preserve environment identity, focused results, determinism comparisons, failure-injection outcomes, resource-limit outcomes, performance measurements, and full-suite baseline comparison.

### `docs/learning_platform_Arch_Eng_Recommendations.md`

**Audience:** Future maintainers. Recommendations will be marked implemented only after documentation and executable evidence exist; unresolved qualification work remains open.

## Risks / Trade-offs

### Persisted evidence compatibility

**Risk:** Adding fields changes deterministic evidence or archive digests and can invalidate existing fixtures.

**Mitigation:** Use optional/defaulted fields, explicit schema versions, and preserve old compatibility projections. Never reinterpret missing fields as observed facts.

### False table merges

**Risk:** Geometry heuristics may overstate a merge in a borderless or damaged table.

**Mitigation:** Keep physical cells and merge proposals separate, require validator evidence, retain competing interpretations, and emit unresolved outcomes when evidence is insufficient.

### Math parser overconfidence

**Risk:** Existing fallback behavior can make unsupported or partially parsed expressions look successful.

**Mitigation:** Add explicit result statuses and structural metadata while retaining fallback text. Completeness treats unresolved mathematical outcomes as non-complete where the expression is mandatory.

### Existing baseline failures

**Risk:** Current table, figure, equation, render-pin, and environment-dependent OCR failures may obscure whether new integrity tests pass.

**Mitigation:** Record a fresh baseline, run focused suites separately, and compare full-suite results by test node ID without weakening or skipping failures.

### Resource limits changing production behavior

**Risk:** Aggressive defaults could refuse documents that currently process.

**Mitigation:** Make limits explicit configuration, leave ordinary defaults compatible, and qualify low-limit behavior in dedicated tests with observable failure evidence.

### Qualification source availability

**Risk:** The complete source PDF for existing 18-page comparison artifacts is absent from the repository.

**Mitigation:** Report those artifacts as historical/unreproducible, qualify available repository fixtures, and do not claim independent regeneration.

### Architecture documentation drift

**Risk:** There is no `docs/dev/architecture.md`, so a future architecture overview may omit the new contracts.

**Mitigation:** Keep this design and implementation report authoritative for this change and record the missing architecture document explicitly.

# Phase 2 Table Reconstruction Data Model

## Status

This document proposes additive internal contracts. It does not authorize implementation and does not claim that the proposed fields currently exist. Existing `TableTopology`, `TableCandidateObservation`, `Block`, `MatrixedGroup`, and extraction models remain compatibility authorities until migration gates pass.

## Model goals

The model must preserve four distinct things without collapsing them:

1. Native observations captured from the PDF or an ingestion provider.
2. Detector-specific candidate interpretations.
3. Detector-independent physical and logical reconstruction.
4. Canonical projection and its validation outcome.

Every derived record must retain a stable path to the source evidence that caused it.

## Responsibility separation

The data model deliberately keeps four contracts separate:

- `NormalizedTableEvidence` describes what a detector/provider observed.
- The reconstruction input/output contract describes how normalized observations become provisional rows, columns, occupancy, and mappings.
- `TableReconciliation` describes how competing provisional observations are compared and which conflicts remain.
- `TableTopology` stores the resulting physical/logical structure and validates bounds, ownership, dispositions, and serialization.

`table_topology.py` must not become the implementation home for detector adapters, boundary clustering heuristics, candidate precedence, or canonical emission. A small evidence or reconstruction module is acceptable only when it preserves these contracts and avoids duplicating existing detector algorithms.

## Stage A normalization envelope

Stage A normalizes observations without accepting a table structure. The envelope is conceptually a page-local immutable record:

```python
@dataclass(frozen=True, slots=True)
class NormalizedTableEvidence:
    candidate_id: str
    detector: str
    strategy: str
    status: TableCandidateStatus
    page_number: int
    bbox: BBox | None
    coordinate_system: str
    original_bbox: BBox | None = None
    boundaries: tuple[TableBoundaryEvidence, ...] = ()
    physical_cells: tuple[PhysicalTableCell, ...] = ()
    source_references: tuple[str, ...] = ()
    source_line_ids: tuple[str, ...] = ()
    source_span_ids: tuple[str, ...] = ()
    source_drawing_ids: tuple[str, ...] = ()
    frame_id: str | None = None
    evidence_kinds: tuple[TableEvidenceKind, ...] = ()
    claimed_dimensions: tuple[int, int] | None = None
    confidence: ConfidenceVector = ConfidenceVector()
    competing_candidate_ids: tuple[str, ...] = ()
    missing_evidence: tuple[str, ...] = ()
    conflicts: tuple[str, ...] = ()
    diagnostics: tuple[str, ...] = ()
```

This envelope is an internal design contract. It may be represented by Pydantic models, frozen dataclasses, or compatible existing models after implementation review. The critical properties are immutable source identity, deterministic serialization, explicit status, and no ownership mutation.

## Identity, namespace, and coordinate contracts

Candidate identity is deterministic and page-scoped. The proposed identity input is a canonical serialization of document identity, page number, detector name, strategy, normalized candidate bbox, claimed dimensions, and sorted primary source references:

```text
candidate_id = sha256(
    schema_version + document_id + page_number + detector + strategy
    + normalized_bbox + rows + columns + sorted(source_reference_ids)
).hexdigest()
```

The digest is an identity key, not a confidence score. Equivalent repeated extraction runs produce the same ID when the captured source and schema version are the same. A changed extraction ID or schema version intentionally creates a new evidence identity rather than pretending continuity.

Stable namespaces are explicit:

| Namespace | Meaning | Relationship to extraction |
| --- | --- | --- |
| `doc:` | Stable document identity | Derived from the existing document identity contract. |
| `page:` | Captured page identity | Includes document ID, page number, and extraction ID. |
| `span:` | Native text span identity | Uses the existing `SourceReference` native position and extraction ID. |
| `line:` | Stable captured/segmented line identity | Derived from page identity, native block/line position, and transformation lineage; synthetic fragments retain parent line IDs plus a deterministic fragment suffix. |
| `draw:` | Native drawing identity | Uses page identity and drawing native position. |
| `boundary:` | Normalized boundary identity | Hashes candidate ID, axis, normalized coordinate interval, kind, detector, and sorted supporting source IDs. |
| `candidate:` | Normalized table candidate identity | Uses the candidate formula above. |
| `cell:` | Physical or logical cell identity | Uses table/candidate identity plus coordinate and topology schema version. |

All geometry carries the existing normalized MuPDF top-left/y-down point coordinate-system name. `original_bbox` preserves the producer observation; `bbox` is the normalized value in the declared coordinate system. A missing source reference is represented by an empty reference tuple plus a required `missing_source_reference` diagnostic and unresolved/degraded status; it is not represented by a fabricated ID.

Duplicate source references are detected by namespace-qualified ID uniqueness within a candidate and by source-atom disposition checks at validation. Duplicate references in supporting evidence are allowed only when they are structural support records, not content ownership claims.

## Boundary identity

`TableBoundaryEvidence` requires an explicit `boundary_id`:

```python
@dataclass(frozen=True, slots=True)
class TableBoundaryEvidence:
    boundary_id: str
    axis: Literal["x", "y"]
    coordinate: float
    start: float
    end: float
    kind: TableEvidenceKind
    detector: str
    source_references: tuple[str, ...] = ()
    source_line_ids: tuple[str, ...] = ()
    source_drawing_ids: tuple[str, ...] = ()
    confidence: float | None = None
    observed: bool = True
    continuity: Literal["continuous", "fragmented", "missing", "conflicted"] = "continuous"
    notes: tuple[str, ...] = ()
```

The boundary ID is generated from the candidate ID, axis, coordinates rounded only according to the existing coordinate serialization policy, kind, detector, and sorted support IDs. Boundary evidence is structural support and may be referenced by multiple adjacent cells; this is not duplicate content ownership.

## Deep immutability

Frozen dataclasses are insufficient when they contain mutable dictionaries. The final implementation must not use a mutable `dict` for frozen confidence or metadata fields. Preferred dependency-free forms are tuples of sorted immutable pairs:

```python
ConfidenceValues = tuple[tuple[str, float | None], ...]


@dataclass(frozen=True, slots=True)
class ConfidenceVector:
    values: ConfidenceValues = ()

    def as_dict(self) -> dict[str, float | None]:
        return dict(self.values)
```

Equivalent Pydantic models should use `ConfigDict(frozen=True)` with tuples and recursively frozen nested records. No mutable mapping may be exposed as a stored field of a frozen evidence/topology record.

## Existing-model compatibility

The current `PhysicalTableCell` and `LogicalTableCell` are frozen dataclasses with `__post_init__` normalization of enum values, bboxes, physical coordinate tuples, source-reference tuples, and provenance. Additive fields must be appended while preserving those behaviors:

```python
# Existing behavior that must remain in __post_init__:
object.__setattr__(self, "state", CellState(self.state))
object.__setattr__(self, "provenance", ProvenanceKind(self.provenance))
object.__setattr__(self, "physical_cells", tuple(tuple(c) for c in self.physical_cells))
object.__setattr__(self, "source_references", tuple(self.source_references))
```

New source-line/span/observation IDs must likewise normalize to sorted tuples where order is not semantic. Existing constructor defaults and serialized field names remain readable. Compatibility conversion must be tested against the actual definitions in `document/table_topology.py`, not implemented by replacing the models with the examples in this document.

Stage A normalization rules:

1. Preserve page coordinates in the existing MuPDF top-left/y-down point system.
2. Preserve original detector coordinates even when a normalized bbox is also recorded.
3. Store observed rules and inferred boundaries separately through `observed` and `kind`.
4. Store source references by stable ID, never Python object identity.
5. Record unavailable geometry or source references as missing evidence, not empty success.
6. Preserve detector-local rejection reasons and audits.
7. Never derive logical spans, occupancy, or canonical cells in the normalization step.

## Logical reconstruction input/output contract

The reconstruction boundary consumes normalized evidence and returns a provisional topology plus findings. It does not consume mutable `Block` ownership as its authority.

```python
@dataclass(frozen=True, slots=True)
class LogicalReconstructionInput:
    candidate_id: str
    page_number: int
    coordinate_system: str
    region_bbox: BBox
    observations: tuple[NormalizedTableEvidence, ...]
    source_lines: tuple[str, ...] = ()
    source_spans: tuple[str, ...] = ()
    iteration_limit: int = 32


@dataclass(frozen=True, slots=True)
class LogicalReconstructionOutput:
    topology: "TableTopology"
    row_boundary_ids: tuple[str, ...] = ()
    column_boundary_ids: tuple[str, ...] = ()
    unresolved_source_ids: tuple[str, ...] = ()
    findings: tuple["TopologyFinding", ...] = ()
    iterations: int = 0
    terminated_by: str = "evidence_exhausted"
```

The output is provisional until reconciliation and conservation validation complete. `terminated_by` is one of `evidence_exhausted`, `no_safe_boundary`, `conflict`, `resource_limit`, or `completed`; a non-completed value cannot silently produce an accepted topology.

## Proposed enums

```python
from enum import StrEnum


class TableEvidenceKind(StrEnum):
    NATIVE_CELL = "native_cell"
    HORIZONTAL_RULE = "horizontal_rule"
    VERTICAL_RULE = "vertical_rule"
    RULE_INTERSECTION = "rule_intersection"
    RULE_TILE = "rule_tile"
    FRAME = "frame"
    TEXT_BOX = "text_box"
    TEXT_GUTTER = "text_gutter"
    TEXT_ALIGNMENT = "text_alignment"
    ROW_BAND = "row_band"
    IMAGE_EDGE = "image_edge"
    OCR = "ocr"


class TableOccupancy(StrEnum):
    POPULATED = "populated"
    EMPTY = "empty"
    SPANNED = "spanned"
    UNRESOLVED = "unresolved"


class TableDisposition(StrEnum):
    REPRESENTED = "represented"
    TRANSFORMED = "transformed"
    MERGED = "merged"
    EXPLICIT_EMPTY = "explicit_empty"
    LOGICAL_ABSENCE = "logical_absence"
    UNSUPPORTED = "unsupported"
    FAILED = "failed"
    UNRESOLVED = "unresolved"


class TableCandidateStatus(StrEnum):
    PROPOSED = "proposed"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    DEGRADED = "degraded"
    UNRESOLVED = "unresolved"
    ERROR = "error"
```

The existing `CellState`, `ProvenanceKind`, and `TableTopology.status` values should remain readable and serializable. A compatibility mapping should translate them to the new logical occupancy/disposition vocabulary rather than replacing old persisted values in one step.

## Boundary evidence usage

`TableBoundaryEvidence` is defined once in the identity section above. Candidate observations reference boundaries by `boundary_id` and preserve the complete boundary record. `source_references` are immutable extraction references; `source_line_ids` and `source_drawing_ids` are stable evidence identifiers within the captured page. Object identity and list order are not valid provenance.

## Candidate observation extension

The current Pydantic `TableCandidateObservation` stores strategy, status, bbox, dimensions, evidence strings, confidence, cells, and diagnostics. The proposed additive fields are:

```python
class TableCandidateObservation(BaseModel):
    strategy: str
    status: Literal[
        "accepted", "rejected", "proposed", "degraded", "unresolved", "error"
    ]
    reason: str = ""
    bbox: BBox | None = None
    rows: int = 0
    columns: int = 0
    geometry_status: Literal[
        "captured", "provider", "inferred", "unavailable"
    ] = "unavailable"
    evidence: list[str] = Field(default_factory=list)
    confidence: float | None = None
    cells: list[list[str]] = Field(default_factory=list)
    diagnostics: list[str] = Field(default_factory=list)

    candidate_id: str = ""
    detector: str = ""
    source_references: list[str] = Field(default_factory=list)
    boundaries: list[TableBoundaryEvidence] = Field(default_factory=list)
    row_boundary_ids: list[str] = Field(default_factory=list)
    column_boundary_ids: list[str] = Field(default_factory=list)
    claimed_source_line_ids: list[str] = Field(default_factory=list)
    claimed_source_span_ids: list[str] = Field(default_factory=list)
    competing_candidate_ids: list[str] = Field(default_factory=list)
    rejection_codes: list[str] = Field(default_factory=list)
```

The original fields remain a compatibility summary. The new fields preserve structured evidence rather than encoding it only in free-form evidence strings.

## Physical observations

`PhysicalTableCell` already contains row, column, state, content, bbox, source references, and merge origin. The additive design is:

```python
@dataclass(frozen=True, slots=True)
class PhysicalTableCell:
    row: int
    column: int
    state: CellState | str = CellState.PHYSICAL_EMPTY
    content: str | None = None
    bbox: BBox | None = None
    source_references: tuple[str, ...] = ()
    source_line_ids: tuple[str, ...] = ()
    source_span_ids: tuple[str, ...] = ()
    observation_ids: tuple[str, ...] = ()
    detector: str = ""
    geometry_status: str = "observed"
    merge_origin: tuple[int, int] | None = None
    disposition: TableDisposition | str = TableDisposition.UNRESOLVED
```

For native cells, `detector` and geometry are native/provider evidence. For matrixed and inferred cells, the physical cell is a derived observation and must identify the line/span/rule observations used to form it. A compatibility cell with no source links is not eligible for a successful source-backed topology unless its content is explicitly marked unresolved.

## Logical cells and occupancy

`LogicalTableCell` already models an origin, row/column spans, state, merge origin, physical cells, source references, provenance, confidence, and merge provenance. Additive fields should be:

```python
@dataclass(frozen=True, slots=True)
class LogicalTableCell:
    row: int
    column: int
    rowspan: int = 1
    colspan: int = 1
    occupancy: TableOccupancy = TableOccupancy.UNRESOLVED
    state: CellState | str = CellState.UNRESOLVED
    merge_origin: tuple[int, int] | None = None
    physical_cells: tuple[tuple[int, int], ...] = ()
    source_references: tuple[str, ...] = ()
    source_line_ids: tuple[str, ...] = ()
    source_span_ids: tuple[str, ...] = ()
    boundary_evidence_ids: tuple[str, ...] = ()
    provenance: ProvenanceKind | str = ProvenanceKind.UNRESOLVED
    confidence: float | None = None
    merge_provenance: MergeProvenance | None = None
```

`occupancy=SPANNED` is used for a coordinate-level continuation record only if the existing topology representation requires explicit continuation cells. If the topology stores only origins, `coordinate_dispositions` remains the authoritative coverage map and the projection must not emit covered cells twice.

## Reconciliation record

```python
@dataclass(frozen=True, slots=True)
class TableReconciliation:
    table_id: str
    candidate_ids: tuple[str, ...] = ()
    accepted_candidate_ids: tuple[str, ...] = ()
    rejected_candidate_ids: tuple[str, ...] = ()
    unresolved_candidate_ids: tuple[str, ...] = ()
    precedence_reason: str = ""
    conflicts: tuple[TopologyFinding, ...] = ()
    agreements: tuple[str, ...] = ()
    missing_evidence: tuple[str, ...] = ()
    status: str = "unresolved"
```

The reconciliation record belongs inside or alongside `TableTopology` and must serialize deterministically. Candidate IDs are stable and sorted for equivalent evidence sets.

## TableTopology additive contract

The existing `TableTopology` should gain additive fields rather than a parallel model:

```python
@dataclass(frozen=True, slots=True)
class TableTopology:
    rows: int
    columns: int
    cells: tuple[LogicalTableCell, ...] = ()
    physical_cells: tuple[PhysicalTableCell, ...] = ()
    status: str = "unresolved"
    observation_status: str = "unresolved"
    findings: tuple[TopologyFinding, ...] = ()
    coordinate_dispositions: tuple[tuple[int, int, str], ...] = ()
    physical_dispositions: tuple[tuple[int, int, str], ...] = ()
    boundary_evidence: tuple[TableBoundaryEvidence, ...] = ()
    candidate_observations: tuple[TableCandidateObservation, ...] = ()
    reconciliation: TableReconciliation | None = None
    content_conservation: str = "unresolved"
    confidence: ConfidenceVector = ConfidenceVector()
```

The exact Pydantic/dataclass boundary must follow the existing module style. The example is a contract sketch, not copy-paste implementation.

## Physical-to-logical mapping

The mapping must be explicit in both directions:

```text
source reference → physical observation → logical cell origin/continuation → canonical cell
```

Every logical cell lists its contributing physical coordinates and source IDs. Every physical cell lists its logical owner or disposition. The validator rejects a logical cell that references an unobserved physical coordinate unless the reference is explicitly unresolved and the topology is degraded/unresolved.

## Content ownership versus structural support

The accounting universe has separate sets because content and structure have different sharing rules.

```text
ContentAtoms = source characters/spans/lines that carry extracted content
PhysicalObservations = native or derived cell positions
StructuralEvidence = rules, drawing segments, frames, gutters, alignments, image edges
LogicalCoordinates = every (row, column) in the reconstructed R × C grid
```

Content ownership is exclusive at the smallest reliable source atom. A line containing multiple spans may be partitioned only at an existing word/span boundary or represented as a whole line; a span containing multiple characters is not partially owned unless the existing word-slice contract proves an exact partition. The content equation is:

```text
ContentAtoms = represented_once
             ⊔ explicitly_unresolved
             ⊔ explicitly_unassigned_flow
             ⊔ extraction_failed
```

The sets are disjoint. A successful accepted table requires every claimed content atom to be in `represented_once`; unassigned flow is allowed only for content outside the accepted table candidate.

Structural evidence is not exclusive. One rule segment may support two adjacent cells or multiple candidate observations. Its accounting is:

```text
StructuralEvidence = observed_or_inferred_support
                   ⊔ missing
                   ⊔ conflicted
                   ⊔ unsupported
```

Structural references may be shared, but every reference records its support role and candidate/boundary IDs. Sharing a boundary does not duplicate content.

Physical-to-logical accounting is exclusive by physical observation:

```text
PhysicalObservations = represented
                      ⊔ transformed
                      ⊔ merged
                      ⊔ explicit_empty
                      ⊔ unsupported
                      ⊔ failed
                      ⊔ unresolved
```

Logical-coordinate accounting is exhaustive and exclusive:

```text
LogicalCoordinates = logical_cell
                   ⊔ spanned_continuation
                   ⊔ explicit_logical_absence
                   ⊔ unresolved
```

`audit_ink()` remains useful for line/span identity, exact partition, bbox containment, fragments, duplicates, foreign leaves, and unowned content. It does not account for structural evidence or logical-coordinate coverage. The additional topology accounting must therefore validate the four partitions above and cross-check each content atom, physical observation, and logical coordinate against its owner/disposition.

## Confidence and ambiguity

Confidence is dimension-specific:

```python
{
    "region": 0.0,
    "rows": 0.0,
    "columns": 0.0,
    "occupancy": 0.0,
    "spans": 0.0,
    "reconciliation": 0.0,
}
```

No arithmetic average may turn a failed conservation result into a passing candidate. Equal candidates carry `status="unresolved"`, competing IDs, and a stable finding such as `ambiguous_candidate_match`.

## Canonical compatibility

During migration, `Block.table_cells`, `table_cell_lines`, span lists, and `MatrixedGroup.cells` remain available. The resolver should populate them from the accepted topology projection or mark them as compatibility views. The emitter should compare the compatibility view with topology and refuse normal success when they disagree. Existing canonical metadata fields such as `source`, `table_topology`, `source_coordinates`, `row_span`, and `col_span` remain the external contract.

## Serialization and versioning

New fields must be additive, deterministic, and backward-readable. Missing fields in old persisted topology mean `unresolved` or `compatibility_projection`, not successful native evidence. Stable ordering is required for candidates, boundary evidence, dispositions, source IDs, findings, and conflict records.

## Explicit non-capabilities

The proposed model does not itself prove rotated-table support, cross-page continuation, nested table hierarchy, shaded-table semantics, or scanned image-only reconstruction. Those capabilities require separate evidence producers and qualification fixtures listed in the Phase 2 test strategy.

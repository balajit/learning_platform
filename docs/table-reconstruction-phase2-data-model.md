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

Identity has two deliberately different layers. Stable source identity identifies the source artifact and document/page location; extraction-instance identity identifies one deterministic capture configuration and schema. Evidence IDs include the extraction instance, while an equivalent repeated run reuses that ID. A changed source artifact, extraction configuration, or extraction schema creates a new extraction instance and therefore new evidence IDs.

The identity records are:

| Record | Definition | Stability |
| --- | --- | --- |
| `document_id` | Existing stable logical document identity, independent of a run. | Stable while the logical source document is unchanged. |
| `source_artifact_digest` | SHA-256 of the source PDF bytes, using lowercase hexadecimal encoding. | Changes when source bytes change. |
| `extraction_run_id` / `extraction_id` | Existing deterministic capture identity derived from the document/source/configuration/schema payload. | Stable for equivalent repeated extraction; changes when source, configuration, or schema changes. |
| `schema_version` | Version of the evidence serialization and identity contract. | Changes only on an intentional schema migration. |
| `page_id` | Canonical `page:{document_id}:{source_artifact_digest}:{page_number}:{extraction_id}` value. | Stable only for the same source and extraction instance. |
| `candidate_id` | Hash of the canonical candidate identity payload below. | Stable for equivalent evidence in the same extraction instance. |
| `boundary_id` | Hash of the canonical boundary payload below. | Stable for equivalent normalized boundary evidence. |
| `table_id` | Canonical table identity derived from `ownership_scope_id`, page identity, and the reconciled table region. | Stable for equivalent reconciliation output in one extraction instance. |
| `physical_observation_id` | Hash of `page_id`, `table_id`, `ownership_scope_id`, observation kind, physical coordinate, and observation ordinal/digest. | Globally qualified within the evidence namespace; never a bare row/column pair. |
| `cell_id` | Hash of `table_id`, `ownership_scope_id`, physical/logical coordinate, cell kind, and topology schema version. | Stable for equivalent topology in the same table identity. |

Candidate identity is deterministic and page-scoped. The candidate input is a canonical serialization of the schema version, page identity, detector, strategy, normalized candidate bbox, claimed dimensions, and sorted primary source-reference IDs:

```text
candidate_id = "candidate:" + sha256(utf8(canonical_json({
    "schema_version": schema_version,
    "page_id": page_id,
    "detector": detector,
    "strategy": strategy,
    "bbox": round_bbox(normalized_bbox, coordinate_precision),
    "rows": rows,
    "columns": columns,
    "source_reference_ids": sorted(unique(source_reference_ids)),
}))).hexdigest()
```

`canonical_json` uses UTF-8, sorted object keys, no insignificant whitespace, explicit `null`, decimal numbers normalized by the existing coordinate serialization policy, and arrays in documented semantic order. `round_bbox` uses that existing policy; the design must not introduce a second geometry tolerance. Native/source-reference order is sorted for set-like fields, while source order is retained for ordered content atoms. The digest is an identity key, not a confidence score.

### Identity test vectors

The following vectors use `coordinate_precision` already defined by the existing coordinate serialization policy and the exact canonical JSON rules above. The first vector is the baseline; the equivalent vector repeats the same payload and must produce the same ID. Each changed field must produce the listed independent ID.

| Vector | Changed input | Expected candidate ID |
| --- | --- | --- |
| Equivalent repeated run | No change from baseline | `candidate:07e8dba2a558155f549b4d933ba71bbce50a6cb53d11d4142fe68ecdfef9552b` |
| Changed source document | `page_id=page:doc:def456:1:run-b` | `candidate:b2400179cae3986c8dc10531ac55d047c6baeb7d1600cc76a569df3a726a2f05` |
| Changed schema | `schema_version=table-evidence-2` | `candidate:a78632fc00ef43cccace6b2b3f02109e6b5b038acced3281b911f995fa0b4795` |
| Changed extraction configuration | `strategy=strict-lines-v2` | `candidate:5f6e4f9588063f058bb68f2193bc24033555ee8938e21727f1e24ae4102f7936` |
| Changed geometry | `bbox=[10.0,20.0,101.0,200.0]` | `candidate:5acbc5429640f6d2f8b047d244cfe7d725cef7698862595f92720cbef72818c2` |
| Changed source references | Replace span/1 with span/2 | `candidate:a1ba5d4e48092f2b7b479360a13a4fc1cd87c58530e3d5ea7e60e831b97685d0` |

Baseline payload: `schema_version=table-evidence-1`, `page_id=page:doc:abc123:1:run-a`, detector `lattice`, strategy `strict-lines`, bbox `[10.0,20.0,100.0,200.0]`, rows `3`, columns `2`, and source references `doc/page/1/span/0@run-a` and `doc/page/1/span/1@run-a`. These are documentation test vectors, not implementation-generated expected outputs.

Stable namespaces are explicit:

| Namespace | Meaning | Relationship to extraction |
| --- | --- | --- |
| `doc:` | Stable document identity | Derived from the existing document identity contract. |
| `page:` | Captured page identity | Includes document ID, source artifact digest, page number, and extraction ID. |
| `span:` | Native text span identity | Uses the existing `SourceReference` native position and extraction ID. |
| `line:` | Stable captured/segmented line identity | Derived from page identity, native block/line position, and transformation lineage; synthetic fragments retain parent line IDs plus a deterministic fragment suffix. |
| `draw:` | Native drawing identity | Uses page identity and drawing native position. |
| `boundary:` | Normalized boundary identity | Hashes candidate ID, axis, normalized coordinate interval, kind, detector, and sorted supporting source IDs. |
| `candidate:` | Normalized table candidate identity | Uses the candidate formula above, including page identity and extraction instance. |
| `cell:` | Physical or logical cell identity | Uses table/candidate identity plus coordinate and topology schema version. |
| `physical:` | Physical observation identity | Includes page, table, ownership scope, coordinate, observation kind, and deterministic observation digest. |

All geometry carries the existing normalized MuPDF top-left/y-down point coordinate-system name. `original_bbox` preserves the producer observation; `bbox` is the normalized value in the declared coordinate system. A missing source reference is represented by an empty reference tuple plus a required `missing_source_reference` diagnostic and unresolved/degraded status; it is not represented by a fabricated ID. Mapping validation requires `physical_observation_id`, `table_id`, `ownership_scope_id`, `logical_cell_id`, `PhysicalTableCell.observation_id`, and `LogicalTableCell.cell_id` to resolve within the same table and ownership scope; the denormalized `logical_owner` must equal the authoritative mapping, including its table and scope.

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

The boundary ID is generated as `boundary:` plus SHA-256 of canonical JSON containing `schema_version`, `page_id`, `candidate_id`, axis, normalized rounded interval, kind, detector, and sorted support IDs. Boundary evidence is structural support and may be referenced by multiple adjacent cells; this is not duplicate content ownership. Logical and physical cell IDs use canonical JSON rather than tuple stringification, with coordinates and topology schema explicit.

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

## Candidate observation extension and immutability boundary

The current Pydantic `TableCandidateObservation` is a mutable operational compatibility model. Its existing list fields and current status literals (`accepted`, `rejected`, `proposed`, `error`) remain unchanged; it is not an immutable evidence record and must not be used as the conservation authority. The immutable `NormalizedTableEvidence`, `TableBoundaryEvidence`, ownership records, and topology records are the source-linked contracts. If structured fields are exposed through `TableCandidateObservation`, adapters must defensively copy them into immutable tuples before normalization.

The proposed additive compatibility fields are therefore explicitly operational and mutable:

```python
class TableCandidateObservation(BaseModel):
    strategy: str
    status: Literal["accepted", "rejected", "proposed", "error"]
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

The original fields remain a compatibility summary. The new fields preserve structured evidence rather than encoding it only in free-form evidence strings. Mutation of this operational object after normalization must not mutate normalized evidence, topology, or ownership records.

## Physical observations

`PhysicalTableCell` already contains row, column, state, content, bbox, source references, and merge origin. The additive design is:

```python
@dataclass(frozen=True, slots=True)
class PhysicalTableCell:
    observation_id: str
    table_id: str
    ownership_scope_id: str
    row: int
    column: int
    state: CellState | str = CellState.PHYSICAL_EMPTY
    content: str | None = None
    bbox: BBox | None = None
    source_references: tuple[str, ...] = ()
    source_line_ids: tuple[str, ...] = ()
    source_span_ids: tuple[str, ...] = ()
    observation_ids: tuple[str, ...] = ()
    logical_owner: "LogicalCellReference | None" = None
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
    cell_id: str
    table_id: str
    ownership_scope_id: str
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
    ownership_scope_id: str
    candidate_ids: tuple[str, ...] = ()
    accepted_candidate_ids: tuple[str, ...] = ()
    rejected_candidate_ids: tuple[str, ...] = ()
    unresolved_candidate_ids: tuple[str, ...] = ()
    precedence_reason: str = ""
    conflicts: tuple[TopologyFinding, ...] = ()
    agreements: tuple[str, ...] = ()
    missing_evidence: tuple[str, ...] = ()
    status: str = "unresolved"


@dataclass(frozen=True, slots=True)
class CandidateObservationSnapshot:
    """Immutable candidate summary stored by topology, not the mutable compatibility model."""

    candidate_id: str
    detector: str
    strategy: str
    status: TableCandidateStatus
    bbox: BBox | None = None
    rows: int = 0
    columns: int = 0
    source_reference_ids: tuple[str, ...] = ()
    boundary_ids: tuple[str, ...] = ()
    diagnostics: tuple[str, ...] = ()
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
    # These defaults are the actual current compatibility defaults and must
    # not be changed by the additive design.
    status: str = "valid"
    observation_status: str = "compatibility_projection"
    findings: tuple[TopologyFinding, ...] = ()
    coordinate_dispositions: tuple[tuple[int, int, str], ...] = ()
    physical_dispositions: tuple[tuple[int, int, str], ...] = ()
    boundary_evidence: tuple[TableBoundaryEvidence, ...] = ()
    candidate_observations: tuple[CandidateObservationSnapshot, ...] = ()
    reconciliation: TableReconciliation | None = None
    content_conservation: str = "unresolved"
    confidence: ConfidenceVector = ConfidenceVector()
    schema_version: str = "2"
    topology_id: str = ""
    ownership_scope_id: str = ""
    canonical_outcome: str = "rejected"
    source_verification: str = "not_verified"
    ownership_assignments: tuple["SourceOwnershipAssignment", ...] = ()
    physical_logical_mappings: tuple["PhysicalLogicalMapping", ...] = ()
    logical_coordinate_coverage: tuple["LogicalCoordinateCoverage", ...] = ()
    observed_structural_evidence: tuple["ObservedStructuralEvidence", ...] = ()
    missing_structural_obligations: tuple["MissingStructuralObligation", ...] = ()
```

The exact Pydantic/dataclass boundary must follow the existing module style. The example is a contract sketch, not copy-paste implementation. `status="valid"` and `observation_status="compatibility_projection"` retain their existing constructor and serialization meanings; they do not imply source verification. New `canonical_outcome="rejected"` and `source_verification="not_verified"` make that distinction explicit for additive records.

## Explicit source ownership and disposition

Ownership is represented by immutable records, not inferred from a cell's aggregate source-reference list:

Scope definitions are authoritative: a `candidate scope` is the source atoms directly claimed by one candidate; a `reconciliation group` is the deterministically matched set of competing candidates for one page region; an `ownership scope` is the stable `ownership_scope_id` assigned to that complete group; a `table scope` is the topology and canonical projection for that ownership scope; and the `source-atom universe` is every captured content atom in the ownership scope, including atoms disposed as flow, unresolved, failed, or rejected. Final ownership, content conservation, canonical acceptance, and emission all use the ownership/table scope, never an individual candidate scope.

```python
class OwnershipDisposition(StrEnum):
    PROVISIONAL_CLAIM = "provisional_claim"
    FINAL_CELL_OWNER = "final_cell_owner"
    EXPLICITLY_UNASSIGNED_FLOW = "explicitly_unassigned_flow"
    EXPLICITLY_UNRESOLVED = "explicitly_unresolved"
    EXTRACTION_FAILED = "extraction_failed"
    EXPLICITLY_REJECTED = "explicitly_rejected"


@dataclass(frozen=True, slots=True)
class SourceOwnershipAssignment:
    assignment_id: str
    ownership_scope_id: str
    source_atom_id: str
    candidate_id: str | None
    logical_cell_id: str | None
    disposition: OwnershipDisposition
    lifecycle: Literal["provisional", "reconciled", "final"]
    prior_assignment_id: str | None = None
    transformation_id: str | None = None
    parent_atom_id: str | None = None
    competing_assignment_ids: tuple[str, ...] = ()
    reason: str = ""


@dataclass(frozen=True, slots=True)
class FlowAssignment:
    """The document-wide final representation decision for one source atom."""

    flow_assignment_id: str
    document_id: str
    source_atom_id: str
    ownership_scope_id: str | None
    source_ownership_assignment_id: str | None
    disposition: Literal["canonical_table", "ordinary_flow", "extraction_failed", "unresolved"]
    emitted_once: bool
    lifecycle: Literal["final"] = "final"
    related_ownership_assignment_ids: tuple[str, ...] = ()
    reason: str = ""


@dataclass(frozen=True, slots=True)
class LogicalCellReference:
    table_id: str
    ownership_scope_id: str
    cell_id: str
    # A physical observation may own only a logical origin. Continuations are
    # represented by LogicalCoordinateCoverage, never by this reference.
    role: Literal["origin"]


@dataclass(frozen=True, slots=True)
class PhysicalLogicalMapping:
    mapping_id: str
    table_id: str
    ownership_scope_id: str
    physical_observation_id: str
    logical_cell_id: str | None
    role: Literal["origin", "empty", "unresolved", "unsupported", "failed"]
    disposition: TableDisposition
    source_reference_ids: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class LogicalCoordinateCoverage:
    coverage_id: str
    table_id: str
    ownership_scope_id: str
    logical_cell_id: str | None
    row: int
    column: int
    role: Literal["origin", "continuation", "explicit_empty", "explicit_absence", "unresolved"]
    physical_observation_ids: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class StructuralSupport:
    support_id: str
    structural_evidence_id: str
    ownership_scope_id: str
    candidate_id: str
    boundary_id: str | None = None
    logical_cell_id: str | None = None
    role: Literal["boundary", "cell_edge", "candidate", "diagnostic"] = "diagnostic"


class StructuralDisposition(StrEnum):
    OBSERVED_SUPPORT = "observed_support"
    CONFLICTED = "conflicted"
    UNSUPPORTED = "unsupported"


@dataclass(frozen=True, slots=True)
class ObservedStructuralEvidence:
    evidence_id: str
    kind: TableEvidenceKind
    detector: str
    page_id: str
    ownership_scope_id: str
    coordinate_system: str
    bbox: BBox | None = None
    source_reference_ids: tuple[str, ...] = ()
    disposition: StructuralDisposition = StructuralDisposition.OBSERVED_SUPPORT
    support_ids: tuple[str, ...] = ()
    conflict_ids: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class MissingStructuralObligation:
    obligation_id: str
    candidate_id: str
    ownership_scope_id: str
    axis: Literal["x", "y", "both"]
    coordinate_system: str
    expected_start: float | None
    expected_end: float | None
    expected_coordinate: float | None
    reason: str
    expected_bbox: BBox | None = None
    source_scope_ids: tuple[str, ...] = ()
    related_evidence_ids: tuple[str, ...] = ()
```

Lifecycle rules are strict:

1. A source atom may have zero or more `PROVISIONAL_CLAIM` records, including claims from competing candidates. Provisional claims require a non-null candidate in the reconciliation group.
2. Reconciliation preserves every claim and records the winning, rejected, or unresolved relationship; it never deletes a claim. A reconciled record requires `prior_assignment_id` pointing to its candidate-specific provisional claim and retains the original non-null `candidate_id`.
3. A final reconciled topology has exactly one final disposition for every source atom in its reconciliation-wide `ownership_scope_id`. Candidate-local claims are not final ownership. Final non-owner assignments use `candidate_id=None` when no candidate claimed the atom; this is the reconciliation group's explicit assignment mechanism, not a synthetic candidate. `FINAL_CELL_OWNER` names a logical cell, and it names exactly one cell.
4. `EXPLICITLY_UNASSIGNED_FLOW`, `EXPLICITLY_UNRESOLVED`, `EXTRACTION_FAILED`, and `EXPLICITLY_REJECTED` have no logical cell owner and require a reason. A reconciled rejected/unresolved claim remains candidate-specific; its later final non-owner assignment has `candidate_id=None` and links back through `prior_assignment_id` or the flow relationship.
5. A transformed or partitioned atom references its parent and a permitted existing word/span slice; arbitrary character-level splitting is invalid.
6. Final assignment IDs are canonical hashes of candidate, source atom, logical cell, disposition, transformation, and schema fields. Duplicate final assignments are validation failures, not deduplicated silently.

The ownership validator independently checks that the final assignment relation is disjoint and exhaustive over the complete reconciliation group's source-atom universe, while allowing provisional claims and structural support to be shared. Two candidates that independently appear valid but claim the same atom for different cells therefore fail global validation unless reconciliation rejects one claim or produces an explicit unresolved/rejected outcome. For atoms with no candidate claim, reconciliation creates a final non-owner assignment with `candidate_id=None`; no synthetic candidate is invented.

The ownership lifecycle/disposition matrix is:

| Lifecycle | Allowed disposition | Required fields and restrictions |
| --- | --- | --- |
| `provisional` | `PROVISIONAL_CLAIM` only | Candidate must be non-null and belong to `ownership_scope_id`; `prior_assignment_id=None`; `logical_cell_id` may be a provisional target; competing claims may coexist. |
| `reconciled` | `PROVISIONAL_CLAIM`, `EXPLICITLY_REJECTED`, or `EXPLICITLY_UNRESOLVED` | Candidate must remain non-null and in scope; `prior_assignment_id` must resolve to a provisional claim by the same candidate/source atom; a reason is mandatory for rejected/unresolved; a reconciled claim is not final ownership. |
| `final` | `FINAL_CELL_OWNER`, `EXPLICITLY_UNASSIGNED_FLOW`, `EXPLICITLY_UNRESOLVED`, `EXTRACTION_FAILED`, or `EXPLICITLY_REJECTED` | `FINAL_CELL_OWNER` requires a non-null accepted candidate and logical cell in the same ownership scope. Every other disposition requires `logical_cell_id=None`, `candidate_id=None`, a reason, and either a `prior_assignment_id` to the reconciled claim or no prior claim only for an unclaimed/extraction-failed atom. Exactly one final record exists per source atom in the ownership scope. |

The validator rejects provisional/final mismatches, missing or wrong prior transitions, reconciled claims without candidate identity, final owners for rejected/unresolved candidates, non-owner records naming cells, final non-owner records naming candidates, assignments whose candidate is outside the ownership scope, duplicate final assignments, missing final assignments for captured atoms, and a final owner plus any other final disposition for the same source atom. Provisional and competing-assignment references must resolve within the same scope and be reciprocal; transformation parent chains must resolve within the source-atom universe and be acyclic. Equivalent runs sort assignments by canonical assignment ID and produce identical final records.

Document-wide representation is one final `FlowAssignment` per `(document_id, source_atom_id)`, independent of how many candidate scopes considered that atom. Its cardinality matrix is:

| Final ownership disposition | FlowAssignment | Linkage and scope | `emitted_once` / emission |
| --- | --- | --- | --- |
| `FINAL_CELL_OWNER` | Exactly one | `disposition="canonical_table"`; `source_ownership_assignment_id` references the final owner; `ownership_scope_id` is required and matches; ordinary-flow assignment is forbidden. | `True`; emitted exactly once through the canonical table. |
| `EXPLICITLY_UNASSIGNED_FLOW` | Exactly one | `disposition="ordinary_flow"`; `source_ownership_assignment_id` is null when no candidate claimed the atom, otherwise references the final non-owner assignment; scope may be null only when the atom was never in a candidate scope. | `True`; emitted exactly once in ordinary flow. |
| `EXPLICITLY_REJECTED` | Exactly one | `disposition="ordinary_flow"`; final assignment reference is required and `related_ownership_assignment_ids` contains the preserved reconciled rejected claim; all references share source atom/scope. | `True`; emitted exactly once in ordinary flow and retained diagnostically as a rejected claim. |
| `EXPLICITLY_UNRESOLVED` | Exactly one | `disposition="unresolved"`; final assignment reference is required, related reconciled claims are preserved, and all references share source atom/scope. | `False`; not emitted as ordinary or canonical content, but retained in completeness/diagnostics. |
| `EXTRACTION_FAILED` | Exactly one | `disposition="extraction_failed"`; final assignment reference is required when a source atom exists, otherwise the failure record carries the document/source identity; no candidate is fabricated. | `False`; failure is accounted for and no extracted content is emitted. |

Missing, duplicate, cross-scope, source-atom-mismatch, contradictory disposition, or table-and-flow double-emission records are deterministic validation failures. A `FlowAssignment` with a null ownership link is permitted only for an unclaimed atom with `EXPLICITLY_UNASSIGNED_FLOW` or an extraction failure with no ownership assignment; rejected and unresolved claims require a final assignment link. The document-wide key prevents multiple reconciliation scopes from creating multiple representations of the same source atom.

`FlowAssignment` records belong to a document-level representation ledger, not to one candidate topology. `document_id` and the globally qualified `source_atom_id` establish the document-wide uniqueness key; `ownership_scope_id` records the originating table/reconciliation scope when one exists and is null only for an atom never claimed by a candidate or for a capture failure with no ownership scope. The linked final ownership assignment and `related_ownership_assignment_ids` provide provenance back through rejected/unresolved candidate claims; `reason` is mandatory for non-emitted unresolved/failure records. The ledger validator enforces one final representation, one emission decision, and source/scope equality across all links before completeness or canonical emission can report success.

## Physical-to-logical mapping

The mapping must be explicit in both directions:

```text
source reference → physical observation → logical cell origin/continuation → canonical cell
```

The authoritative reverse mapping is the `physical_logical_mappings` index. `PhysicalTableCell.logical_owner` is a denormalized, serialized convenience field and must equal the corresponding single mapping entry. Every physical observation has exactly one final mapping disposition and at most one logical-cell owner. `origin` requires a non-null logical cell; `empty`, `unresolved`, `unsupported`, and `failed` require `logical_cell_id=None` in the mapping. Logical coordinate coverage is a separate `LogicalCoordinateCoverage` relation: a single physical observation may map to one logical origin cell, while that logical cell covers multiple coordinates through one origin coverage record and continuation coverage records that do not claim additional physical ownership. An observed empty position uses mapping role `empty`, disposition `explicit_empty`, and coverage role `explicit_empty` with a logical empty cell; it is complete and may be emitted as an explicit empty canonical cell. A known logical absence has coverage role `explicit_absence`, `logical_cell_id=None`, and no physical observation IDs; it is complete but emits no cell content. An unknown coordinate uses coverage role `unresolved`, `logical_cell_id=None`, and may reference only physical observations whose mapping disposition is `unresolved`; it is non-accepted. Unsupported and failed observations have no logical owner. Every logical cell's `physical_cells` must resolve to existing observations, and every continuation coordinate must point to the origin cell's `cell_id`. Missing physical evidence cannot be fabricated: a logical reference without a physical observation is valid only with unresolved coverage and a non-accepted outcome.

Examples:

| Case | Physical disposition | Logical mapping | Canonical effect |
| --- | --- | --- | --- |
| Normal populated cell | `represented` | One `origin` owner | One canonical cell with exclusive content assignments. |
| Observed empty cell | `explicit_empty` | `empty` mapping plus `explicit_empty` coverage tied to a logical empty cell | Emit one explicit empty canonical cell; it counts complete and is compatible with `accepted`. |
| Known logical absence | No physical observation | `explicit_absence`, null logical cell, no physical IDs | Complete coordinate accounting; emit no content cell. |
| Unknown coordinate | `unresolved` or no established state | `unresolved`, null logical cell, only unresolved physical IDs | Preserve finding; non-accepted outcome. |
| Three-column merged header | One physical observation with one `origin` mapping | One origin coverage plus two `continuation` coverage records | Emit one canonical header cell; never emit continuation cells separately or assign the physical observation three times. |
| Missing geometry | `unresolved` | No owner, `unresolved` role | Non-accepted outcome with preserved finding. |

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
             ⊔ explicitly_rejected
             ⊔ extraction_failed
```

The sets are disjoint. `EXPLICITLY_REJECTED` maps to `explicitly_rejected` and remains in the conservation universe even though rejected candidate content remains ordinary document flow. A successful accepted table requires every atom in its ownership scope to be in `represented_once`; unassigned flow, explicit rejection, unresolved, and extraction failure cannot be emitted as successful table content.

Structural evidence is not exclusive. One rule segment may support two adjacent cells or multiple candidate observations. Sharing is a support relation, not an ownership disposition. The structural universe contains only observed or provider-reported structural records; missing obligations are separate records:

```text
ObservedStructuralEvidence = observed_or_inferred_support
                            ⊔ conflicted
                            ⊔ unsupported
MissingStructuralObligations = expected_but_not_observed
```

An observed rule/drawing/gutter/alignment has one immutable structural identity and one disposition in `ObservedStructuralEvidence`; it may have many `StructuralSupport` relationships containing candidate, boundary, and cell roles. A missing boundary is never inserted into the observed universe: it is a candidate-specific obligation with the expected axis, interval, reason, and source scope. A conflict is an observed identity with incompatible interpretations, while unsupported means the provider/path cannot establish the requested interpretation. Structural sharing cannot create duplicate content owners or duplicate structural identities.

Coverage validation is role-specific: every record's `ownership_scope_id` must match its table, logical cell, and referenced physical observations. `origin` and `continuation` require a non-null logical cell that resolves in the same table; `origin` must match the logical cell's origin coordinate and may reference the physical origin observation; `continuation` must be covered by that cell's rowspan/colspan and must not reference the physical origin as a new owner. `explicit_empty` requires a logical empty cell and at least one physical observation whose mapping role is `empty`; `explicit_absence` and `unresolved` require `logical_cell_id=None`; explicit absence has no physical observations, while unresolved may reference only observations explicitly marked unresolved, unsupported, or failed. Unsupported or failed observations cannot establish populated, empty, or continuation coverage without independent structural evidence; absent that evidence, their coordinate is unresolved. Each `(table_id, ownership_scope_id, row, column)` has exactly one coverage record, and a continuation must reference an existing origin coverage record. Contradictory duplicate coordinate records are invalid.

Structural-record validation is bidirectional: every `ObservedStructuralEvidence.support_ids` entry resolves to exactly one `StructuralSupport` with the same `structural_evidence_id`, and every `StructuralSupport.structural_evidence_id` resolves to an observed record. Support IDs are unique within the ownership scope. `candidate_id` is scope context and is mandatory for every support; it must resolve to a candidate in the same ownership scope. Role targets are exact: `boundary` requires `boundary_id` and forbids `logical_cell_id`; `cell_edge` requires `logical_cell_id` and forbids `boundary_id`; `candidate` requires neither optional target; `diagnostic` requires neither target and is valid only when its reason/diagnostic context is carried by the containing evidence. Multiple optional targets are forbidden. Candidate, boundary, and logical-cell references must resolve when present and must share page/table/scope. Supports to rejected candidates are allowed only as diagnostic evidence and cannot establish `OBSERVED_SUPPORT` for accepted ownership. Shared support across candidates/cells is legal. An observed evidence record may have zero supports only when its disposition is `UNSUPPORTED` or `CONFLICTED` with a corresponding finding; `OBSERVED_SUPPORT` requires at least one support. Missing support records, orphan supports, duplicate identities, unknown references, and a conflicted record without a conflict finding are invalid.

Missing-obligation validation is geometric and referential:

- `axis="x"` requires a non-empty coordinate system, finite `expected_coordinate` on x, finite `expected_start`/`expected_end` on y, `expected_start < expected_end`, and `expected_bbox=None`.
- `axis="y"` requires a non-empty coordinate system, finite `expected_coordinate` on y, finite `expected_start`/`expected_end` on x, `expected_start < expected_end`, and `expected_bbox=None`.
- `axis="both"` requires a finite, positive-area `expected_bbox` and requires the three scalar geometry fields to be `None`.
- Endpoints use the normalized MuPDF top-left/y-down point system and half-open intervals `[start, end)`; zero-length intervals are invalid. `expected_bbox` uses the declared `coordinate_system`, has `x0 < x1` and `y0 < y1`, and cannot contain NaN, positive infinity, or negative infinity.
- Every obligation has a non-empty `source_scope_ids` tuple whose atom IDs resolve within `ownership_scope_id`; `candidate_id` must belong to that scope; related evidence IDs must resolve when supplied and must be on the same page/extraction instance.
- Rotation is already normalized by the capture geometry contract; an obligation records the normalized system and may retain original geometry only as source evidence. No obligation may contain both scalar axis geometry and a bbox, reversed endpoints, non-finite values, or fabricated source references.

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
                    ⊔ explicit_empty
                    ⊔ spanned_continuation
                   ⊔ explicit_logical_absence
                   ⊔ unresolved
```

`audit_ink()` remains useful for line/span identity, exact partition, bbox containment, fragments, duplicates, foreign leaves, and unowned content. It does not account for structural evidence or logical-coordinate coverage. The additional topology accounting must therefore validate the four partitions above and cross-check each content atom, physical observation, and logical coordinate against its owner/disposition. Table-claim accounting and document-flow accounting are separate universes: a rejected table claim is one final ownership disposition, while the same source atom receives exactly one document-flow assignment and is emitted once in ordinary flow. It is not counted twice in either partition. The relationship from the rejected assignment to the flow assignment is explicit and auditable; diagnostics reference the same atom and do not create another content atom.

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

## Legacy topology compatibility and promotion

The actual legacy constructor contract remains `status="valid"` and `observation_status="compatibility_projection"`. Legacy deserialization must accept absent additive fields and preserve the original serialized field names and values. The compatibility interpretation is:

| Record | Interpretation |
| --- | --- |
| Old topology with `status="valid"` and no evidence fields | Historically valid compatibility projection; `source_verification="not_verified"`, `canonical_outcome="rejected"` until revalidated. |
| New compatibility projection | Legacy-compatible cells are present, but source ownership and topology equivalence have not passed the new gate. |
| Source-verified topology | New evidence, ownership, physical/logical mapping, and conservation validators pass; this is a new explicit `source_verification="verified"` state. |
| Explicit unresolved topology | New findings or missing evidence are serialized with `canonical_outcome` `accepted_unresolved` only when required evidence and source verification are complete and otherwise with `degraded`; it is never inferred from an old `valid` value. |

Promotion is one-way for a given result: compatibility projection → shadow comparison → source-verified validated topology → canonical projection. Deserialization alone never promotes. A new schema version records additive fields; old payloads round-trip without silently rewriting historical status semantics.

## Canonical compatibility

During migration, `Block.table_cells`, `table_cell_lines`, span lists, and `MatrixedGroup.cells` remain available. The resolver should populate them from the accepted topology projection or mark them as compatibility views. The emitter should compare the compatibility view with topology and refuse normal success when they disagree. Existing canonical metadata fields such as `source`, `table_topology`, `source_coordinates`, `row_span`, and `col_span` remain the external contract.

## Serialization and versioning

New fields must be additive, deterministic, and backward-readable. Missing fields in old persisted topology mean `compatibility_projection` and `source_verification="not_verified"`, not successful native evidence. Stable ordering is required for candidates, boundary evidence, ownership assignments, mappings, dispositions, source IDs, findings, and conflict records. Serialization converts tuples and frozen records to JSON arrays/objects only at the boundary; deserialization reconstructs immutable records and rejects post-construction mutation in evidence/topology tests.

## Explicit non-capabilities

The proposed model does not itself prove rotated-table support, cross-page continuation, nested table hierarchy, shaded-table semantics, or scanned image-only reconstruction. Those capabilities require separate evidence producers and qualification fixtures listed in the Phase 2 test strategy.

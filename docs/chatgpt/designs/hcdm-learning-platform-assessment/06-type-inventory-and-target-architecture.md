# Part 06 — Cross-Stage Type Inventory, Gap Disposition, and Target Architecture

## 1. Executive recommendation

Evolve the existing production types into the HCDM architecture. Do not add a second canonical document tree.

The production code already contains most of the building blocks HCDM describes:
- immutable native evidence and stable SourceReferences;
- a rich mutable PageLayout and specialized PDF pipeline;
- typed canonical DocumentNodes and ContentBlock variants;
- extraction archives and completeness/source-flow reconciliation;
- run-scoped LearningUnit identity/version/lineage;
- Annotation and Concept models;
- graph and StudyPlan builders;
- revisioned Book structure/content/source disposition/LearningUnit mappings;
- immutable source snapshots and one ProcessingRun publication authority.

The real gaps are not primarily missing class names. They are incomplete cross-stage contracts, inconsistent identity/provenance representations, weak canonical hierarchy invariants, and missing orchestration in the current pagewise PDF path.

## 2. Type inventory and disposition

| Stage | Existing type(s) | Current responsibility | Recommended disposition |
|---|---|---|---|
| PDF capture | SourceReference, PageGeometry, TextRunAtom, RawCharacter, RawLine, RawTextBlock, RawWord, RawImage*, RawDrawing, RawTable*, RawNativeObject | Immutable native PDF evidence | RETAIN; strengthen generic adapter boundary |
| Evidence | PageExtraction, DocumentExtraction, ExtractionCoverage, ExtractionFailure, ElementInventory, OcrRegionOutcome | Page/document evidence and coverage | RETAIN; define common aggregation semantics |
| Transformations | TextTransformation, TransformationRecord, SpanProvenance | Text and layout transformation provenance | CONSOLIDATE semantics; avoid third parallel type |
| Layout | PageLayout, Column, Block, Line, Span, BlockKind, Detector | PDF-specific interpreted layout | RETAIN inside PDF adapter |
| Layout verification | layout findings, table observations/topology, verify_layout, verify_completeness | Structural and source fidelity checks | RETAIN; separate layout validity from canonical completeness |
| Canonical source | CanonicalDocument, DocumentNode, DocumentMetadata | Authoritative document content | RETAIN and REFACTOR invariants |
| Canonical content | ContentBlock union and typed payloads; TextRun, StyledText, TableRow, CanTableCell, Figure, Equation, etc. | Typed semantic content payloads | RETAIN; extend only where format-neutral semantics are missing |
| Canonical provenance | SourceLocation, BoundingBox, ExtractionBinding | Location and archive binding | EXTEND with typed evidence links and explicit coordinate basis |
| Page grouping | PageContext | Page-level input to unit builder | RETAIN as transient build context; do not persist as canonical domain |
| Pedagogical units | LearningUnit, NodeRef, UnitType, Difficulty | Learning structure and source references | RETAIN; clarify redundant hierarchy/source fields |
| Unit versioning | LearningUnitIdentity, LearningUnitVersion, SourceNodeEvidence, LearningUnitLineage* | Stable identity, immutable versions and continuity | RETAIN; preserve run-scoped authority |
| Annotation | Annotation variants, ObjectiveAnnotation | Detector-produced node annotations | RETAIN; connect a real producer to pagewise path |
| Concepts | Concept, ConceptDescription, ConceptRelationship, ConceptMap | Domain knowledge and concept links | RETAIN; current pagewise path does not populate them |
| Graph | GraphNode, GraphEdge, KnowledgeGraph | Derived unit/concept graph for planning | RETAIN as a derived model; validate all source relationships before graph projection |
| Study plan | StudyPlan, Lesson, Milestone, Checkpoint | Ordered pedagogical sequence | RETAIN; clarify exact unit-version resolution through run selection |
| Book | Book, BookRevision, BookRevisionManifest | Stable Book and immutable semantic revisions | RETAIN |
| Book structure/content | BookStructureNode, BookContentBlock, BookContentReference, BookFigureContent, UnknownBookContent | Presentation hierarchy and typed content | RETAIN; preserve source lineage |
| Book interpretation | BookStructuralCandidate, CandidateEvidence, ValidationDiagnostic, BookValidationReport | Evidence and uncertainty in structural interpretation | RETAIN |
| Book source accounting | BookSourceDisposition, SourceDispositionType | Exactly one canonical-node disposition per Book revision | RETAIN; do not confuse with native source-atom disposition |
| Book learning mapping | BookLearningUnitMapping, LearningMappingEvidence, LearningUnitMappingInput | Map unit identity to Book structure/content | RETAIN; verify exact version context via run artifact |
| Readiness | BookReadinessAssessment, BookRevisionReadiness | Immutable Book/StudyPlan readiness evaluation | RETAIN; separate from assembly/publication |
| Run lifecycle | DocumentProcessingRunRow, DocumentCurrentRunRow, CanonicalSourceSnapshotRow, DocumentProcessingRunArtifactRow | Run, immutable source, selected outputs, publication | RETAIN as sole lifecycle/publication authority |

## 3. What is genuinely missing

### 3.1 Production adapter contract

The isolated HCDM scaffold has BaseAdapter/DocumentAdapter protocols, but the production package does not yet have a generic format adapter contract. This is a genuine architectural capability gap. Add the contract at the boundary; keep PyMuPDF types out of the core.

### 3.2 Unified evidence-to-canonical mapping contract

Production has SourceReference, transformation records, text-run inventory, FlowAssignment/FlowRepresentation, completeness reports, and BookSourceDisposition. These are strong partial implementations, but they operate at different granularities and stages.

The missing capability is a documented and validated mapping contract spanning native evidence → intermediate interpretation → canonical node → downstream product.

Do not automatically add a new EvidenceDisposition type. First assess whether the existing flow assignment and completeness contracts can be generalized without conflating terminal text atoms, non-text assets, and canonical-node disposition. A new type is justified only if it represents a distinct inventory and lifecycle.

### 3.3 Canonical provenance and relationship invariants

DocumentNode has SourceLocation, BoundingBox, metadata and children, but no strongly typed, general source-evidence/transformation references. CanonicalDocument hierarchy/index integrity is permissive.

Extend existing DocumentNode/CanonicalDocument types with:
- typed source evidence references;
- typed transformation references;
- explicit coordinate basis where geometry is retained;
- strict node ID, parent/child, ordering and cycle validation;
- one canonical ownership rule for hierarchy and flat index.

A generic CanonicalRelationship is not automatically required. Link, Reference, caption IDs, specialized association annotations, ConceptRelationship and graph edges already represent several relationship types. Add a generic canonical relationship type only if a concrete cross-format non-containment relationship cannot be represented and validated by existing typed fields.

### 3.4 Pagewise annotation/concept orchestration

This is a concrete functional gap. The pagewise PDF path persists empty annotation and Concept inventories and builds the graph/StudyPlan from units alone. If objectives or concept-derived prerequisites are required, add explicit producer stages and lifecycle outcomes. Do not infer that the existence of model/repository types means the stage ran.

### 3.5 Objective identity and versioning

The approved Objective Model Design v1 addresses the lack of objective identity/version and normalized LearningUnit association. It is additive and uses the existing run/snapshot authority. Its upstream annotation producer dependency remains unresolved by this trace.

### 3.6 Format-neutral terminal result

The current pipeline has unit-stage statuses, ExtractionBinding status, CompletenessReport, pipeline_stage_outcome in run detail, and publication status. The architecture needs a documented terminal-result contract that distinguishes:
- capture complete/partial/failed;
- canonical projection valid/degraded/failed;
- evidence certification status;
- learning-domain stage executed/not-run/empty/failed;
- downstream artifact completeness;
- publication won/lost/superseded.

This may be an extension of existing result/status types and ProcessingRun detail contract; do not create a parallel run state machine.

## 4. Target architecture using existing types

### Layer A — Format adapter and source evidence

For PDF:
- PyMuPDF capture produces PageExtraction/DocumentExtraction.
- Existing segment/detect/resolve/verify specialists produce PageLayout.
- ExtractionArchive preserves immutable evidence and effective configuration.
- A production adapter contract orchestrates these steps without exposing PyMuPDF classes to the generic core.

For DOCX/HTML:
- future adapters produce equivalent evidence and canonical projections;
- they must preserve native identities and logical structure;
- they are not implemented by this assessment.

### Layer B — Canonical document

CanonicalDocument, DocumentNode, DocumentMetadata, ContentBlock variants and ExtractionBinding are the authoritative format-neutral source representation.

The canonical model should not contain PDF-only concepts such as PyMuPDF block indices as core semantics. PDF source references and geometry remain attached as typed provenance.

### Layer C — Learning domain

LearningUnit and its identity/version/lineage model, Annotation, Objective versions, Concept and relationships form the pedagogical/domain representation. All source links must resolve against the exact CanonicalSourceSnapshot for the same ProcessingRun.

### Layer D — Product projections

- KnowledgeGraph is a derived relationship projection used by planning.
- StudyPlan is an immutable semantic sequence selected by the run artifact.
- BookRevision is an immutable semantic/presentation projection of canonical source nodes and LearningUnits.
- BookReadinessAssessment evaluates the exact BookRevision and StudyPlan version.

### Layer E — Persistence and publication

ProcessingRun, CanonicalSourceSnapshot, DocumentProcessingRunArtifact and DocumentCurrentRun remain authoritative. Do not add independent current pointers for canonical documents, Book, StudyPlan, Objective, or Concept.

## 5. Implementation sequencing recommendation

This is a proposed sequence for later design and owner approval. It is not implementation authorization.

### Phase 0 — Contract and invariants
- Inventory every DocumentNode/content payload producer and consumer.
- Define canonical identity, hierarchy, source evidence, transformation and coordinate contracts.
- Define exact terminal result semantics.
- Define evidence inventory granularity and reconciliation ownership.
- Pin the current PDF output corpus and completeness baseline.

### Phase 1 — Canonical type cleanup
- Strengthen CanonicalDocument and DocumentNode invariants.
- Consolidate source/evidence/transformation references.
- Preserve all existing content payloads and source locations.
- Establish serialization/snapshot compatibility and migration policy.
- Add adversarial tests for malformed trees, duplicate IDs and foreign evidence links.

### Phase 2 — PDF adapter facade
- Introduce the production adapter protocol.
- Wrap existing PyMuPDF capture and specialist stages.
- Do not recapture or simplify PDF content.
- Preserve pagewise durability, resume behavior, resource limits and archive contracts.
- Prove output/completeness parity before switching callers.

### Phase 3 — Learning-domain orchestration
- Add explicit annotation/concept stage outcomes and producers where required.
- Integrate ObjectiveAnnotation producer and the approved Objective model only after the producer contract is agreed.
- Normalize/validate prerequisite and source associations only where consumer inventory proves the need.
- Preserve LearningUnit identity/version/lineage.

### Phase 4 — Book and StudyPlan projection integration
- Keep existing assemblers/builders and their output types.
- Ensure every projection references the exact canonical snapshot and run-selected LearningUnit versions.
- Verify the indirect identity-to-version resolution used by Lesson and Book mappings.
- Preserve uncertainty, readiness and publication boundaries.

### Phase 5 — Additional format adapters
- DOCX and HTML adapter slices, each with native-identity and structural fidelity fixtures.
- No cross-format release based only on the PDF adapter.
- Each adapter must declare supported, absent, unavailable and failed facets.

Each phase must have its own design review, acceptance criteria and owner authorization before implementation.

## 6. Highest-priority findings

| ID | Priority | Finding | Recommended action |
|---|---|---|---|
| HCDM-01 | High | CanonicalDocument/DocumentNode hierarchy and index invariants are permissive | Refactor existing types and validate strictly |
| HCDM-02 | High | Canonical source evidence and transformation links rely partly on metadata conventions | Add typed links to existing types |
| HCDM-03 | High | Pagewise PDF path does not execute annotation/concept extraction | Add explicit producer/orchestration seam |
| HCDM-04 | High | ObjectiveAnnotation producer is absent from the traced path | Resolve producer contract before Objective implementation |
| HCDM-05 | High | No production format adapter contract | Add a generic protocol around existing format-specific specialists |
| HCDM-06 | Medium | TextTransformation and TransformationRecord overlap | Consolidate their semantics |
| HCDM-07 | Medium | Unit source/hierarchy relationships have redundant representations | Define authority and derive compatibility fields |
| HCDM-08 | Medium | Lesson/Book mappings use logical unit IDs and rely on run selection for version resolution | Prove all historical consumers resolve through run context |
| HCDM-09 | Medium | Terminal outcomes are spread across several statuses and run detail JSON | Define a unified terminal-result contract by extending existing status types |
| HCDM-10 | Medium | Archive sidecar lifecycle is separate from DB snapshot lifecycle | Define retention, backup, integrity and orphan cleanup |

## 7. Explicit non-decisions

This assessment does not decide:
- final canonical node vocabulary;
- whether DocumentNode must have one explicit root or an implicit document root;
- whether generic CanonicalRelationship or EvidenceDisposition types are required;
- whether all native evidence or only terminal atoms receive terminal dispositions;
- whether Book/StudyPlan mapping rows should carry direct LearningUnit version IDs;
- objective producer algorithm and multi-annotation grouping;
- exact archive storage/retention implementation;
- DOCX/HTML initial capability subsets.

These need concrete source examples and consumer evidence, not class-name-driven assumptions.

## 8. Validation standard

Before implementation, capture a pinned baseline for page capture/layout output; archive and evidence digests; canonical node inventory and source mappings; LearningUnit identities/lineage; graph and StudyPlan output; Book revision fingerprint, structure, content and dispositions; readiness assessment and run artifact; publication CAS under concurrent candidate runs.

Validation must include negative-path and failure-injection tests. A coding agent's report is not independent evidence; distinguish tests actually executed from reported results and static inspection.


## 9. Additional confirmed run-outcome gap

The pagewise run detail marks pipeline_complete=true and pagewise_attach as the completed stage. It lists annotations and concepts as required and persisted artifacts because the code writes empty repository inventories. No annotation/concept producer ran in that path. Therefore artifact persistence is currently conflated with producer execution/completion.

The terminal-result contract must distinguish not-run, completed-empty, partial/degraded and failed for each optional/required producer. This is an extension of existing run detail and stage outcome semantics unless later evidence demonstrates a separate lifecycle.

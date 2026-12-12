# Part 06 — Canonical Type Inventory, Target Architecture, and Bounded Scope

## 1. Executive recommendation

Evolve the existing production canonical document and extraction-evidence types into the authoritative target model. Do not add a parallel canonical document tree.

The target architecture in this assessment covers:
- PDF source capture and specialist layout interpretation;
- immutable extraction evidence and reconciliation;
- canonical document projection and its invariants;
- Book assembly as a source-content/presentation projection;
- persistence, source snapshots, Book revision selection, readiness and publication contracts.

**Learning intelligence and knowledge management are explicitly out of scope.** Their current types and persistence are inventoried only where they are unavoidable compatibility dependencies of Book, StudyPlan and Resource publication. Their builders, stage sequence, algorithms, checkpoint/resume behavior and future contracts will be rebuilt in separate designs.

## 2. Existing type inventory and disposition

| Concern | Existing production types | Disposition in this work |
|---|---|---|
| PDF native evidence | SourceReference, PageGeometry, TextRunAtom, RawCharacter, RawLine, RawTextBlock, RawWord, RawImage*, RawDrawing, RawTable*, RawNativeObject | RETAIN; format-specific evidence owned by PDF adapter |
| Extraction coverage | PageExtraction, DocumentExtraction, ExtractionCoverage, ExtractionFailure, ElementInventory, OcrRegionOutcome | RETAIN; strengthen aggregation and terminal evidence semantics |
| Transformation evidence | TextTransformation, TransformationRecord, SpanProvenance | CONSOLIDATE semantics; do not create another parallel transformation class |
| PDF layout | PageLayout, Column, Block, Line, Span, BlockKind, Detector | RETAIN as PDF-specific interpretation types |
| Canonical document | CanonicalDocument, DocumentNode, DocumentMetadata, ContentBlock variants | RETAIN and REFACTOR invariants; one authoritative canonical representation |
| Canonical provenance | SourceLocation, BoundingBox, ExtractionBinding | EXTEND with typed source evidence and coordinate-system references where justified |
| Extraction archive | ExtractionArchive, ExtractionManifest, ExtractionBinding | RETAIN; establish archive lifecycle/retention policy |
| Book aggregate/revision | Book, BookRevision, BookRevisionManifest | RETAIN |
| Book structure/content | BookStructureNode, BookContentBlock, BookContentReference, BookFigureContent, UnknownBookContent | RETAIN; preserve typed payloads and unknown content |
| Book interpretation | BookStructuralCandidate, CandidateEvidence, BookValidationReport, ValidationDiagnostic | RETAIN; preserve uncertainty and evidence |
| Book source accounting | BookSourceDisposition, SourceDispositionType | RETAIN; distinct from native extraction flow assignment |
| Book mapping | BookLearningUnitMapping, LearningMappingEvidence, LearningUnitMappingInput | RETAIN as current persisted contract; future input boundary is deferred with learning intelligence |
| Readiness | BookReadinessAssessment, BookRevisionReadiness | RETAIN as exact Book/StudyPlan compatibility contract; do not redesign readiness here |
| Processing lifecycle | DocumentProcessingRunRow, DocumentCurrentRunRow, CanonicalSourceSnapshotRow, DocumentProcessingRunArtifactRow | RETAIN as sole run and publication authority |
| Learning domain (inventory only) | LearningUnit, LearningUnitIdentity/Version/Lineage, Annotation, ObjectiveAnnotation, Concept, ConceptRelationship | DEFER target design; preserve current persisted data while future learning-intelligence/knowledge-management work is scoped |
| Graph/planning (inventory only) | KnowledgeGraph, GraphNode, GraphEdge, StudyPlan, Lesson, Milestone, Checkpoint | DEFER target design; current artifact and API dependencies are documented, not endorsed as future architecture |

## 3. Confirmed canonical-document capability gaps

### 3.1 No production format-adapter contract

The production PDF path is implemented directly in runner and structure modules and does not yet expose a format-neutral adapter boundary. If additional formats are introduced, add that boundary around the existing PDF capture and specialist pipeline. Do not move PyMuPDF provider objects into the shared document model or replace PDF specialists with a simplistic raw-text adapter.

### 3.2 No single validated evidence-to-canonical mapping contract

Production already has SourceReference, transformation records, terminal text-run inventory, FlowAssignment/FlowRepresentation, completeness reports and BookSourceDisposition. These operate at different granularities and stages.

The target needs explicit contracts connecting:
native evidence → interpreted layout → canonical DocumentNode → Book content/source lineage.

Do not collapse source-atom disposition and canonical-node disposition. Decide whether a new generic disposition type is necessary only after these distinct inventories and lifecycles are formally compared.

### 3.3 Canonical hierarchy and identity invariants are insufficiently strict

Existing CanonicalDocument and DocumentNode should be strengthened:
- duplicate node IDs rejected;
- missing parent IDs rejected;
- cycles rejected;
- parent_id and children consistency validated;
- reading order deterministic;
- root semantics explicit;
- flat index derived from the authoritative hierarchy rather than maintained as a competing mutable truth;
- repeated object references and distinct objects sharing an ID rejected.

The current rebuild_index() reconstructs or preserves trees permissively and retains orphan nodes. The current PDF emitter commonly emits nodes with parent_id=None and children=[]. The model therefore needs an explicit document-root/multi-root contract, not an assumption that the first emitted node is the root.

### 3.4 Canonical source provenance is partly implicit

DocumentNode currently carries SourceLocation, BoundingBox and metadata. Extraction evidence uses SourceReference and explicit coordinate systems. The mapping is bridged partly through metadata conventions and flow validation.

Extend the existing DocumentNode/DocumentMetadata types with typed source-evidence and transformation references, plus explicit coordinate-basis references where required. Do not introduce a second canonical node type.

### 3.5 Canonical content vocabulary and Book support are intentionally non-identical

DocumentNode's ContentBlock union is richer than the set of content types directly materialized by BookAssembler. BookAssembler classifies page markers/TOC as non-content and wraps unsupported payloads as UnknownBookContent. Preserve this distinction: unsupported canonical content must remain represented and receive an explicit Book disposition rather than being silently dropped.

## 4. Consumer and compatibility findings that constrain the canonical design

1. The canonical model is not wholly private: /documents/{doc_id}/tree exposes a deliberately reduced tree response. The full internal model is not returned, but IDs, types, page/level, text/image projections and child structure are externally observable.
2. The current tree route selects document.nodes[0] as its sole response root. The PDF emitter commonly emits each node with no parent and no children. Consequently the route can return only the first top-level node even though the canonical document and Book assembler contain many nodes. This is a confirmed mismatch between current model/emitter and API projection, and requires an explicit root/multi-root decision.
3. BookAssembler consumes every canonical node from CanonicalDocument.nodes (including nested occurrences), orders them by page/sequence/ID, and preserves content payloads, source locations and canonical child IDs. It does not rely on the tree API projection.
4. BookAssembler currently consumes LearningUnit objects to create BookLearningUnitMapping and includes their mapping inventory/digest in the Book revision fingerprint. This is a deferred learning-intelligence integration seam, not a target dependency contract.
5. StudyPlan is exposed by /documents/{doc_id}/study-plan; Book readiness requires an exact selected StudyPlan version and uses its lesson unit identities. Keep this as a current product compatibility boundary only.
6. Resource processing does not assemble a Book, but ResourceSnapshotPublicationService currently requires run-selected LearningUnit versions, KnowledgeGraph nodes and a StudyPlan. Rebuilding learning intelligence/knowledge management will require revisiting this publication contract before removing those outputs.
7. The ProcessingRun artifact and DocumentCurrentRun pointer select the exact canonical snapshot and downstream Book/StudyPlan outputs. These remain the only current-publication authority.

Detailed evidence and paths are in Part 07.

## 5. Focused target architecture

### Layer A — Format adapter and immutable source evidence

For PDF, preserve the existing PyMuPDF capture and segment/detect/resolve/verify specialists. The adapter boundary owns format-specific provider APIs, native identities, layout interpretation and extraction diagnostics.

### Layer B — Canonical document

Evolve CanonicalDocument, DocumentNode, DocumentMetadata, ContentBlock variants and ExtractionBinding into the authoritative canonical document representation. Enforce identity, hierarchy, source-evidence, transformation and coordinate invariants. The canonical model formalizes a typed content hierarchy plus distinct semantic, spatial and reading-order relationship contracts; these must not be collapsed into one generic edge collection.

### Layer C — Book projection

Book remains a derived, immutable semantic/presentation projection of canonical content. Preserve BookStructureNode, BookContentBlock, structural candidates, source dispositions, source lineage, validation reports and revision fingerprints.

The current LearningUnit mapping input is a known coupling. Do not redesign learning intelligence here. Before implementation, decide whether the existing mapping contract can be preserved temporarily behind an explicit input boundary or whether Book assembly needs a source-only mode during the learning-intelligence rebuild. That decision belongs to the later cross-domain design.

### Layer D — Persistence and publication

Preserve immutable CanonicalSourceSnapshot, run artifact selection, Book revision persistence, readiness assessment and ProcessingRun compare-and-swap publication. The current pointer/artifact pair remains the publication authority.

StudyPlan and learning-domain artifacts are outside this target architecture except as compatibility dependencies documented in Parts 03, 05 and 07.

## 6. Implementation sequence proposed for later approval

This is a design recommendation, not implementation authorization.

### Phase 0 — Consumer contracts and baseline

- Inventory canonical model producers and all known consumers.
- Freeze current PDF corpus outputs and extraction archive/completeness results.
- Capture canonical node inventories, IDs, source references, hierarchy and payloads.
- Capture Book structure/content/disposition/mapping and revision fingerprints.
- Capture current API response behavior, including the tree-root mismatch.
- Record current Resource publication prerequisites without changing them.

### Phase 1 — Canonical model invariants

- Define root/multi-root semantics.
- Define authoritative hierarchy and derive flat index.
- Add strict identity, parent/child, cycle and order validation.
- Define typed source-evidence, transformation and coordinate references.
- Preserve ContentBlock payload compatibility and unknown content.
- Define persisted snapshot schema compatibility and migration/reconstruction strategy.

### Phase 2 — PDF adapter boundary

- Define a format-neutral adapter protocol.
- Wrap existing capture and specialist stages without simplifying them.
- Preserve page persistence, bounded resource use, source-byte integrity and archive behavior.
- Prove output and completeness parity before switching the caller.

### Phase 3 — Book projection boundary

- Preserve Book revision, source disposition, structural uncertainty and content lineage.
- Reassess Book's dependency on LearningUnit mapping as part of the separate learning-intelligence design.
- Ensure every Book content/source reference resolves against the exact canonical snapshot.
- Keep readiness and publication separate from assembly.

### Phase 4 — Additional formats

- Design DOCX and HTML adapters independently, using native identity and structural-fidelity fixtures.
- Do not claim cross-format readiness from PDF validation alone.
- Each adapter must distinguish supported, absent, unavailable, unsupported and failed facets.

No learning-intelligence or knowledge-management builder is part of these phases.

## Development-phase clean-design rule

Apply the authoritative rule in [Canonical Document Contract v1 §0.5](../canonical-document-contract-v1.md): there is no production CanonicalDocument V1 dataset to migrate. Do not preserve superseded V1 models, payloads, APIs, snapshots, or serialization paths for compatibility. Change the current contract and all in-repository producers/consumers/tests together; delete obsolete paths. Any genuine production consumer compatibility is a separate future integration decision, not a constraint on the development design.

## 7. Highest-priority findings

| ID | Priority | Finding | Action |
|---|---|---|---|
| CD-01 | High | Canonical hierarchy/index invariants are permissive | Refactor existing types and validate strictly |
| CD-02 | High | PDF emitter is flat/multi-root while API assumes one root | Define root contract and correct API projection in a separately approved change |
| CD-03 | High | Source-evidence/transformation links partly rely on metadata conventions | Add typed links to existing canonical types |
| CD-04 | High | No production format-adapter contract | Add generic adapter boundary around existing specialists |
| CD-05 | High | Evidence mapping is fragmented across source atoms, canonical nodes and Book dispositions | Define staged mapping/reconciliation contracts |
| CD-06 | Medium | TextTransformation and TransformationRecord overlap | Consolidate semantics |
| CD-07 | Medium | Book mapping fingerprint depends on current LearningUnit inventory | Revisit at learning-intelligence integration |
| CD-08 | Medium | Resource publication requires KnowledgeGraph and StudyPlan artifacts | Revisit at knowledge-management/learning-intelligence integration |
| CD-09 | Medium | Archive sidecar lifecycle is separate from DB snapshot lifecycle | Define retention, backup, integrity and orphan cleanup |

## 8. Explicit exclusions and non-decisions

This assessment does not design:
- LearningUnit construction or hierarchy policy;
- Objective detection or ObjectiveAnnotation production;
- Concept extraction or concept identity;
- KnowledgeGraph ownership or construction;
- StudyPlan/lesson/prerequisite generation;
- old DocumentLoop stage sequence or its resume/checkpoint model;
- replacements for current Book mapping inputs;
- replacements for Resource publication prerequisites.

These are reserved for future learning-intelligence and knowledge-management designs.

Also undecided:
- the root representation is decided by Canonical Document Contract v1: CanonicalDocument is the logical root/container over an ordered forest; no synthetic content node is introduced;
- whether a generic CanonicalRelationship or EvidenceDisposition type is necessary;
- whether every native evidence facet or only terminal atoms require terminal disposition;
- whether Book mappings should carry direct LearningUnit version IDs;
- archive storage and retention implementation;
- initial DOCX/HTML support subsets.

## 9. Validation standard

Before implementation, pin a baseline for PDF capture/layout; archive/evidence digests; canonical node identity/hierarchy/source mappings; Book revision fingerprint, content, source dispositions and mapping; API tree response; readiness assessment; artifact selection and publication CAS.

Validation must include malformed hierarchy, duplicate/foreign evidence, serialization/reload, unknown content preservation, failure injection, stale publication and Resource publication regression. Tests must be reported as executed only when actually run.

## 10. Formal Canonical Document Contract — produced and adversarially reviewed

The owner approved moving from the source-traced assessment to a formal Canonical Document Contract. The contract is now recorded in docs/chatgpt/designs/canonical-document-contract-v1.md. This work authorizes design and adversarial review only, not implementation.

The formal contract will retain the existing production pipeline responsibilities:

- extraction/models.py: immutable source evidence and stable source references;
- PDF layout models: the existing page/column/block/line/span interpretation hierarchy;
- segment.py: spatial segmentation;
- detect.py and resolve.py: classification and structural reconstruction;
- table_contracts.py and table_topology.py: table evidence, topology and ownership;
- verify.py: structural verification;
- emit.py: projection into canonical content;
- structure.py: canonical document construction and downstream document integration;
- completeness.py: source accounting, reconciliation and certification.

The design must preserve the distinction between immutable DocumentExtraction/PageExtraction evidence and mutable derived PageLayout. It must not replace or simplify the PDF specialist pipeline.

The contract will formalize the conceptual hierarchy (document metadata/root; sections; headings and text runs; paragraphs with text/equations/inline references; nested lists; tables with rows/cells and nested content; figures/images/captions; additional sections/pages) and distinct relationship classes (hierarchy, semantic, spatial, reading order), together with typed source provenance.

Required contract topics: identity and version semantics; root/hierarchy authority; typed content and unknown-content preservation; relationship cardinality/direction/order; source-evidence and transformation links; coordinate-system preservation; uncertainty/disposition vocabulary; deterministic serialization and snapshot compatibility; certification invariants; and Book consumption boundary.

The formal contract resolves the domain root as CanonicalDocument over an ordered forest of content roots; a synthetic content-bearing DocumentNode is not part of the target. The existing tree endpoint's first-root behavior remains a confirmed API projection defect. Any correction requires a separately approved, versioned API migration that preserves legacy clients.

No learning-intelligence or knowledge-management architecture is included. The old DocumentLoop stage chain and its resume/checkpoint support remain explicitly excluded.

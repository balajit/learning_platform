# Part 04 — Book Assembly, Canonical Content Projection, and LearningUnit Mapping

## 1. Stage responsibility

BookAssembler builds a revisioned semantic/presentation model from the CanonicalDocument and the exact LearningUnit set for a processing run. It is not the canonical document model and it is not the StudyPlan.

Primary sources:
- stages/book_assembler/assembler.py
- models/book.py
- infrastructure/persistence/repositories/book.py
- infrastructure/persistence/models/book_revision.py
- services/book_studyplan_integrity.py

## 2. Actual assembly algorithm

BookAssembler.assemble() receives LearningUnits and CanonicalDocument.

It:
1. inventories canonical source-node occurrences;
2. orders distinct source nodes by page, sequence and ID;
3. derives a raw-source digest and LearningUnit mapping inventory/digest;
4. determines plan-eligible LearningUnits;
5. computes a deterministic revision fingerprint from source/archive identity, mapping inventory, schema/algorithm versions and configuration digest;
6. analyzes heading candidates using explicit heading level, numbering, TOC anchors, style/layout evidence, repeated page-edge evidence and conflicts;
7. preflights source-node ownership;
8. constructs accepted semantic structure and preserves unresolved/unsupported content in explicitly non-semantic presentation buckets;
9. materializes BookContentBlocks from canonical content payloads;
10. creates exactly one primary BookSourceDisposition per canonical source node;
11. creates structural content references;
12. maps LearningUnits to structure nodes or content blocks;
13. reconciles source inventory, ownership, content assignment and LearningUnit mappings;
14. returns an immutable BookRevision.

Page-based fallback buckets are explicitly marked presentation-only, not semantic ownership and not readiness-eligible. This distinction must survive the canonical-document architecture.

## 3. Existing Book domain types

### Revision identity and reproducibility
- Book: stable per-document aggregate root.
- BookRevision: immutable semantic assembly result.
- BookRevisionManifest: source digest, archive ID, canonical source node IDs, schema/analyzer/assembler/mapping/normalization/transformation versions, configuration digest, revision fingerprint, LearningUnit mapping digest/inventory, eligible unit IDs and validation report identity.

### Semantic structure and content
- BookStructureNode: revision-owned hierarchy, stable key, type, order, children, source node IDs and content references.
- BookContentBlock: typed content payload, stable key, source node IDs/locations, transformation lineage and metadata.
- BookContentReference: ordered reference from structure node to content block.
- BookFigureContent and BookAssetReference: image asset pointer without embedding binary payload in Book content.

Book content payloads largely reuse canonical content types such as Paragraph, Heading, Definition, Note, Callout, Reference, Exercise, Question, TableBlock, Equation, CodeBlock, ListBlock, FormAreaBlock and Link. UnknownBookContent preserves unknown payloads rather than dropping them.

### Structural interpretation and source accounting
- BookStructuralCandidate and CandidateEvidence: evidence-backed candidate interpretation.
- BookSourceDisposition: one primary disposition per canonical source node.
- SourceDispositionType: included, intentionally excluded, non-content, duplicate/alias, unsupported-preserved, unresolved.
- BookValidationReport and ValidationDiagnostic: assembly validation and findings.

### LearningUnit mapping
- BookLearningUnitMapping: maps a LearningUnit identity to exactly one structural node or content block.
- LearningMappingEvidence: explicit/structural/order-only/manual evidence, grade and details.
- LearningMappingStatus: exact, supported, inferred, ambiguous, unmatched, invalid.
- LearningMappingMethod: explicit, structural evidence, order-only, manual.
- LearningUnitMappingInput: stable mapping fields captured in the revision manifest.

Order-only mappings remain inferred and are not eligible for learning readiness. Exact/supported mappings require evidence.

## 4. Critical distinction: two source-disposition levels

The extraction/canonical pipeline reconciles native source atoms (especially terminal text-run atoms) to canonical representation and evaluates broader archive/native completeness.

BookAssembler then reconciles canonical DocumentNode occurrences to Book structure/content:
- every canonical source node must receive exactly one primary BookSourceDisposition;
- included nodes must have content/structure assignment;
- unresolved and unsupported-preserved nodes must remain represented in content;
- duplicate/alias nodes require a valid alias target and no duplicate materialization;
- intentionally excluded/non-content nodes cannot be assigned as ordinary content;
- multiple owners/content references require shared-content evidence.

These are separate inventories and lifecycle stages. Do not reuse BookSourceDisposition as a replacement for extraction evidence disposition.

## 5. Mapping is not content duplication

LearningUnit contains NodeRefs to canonical nodes. BookAssembler creates content blocks from canonical DocumentNodes, then maps LearningUnits to those structures/content blocks. It does not simply copy LearningUnit content into Book.

The correct broad separation is:
- CanonicalDocument owns source-derived content.
- LearningUnit owns pedagogical grouping and references.
- BookRevision owns presentation/semantic organization.
- StudyPlan owns ordered learning sequence.

Preserve this separation while improving evidence links between them.

## 6. Confirmed design considerations

1. **Book mapping is identity-oriented.** BookLearningUnitMapping.learning_unit_id refers to the logical LearningUnit ID. The exact run selects the version through DocumentProcessingRunUnitRow. The mapping does not itself carry the LearningUnit version ID. Verify that all consumers resolve it through the run artifact before deciding whether to strengthen the mapping anchor.
2. **BookRevision is selected through the run artifact.** BookRevisionRow's legacy processing-run/source-provenance columns are not the authority; the DocumentProcessingRunArtifact selects the revision.
3. **The Book is a projection, not the source of learning semantics.** Do not move objective identity, prerequisite truth, or canonical source ownership into Book.
4. **Structural candidates preserve uncertainty.** Do not promote inferred page grouping to semantic hierarchy.
5. **Unknown content preservation is valuable.** Keep the typed unknown fallback; do not make unsupported canonical content disappear.
6. **Revision fingerprint includes LearningUnit mapping inventory.** Changes in unit mapping can produce a different Book revision even when raw source bytes are unchanged. Preserve and document this behavior.

## 7. Recommended treatment

- Retain Book, BookRevision, BookRevisionManifest, BookStructureNode, BookContentBlock, BookContentReference, BookStructuralCandidate, BookSourceDisposition, BookLearningUnitMapping and their evidence types.
- Do not introduce a second Book model or a competing presentation tree.
- Keep BookAssembler downstream of canonical source and LearningUnit derivation.
- Strengthen source and unit mapping references only where consumer tracing proves current indirect references insufficient.
- Preserve all uncertainty, unsupported content and presentation-only fallback semantics.
- Keep Book readiness assessment separate from assembly and from publication.

## 8. Validation evidence required

- Canonical source-node inventory equals BookSourceDisposition inventory exactly.
- No duplicate or foreign source node IDs.
- Every included/unsupported/unresolved node has required materialization.
- Alias/exclusion rules and shared-content evidence are enforced.
- Every Book content block is referenced; no orphan content block.
- Every LearningUnit mapping target exists and is consistent with source evidence.
- Order-only mapping cannot make a Book learning-ready.
- Revision fingerprint/replay is deterministic for identical inputs and changes when a mapping-affecting input changes.
- Historical BookRevision loads through the exact run artifact.

No tests were executed as part of this assessment.


## 9. Consumer-boundary clarification — LearningUnit mapping is a deferred seam

BookAssembler's current signature accepts list[LearningUnit] plus CanonicalDocument. It builds BookLearningUnitMapping by intersecting each unit's declared source-node IDs/NodeRefs with canonical node IDs and mapping them to Book content blocks and structural nodes. The LearningUnit mapping inventory and digest are included in the BookRevisionManifest and revision fingerprint.

This is an existing coupling, not a target endorsement of the current LearningUnit builder or hierarchy. Learning intelligence will be rebuilt separately. Its future design must decide whether Book mapping consumes a new stable source-to-learning projection contract, whether the current LearningUnit input can be retained temporarily behind an adapter, or whether Book assembly supports a source-only mode during transition. No choice is made here.

Book content assembly itself is separable from this mapping: canonical nodes drive source inventory, structural interpretation, content blocks, source dispositions and source lineage. Readiness remains a later assessment against an exact StudyPlan version and is outside the Book assembler.

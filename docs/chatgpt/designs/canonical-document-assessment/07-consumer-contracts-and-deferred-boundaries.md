# Part 07 — Consumer Contracts, External Projections, and Deferred Integration Boundaries

## 1. Purpose and scope

This part records the consumers and persisted contracts discovered while tracing the current PDF path beyond canonical construction.

The owner has explicitly excluded the old DocumentLoop learning-stage chain and its resume/checkpoint support from the canonical-document target. Learning intelligence and knowledge management will be rebuilt later. This part therefore:
- traces current behavior only where it creates a compatibility dependency;
- distinguishes canonical/Book concerns from learning-intelligence/knowledge-management concerns;
- identifies coupling that must be revisited in those future designs;
- does not propose a replacement learning-intelligence pipeline.

## 2. Current queued PDF path — authoritative source path

The current queued PDF path is implemented in the v3 pagewise runner, not as the target design described by the old DocumentLoop.

| Step | Current implementation | Output / durable boundary |
|---|---|---|
| Queue | api/routes/documents_write.py — POST /{doc_id}/process | DocumentProcess row is enqueued |
| Admission and run identity | pipeline/document/runner.py — _run_pipeline_impl | Validates process/document/run correlation and Resource source integrity where applicable |
| Prescan and division | pipeline/pagewise/worker.py — prescan_and_plan | DocumentUnitRow and DocumentPageRow plan/signal rows |
| Page evidence and layout | pipeline/document/runner.py — _process_unit_pages; extraction/capture.py; segment.py; detect.py; resolve.py; verify.py | Page rows persist layout and extraction envelopes |
| Canonical emission | pipeline/document/emit.py — emit_nodes | Flat DocumentNode-shaped dictionaries from verified PageLayout |
| Canonical construction | pipeline/document/structure.py — build_pages_and_units and _attach_pagewise_document | Validated DocumentNode objects and CanonicalDocument |
| Evidence archive and certification | pipeline/document/structure.py — _archive_binding, _production_document_flow; completeness.py | ExtractionArchive, ExtractionBinding and CompletenessReport |
| Immutable source history | DocumentRepository.stage_source_snapshot | CanonicalSourceSnapshotRow selected in run artifact |
| Existing learning artifacts | structure.py — _stage_pagewise_run | Current LearningUnit versions, empty Annotation/Concept inventories, KnowledgeGraph and StudyPlan |
| Book projection | structure.py — _attach_pagewise_document; BookAssembler.assemble | Immutable BookRevision and mapping/source-disposition inventories |
| Readiness and publication | book_studyplan_integrity.py; ProcessingRunRepository.publish_run | Exact readiness assessment and current-run compare-and-swap |

This is a source trace, not a proposed stage sequence. The current runner's LearningUnit/graph/StudyPlan work is recorded only because the current Book and Resource publication paths depend on its outputs.

### 2.1 Current pagewise learning artifact behavior — compatibility fact only

build_pages_and_units() calls LearningUnitBuilder.build_pages(). _stage_pagewise_run() then constructs a KnowledgeGraph with an empty ConceptMap and builds a StudyPlan using NetworkxGraphBuilder and TopologicalSequenceBuilder. It persists empty annotation and concept inventories; this path does not execute SemanticEnricher or ConceptExtractor.

This current implementation is not a target architecture recommendation. The old DocumentLoop chain and its checkpoint/resume mechanics are explicitly excluded. The entire learning-intelligence and knowledge-management responsibility will be redesigned later.

## 3. CanonicalDocument and DocumentNode consumers

### 3.1 Persistence and historical reconstruction

Files:
- models/document.py
- infrastructure/persistence/repositories/document.py
- infrastructure/persistence/models/document.py
- infrastructure/persistence/models/processing_run.py

CanonicalDocument is persisted in the legacy lp_documents row for stable document identity/ownership and is also serialized into immutable CanonicalSourceSnapshotRow per processing run. DocumentRepository.find_document() resolves the published run pointer and selected artifact, then reconstructs the exact snapshot. Legacy mutable document JSON is only used when there is no run history.

The snapshot digest covers source, source type, title, metadata and serialized nodes. Changing canonical serialization or fields therefore affects durable snapshot identity and requires an explicit compatibility/migration/reconstruction policy, even if a field is not returned by the public API.

DocumentRepository._to_domain() validates the node list and calls CanonicalDocument.rebuild_index(). The current rebuild operation is permissive: it builds the node map, reconstructs parent/child references where parent_id exists, preserves multiple roots, and retains orphans rather than rejecting the invalid tree.

### 3.2 API read projections

Files:
- api/routes/documents_read.py
- api/routes/documents_common.py
- api/schemas.py

The CanonicalDocument model is not returned wholesale, but the following API read projections are externally observable:

| Endpoint | Source contract exposed |
|---|---|
| GET /documents/{doc_id}/tree | DocumentTreeResponse and recursive DocumentTreeNodeResponse: node ID, type, page, level, limited title/text, image URL/data and children |
| GET /documents/{doc_id}/units | LearningUnitResponse projection |
| GET /documents/{doc_id}/concepts | Concept and relationship projection |
| GET /documents/{doc_id}/study-plan | StudyPlan, Lesson, Milestone and Checkpoint projection |
| GET /documents/{doc_id}/nodes/{node_id}/image | Binary image associated with a canonical figure node |
| GET /documents/{doc_id}/export/json | Cache-backed export of the complete pipeline result set |

The unit, concept and StudyPlan endpoints are listed as current contracts only. Their domain models and generation logic are excluded from this canonical-document design.

### 3.3 Confirmed canonical tree API mismatch

The current PDF emitter's common node factories explicitly set parent_id=None and children=[]. build_pages_and_units() validates and groups nodes by page but does not construct a document-wide parent/child tree. CanonicalDocument is then created with this flat node list.

The tree endpoint sets root_node = document.nodes[0] and calls build_tree_node() recursively from that one node. DocumentRepository reconstruction retains all top-level nodes when their parent_id is None. Consequently the endpoint response can expose only the first top-level node, while BookAssembler inventories the full document.nodes list.

This is a concrete model/emitter/API mismatch:
- CanonicalDocument supports multiple top-level nodes in its current representation.
- The PDF emitter commonly produces multiple independent top-level nodes.
- DocumentTreeResponse has one root field.
- The route chooses the first node rather than wrapping or returning all roots.

The domain root decision is settled by Canonical Document Contract v1: CanonicalDocument is the logical root/container over an ordered forest of top-level content nodes. No synthetic content-bearing DocumentNode is introduced. The API remains a separate projection concern: the current singular response can expose only the first root, so a future versioned response must expose roots[] (or an explicitly documented presentation wrapper) while preserving the legacy endpoint during migration. No API change is authorized here.

## 4. Book projection consumer contract

Files:
- stages/book_assembler/assembler.py
- models/book.py
- infrastructure/persistence/models/book_revision.py
- infrastructure/persistence/repositories/book.py

BookAssembler consumes CanonicalDocument plus the current list of LearningUnit objects. Its canonical-source work is distinct from learning-intelligence generation:

1. It inventories all source node occurrences from document.nodes and nested children.
2. It rejects distinct source objects that share a canonical node ID.
3. It orders canonical nodes by page, sequence and ID.
4. It analyzes headings using heading level, numbering, TOC anchors, typography/layout evidence and conflicts.
5. It builds BookStructureNode hierarchy and BookContentBlock payloads.
6. It assigns exactly one BookSourceDisposition per canonical source node.
7. It preserves source locations, transformation lineage and child-node references.
8. It creates BookLearningUnitMapping records from LearningUnit source-node overlap.
9. It reconciles the complete source inventory, content ownership and mapping targets before returning BookRevision.

### 4.1 Canonical payload coverage

BookAssembler directly supports a subset of the canonical ContentBlock union. PageBreak, PageHeader, PageFooter and TableOfContents are treated as non-content/structural evidence. Other unsupported content payloads are wrapped as UnknownBookContent and receive unsupported-preserved disposition when they have a semantic owner. Unresolved nodes are still preserved in presentation-only page buckets and are not promoted to semantic ownership.

This is intentional uncertainty preservation, not permission to drop content. The canonical and Book vocabularies need not be identical as long as every source node has a validated disposition and its content remains recoverable.

### 4.2 LearningUnit mapping is a deferred integration seam

BookAssembler currently requires list[LearningUnit]. It intersects each unit's source_node_ids and role-specific NodeRefs with canonical node IDs and creates mappings to content blocks and structure nodes.

The BookRevisionManifest stores the LearningUnit mapping inventory and digest. The revision fingerprint includes both, so changes in LearningUnit mapping can change Book revision identity even when the source PDF bytes are unchanged.

This is a material coupling. Learning intelligence will be rebuilt separately. That future design must decide how Book obtains a stable source-to-learning mapping input, whether a compatibility adapter can temporarily supply current LearningUnit data, or whether Book assembly should support source-only mode during transition. No choice is made here.

## 5. StudyPlan, readiness and publication compatibility

Files:
- models/sequence.py
- infrastructure/persistence/models/sequence.py
- infrastructure/persistence/repositories/sequence.py
- services/book_studyplan_integrity.py
- infrastructure/persistence/models/processing_run.py
- infrastructure/persistence/repositories/processing_run.py

StudyPlan is an immutable semantic version selected in DocumentProcessingRunArtifactRow. Current reads join DocumentCurrentRunRow to the selected run artifact and then load the selected StudyPlanRow. StudyPlanRow.is_current is a compatibility marker, not publication authority.

LessonRow.unit_id references LearningUnitIdentityRow, not LearningUnitRow.id/version_id. The exact LearningUnit version is selected by DocumentProcessingRunUnitRow for the same ProcessingRun. The StudyPlan lesson's logical unit identity is therefore resolved in run context; it does not carry a direct version reference.

Book readiness is a separate immutable assessment against:
- an exact BookRevision;
- an exact StudyPlan version selected by the same ProcessingRun artifact;
- the eligible LearningUnit identity set and its digest;
- the exact canonical source snapshot, raw source digest and archive ID;
- an operationally complete run outcome.

Publication then transitions/completes the ProcessingRun and uses expected_current_run_id compare-and-swap to advance DocumentCurrentRunRow. Book and StudyPlan current flags are synchronized after successful publication.

These are current product and historical-data contracts. The future StudyPlan algorithm and learning-domain model are explicitly deferred.

## 6. Resource processing compatibility boundary

Files:
- pipeline/document/runner.py
- pipeline/document/structure.py — attach_resource
- services/learning_resource_processing_service.py
- services/resource_snapshot_publication.py

Resource processing uses the same PDF capture/layout/canonical/archive/source-snapshot path, but it does not assemble a Book. It publishes the selected canonical source snapshot through ResourceSnapshotPublicationService.

The current Resource publication validator additionally requires:
- complete page evidence and exact run-selected LearningUnit versions;
- a persisted KnowledgeGraph with at least one node;
- a selected StudyPlan with lessons that refer to selected LearningUnit identities and graph unit nodes;
- source archive and source-integrity consistency;
- run detail that marks source snapshot, LearningUnits, annotations, concepts, KnowledgeGraph and StudyPlan artifacts complete.

Therefore Resource publication currently depends on both learning-intelligence and knowledge-management outputs even without a Book. This is a hard integration seam that must be revisited when those domains are redesigned. Do not remove these requirements as part of canonical-document work without a separately approved Resource publication design.

## 7. Explicit exclusions

The following are not target architecture or implementation work in this assessment:
- pipeline/document_loop.py and its SemanticEnricher → LearningUnitBuilder → ConceptExtractor → KnowledgeGraphBuilder → StudyPlanBuilder chain;
- its resume/checkpoint support for those stages;
- current or legacy enricher, concept-extractor, graph-builder and sequence-builder orchestration;
- LearningUnit construction, hierarchy or pedagogical identity redesign;
- objective and concept extraction algorithms;
- KnowledgeGraph construction or semantics;
- StudyPlan generation and prerequisite ordering.

The current pagewise implementation's use of LearningUnitBuilder, NetworkxGraphBuilder and TopologicalSequenceBuilder is noted only to explain existing artifact dependencies. It is not being adopted as the future architecture.

## 8. Source files inspected

- src/learning_platform/api/routes/documents_write.py
- src/learning_platform/api/routes/documents_read.py
- src/learning_platform/api/routes/documents_common.py
- src/learning_platform/api/schemas.py
- src/learning_platform/pipeline/document/runner.py
- src/learning_platform/pipeline/document/emit.py
- src/learning_platform/pipeline/document/structure.py
- src/learning_platform/pipeline/pagewise/worker.py
- src/learning_platform/models/document.py
- src/learning_platform/models/book.py
- src/learning_platform/models/sequence.py
- src/learning_platform/infrastructure/persistence/repositories/document.py
- src/learning_platform/infrastructure/persistence/repositories/book.py
- src/learning_platform/infrastructure/persistence/repositories/sequence.py
- src/learning_platform/infrastructure/persistence/repositories/processing_run.py
- src/learning_platform/services/book_studyplan_integrity.py
- src/learning_platform/services/resource_snapshot_publication.py
- src/learning_platform/services/learning_resource_processing_service.py
- src/learning_platform/infrastructure/persistence/models/document.py
- src/learning_platform/infrastructure/persistence/models/book_revision.py
- src/learning_platform/infrastructure/persistence/models/sequence.py
- src/learning_platform/infrastructure/persistence/models/processing_run.py
- src/learning_platform/infrastructure/persistence/repositories/agent_process.py
- src/learning_platform/infrastructure/persistence/models/agent_process.py
- src/learning_platform/pipeline/agent_pipeline.py
- src/learning_platform/infrastructure/persistence/repositories/agent_pipeline_outputs.py

## 10. Agent pipeline is a downstream consumer of the exact Book/StudyPlan tuple

Files:
- infrastructure/persistence/repositories/agent_process.py
- infrastructure/persistence/models/agent_process.py
- pipeline/agent_pipeline.py
- infrastructure/persistence/repositories/agent_pipeline_outputs.py

The agent workflow is not part of PDF canonicalization or Book assembly, but it is a concrete downstream consumer of their published outputs.

AgentProcessRepository.require_ready_current_assessment() requires and validates the exact tuple:
- document ID;
- current BookRevision ID;
- StudyPlan version ID;
- READY BookReadinessAssessment ID;
- ProcessingRun ID.

It verifies that the current run artifact selects the same Book revision and StudyPlan version, that the revision belongs to the document and is current, and that the readiness assessment is eligible. The AgentProcess persistence model has composite foreign keys tying its run/revision/plan/readiness tuple to the readiness assessment. AgentPipeline.run() receives the pinned Book revision, StudyPlan version, readiness assessment and agent-process identity.

Therefore the StudyPlan is not merely an optional UI projection in the current system: it participates in Book readiness and gates downstream agent execution. The future learning-intelligence redesign must preserve or deliberately replace this exact authorization/provenance boundary. This assessment does not design the agent pipeline or the future StudyPlan replacement.

## 11. Confidence and verification

The findings are based on direct source inspection of intg/main_with_content_model. They are static source findings, not runtime observations. No tests were executed.

Highest-value validation still required:
- reproduce the DocumentTreeResponse first-root behavior using a multi-node PDF fixture;
- prove canonical serialization/reload preserves the full node inventory and intended hierarchy;
- verify Book source inventory and BookSourceDisposition reconcile every canonical node;
- verify unsupported canonical content is retained as UnknownBookContent or explicit non-content;
- prove historical StudyPlan/Book resolution uses the same run artifact and exact selected identities;
- preserve Resource publication acceptance/rejection behavior until its future contract is redesigned.



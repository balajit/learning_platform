# Part 03 — Learning Domain Derivation and StudyPlan Construction

## 1. Stage responsibility

This stage turns canonical source nodes into pedagogical units, optionally enriches those units with annotations and concepts, builds a knowledge graph, and derives an ordered StudyPlan.

Relevant types/components:
- LearningUnit, NodeRef, UnitType, Difficulty, LearningUnitVersion, LearningUnitIdentity, LearningUnitLineage*
- Annotation variants, including ObjectiveAnnotation
- Concept, ConceptRelationship, ConceptMap
- GraphNode, GraphEdge, KnowledgeGraph
- Lesson, Milestone, Checkpoint, StudyPlan
- LearningUnitBuilder, NetworkxGraphBuilder, TopologicalSequenceBuilder
- LearningUnitRepository, AnnotationRepository, ConceptRepository, KnowledgeGraphRepository, StudyPlanRepository

## 2. Actual pagewise PDF path

### 2.1 LearningUnit construction

build_pages_and_units() validates emitted dictionaries as DocumentNode, groups them into PageContext by page number, and invokes LearningUnitBuilder.build_pages().

LearningUnitBuilder uses headings and page order to form a COURSE/MODULE/LESSON/TOPIC hierarchy. It accumulates source_node_ids and typed NodeRef collections for content, definitions, examples, figures, tables, equations, and exercises. It estimates study time and difficulty from the collected content.

NodeRef intentionally contains only node_id and a summary; content remains in CanonicalDocument. This avoids copying source content into LearningUnit.

The non-page-aware build(document, annotations) method also exists. It can derive objective strings, definitions, and examples from supplied annotations. The queued pagewise path shown here calls build_pages() and does not supply an annotation inventory.

### 2.2 Current annotation and concept behavior

In _stage_pagewise_run(), the implementation explicitly comments that pagewise has no separate annotation/concept stage. It persists:
- an empty AnnotationRepository inventory;
- an empty ConceptMap through ConceptRepository;
- a graph built from the saved LearningUnits and empty ConceptMap;
- a StudyPlan built from that graph.

Therefore:
- ObjectiveAnnotation exists as a domain type and AnnotationRepository can persist run-scoped annotations, but the pagewise PDF path does not produce or pass ObjectiveAnnotations.
- Concept and ConceptRelationship exist, and run-scoped Concept persistence exists, but this path does not extract Concepts.
- The current pagewise graph is principally a LearningUnit hierarchy/prerequisite graph, not a concept-rich knowledge graph.

This is a confirmed execution-path gap, not a missing class.

### 2.3 Graph and StudyPlan

teachable_units() creates planning copies: MODULE units are treated as LESSON units, and a content-bearing leaf COURSE can also be copied as a LESSON. The persisted LearningUnit type is not mutated.

NetworkxGraphBuilder creates:
- UNIT GraphNodes with unit type, difficulty, estimated time, parent ID and content count metadata;
- CONCEPT GraphNodes for supplied Concepts;
- CONTAINS edges from parent unit to child unit;
- DEPENDS_ON edges from prerequisite unit to dependent unit;
- REFERENCES edges from unit to Concept;
- Concept-to-Concept edges derived from ConceptRelationship.

TopologicalSequenceBuilder selects eligible lesson/topic units (with a degraded leaf-module fallback), builds prerequisite and containment ordering, lifts concept prerequisites to unit order when concepts are present, and fails if the unit prerequisite graph cannot be fully topologically ordered.

It creates Lesson entries, groups them into Milestones, adds Checkpoints, and returns StudyPlan. Lesson carries a logical LearningUnit ID, title, description, objective strings, difficulty, estimated time, milestone and prerequisite IDs.

## 3. Existing LearningUnit identity and version model

The production model already distinguishes:
- logical identity: LearningUnit.id / LearningUnitIdentityRow;
- immutable version: LearningUnit.version_id and LearningUnitRow.id;
- run ownership: processing_run_id;
- source anchors: source_node_ids and NodeRef collections;
- lineage: LearningUnitLineage and LearningUnitLineageRow;
- exact run selection: DocumentProcessingRunUnitRow.

The lineage model supports unchanged, replaced, split, merged, removed, created, and unresolved decisions, with evidence and decision provenance. The repository validates document/run ownership, version uniqueness, identity continuity, same-run parent versions, append-only persistence, and replay behavior.

stabilize_unit_ids() proposes stable IDs only from unambiguous exact canonical source-node anchors. The lineage resolver then compares current and previous versions using source evidence. This is a valuable existing capability; do not replace it with title/position identity matching.

### LearningUnit fields needing attention

- learning_objectives is list[str], not an identity-bearing domain association.
- parent_id and children_ids are both stored on the domain object, while persistence has a same-run parent relationship and JSON child IDs. Define which representation is authoritative and derive the other.
- prerequisite_ids are stored as a list and converted into graph edges. Validate self-reference, unknown endpoints, same-run membership and cycles at a domain/persistence boundary.
- source_node_ids and typed NodeRef collections overlap in purpose. Define which is the complete unit source inventory and which are role-specific references.

## 4. First-class Learning Objectives

The separately approved Objective Model Design v1 proposes one immutable LearningObjectiveVersion entity and an ordered LearningUnitObjective association. It reuses ObjectiveAnnotation/AnnotationRow as source evidence and the existing ProcessingRun/CanonicalSourceSnapshot lifecycle. It retains LearningUnit.learning_objectives as a compatibility projection.

That design direction remains useful, but this source trace identifies a necessary integration dependency:

**The pagewise PDF path currently writes no ObjectiveAnnotations.**

Before implementing the approved objective model, the architecture must specify:
1. where objective candidate detection/interpretation runs;
2. whether the producer emits one ObjectiveAnnotation per objective statement or groups multiple source annotations;
3. how candidates are associated with exact canonical node IDs;
4. how candidate identity is resolved against the expected current published run;
5. where objective versions and LearningUnit associations are persisted relative to LearningUnit version creation and artifact selection.

Do not create an Objective entity and assume that it will be populated by a producer that is not in this path. The approved one-source-annotation-per-objective v1 boundary must be revalidated against actual extraction behavior.

## 5. StudyPlan identity and persistence

StudyPlan is a domain aggregate composed of Lesson, Milestone, and Checkpoint. It does not itself carry processing_run_id in the domain model.

StudyPlanRepository:
- computes a semantic fingerprint excluding generated storage identities;
- reuses an equivalent historical semantic version;
- otherwise appends a StudyPlanRow and child rows;
- selects the plan version in the ProcessingRun artifact when processing_run_id is supplied;
- reads the current plan by joining DocumentCurrentRunRow to the selected run artifact.

LessonRow.unit_id references LearningUnitIdentityRow, not LearningUnitRow.version_id. The run's DocumentProcessingRunUnitRow provides the exact identity-to-version selection for that run. Thus the exact version relationship is indirect through the run selection, not stored directly on LessonRow.

This is an important existing design boundary. Do not add a version ID to Lesson without deciding whether the run artifact plus run-unit selection is sufficient for every consumer and whether historical plan consumers need a direct version anchor.

StudyPlan objectives are still JSON strings on LessonRow. The Objective Model Design's compatibility projection preserves this behavior during transition.

## 6. Scope disposition — learning intelligence and knowledge management deferred

This part is retained as a **current-state source trace only**. It documents the types and persisted contracts encountered on the existing PDF path. It is not a target design for learning intelligence or knowledge management.

Per the 2026-12-05 architecture direction:

- Do not preserve the old DocumentLoop orchestration as a target.
- Do not design or implement the SemanticEnricher → LearningUnitBuilder → ConceptExtractor → KnowledgeGraphBuilder → StudyPlanBuilder chain in this canonical-document work.
- Do not carry forward its stage ordering, resume/checkpoint model, or assumptions about stage boundaries.
- Learning intelligence and knowledge management will be redesigned as separate future architecture work.

The existing LearningUnit, Annotation, Concept, KnowledgeGraph and StudyPlan types remain relevant only as current persisted data and consumer contracts that must be understood before those systems are rebuilt. Their future responsibilities, relationships, production algorithms, and orchestration are deliberately undecided.

## 7. Current compatibility boundaries to retain in the assessment

1. LearningUnitRepository persists run-scoped logical identity, immutable version, exact run selection and lineage. This is current data history, not approval to preserve the current builder.
2. StudyPlanRepository stores immutable semantic plan versions and the run artifact selects the version. The StudyPlan API exposes a read projection of that selected version.
3. BookAssembler currently accepts LearningUnit objects and produces BookLearningUnitMapping records. Its manifest fingerprint includes the mapping inventory. This is a real coupling that must be addressed when learning intelligence is redesigned; this document does not choose the replacement input contract.
4. BookReadinessAssessment evaluates a Book revision against an exact StudyPlan version and eligible LearningUnit identities. It is a product/publishing compatibility boundary, not a design endorsement of the existing planning algorithm.
5. Resource publication currently requires LearningUnit versions, a KnowledgeGraph, and a StudyPlan even though it does not create a Book. That coupling is recorded in Part 07 and must be revisited when knowledge management and learning intelligence are designed.

## 8. Explicitly deferred design decisions

- LearningUnit hierarchy semantics, source-node association model and pedagogical identity policy.
- Objective detection, ObjectiveAnnotation production and Objective version lifecycle.
- Concept extraction, concept identity and relationship semantics.
- KnowledgeGraph ownership, graph schema and construction.
- StudyPlan generation, lesson/prerequisite semantics and pedagogical ordering.
- Resume/checkpoint support for any future learning-intelligence or knowledge-management stages.
- Replacement of current LearningUnit inputs to Book mapping and readiness.
- Resource publication prerequisites that currently require graph and plan artifacts.

These topics are not being solved by the canonical-document design. They will be handled in dedicated learning-intelligence and knowledge-management designs with their own source trace, adversarial review and approval.

## 9. Additional orchestration finding — persisted empty artifacts are not completed producers

The pagewise run detail currently sets pipeline_complete=true and records pagewise_attach as the completed stage. Its required_artifacts and artifact_outputs_persisted lists include annotations and concepts because empty inventories are written to their repositories. This proves that empty persistence records exist; it does not prove that annotation detection or concept extraction executed.

The target result contract must distinguish:
- producer not configured/not run, with an empty compatibility inventory if required;
- producer executed successfully and found zero candidates;
- producer executed partially/degraded;
- producer failed.

This distinction matters for readiness, analytics and future objective adoption. Do not change the current pipeline status semantics without a separately approved design.

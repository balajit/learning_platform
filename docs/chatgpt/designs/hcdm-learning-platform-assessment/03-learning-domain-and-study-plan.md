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

## 6. Confirmed gaps and recommendations

1. **No annotation/concept producer in pagewise path.** Add a deliberate stage or bounded integration seam; do not invent another annotation model.
2. **Objective source production is unresolved.** ObjectiveAnnotation exists, but current PDF flow does not populate it.
3. **Objective strings have no stable identity or structured provenance.** Use the approved Objective version/association design only after the producer contract is specified.
4. **Prerequisite semantics are weakly normalized.** Validate self-reference, unknown endpoints, same-run membership and cycles. Preserve current graph behavior until consumers are mapped.
5. **Unit source relationships are partly redundant.** Clarify source_node_ids versus role-specific NodeRefs and parent_id versus children_ids before adding more associations.
6. **StudyPlan lessons reference logical unit identity.** Exact version is resolved by the run-unit selection; document and test this contract.
7. **StudyPlan fingerprint is semantic.** Preserve semantic deduplication and run-artifact selection; do not make the plan itself the run authority.

## 7. Recommended treatment of types

- Retain and strengthen LearningUnit, NodeRef, LearningUnitVersion, identity and lineage types.
- Retain Annotation and ObjectiveAnnotation; add a real producer to the pagewise path if product scope requires them.
- Retain Concept/ConceptMap/ConceptRelationship and run-scoped persistence. Do not persist an empty inventory as if concept extraction had run successfully; terminal stage outcome should distinguish not-run from completed-empty.
- Retain KnowledgeGraph as a derived planning representation. It is not the canonical source of learning-domain truth.
- Retain StudyPlan/Lesson/Milestone/Checkpoint and semantic versioning.
- Do not add learner progress or assignment state to these content models.

## 8. Validation evidence required

- Tests that a pagewise run produces objective annotations only when a producer actually ran.
- Tests for objective-to-node and objective-to-unit provenance against the exact run snapshot.
- LearningUnit source-node membership and hierarchy consistency tests.
- Identity/lineage tests for unchanged, revised, split, merged, removed and unresolved units.
- Prerequisite tests for missing, cross-run, self-referential and cyclic edges.
- StudyPlan semantic replay and historical artifact-resolution tests.
- Tests proving Lesson.unit_id resolves to the exact run-selected LearningUnit version for historical runs.

No tests were executed as part of this assessment.


## 9. Additional orchestration finding — persisted empty artifacts are not completed producers

The pagewise run detail currently sets pipeline_complete=true and records pagewise_attach as the completed stage. Its required_artifacts and artifact_outputs_persisted lists include annotations and concepts because empty inventories are written to their repositories. This proves that empty persistence records exist; it does not prove that annotation detection or concept extraction executed.

The target result contract must distinguish:
- producer not configured/not run, with an empty compatibility inventory if required;
- producer executed successfully and found zero candidates;
- producer executed partially/degraded;
- producer failed.

This distinction matters for readiness, analytics and future objective adoption. Do not change the current pipeline status semantics without a separately approved design.

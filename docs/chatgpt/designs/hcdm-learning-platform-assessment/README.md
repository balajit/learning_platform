# HCDM and Learning Platform — Source-Traced Architecture Assessment

**Status:** Source assessment and target-architecture recommendation v1.0  
**Target branch:** intg/main_with_content_model  
**Known scaffold commit:** 497063594840c6e1ac0b47e30e731f4b5779bd26  
**Authorization:** Documentation and architecture assessment only. No production implementation, migration, test change, or runtime behavior change is authorized by this deliverable.

## Purpose

This assessment traces the existing PDF processing path through canonical document construction, LearningUnit derivation, graph and StudyPlan construction, Book assembly, readiness assessment, persistence, and ProcessingRun publication.

The governing approach is **existing types first**:

1. Preserve types that already represent the required domain concept.
2. Extend or clean up an existing type when the missing capability belongs to that concept.
3. Refactor responsibility when an existing type mixes unrelated concerns.
4. Introduce a new type only where a genuinely separate identity, lifecycle, invariant, or relationship is required.

The HCDM scaffold is an architectural reference, not a second production canonical model. The target should evolve the existing production model rather than maintain parallel HCDM and CanonicalDocument trees. Learning intelligence and knowledge management are explicitly deferred; the old DocumentLoop stage chain and its resume/checkpoint model are not target architecture.

## Read this assessment in order

| Part | Scope | Primary source path |
|---|---|---|
| 01 | PDF admission, native capture, page layout, verification | src/learning_platform/pipeline/document/runner.py; pipeline/pagewise/worker.py; pipeline/document/extraction/ |
| 02 | Layout emission, canonical nodes, extraction archive, completeness | pipeline/document/emit.py; pipeline/document/structure.py; models/document.py |
| 03 | LearningUnits, annotations, Concepts, graph, StudyPlan | stages/unit_builder/; stages/graph_builder/; stages/sequence_builder/ |
| 04 | Book structure, content, source disposition, LearningUnit mapping | stages/book_assembler/assembler.py; models/book.py |
| 05 | Persistence, artifact selection, readiness, publication | infrastructure/persistence/repositories/; services/book_studyplan_integrity.py |
| 06 | Canonical type inventory, HCDM target and bounded implementation sequence | CanonicalDocument, DocumentNode, evidence and Book boundary |
| 07 | Consumer contracts and deferred integration seams | API read projections, Book mapping, StudyPlan/readiness and Resource publication |

## End-to-end execution path

The queued PDF path is:

1. A durable DocumentProcess identifies the source path and CanonicalDocument identity.
2. run_pipeline verifies process/run provenance and, for receipt-backed Resource processing, verifies and reads a private source copy.
3. prescan_and_plan uses the division planner to create page-range DocumentUnitRows and page signal records.
4. Each unit is processed pagewise. _process_unit_pages captures immutable page evidence, segments, detects, resolves, verifies, and persists a page envelope containing both layout and extraction evidence.
5. Once all required units are complete, the runner calls attach_book for Book processing.
6. Attachment emits canonical node dictionaries, validates them as DocumentNodes, groups them into PageContexts, and builds LearningUnits.
7. Attachment builds the immutable extraction archive, completeness report, ExtractionBinding, and CanonicalDocument.
8. The run stages an immutable CanonicalSourceSnapshot and selects it in the run artifact.
9. LearningUnit versions and lineage are persisted. The current pagewise path persists empty annotation and Concept inventories, then persists the graph and StudyPlan.
10. BookAssembler independently interprets canonical source nodes into a semantic BookRevision and maps LearningUnits to that presentation model.
11. Book readiness is assessed against the exact selected StudyPlan version and source snapshot.
12. The ProcessingRun is completed and publication uses the existing expected-current-run compare-and-swap. The current-run pointer and selected artifact are authoritative.

Resource processing shares much of the PDF extraction/canonicalization path but intentionally calls attach_resource and publishes a Resource snapshot without Book assembly. This assessment focuses on the Book path after noting that branch.

## Architecture recommendation

- **Format adapter and immutable source evidence:** format-specific capture and provider details remain outside the generic canonical contract. For PDF, reuse the existing PyMuPDF capture and specialist pipeline.
- **Canonical document:** the existing DocumentNode, ContentBlock variants, CanonicalDocument, and DocumentMetadata are evolved into the authoritative format-neutral representation.
- **Evidence and reconciliation:** existing extraction archive, SourceReference, TextTransformation, completeness report, and source-flow validation are reused and strengthened. HCDM adds a useful unifying contract, but most of its concepts already have partial production counterparts.
- **Learning domain:** LearningUnit, lineage, Annotation, Concept, and KnowledgeGraph remain distinct from canonical source content. Their source links must resolve against the exact canonical snapshot and run.
- **Product projections:** BookRevision and StudyPlan remain separate derived products. They consume the canonical and learning-domain representations; neither becomes the canonical document.
- **Run and publication authority:** DocumentProcessingRun, CanonicalSourceSnapshot, DocumentProcessingRunArtifact, and DocumentCurrentRun remain the lifecycle and publication boundary.

## Important confirmed observation

The current pagewise PDF path does not execute an annotation or concept extraction stage. It saves an empty annotation inventory and an empty ConceptMap, then builds the graph and StudyPlan from LearningUnits alone. The existence of ObjectiveAnnotation, AnnotationRepository, Concept, and ConceptRepository must not be mistaken for their use in this execution path.

This is a design dependency for first-class learning objectives and concept-aware planning. It must be resolved at the pipeline orchestration seam.

## Scope boundaries

Included: PDF extraction and production types on the path to Book and StudyPlan; existing model and persistence responsibilities; HCDM alignment; gaps, invariants, migration implications, and evidence required before implementation.

Not included: production source changes or DDL-level migration design; replacing PDF specialists; implementing DOCX/HTML adapters; learner progress or student-specific StudyPlan state; changing publication authority or authorization.

## Evidence and confidence

The assessment is based on source inspection of the integration branch. It is not a runtime trace and no tests were executed as part of this documentation work. Statements about current behavior are based on the inspected implementation; proposed changes are recommendations, not implemented behavior.

See Parts 06–07 for the focused canonical/Book target, consumer contracts and deferred integration seams. Part 03 is a current-state inventory only; it does not design learning intelligence or knowledge management.

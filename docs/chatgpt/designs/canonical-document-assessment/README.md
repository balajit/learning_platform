# Canonical Document Architecture — Pipeline V1 Design

**Status:** Pipeline V1 architecture and implementation plan  
**Source inspection branch:** intg/main_with_content_model  
**Scope:** New PDF-to-CanonicalDocument pipeline only. No production migration is required.

## Current M2 G03 design amendment

The immutable decomposed Stage 4M-M2 corpus is indexed [here](31-pipeline-v1-p4-stage-4m-m2/README.md). The active, independently evolving G03 contract and adversarial review are maintained in the [G03 working design](31-pipeline-v1-p4-stage-4m-m2-working/README.md); do not edit the generated baseline blocks. Existing `pipeline/document/` remains untouched until V1 is fully validated.

## Purpose

This design defines a new, independently implemented PDF-to-CanonicalDocument pipeline under `src/learning_platform/pipeline/v1/`. Its scope ends when a canonical document has passed the agreed quality gates. Application integration, Book projection, learning intelligence, knowledge management and downstream workflows are a later phase and are not part of this implementation plan.

There is no production version to migrate. The existing `pipeline/document/` implementation remains untouched until V1 has passed full validation, except that the PyMuPDF-to-canonical mapper is V1 work and has been moved into `pipeline/v1/mapper/`. Do not copy existing modules wholesale or create compatibility shims. Inspect existing code as reference material, selectively borrow sound algorithms, and recreate them against V1-owned contracts. The existing V1 canonical model under `models/v1` is the contract to qualify and evolve. Its container/content composition is now resolved: one typed element hierarchy with V1-owned typed payloads, structural containers, ordered child ownership, and explicit semantic relationship validation. The entity is named `CanonicalDocument`; the version is represented by the schema and namespace, not the entity name. OCR is out of scope.

The governing approach is **V1-owned domain types, informed by existing semantics**:

1. Use existing models as reference material to understand domain concepts and proven behavior.
2. Recreate the required concepts as V1-owned types when legacy shapes cannot express the required hierarchy or invariants.
3. Keep structural ownership separate from typed content payloads while representing both in one element hierarchy.
4. Introduce distinct types where a genuinely separate semantic role, identity, lifecycle, invariant, or relationship exists.

The direct PyMuPDF mapper creates immutable baseline CanonicalDocument A. All specialist stages collectively construct one specialized CanonicalDocument B using the same V1 contract. Intermediate specialist results are artifacts, not additional canonical documents; B is reconciled directly against A. The target architecture evolves the existing V1 CanonicalDocument envelope and replaces its legacy content-payload dependency with V1-owned typed element and payload models. It does not introduce a second canonical schema or a mutable shared tree. Learning intelligence and knowledge management are explicitly deferred; the old DocumentLoop stage chain and its resume/checkpoint model are not part of this design.

The formal Canonical Document Contract v1 at [canonical-document-contract-v1.md](../canonical-document-contract-v1.md) records the two-document baseline/specialized-output decision and the lineage-complete element identity contract. It now also defines CanonicalDocumentMould: independent invocations of the same mapper contract create A and B from the same sealed observations; A is sealed and B is independently mutable. The mapper is independently testable from deterministic capture-observation fixtures without PyMuPDF or pipeline orchestration. Every baseline element receives an origin ID; each meaningful transformation derives a Base64URL composite ID carrying the full split/merge lineage. Parts 14–23 apply that rule to provenance, stage contracts, accounting, specialists, assembly, persistence and qualification. The 2026-12-08 decision update in that contract and the current `models/v1/document.py` define the typed element hierarchy; historical sections below are reference material where they conflict with the update.

## Read this assessment in order

| Part | Scope | Primary source path |
|---|---|---|
| 01 | PDF admission, native capture, page layout, verification | src/learning_platform/pipeline/document/runner.py; pipeline/pagewise/worker.py; pipeline/document/extraction/ |
| 02 | Layout emission, canonical nodes, extraction archive, completeness | pipeline/document/emit.py; pipeline/document/structure.py; models/document.py |
| 03 | Current-state learning-domain inventory only; future design deferred | Existing model, repository and pagewise attachment paths |
| 04 | Book structure, content, source disposition, LearningUnit mapping | stages/book_assembler/assembler.py; models/book.py |
| 05 | Persistence, artifact selection, readiness, publication | infrastructure/persistence/repositories/; services/book_studyplan_integrity.py |
| 06 | Canonical type inventory, target architecture and bounded implementation sequence | CanonicalDocument, DocumentNode, evidence and Book boundary |
| 07 | Consumer contracts and deferred integration seams | API read projections, Book mapping, StudyPlan/readiness and Resource publication |
| 08 | PyMuPDF mapper integration impact, pipeline gaps and test design | pipeline/document/mapper; pipeline/document/emit.py; pipeline/document/structure.py; parser2 adapter |
| 09 | Independent PDF Pipeline V1 architecture and implementation plan | pipeline/v1; models/v1/document.py; PyMuPDF source mapper; source mould, interpretation, reconciliation and migration |
| 10 | Pipeline V1 Phase 2: evidence-first table reconstruction | SD-10 region/boundary; SD-11 topology; SD-12 cell ownership, mixed content and completeness; textbook mixed-content certification is gated by Stage 4_M math qualification |
| 11 | Pipeline V1 Phase 3: evidence-first figure, image, drawing and graph reconstruction | SD-13 image/figure regions; SD-14 image source representation; SD-15 composition; SD-16 captions/labels/references; SD-17 vector graphics and page paint |
| 12 | Pipeline V1 notation capability design (phase-level architecture) | SD-05 notation recognition; SD-06 script position/attachment; SD-07 expression geometry/structure; SD-08 inline prose interleaving; SD-09 display layout, alignment and labels; execution is pulled forward as P4 Stage 4_M |
| 13 | Pipeline V1 Phase 5: page layout and cross-region relationships | SD-18 page frames, region inventory and spatial organization; SD-19 cross-region/cross-page continuity, native PDF navigation, destinations and page labels |
| 14 | Pipeline V1 cross-cutting integrity design (Phase 6 document): structural ambiguity, source fidelity and completeness | SD-20 claim-level ambiguity, evidence and abstention; SD-21 immutable source provenance and transformations; SD-22 inventory reconciliation and profile-relative certification; staged P0–P7 implementation sequence applied before and across Phases 2–5 |
| 15 | Pipeline V1 end-to-end blueprint | PyMuPDF-to-canonical stage graph, page/document scopes, hand-off contracts, transformations, quality gates, parallel execution, global context and final assembly; V1-owned code under `pipeline/v1/`, persistence remains in existing `infrastructure/persistence/` Repository/Row boundary |
| 16 | P0 baseline audit and stage contracts | Repository trace, typed stage interfaces, DAG, transformation registry, quality gates, fixture/archetype matrix and parallelism decisions |
| 17 | P1 source identity, immutable capture and page parallelism | Verified source identity, PyMuPDF worker isolation, page work manifest, archive merge/reload and capture gates |
| 18 | P2 source observation inventory and capture accounting substrate | Archive-derived observation identity, reverse resolution, profile-relative facet coverage, and separation from mapper fidelity/construction progress; family terminal units are transferred to P4 |
| 19 | P3 claims, evidence and ambiguity | Material claim contract, alternatives, evidence independence, dependency scope, abstention and review |
| 20 | P4 specialist vertical slices | Stage 4_M mathematical/scientific notation before Stage 4_T textbook table certification; then figure/graphic and page-region specialists through canonical projection and reconciliation |
| 21 | P5 document context, relationships and certification | Running furniture, page roles, chapter/unit boundaries, TOC/index/native links, cross-page continuity, global order and final assembly |
| 22 | P6 canonical output and diagnostic artifact persistence | Existing Row/Repository persistence boundary, canonical reload validation, optional page-targeted diagnostic artifacts |
| 23 | P7 offline corpus qualification | Adjudicated corpus, capability metrics, source-to-canonical fidelity, structural validation and acceptance |
| 24 | P4 Stage 4_M mathematical/scientific notation design | Detailed source-evidence, typed-contract, specialist-order, four-owner-context, rendering, testing and certification design; gates Stage 4_T textbook table certification |
| 25 | P4 Stage 4_M.0 contract decisions | Canonical Equation boundary, P2 source locators/ranges, dual accounting, owner composition, P1 capability, parser/rendering policy and independent oracle boundary |
| 26 | P4 Stage 4_M.0 qualification progress | M0_1 test infrastructure, M0_2 adversarial corpus, M0_3 P1/P2 evidence ledger, M0_4 parser alternatives and M0_5 canonical composition; execution status and exit gates |
| 27 | P4 Stage 4_M.1 source-neutral evidence qualification progress and closure | M1-A source-atom adjudication, M1-B neutral script evidence, M1-C bounded geometry/paint evidence, M1-D profile-v6 compatibility and M.1 closure decision |
| 28 | P4 Stage 4_M.2 bounded notation recognition plan | Verified current V1 notation baseline, supported-family matrix, tokenization/grammar/parser/resolution activities, evidence/accounting, four-owner recognition qualification and M.2 gates |
| 29 | P4 Stage 4_M five-step delivery plan | Five-step roadmap from full capability/evidence/oracle qualification through compositional recognition, geometric structure, owner composition, display layout, rendering and corpus certification |\n| 30 | P4 Stage 4_M M2 generalized parser architecture and implementation | Earley over lexical token lattice, packed parse forest, source/evidence invariants, bounded ambiguity and parser-focused validation |

**Implementation sequencing note:** Parts 15–24 turn the P0–P7 sequence in Part 14 into an actionable blueprint and phase-by-phase design, updated by the confirmed 2026-12-08, 2026-12-10 and 2026-12-13 decisions. Within P4, the approved execution order is now Stage 0–3, Stage 4_M (mathematical/scientific notation), Stage 4_T (table specialization and textbook table certification), then the remaining family stages. Stage 4_M must qualify mathematical content in standalone expressions, paragraphs, lists and table cells before textbook table certification can be granted. Part 15 is the end-to-end pipeline blueprint; Part 16 defines P0; Parts 17–23 define P1–P7. This sequence is not "finish all content families, then add integrity": P1 capture and P2 archive-derived identity/coverage establish the source substrate; P3 defines shared claim semantics; P4 defines family terminal units, cardinality, dispositions and split/merge lineage as each specialist produces concrete outputs; P5 performs document-wide assembly and reconciliation. SD-18 page context may be pulled forward when needed; SD-19 global relationships follow stable endpoint identities.

## Historical current-state assessment (reference only; not the V1 target)

The following Parts 01–14 and source traces document the prior implementation and its application integrations. They are retained as historical/reference material. They do not authorize modifying the existing pipeline during V1 development, and downstream Book/application behavior is outside the V1 pipeline scope.

## Current end-to-end behavior (historical source trace, not target design)

The following is the current queued PDF path. The learning-domain and StudyPlan work shown here is recorded only to expose present compatibility dependencies; it is not the future architecture:

1. A durable DocumentProcess identifies the source path and CanonicalDocument identity.
2. run_pipeline verifies process/run provenance and, for receipt-backed Resource processing, verifies and reads a private source copy.
3. prescan_and_plan uses the division planner to create page-range DocumentUnitRows and page signal records.
4. Each unit is processed pagewise. _process_unit_pages captures immutable page evidence, segments, detects, resolves, verifies, and persists a page envelope containing both layout and extraction evidence.
5. Once all required units are complete, the runner calls attach_book for Book processing.
6. Attachment emits canonical node dictionaries, validates them as DocumentNodes, groups them into PageContexts, and currently calls LearningUnitBuilder.
7. Attachment builds the immutable extraction archive, completeness report, ExtractionBinding, and CanonicalDocument.
8. The run stages an immutable CanonicalSourceSnapshot and selects it in the run artifact.
9. The current pagewise path persists LearningUnit versions and lineage, empty annotation and Concept inventories, then a graph and StudyPlan. This current behavior is not being adopted as a target design.
10. BookAssembler independently interprets canonical source nodes into a semantic BookRevision and maps LearningUnits to that presentation model.
11. Book readiness is assessed against the exact selected StudyPlan version and source snapshot.
12. The ProcessingRun is completed and publication uses the existing expected-current-run compare-and-swap. The current-run pointer and selected artifact are authoritative.

Resource processing shares much of the PDF extraction/canonicalization path but intentionally calls attach_resource and publishes a Resource snapshot without Book assembly. This assessment focuses on the Book path after noting that branch.

## Architecture recommendation

- **Format adapter and immutable source evidence:** format-specific capture and provider details remain outside the generic canonical contract. For PDF, reuse the existing PyMuPDF capture and specialist pipeline; do not replace its specialists with generic raw-text extraction.
- **Evidence capture and interpretation:** retain the separation between immutable DocumentExtraction/PageExtraction evidence and mutable, derived PageLayout. The capture contract records what the source exposed; segmentation, detection and resolution interpret it; verification challenges that interpretation.
- **Canonical document:** the existing DocumentNode, ContentBlock variants, CanonicalDocument, and DocumentMetadata evolve into the authoritative format-neutral representation. emit.py remains the projection boundary from verified specialist output.
- **Evidence and reconciliation:** existing extraction archive, SourceReference, text-transformation records, completeness report, and source-flow validation are reused and strengthened. Do not duplicate these contracts with a second evidence hierarchy.
- **Learning intelligence and knowledge management:** explicitly deferred. Existing LearningUnit, Annotation, Concept, KnowledgeGraph and StudyPlan types are inventoried only where current persistence, Book mapping, readiness or Resource publication depends on them. Their future architecture and orchestration will be rebuilt separately.
- **Book projection:** BookRevision remains the target downstream source-content/presentation projection. Its current LearningUnit mapping input is a deferred integration seam.
- **StudyPlan:** treated only as a current API/readiness/publication compatibility artifact in this assessment; its future generation and domain semantics are out of scope.
- **Run and publication authority:** DocumentProcessingRun, CanonicalSourceSnapshot, DocumentProcessingRunArtifact, and DocumentCurrentRun remain the lifecycle and publication boundary.

### Conceptual Canonical Document shape to formalize

```text
CanonicalDocument (logical document root/container)
├── DocumentMetadata
├── Ordered content roots (forest)
│   ├── DocumentNode
│   │   ├── Section
│   │   ├── Heading
│   │   │   └── TextRun
│   │   ├── Paragraph
│   │   │   ├── TextRun
│   │   │   ├── Equation
│   │   │   └── InlineReference
│   │   ├── List
│   │   │   └── ListItem
│   │   │       ├── Paragraph
│   │   │       └── NestedList
│   │   ├── Table
│   │   │   └── TableRow
│   │   │       └── TableCell
│   │   │           ├── Paragraph
│   │   │           ├── List
│   │   │           └── NestedTable
│   │   └── Figure
│   │       ├── Image
│   │       └── Caption
│   └── Additional sections / pages
├── Semantic relationships
├── Spatial relationships
├── Reading-order sequences
└── Source provenance
```

This is a conceptual shape, not a literal inventory of current production classes. The formal contract refines the earlier synthetic-DocumentNode proposal: CanonicalDocument itself is the logical root container, with an explicitly ordered set of top-level content roots. A fake content node is not introduced. See the formal contract for rationale, invariants, type gaps and the remaining adversarial decisions. Hierarchy, reading order, spatial relationships and semantic relationships remain distinct contracts.

## Important confirmed observation

The current pagewise PDF path does not execute an annotation or concept extraction stage. It saves an empty annotation inventory and an empty ConceptMap, then builds the graph and StudyPlan from LearningUnits alone. The existence of ObjectiveAnnotation, AnnotationRepository, Concept, and ConceptRepository must not be mistaken for their use in this execution path.

This is a deferred dependency for the future learning-intelligence and knowledge-management designs. It is not being resolved as part of canonical document processing.

## Scope boundaries

Included: PDF admission, capture, immutable evidence archive, interpretation, specialists, document reconstruction, canonical assembly, validation, quality gates and canonical output. Existing persistence may be used for canonical/diagnostic artifacts where needed.

Not included: modifying or replacing the existing pipeline before V1 validation; production migration; OCR; Book/application integration; downstream learning workflows; DOCX/HTML adapters; learner progress or StudyPlan state.

## Evidence and confidence

The assessment is based on source inspection of the integration branch. It is not a runtime trace and no tests were executed as part of this documentation work. Statements about current behavior are based on the inspected implementation; proposed changes are recommendations, not implemented behavior.

See Parts 06–07 for the focused canonical/Book target, consumer contracts and deferred integration seams. Part 03 is a current-state inventory only; it does not design learning intelligence or knowledge management.


## Formal Canonical Document Contract v1

The proposed formal contract is recorded in [canonical-document-contract-v1.md](../canonical-document-contract-v1.md). It establishes CanonicalDocument as the logical root/container over an ordered forest of content nodes (rather than adding a synthetic DocumentNode), and specifies identity, hierarchy, typed content, relationships, provenance, dispositions, certification, snapshots, Book consumption and API projection. The contract identifies concrete gaps in nested list/table content, inline references, node identity, spatial coordinates, and validation. The adversarial review is complete at the design-baseline level; capability-specific gates remain explicit in §16 and §20. Model-contract evolution and its unit tests are authorized; full pipeline implementation and downstream integration remain separately gated.

**V1 package-boundary note:** The target implementation layout is `src/learning_platform/pipeline/v1/` (not `pipeline/v1/pdf/`). V1 stage logic, contracts and intermediate artifacts belong there. SQLAlchemy `*Row` models and `*Repository` classes remain under `src/learning_platform/infrastructure/persistence/`; no `pipeline/v1/persistence/` package is proposed. See Part 15 §11 and Part 16 §4.


## Development-phase clean-design rule (2026-12-12)

The authoritative rule is [Canonical Document Contract v1 §0.5](../canonical-document-contract-v1.md). CanonicalDocument V1 and Pipeline V1 are in development; no production V1 persisted data or archives exist to migrate. Do not add compatibility shims, adapters, parallel implementations, deprecated aliases, fallback serializers, or migrations to preserve earlier development-only V1 logic. Change the current contract directly, update all affected producers/consumers/tests/fixtures/docs together, and delete obsolete paths. Actual external production compatibility is a separate future integration decision, not a design constraint now.

## Confirmed implementation decisions (2026-12-08)

- V1 is a new implementation. Existing `pipeline/document/` remains untouched until V1 passes full validation.
- Existing code is inspected for ideas only; sound algorithms may be selectively recreated, but no wholesale copying.
- One immutable capture archive is authoritative for source evidence.
- OCR is excluded. Image-only/scanned pages retain captured evidence and an explicit text-extraction unavailable/unsupported outcome.
- Specialists are built and tested individually, alongside an evidence-driven specialist probe. The first integrated vertical slice is text flow/paragraphs, followed by tables as the first complex specialist.
- Concurrency is hybrid and stage-specific, enabled where measured efficiency justifies it.
- Detailed diagnostic artifacts are opt-in and page-targetable; math and tables require particularly rich traceability.
- Certification demonstrates source accounting and faithful, structurally valid canonical representation without loss or malformed data.
- The canonical container/content composition is resolved in the V1 model: typed structural and content-bearing elements share one ordered hierarchy; semantic parent-child rules are validated.
- Development-time compatibility with superseded V1 internals or artifacts is explicitly rejected; update contracts and all in-repository dependents together, and remove obsolete paths.
- Application integration starts only after the PDF-to-canonical pipeline is fully qualified.

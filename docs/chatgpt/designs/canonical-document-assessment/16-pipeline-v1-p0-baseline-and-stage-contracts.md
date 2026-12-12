# 16 — Pipeline V1 P0: Baseline Audit, Pipeline Design and Stage Contracts

> **Architecture decision update — 2026-12-08 (authoritative):** This design follows the two-CanonicalDocument model: direct mapping of captured PyMuPDF observations produces immutable baseline A; all pipeline specialists collectively construct one specialized CanonicalDocument B. Specialists produce intermediate stage artifacts, not separate CanonicalDocuments. The mapper/builder is a dumb construction utility (setters/getters); interpretation and reconstruction belong to specialists. Structural hierarchy, reading order and spatial position are independent. A's original evidence and positions are never overwritten. B may enrich and reorganize but must remain traceable to A. Failed/uncertain transformations remain explicit. Final reconciliation is B directly against A. This decision supersedes conflicting stage-snapshot language below. Keep the model minimal; defer broader semantic/spatial frameworks until concrete specialist needs arise.


> **Decision update — 2026-12-08:** P0 is a design and repository-inspection phase for the new V1 pipeline only. It must not edit or refactor the remaining legacy `pipeline/document/` implementation. The PyMuPDF-to-canonical mapper is the explicit exception: it is V1 work, has been relocated to `pipeline/v1/mapper/`, and creates the immutable source-grounded baseline CanonicalDocument from the exact typed PyMuPDF observations in the sealed capture archive. It must not independently reopen the PDF or repeat extraction APIs; mapping fidelity is reconciled separately from A-to-B pipeline deviations. P0 inspects legacy logic and tests as reference material and selectively recreates sound algorithms under V1 contracts. No production migration, compatibility shims, Book/application integration or downstream workflow work is in scope. P0 must qualify/evolve the existing `models/v1` canonical contract and content types. The canonical container/content composition is resolved in the current V1 model. OCR is excluded. Decide concurrency per stage based on actual work and measurement. Define opt-in, page-targetable diagnostic artifact capture, with detailed math/table traces. All specialist stages collectively construct one specialized CanonicalDocument B under the same contract; final B is reconciled directly against baseline A. 

**Status:** Detailed implementation-planning design — design only  
**Depends on:** Parts 09, 14 and 15  
**Outcome:** Approved pipeline blueprint, stage I/O contracts, transformation policy, quality-gate matrix, source-family accounting matrix and implementation backlog.

## Development-phase clean-design rule

P0/Pipeline V1 design and implementation must apply [Canonical Document Contract v1 §0.5](../canonical-document-contract-v1.md). There is no production V1 archive/snapshot data to migrate. Do not keep superseded V1 internals working through compatibility wrappers or parallel paths. When a stage contract changes, update its producer, consumers, tests, fixtures, and documentation together, and remove obsolete code. Preserve source identity and evidence invariants; do not preserve obsolete implementation behavior. Real external consumer compatibility, if required later, belongs to a separately authorized integration phase.

## 1. Objective

P0 turns the target architecture into an implementable contract. It is not a production coding phase. It inspects the current repository, resolves ownership and compatibility decisions, and freezes the interfaces that P1–P7 must implement.

P0 must answer, with source and test references: what is already implemented, what is only partially implemented, what is a design proposal, and what is absent. No new abstraction is justified merely because a proposed file name exists in Part 15.

## 2. Work packages

### P0.1 — Repository baseline and behavior trace
- Trace source admission and verified-byte handling.
- Trace PyMuPDF document open/close lifecycle, page iteration, extraction, page-level errors and archive sealing.
- Trace mapper input/output and identify which mapped fields are direct source observations versus derived projections.
- Trace current page-layout pipeline, table and notation specialists, verification and repairs.
- Trace canonical V1 builder, source bindings, reading order, completeness, snapshot persistence, Book projection and publication.
- Trace existing tests and fixtures for malformed PDFs, rotated/cropped pages, multiple columns, links, outlines, page labels, page furniture, chapter starts, multi-page tables and equations.
- Produce a compatibility matrix; do not rename/move existing modules in this phase.

**Proposed files (planning artifacts, not production code):**
- `docs/chatgpt/designs/canonical-document-assessment/16-pipeline-v1-p0-baseline-and-stage-contracts.md`
- `docs/chatgpt/designs/canonical-document-assessment/15-pipeline-v1-end-to-end-blueprint.md`
- `docs/chatgpt/designs/canonical-document-assessment/24-pipeline-v1-p0-repository-contract-inventory.md` (create only if the inventory cannot fit cleanly in this document)
- `docs/chatgpt/designs/canonical-document-assessment/25-pipeline-v1-p0-decision-log.md` (decision log for approved/rejected alternatives)

### P0.2 — Stage contract freeze
Define typed, versioned boundaries for:
1. `SourceAdmission`: exact source identity, digest, size, access policy and processing profile.
2. `CaptureArchive`: existing `ExtractionArchive`/manifest/evidence/assets and page outcomes.
3. `SourceObservationIndex`: stable source refs and family inventories, derived from the archive.
4. `PageWorkItem`: archive ID, page extraction ID, page number, work profile and immutable context refs.
5. `PageAnalysisResult`: page-local regions, specialist results, local order sequences, claims, bindings, transformations and findings.
6. `DocumentContext`: page summaries, page-role hypotheses, furniture candidates, section candidates and navigation index.
7. `RelationshipSet`: typed endpoints, relation kind, evidence, resolution and uncertainty.
8. `CanonicalDocument`: the two canonical outputs only—direct-mapped baseline A and pipeline-produced specialized B—using the same V1 roots, node inventory, order sequences and typed payload contract.
9. `BaselineMappingReport`: mapping-fidelity record produced with A from the sealed capture archive. For every observation covered by the declared mapper contract, it records the source ref, mapping disposition and canonical target element refs (zero, one or many); it supports reverse lookup from each A element to its supporting capture observations. It is distinct from the archive-derived source observation inventory and from final A-to-B reconciliation.
10. `SpecialistStageArtifact`: intermediate lineage envelope containing stage identity/version, input artifact references, scoped results, declared coverage, transformation manifest, findings and digest; every derived element output carries a composite ID with its complete parent transformation lineage. It does not reference a stage-specific CanonicalDocument.
11. `ReconciliationReport`: evidence-aware comparison of final B directly against immutable baseline A; extend existing completeness concepts only where the formal contract shows a real gap.
12. `CertificationResult`: profile-specific capability outcomes, not a single unqualified boolean.

For each contract specify schema version, required/optional fields, immutable/mutable ownership, stable IDs, serialization, error semantics, retry behavior and producer/consumer.

### P0.3 — Stage dependency and transformation registry
Create a directed acyclic stage graph with declared input/output contract versions. Each stage declares:
- source evidence it reads;
- derived evidence it may produce;
- claims it owns;
- transformations it may apply;
- source inventories it consumes/produces;
- idempotency key and deterministic ordering;
- quality gates and failure policy;
- retry/replay behavior;
- worker scope (page, document, or archive).

A specialist stage must not mutate baseline A or overwrite source evidence. It emits scoped intermediate artifacts and findings. Qualified stage outputs may feed dependent specialists; the coordinator uses the shared builder to construct B. Final B is reconciled directly against A. A repair creates a new versioned result with links to the original result and repair operation.

### P0.4 — Quality-gate matrix
Define mandatory gates and profile-scoped gates per stage. A gate has an ID, stage, invariant, inputs, finding codes, severity, pass/blocked semantics, and evidence required to clear it. Gates must not be implemented as scattered booleans or arbitrary score thresholds.

### P0.5 — Document archetype and fixture matrix
Include textbooks, training manuals, course notes, instructor guides, slide decks, workbooks, lab manuals, standards/specifications and scanned/hybrid PDFs. Include:
- front matter and title pages;
- copyright, preface, TOC and index;
- running headers/footers and page numbers;
- chapter/unit transitions and appendices;
- multi-column layouts, sidebars and callouts;
- tables split across pages;
- figures with multi-panel labels/captions;
- inline/display math, aligned derivations and chemistry notation;
- footnotes/endnotes;
- native outlines, internal links, remote links and malformed destinations;
- printed TOC references with Roman/Arabic page labels and offsets;
- blank, rotated, cropped, mixed-size and image-only pages.

### P0.6 — Persistence and observability decisions
Decide whether page results/context/claims are persisted as immutable run artifacts, recomputed from the archive, or both. Define retention and content-addressed storage policy. Reuse existing ProcessingRun/artifact and canonical snapshot lifecycle; do not add a new database subsystem without proving it is needed.

Specify structured events and metrics for stage latency, queue depth, retries, page failures, memory/asset bytes, gate outcomes, unresolved claims, inventory coverage, relationship resolution and snapshot publication.

**Minimal observability contract decision:** use Python standard-library structured logging with stable key/value fields supplied by each stage; do not add a telemetry backend or a generic observability service in V1. Each stage emits start, completion and failure events with stage ID/version, run or capture identity, outcome, elapsed time and a stable failure code; page-scoped events also identify the physical page index. Stage-owned typed results expose the counters and measurements meaningful to that stage (capture attempts, page/facet outcomes, bytes, queue and memory measurements; later claim, inventory, gate and relationship outcomes). The application boundary records canonical snapshot selection/publication. Metrics remain stage-result/operational evidence, not a second persisted artifact hierarchy. This contract is extended by each phase only when its measurements become available; no speculative fields are added to unrelated stages.

## 3. Required design artifacts

| Artifact | Must contain | Exit reviewer |
|---|---|---|
| Pipeline blueprint (Part 15) | stage graph, page/document scope, data flow, transforms, quality gates | architecture owner |
| Current-state inventory | verified files/classes/tests and reuse/gap decisions | repository owner |
| Contract catalog | schemas, ownership, versioning, error semantics | stage owners |
| Stage dependency graph | DAG, barriers, retry and replay rules | orchestrator owner |
| Quality gate catalog | gate IDs, severity, evidence and profile policy | verification owner |
| Family accounting matrix | authoritative inventory and terminal unit/cardinality per source family | integrity owner |
| Parallelism decision record | PyMuPDF worker isolation, memory limits and deterministic merge | runtime owner |
| Document archetype corpus plan | representative fixture matrix and adjudication criteria | domain reviewer |
| Decision log | accepted/rejected alternatives and unresolved issues | architecture owner |

## 4. Proposed target code layout for later phases

All V1-owned pipeline code is organized under `src/learning_platform/pipeline/v1/`, as specified in Part 15 §11. There is no `pipeline/v1/pdf` subpackage and no pipeline-owned persistence package.

P0 must verify the proposed ownership and migration path against actual imports/tests. Do not create or move files during P0.

| Concern | Target package/files | Contract responsibility |
|---|---|---|
| Orchestration | `application/document_pipeline.py`, `pipeline_plan.py`, `run_context.py`, `stage_executor.py` | Stage DAG, run identity, barriers, retries |
| Stage hand-offs | `contracts/stage_contracts.py`, `capture_contracts.py`, `page_contracts.py`, `document_contracts.py` | Typed/versioned inputs and outputs |
| Claims and transformations | `contracts/claim_contracts.py`, `transformation_contracts.py`, `relationship_contracts.py`, `quality_contracts.py` | Evidence, lineage, relationships and gate semantics |
| Admission | `admission/source_admission.py`, `source_identity.py`, `processing_limits.py` | Verified source identity and bounded processing |
| PyMuPDF capture | `capture/pymupdf/document_capture.py`, `page_capture.py`, `page_worker.py`, `capture_coordinator.py`; `capture/archive.py` | Immutable source evidence and deterministic page work |
| Inventory and normalization | `inventory/*`, `normalization/*` | Source accounting and derived views |
| Page work | `page/page_work_item.py`, `page_processor.py`, `page_result.py`, `page_quality_gate.py` | Page-scoped processing envelope and validation |
| Global context | `context/*` | Page roles, recurring furniture and section candidates |
| Specialists | `specialists/text/*`, `tables/*`, `figures/*`, `notation/*` | Family-specific reconstruction |
| Relationships and structure | `relationships/*`, `structure/*` | TOC/link resolution, continuity, hierarchy and final assembly |
| Integrity and qualification | `integrity/*`, `profiles/*` | Reconciliation, certification and document profiles |
| Observability | `observability/*` | Stage events, metrics and failure classification |

Existing code in `pipeline/document/extraction`, `pipeline/document/mapper`, `pipeline/document/completeness.py` and the current specialist modules is classified during P0 as reuse-in-place behind a V1-owned adapter, refactor-behind-contract, or legacy-only. Do not use compatibility re-exports or modify the legacy modules. No duplicate active implementation is permitted.

Persistence is outside this tree. The application/service boundary uses the existing `infrastructure/persistence/models/*Row` and `infrastructure/persistence/repositories/*Repository` pattern. In particular, P0 must inspect `DocumentProcessingRunRow`, `DocumentProcessingRunArtifactRow`, `CanonicalSourceSnapshotRow`, `DocumentRepository` and `ProcessingRunRepository`. P6 may propose only the smallest additive change after proving the existing run/artifact/snapshot lifecycle is insufficient.

The Book consumer remains the existing `pipeline/book_pipeline.py` path, which reads the run-scoped canonical snapshot and learning-unit versions. V1 must not add a second Book assembler or move ORM/session handling into pipeline stages.

P0 should avoid a generic plugin framework unless at least two real producers/consumers need dynamic registration. Explicit typed protocols and a fixed DAG are preferred initially.

## 5. Required stage contracts and transformation rules

- Captured source evidence in the sealed archive is immutable and authoritative for what the capture profile observed.
- The direct mapper consumes the archive's exact typed observations; it does not reopen the PDF or independently repeat PyMuPDF extraction calls.
- Capture-to-A mapping fidelity is evaluated separately from A-to-B pipeline reconciliation; neither is replaced by count-only comparison.
- Normalized text, geometry, groups, region maps and semantic roles are derived views.
- A source atom may feed multiple hypotheses, but its terminal disposition is reconciled under the family-specific accounting cardinality.
- Every transformation identifies exact input refs, parent element IDs, output refs/child element IDs, stable output discriminators, operation, reason, algorithm/version/config digest, coordinate effect and whether it changes order or content. Composite output IDs preserve the complete lineage DAG; split and merge cardinality is explicit.
- Every material interpretation claim identifies owner, scope, evidence refs, dependencies, alternatives, assessment and disposition.
- A page worker cannot allocate canonical document IDs or resolve a document-wide section hierarchy.
- A document resolver cannot fabricate missing source observations or erase page-level evidence.
- Canonical assembly consumes qualified results; it does not rerun PDF extraction or perform specialist recognition.
- The source observation inventory is derived from the sealed archive. The baseline mapping report records how mapper-contract observations are represented in A; it is not a replacement inventory.
- Book projection must produce a mapping/loss manifest.

## 6. P0 quality gates

| Gate | Pass condition | Block condition |
|---|---|---|
| P0-G1 source trace | every target stage maps to real current behavior or explicit gap | invented or unverified capability |
| P0-G2 contract ownership | one owner and one authoritative source for each artifact | duplicate archive/tree/inventory |
| P0-G3 stage DAG | no cycles; dependencies and barriers explicit | hidden dependency or order-dependent result |
| P0-G4 transformation lineage | every allowed transformation has input/output provenance and deterministic lineage-complete output IDs | untraceable normalization/join, split, merge or truncated ancestry |
| P0-G5 accounting | family-specific inventory and terminal unit/cardinality defined | count-only or 1:1 assumption |
| P0-G6 quality semantics | stage gates and severity/failure scope explicit | warning silently treated as pass |
| P0-G7 parallelism | worker isolation, bounded resources and deterministic merge defined | shared mutable PyMuPDF handles |
| P0-G8 global context | furniture, page roles, units, TOC/link resolution have evidence rules | page-local guess presented as document truth |
| P0-G9 consumer | **Superseded / OUT_OF_SCOPE for V1 P0–P7.** Book projection and application integration are explicitly deferred by the README and Part 15 scope decisions. | Do not add Book-consumer gates or projection code to V1. |
| P0-G10 rollout | **Superseded / OUT_OF_SCOPE for V1 P0–P7.** Production migration, rollout and rollback are deferred until a separately authorized integration phase. | Do not add production rollout/migration work to V1. |

## 7. Deliverables and exit criteria

P0 is complete only when:
- Parts 15 and 16 have no contradictory stage ownership;
- current files and tests are mapped to the proposed architecture;
- every hand-off has a typed contract or a deliberate reuse decision;
- stage dependency DAG and transformation registry are reviewed;
- quality gates and failure scopes are explicit;
- page/document parallelism is supported by the pinned runtime decision;
- document archetype/fixture corpus and first vertical-slice candidate are selected;
- persistence ownership for page results, claims and context is decided;
- unresolved decisions have an owner and due phase.

**Scope clarification:** P0-G9 and P0-G10 are retained here only as historical gate identifiers. They are not active P0 exit criteria for this V1 effort; the later README/Part 15 scope decisions supersede them.

No production code, model migrations, API changes, or behavior changes are included in P0.


## 10. CanonicalDocumentMould and mapper testability contract

The mapper is replaceable implementation behind a stable contract; the current live-document mapper is not the architecture. Capture owns all PyMuPDF calls and seals typed observations. The mapper accepts only the versioned serializable capture-observation input contract, which can be supplied from the archive in production or deterministic fixtures in independent tests.

CanonicalDocumentMould invokes the same mapper contract independently twice against the same sealed observations: once to create A and once to create B. The outputs have equivalent initial canonical content, origin IDs and mapping-fidelity reports, but distinct artifact identities and independent deep object graphs. A is sealed after validation; B enters specialist processing. B must not be initialized by mutating A or by sharing nested mutable values with A.

The mapper's unit-test boundary is independent of the pipeline runner, live PDF, PyMuPDF runtime, database and persistence. Archive-adapter integration tests separately prove that production input is the exact archive observation set. This separates mapper correctness from capture correctness and pipeline orchestration.

### U-03 — capture profile decision direction

Capture facets are defined by the evidence contract, not by a blanket request to enable every PyMuPDF flag. Preserve native text/geometry/paint/image/drawing/resource observations without applying destructive normalization. The profile records exact API, flags, sort behavior, TextPage reuse, PyMuPDF and MuPDF versions, and per-facet outcome. Candidate text flags to qualify include TEXT_PRESERVE_WHITESPACE and TEXT_PRESERVE_LIGATURES; TEXT_DEHYPHENATE and TEXT_INHIBIT_SPACES must not be applied to the authoritative raw observation. Geometric sorted output, if useful, is a separately labeled derived view and never replaces unsorted source order. Image extraction/occurrence capture remains explicit rather than relying solely on TEXT_PRESERVE_IMAGES. Exact availability and semantics must be checked against the pinned runtime before freezing the profile.

### U-04 — performance qualification resources

Performance qualification compares sequential, thread and process execution on representative text-heavy, image-heavy, vector-heavy and mixed/table PDFs, at several worker counts and page chunk sizes. Record CPU utilization/time, peak RSS per worker and aggregate, temporary/archive disk, source/archive I/O, serialization cost, image decoded bytes/pixel area, queue depth/backpressure, pages per second, wall time, retries, timeouts, crashes and failed-page rate. Derive bounded limits for source bytes, page count, per-page time, text bytes, image dimensions/bytes/pixels, drawing count, per-worker/aggregate memory, worker count, queue depth and temporary storage from measured worst cases with safety headroom. Do not freeze numeric limits or a universal thread/process choice before measurement.

### U-05 — baseline sealing decision

CanonicalDocumentMould owns A/B construction and sealing. It validates mapper output, creates independent deep object graphs for A and B, and seals A as an immutable snapshot/view with a canonical serialized digest. Nested payloads, metadata and collections must not remain mutable through aliases. B is a separate mould invocation from the same observations, not a copy-on-write branch of A. Tests prove that attempted nested mutation is rejected or cannot affect the sealed snapshot, that A's digest remains stable through B processing, and that repeated mould invocations produce equivalent initial documents.

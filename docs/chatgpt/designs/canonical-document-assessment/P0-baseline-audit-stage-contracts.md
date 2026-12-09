# P0 — Repository Baseline Audit and Exit Review

**Status:** Repository baseline reviewed against the governing Pipeline V1 design. This document is an audit/cross-reference and P0 exit assessment; it does not replace Parts 14–18 or create a second architecture.  
**Branch:** `feat/dev_canonical_model_impl_p1`  
**Pre-P1 baseline:** `f0defbb9836c1b67eeca1e611383a04771100a2f`  
**Implementation reviewed through:** `281837d32bd577810185654bd9966affebb15048`  
**Audit date:** 2026-12-09  
**Scope:** Repository facts and P0 readiness for the PDF-to-CanonicalDocument V1 pipeline.  
**Governing documents:** `README.md`, Parts 14–18, and the existing Canonical Document Contract v1. Solution designs SD-01–SD-23 provide family-specific requirements.

> **Reading rule:** Parts 14–18 are the design authority. This document records what the repository already implements, what it does not yet implement, whether the P0 work packages are evidenced, and which implementation details remain unresolved. It must not restate settled architecture as new decisions.

---

## 1. Governing design — decisions not reopened here

The README establishes the sequence: Part 14 defines cross-cutting integrity; Part 15 is the end-to-end blueprint; Part 16 defines P0; Parts 17 and 18 define P1 and P2. Parts 19–23 continue P3–P7. The following decisions are already made and are not P0 approval questions:

1. **Two CanonicalDocuments under one V1 contract:** direct PyMuPDF mapping produces immutable baseline A; specialists collectively construct one specialized B. Intermediate specialist outputs are artifacts, not additional CanonicalDocuments. Final B is reconciled directly against A.
2. **One canonical hierarchy:** evolve `models/v1`; do not create another envelope, parallel tree or legacy ContentBlock dependency. The current V1 model's typed element hierarchy and container/content composition are settled.
3. **Dumb builder:** builder operations create/access elements, set payloads/properties and establish explicitly requested relationships/order. Specialists own interpretation, reconstruction and quality decisions.
4. **Independent dimensions:** hierarchy, reading order and spatial position remain separate. Provider order, paint order and derived reading order must not be collapsed.
5. **Evidence preservation:** the source archive and A remain immutable. B can enrich/reorganize only with traceability. Failed and uncertain transformations remain explicit.
6. **V1 isolation:** new pipeline work belongs under `pipeline/v1/`. Existing `pipeline/document/` and `pipeline/pagewise/` remain untouched until V1 qualification. Existing code is reference material; no wholesale copy or compatibility shim.
7. **Scope:** output ends at a quality-gated CanonicalDocument. Book/application integration, learning workflows, production migration and rollout are deferred.
8. **OCR:** excluded. Scanned/image-only pages retain captured evidence and an explicit unavailable/unsupported text outcome.
9. **Concurrency:** hybrid and stage-specific; no blanket process-per-page policy. Runtime choice must be evidence/measurement based.
10. **Diagnostics:** normal intermediate persistence is off; selected-page serializable traces are opt-in, with particularly rich math/table traces.

These are source-derived decisions, not recommendations newly introduced by this audit.

## 2. Verified repository baseline

### 2.1 V1 implementation present

| Area | Verified source | Actual current capability | Gap against Parts 15–18 |
|---|---|---|---|
| Canonical contract | `src/learning_platform/models/v1/document.py` | Typed element hierarchy/payload union, roots and child ownership, page/native-object records, source addresses, order sequences, extraction binding vocabulary and graph validation | Binding is not populated by mapper; object graph is mutable by default; page capture outcomes are not bound from an archive |
| Direct mapper | `src/learning_platform/pipeline/v1/mapper/pdfmapperpmp_to_cd_mapper.py`; `mapper/archive_adapter.py` | Pure projection from versioned `CaptureObservationDocument` into CanonicalDocument plus `BaselineMappingReport`; deterministic source-address-based origin UUIDs; no PyMuPDF dependency; `ArchiveToMapperAdapter` verifies the sealed archive and supplies its stored mapper input; page outcomes and extraction binding are populated | Mapper-contract observations have explicit forward dispositions and reverse lookup; text blocks/spans and raw native facets remain unsupported by the P1 mapping contract rather than being semantically classified; full family inventory/accounting belongs to P2 and transformation lineage is implemented by later specialist phases |
| V1 tests | `tests/unit/models/v1/test_document.py`; `tests/unit/pipeline/v1/admission/`; `tests/unit/pipeline/v1/`; `tests/unit/pipeline/v1/mapper/` | Model, admission, capture contracts, archive/reload, adapter, merge, mapper and A/B mould tests; `test_pymupdf_capture.py` includes representative-PDF and mixed-geometry integration cases | Tests are authored but have not been executed in this session; no GitHub Actions run/status is recorded for the reviewed branch head |
| V1 package | `src/learning_platform/pipeline/v1/admission/`, `capture/`, `capture/pymupdf/`, `mapper/` | Verified-byte source admission and identity; explicit processing limits; pinned PyMuPDF profile/runtime; document session; sequential page capture; deterministic merge; immutable content-addressed archive; archive-to-mapper adapter; pure mapper; sealed A and independent B mould | P1 has no parallel capture path yet; page-time and several memory/temporary-storage limits are detected after provider allocation rather than enforced as hard bounds; worker/aggregate RSS and queue budgets are not actively measured; performance qualification remains outstanding. P2–P7 stages are intentionally not implemented in P1 |

The mapper preserves provider block order as source order, does not claim it is verified reading order, and retains table candidates unresolved rather than projecting duplicate table text. Those are correct baseline behaviors; they are not specialist reconstruction.

### 2.2 Existing code is reference material, not V1 implementation

| Existing area | Verified paths | Relevant behavior available to study | V1 status |
|---|---|---|---|
| Admission/runner | `pipeline/document/runner.py` | Private source copy/hash behavior, run lifecycle and page/unit orchestration | Legacy; not V1 admission |
| Capture models and capture | `pipeline/document/extraction/models.py`, `capture.py` | Page/document observations, source refs, coverage, failures, geometry, text, images, drawings, tables, links, annotations/widgets | Legacy reference; capture facets need P1 qualification |
| Archive | `pipeline/document/extraction/archive.py` | Manifest, page outcomes, content-addressed assets, atomic write, digest verification and reload | Legacy reference; no V1-owned archive coordinator |
| Limits | `pipeline/document/extraction/limits.py` | Existing extraction/table bounds | Reference for V1 profile limits |
| Layout/specialists | `pipeline/document/segment.py`, `detect.py`, `resolve.py`, `verify.py`, `emit.py`, `structure.py` | Existing segmentation, detection, repair/resolve, verification and projection behavior | Legacy; selectively recreate against V1 contracts |
| Table/math | `pipeline/document/tables.py`, `table_contracts.py`, `table_topology.py`, `table_builder.py`, `math_helper.py`, `math_reconstruction.py` | Domain algorithms and focused tests | Legacy; not V1 specialists |
| Completeness | `pipeline/document/completeness.py` | Source reference, inventory, transformation and projection reconciliation concepts | Legacy reference; P2 must define V1 ownership |
| Pagewise worker | `pipeline/pagewise/worker.py`, `layout.py` | Existing page/unit scheduling and persistence | Legacy; not V1 orchestration |

### 2.3 Persistence boundary

The repository has `DocumentProcessingRunRow`, `CanonicalSourceSnapshotRow`, `DocumentProcessingRunArtifactRow`, `CanonicalDocumentRow`, `ProcessingRunRepository` and `DocumentRepository` under `infrastructure/persistence/`.

The run stores source/input digests and archive/provenance references; the canonical snapshot stores serialized canonical source; the run-artifact row selects a snapshot and optional downstream version references. It is not a generic arbitrary stage-artifact blob store.

**Consistent with Parts 15/16:** pipeline stages return typed serializable results/references and do not import ORM rows, repositories or SQLAlchemy sessions. Canonical snapshot persistence remains at the application boundary. Intermediate page/context/claim artifacts are recomputed from the archive/config by default; selected-page diagnostics are opt-in. Part 22/P6 verifies the actual backing-store need for those diagnostics and may add only the smallest required support.

---

## 3. Source-to-design gap assessment

### 3.1 Admission, identity, capture and baseline A — P1

**Implemented on this branch:**

- `admit_source` copies the exact bytes read into a content-addressed, owner-only staging directory, enforces `max_source_bytes`, checks an optional expected SHA-256 and publishes the source copy without overwriting an existing digest path.
- `SourceIdentity.capture_identity` binds the source digest/size to archive schema, profile ID/version, full profile configuration and exact Python/PyMuPDF/MuPDF versions. `CaptureManifest` recomputes and validates that identity during archive verification.
- The PyMuPDF profile declares API calls, text flags, sorting/normalization policy, required/optional/unsupported facets and explicit resource limits. The current execution mode is sequential; parallel execution is not enabled before measurement.
- `PageWorkItem` uses zero-based physical page indexes; the document session captures metadata/navigation and the page worker returns serializable observations without exposing live PyMuPDF objects.
- The coordinator records one outcome per physical page, merges deterministically, externalizes content-addressed image assets and seals an immutable archive. Reload verifies evidence and asset digests.
- `ArchiveToMapperAdapter` verifies the archive and supplies the stored versioned mapper input. The pure mapper creates A's source-grounded metadata/page representation and a mapping-fidelity report; it does not import PyMuPDF or reopen the source.
- `CanonicalDocumentMould` independently invokes the mapper for sealed A and working B. Tests cover repeatability, mapping dispositions, archive identity, reverse lookup and nested A/B independence.

**Remaining P1 qualification gaps:**

- The profile checks the presence of required text flags, but exact API/flag behavior still needs execution against the pinned runtime and representative fixtures.
- `max_page_seconds` is checked after page work returns, so it is a deadline detector rather than a hard interrupt. Text/image/drawing budgets can also be checked after PyMuPDF has materialized provider data; worker/aggregate RSS limits and queue depth are not actively enforced by the sequential coordinator.
- The benchmark harness exists, but no sequential/thread/process benchmark has been run. Numeric resource budgets and a concurrency choice therefore remain unqualified.
- Capture-facet coverage is limited to the declared P1 profile; full source-family inventories and terminal accounting are P2, not part of the canonical page-element construction inventory.
- Tests are authored, including an 18-page representative PDF workflow, but execution evidence is still pending.

**Resolved target contract (not an open architecture choice):** The capture operation is the sole owner of PyMuPDF extraction. It seals one immutable archive containing typed mapper observations and raw capture evidence. The direct mapper consumes the exact mapper input stored in that archive and produces A plus a mapping-fidelity report; it does not reopen the PDF or independently repeat PyMuPDF extraction calls. The authoritative source observation inventory is derived from the same archive in P2. The lightweight `CanonicalDocument.page_element_inventory` remains only a construction-progress view.

### 3.2 Observation inventory and terminal accounting — P2

Part 18's distinction is binding:

- **Capture observation inventory:** what the sealed archive/profile observed, including failures and unavailable/unsupported facets.
- **Family-specific terminal accounting:** what a specialist/reconciliation contract promises to account for.

They are not interchangeable. Multiple observations may describe overlapping text; one resource may have many occurrences; multiple source atoms may form one canonical element; drawing/figure/table grouping may be many-to-many. Reconciliation is identity/lineage based, not count based. Each terminal unit receives exactly one terminal disposition under its declared family cardinality.

The V1 implementation does not yet contain the authoritative archive-derived source observation index, family inventory declarations, terminal accounting units or inventory reconciler. A separate lightweight `CanonicalDocument.page_element_inventory` tracks page-level source IDs, source types and pending/consumed construction status; it is not a substitute for the archive-derived inventory or terminal accounting. The legacy completeness implementation is reference material only. The eight coverage states in Part 18 (observed, absent, partial, failed, unsupported, unavailable, not applicable, not checked) must remain distinct.

The Part 18 family matrix is the starting contract; exact terminal unit definitions/cardinalities are to be qualified by family in P2, not re-decided generically in P0.

### 3.3 Claims, transformations and uncertainty — P3 / cross-cutting

No V1 claim/alternative/assessment or transformation registry implementation exists yet. Part 14/SD-20/21/22 already decide the principles: claim-level evidence and alternatives, dependency-aware scope, qualitative assessment/abstention, exact input/output lineage, composite element IDs that retain every split/merge turn, immutable source observations, identity-level reconciliation and profile-relative certification. Do not introduce a universal confidence scalar, correlated-API vote, second provenance graph or parallel completeness system.

### 3.4 Specialists and canonical B — P4/P5

No V1 text/table/figure/notation specialists, page gates, document-context resolver, relationship resolver, B assembler, direct B-to-A reconciler or certification evaluator currently exist. Part 15 defines the stage graph and barriers. Part 20 selects text flow/paragraphs as the first integrated vertical slice and tables as the first complex slice. The existing legacy algorithms are candidates for selective recreation, not evidence that V1 stages exist.

### 3.5 Persistence and observability — P0 policy / P6 mechanism

The persistence ownership boundary and default recomputation policy are established above. The current database artifact-selection row is not sufficient evidence of a page-targeted diagnostic blob store; P6 must inspect the actual backing storage before adding anything.

Part 16 §2.6 also calls for structured stage events and metrics (latency, queue depth, retries, page failures, memory/asset bytes, gate outcomes, unresolved claims, inventory coverage, relationship resolution and snapshot publication). The audit confirms the persistence boundary, but does not yet identify a complete existing V1 observability contract. This remains a P0 contract-definition gap unless the current observability facilities are explicitly mapped to those measures.

---

## 4. P0 work-package status against Part 16

| Part 16 work package | Evidence in repository / design | Assessment |
|---|---|---|
| P0.1 Repository baseline and behavior trace | §§2–3 of this audit; current V1 model/mapper, legacy capture/archive/runner/specialists, persistence and tests traced | **Complete as a source audit**, subject to owner validation of any disputed trace |
| P0.2 Typed stage contract freeze | Part 15 §4 and Part 16 §5 define logical contracts and required responsibilities; current V1 has model types but not the pipeline hand-off schemas | **Partial** — logical contract catalog exists; schema/version/required fields/ownership/error/retry/serialization details need a contract-by-contract freeze or explicit reuse decision |
| P0.3 Stage DAG and transformation registry | Part 15 §§3–7 and Part 16 §§5–7 define DAG, barriers, transformations and lineage | **Design defined** — audit must ensure stage owners, failure scopes, idempotency/replay and input/output contract versions are captured in the implementation backlog |
| P0.4 Quality-gate matrix | Part 15 and Part 16 gate requirements plus SD-20–22 integrity semantics | **Design defined, scope correction required** — Part 16 G9 Book-consumer and G10 rollout gates conflict with the later scope decisions in README/Part 15 and should not be treated as V1 P0 gates |
| P0.5 Archetype/fixture matrix | 316 PDFs; A2 expected JSON; source-table and adversarial SD-10 sets; synthetic table cases; longer PDFs | **Partial** — useful corpus and first slice are selected; independently adjudicated/held-out coverage remains a P7 qualification task |
| P0.6 Persistence and observability | Existing run/snapshot/repository boundary; normal intermediate recomputation; selected-page diagnostics opt-in | **Partial** — persistence policy is clear; structured event/metric ownership is not yet fully mapped; diagnostic backing store belongs to P6 |

### 4.1 Quality-gate scope correction

Part 16 now explicitly marks P0-G9 (Book-consumer mapping) and P0-G10 (production rollout/rollback) as superseded and out of scope for V1 P0–P7. Part 14 and the README/Part 15 scope updates agree: Book/application integration and production migration/rollout are deferred. These are not active P0 gates, and no Book projection or rollout work should be added to P1.

The active P0 gates G1–G8 remain: verified source trace; single artifact ownership; acyclic DAG/barriers; transformation lineage; family accounting semantics; quality/failure semantics; bounded isolated worker design; and evidence-based global context.

---

## 5. P0 exit assessment

P0 is a design and repository-baseline phase. It establishes the architecture, scope, stage ownership, phase contracts, quality gates, fixture plan, persistence boundary and observability policy. Runtime/API behavior and performance qualification are P1 implementation/qualification activities; they do not require reopening the settled P0 architecture.

| Exit criterion | Current assessment | Why |
|---|---|---|
| No contradictory stage ownership in Parts 14–16 | **Pass** | Two-document ownership, dumb mapper/builder, specialist ownership, capture-to-A hand-off and V1 scope are consistent. G9/G10 are explicitly superseded. |
| Current files/tests mapped | **Pass** | §§2–3 map legacy reference-only areas and the current V1 implementation, including the new P1 admission/capture/archive/adapter/test paths. |
| Each hand-off typed or deliberate reuse decision | **Pass at design level** | Parts 15–23 define producer/consumer responsibilities and phase boundaries; P1 admission/capture/mapper contracts are now versioned implementation types. Later phase-specific schemas are frozen before their respective implementation, not implemented speculatively in P1. |
| DAG and transformation registry reviewed | **Pass at design level** | Part 15 §§3–7 and Part 16 §§5–7 define graph, barriers, lineage and failure ownership. |
| Quality gates/failure scopes explicit | **Pass at design level** | Active G1–G8 and SD-20–22 integrity semantics are defined; Book/rollout gates are explicitly out of scope. |
| Page/document parallelism supported by pinned-runtime decision | **Pass as an interim policy** | Current P1 capture is sequential and parallel modes remain disabled until measured; the benchmark/measurement itself is a P1 qualification item. |
| Archetypes and first vertical slice selected | **Pass for P0** | Text flow/paragraphs first; tables first complex slice. Independent adjudication/held-out corpus remains P7. |
| Persistence and observability ownership decided | **Pass at policy level** | Existing Row/Repository boundary and recomputation policy are retained; Part 16 §2.6 now defines minimal structured logging and stage-owned metrics without a new backend/artifact hierarchy. |
| Unresolved decisions have owner and due phase | **Pass** | U-03/U-04/U-05 are explicitly P1 qualification tasks; U-06 is resolved by the Part 16 observability policy. |

**P0 closure:** P0 is complete as the architecture/baseline design phase. This does not imply P1 is complete: P1 runtime/API qualification, measured performance/resource budgets, and execution of its authored tests remain open and are tracked separately below.

---

## 6. Implementation and migration boundaries

No production code, model migrations, API changes, runtime behavior changes, legacy module edits, Book integration or rollout are part of P0.

- V1 work stays under `src/learning_platform/pipeline/v1/`.
- The existing V1 canonical model is evolved in place.
- Existing legacy capture/archive/specialist code remains untouched and is studied selectively.
- Persistence remains outside the pipeline under existing `infrastructure/persistence/` Row/Repository boundaries.
- Do not create placeholder modules to mirror the proposed package tree.
- Do not build a generic plugin framework absent multiple real dynamic producers/consumers.
- Do not introduce OCR, a second canonical envelope, a second archive, a second completeness system or a general-purpose semantic/spatial graph.

---

## 7. Remaining P1 qualification items

U-01 (mapper ↔ capture) and U-02 (element identity/lineage) are resolved target contracts. U-06 (observability policy) is resolved in Part 16 §2.6. The following are implementation/qualification work within the agreed P1 scope, not requests to reopen architecture.

| ID | Item | Current evidence | Remaining action | Owner / phase |
|---|---|---|---|---|
| U-03 | **Capture profile qualification** | V1 profile declares APIs, flags, sorting/normalization, required/optional/unsupported facets and runtime versions; profile creation checks required flag availability. | Execute behavior tests against the pinned PyMuPDF/MuPDF runtime and representative PDFs; preserve explicit per-facet outcomes. | Capture owner / P1 |
| U-04 | **Runtime performance qualification** | The benchmark script compares sequential/thread/process modes, worker counts and chunk sizes and records CPU, wall time, throughput, RSS, serialization and source-facet counts. | Run the benchmark on representative text/image/vector/table/mixed PDFs; record results, measure resource headroom and derive numeric budgets. Until then, sequential remains the only enabled mode. | Runtime owner / P1 |
| U-05 | **CanonicalDocumentMould qualification** | Mould independently invokes the mapper for A and B; A is serialized/digest-sealed; tests assert repeatability, report equality and nested object independence. | Execute the authored tests and add any regression coverage exposed by the run. | Model/contract owner / P1 |

**Resolved implementation direction — U-02 (element identity and transformation lineage):** Every element entering baseline A receives a deterministic origin ID. Each meaningful transformation at any later stage creates a new composite ID that carries the complete ancestry from the origin through every split, merge and subsequent operation. Split outputs have distinct stable child discriminators; merge outputs retain all parent lineages. The complete lineage DAG is canonically serialized and Base64URL-encoded (not replaced by a hash-only ID); structured transformation records remain available for query and validation. Run/process IDs remain provenance, not transformation identity inputs. Baseline origin IDs are implemented as deterministic UUID5 values derived from stable source addresses; lineage-complete derived IDs are required when specialist transformations are introduced.

**Resolved implementation direction — U-01 (mapper ↔ capture):** A is mapped from the exact typed observations stored in the single sealed capture archive. Capture owns all PyMuPDF extraction calls; the mapper must not independently reopen the PDF or repeat extraction APIs. A is accompanied by a mapping-fidelity report with explicit dispositions and reverse lookup. ArchiveToMapperAdapter now verifies the archive and supplies the versioned mapper input; archive-derived source inventory and family terminal accounting remain P2 responsibilities.

**Resolved implementation direction — U-06 (observability):** Part 16 §2.6 specifies standard-library structured logging with stable stage/run/capture/page fields, stage-owned typed metrics, and application-boundary snapshot publication events. It explicitly avoids a new telemetry backend or generic persisted event hierarchy. Each phase implements only the measurements relevant to its stage.

---

## 8. Source-document consistency

The previously identified editorial inconsistencies are corrected in the governing branch:

1. Part 14 now states that canonical container/content composition is resolved in the V1 typed element hierarchy.
2. Part 16 marks G9/G10 superseded and out of scope for V1 P0–P7.
3. Part 15 mapper ownership/input specifies the archive-backed typed observations and capture-to-A fidelity.
4. Parts 16 §4 and 17 §3 specify V1-owned adapter/recreation boundaries without compatibility re-exports or legacy-module edits.

The remaining P0 design gap for observability is resolved by the minimal policy in Part 16 §2.6. P0 is therefore closed as a design/baseline phase; P1 runtime and performance qualification remains open.

---

## 9. References actually used for this review

### Governing design

- `README.md` — authority/order of Parts 14–23 and implementation sequencing.
- `14-pipeline-v1-phase-6-ambiguity-fidelity-and-completeness.md` — SD-20/21/22 integrity rules and cross-cutting boundaries.
- `15-pipeline-v1-end-to-end-blueprint.md` — two-document architecture, stage contracts, DAG, transformation policy, parallelism, first vertical slice and scope.
- `16-pipeline-v1-p0-baseline-and-stage-contracts.md` — P0 work packages, required contracts, gates and exit criteria.
- `17-pipeline-v1-p1-source-capture-and-page-parallelism.md` — verified source identity, archive, worker isolation, capture gates and P1 exit.
- `18-pipeline-v1-p2-source-inventory-and-accounting.md` — observation inventory vs terminal accounting, coverage states and family cardinality.

### Repository implementation reviewed

- `models/v1/document.py` and `pipeline/v1/mapper/pdfmapperpmp_to_cd_mapper.py`.
- V1 model/mapper tests.
- Legacy runner, capture models/code/archive/limits, pagewise runner, segment/detect/resolve/verify/emit/structure, table/math/completeness modules.
- Processing-run, canonical snapshot and run-artifact Row models and their repositories.
- PDF fixture manifests, focused table/adversarial fixtures and existing tests.

**Evidence discipline:** design requirements are not implementation proof. Legacy capabilities are not V1 capabilities. Fixture counts are not independent adjudication. An API's absence of output is not proof of source absence. This audit distinguishes verified repository facts from design requirements and unresolved implementation choices.


### U-03/U-04/U-05 design decisions recorded

These are no longer open architecture choices. The implementation and empirical qualification remain outstanding:

- U-03: preserve authoritative unsorted/native observations; qualify whitespace and ligature preservation; do not dehyphenate or inhibit spaces in the authoritative profile; sorted output is a derived view; image/resource/occurrence and other non-text facets are captured explicitly. Exact flag/API semantics must be checked on the pinned runtime.
- U-04: benchmark sequential, threads and processes; record CPU, per-worker/aggregate RSS, disk, I/O, serialization, image memory/pixels, queue/backpressure, throughput, latency and reliability; derive bounded resource limits from results.
- U-05: CanonicalDocumentMould independently invokes the same mapper for A and B from the same sealed observations. A is deeply sealed and digest-verified; B has an independent object graph. Mapper unit tests run directly on deterministic observation fixtures, without a live PDF or pipeline runtime.


### Mapper, mould and P1 implementation update (2026-12-09)

The live-PyMuPDF mapper has been replaced with a pure mapper over versioned CaptureObservationDocument input. ArchiveToMapperAdapter verifies the sealed archive and supplies the stored mapper input; the mapper returns CanonicalDocument A plus BaselineMappingReport without reopening the PDF or invoking PyMuPDF. CanonicalDocumentMould independently invokes the mapper to create digest-sealed A and working B. Unit and integration tests are authored for admission, capture profile/contracts, deterministic merge, archive write/reload/tamper detection, adapter fidelity, mapper dispositions/reverse lookup, and A/B independence. The 18-page representative PDF workflow is included. These tests have not yet been executed in this session; GitHub Actions has no recorded run/status for the reviewed branch head.

P1 code review also identified and corrected source-staging permissions, capture-identity/configuration validation, image-only text-unavailable outcomes, partial image-capture reporting, and preservation of image evidence when text extraction fails. Remaining P1 qualification gaps are hard enforcement of page-time/memory/queue limits, exact pinned-runtime API behavior, measured performance budgets and test execution. The mapper uses deterministic UUID5 origin IDs; lineage-complete derived IDs are required when later specialist transformations are implemented.

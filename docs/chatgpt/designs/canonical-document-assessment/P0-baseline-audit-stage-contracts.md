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

The current Part 16 text still lists:
- **P0-G9:** canonical-to-Book mapping/loss contract.
- **P0-G10:** compatibility/versioning/rollback/rollout.

These conflict with the README and Part 15 decision updates that explicitly defer Book/application integration and production migration/rollout. For this V1 scope, G9/G10 are **not P0 exit gates**. Do not implement Book projection or rollout planning to satisfy them. The governing scope should be made consistent editorially in Part 16; this audit does not silently treat those old gates as active requirements.

The remaining P0 gates G1–G8 remain applicable: verified source trace; single artifact ownership; acyclic DAG/barriers; transformation lineage; family accounting semantics; quality/failure semantics; bounded isolated worker design; and evidence-based global context.

---

## 5. P0 exit assessment

Part 16 says P0 exits when the Parts 15/16 stage ownership is consistent; repository files/tests are mapped; every hand-off has a typed contract or deliberate reuse decision; DAG/transformation registry and quality/failure semantics are reviewed; parallelism is supported by a pinned-runtime decision; fixture/archetype and first slice are selected; persistence ownership is decided; and unresolved decisions have owners/due phases.

| Exit criterion | Current assessment | Why |
|---|---|---|
| No contradictory stage ownership in Parts 15/16 | **Partial** | The two-document/builder/specialist ownership and capture-to-A hand-off are explicit. Part 16 G9/G10 still require scope correction; remaining field-level hand-offs are part of contract freeze. |
| Current files/tests mapped | **Pass as audit** | §§2–3 map V1 and reference-only legacy areas; existing tests are inventoried. |
| Each hand-off typed or deliberate reuse decision | **Partial** | Logical contracts exist; field-level schemas and explicit reuse decisions are not frozen for every boundary. |
| DAG and transformation registry reviewed | **Pass at design level** | Part 15 §§3–7 and Part 16 §§5–7 define graph, barriers and lineage. Implementation-specific idempotency/failure details must be recorded before the corresponding stages are built. |
| Quality gates/failure scopes explicit | **Partial** | G1–G8 and SD integrity rules provide the basis; Book/rollout G9/G10 must be removed from this scope; telemetry/failure ownership needs final mapping. |
| Page/document parallelism supported by pinned runtime decision | **Not yet evidenced** | Hybrid strategy and bounded resource policy are decided; actual thread/process choice needs pinned PyMuPDF/MuPDF benchmark evidence. |
| Archetypes and first vertical slice selected | **Pass for P0** | Text flow/paragraphs first; tables first complex slice. Full independent adjudication/held-out corpus belongs to P7. |
| Persistence ownership decided | **Pass for default policy** | Existing Row/Repository boundary; recompute intermediates; selected diagnostics opt-in and storage mechanism in P6. |
| Unresolved decisions have owner and due phase | **Partial** | See §7; identity/capture-profile details and the pinned-runtime benchmark still need owner acceptance. |

**P0 is not yet demonstrably complete.** This is not because the architecture needs another approval round. It is because the audit has not yet frozen all typed hand-offs, completed the remaining identity and capture-profile contracts, documented the pinned-runtime benchmark plan, and mapped the required observability contract. The settled architectural decisions above are not being reopened.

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

## 7. Unresolved implementation decisions for owner discussion

These are the remaining issues this audit recommends bringing to an owner for explicit resolution before/within P1. U-01 (mapper ↔ capture) and U-02 (element identity and transformation lineage) are resolved target contracts and are recorded below; neither is an alternative-design question. The remaining items are implementation-contract details inside the agreed architecture, not requests to reconsider Parts 14–18.

| ID | Unresolved issue | What must be decided/documented | Owner / due phase | Blocking effect |
|---|---|---|---|---|
| U-03 | **Capture profile qualification** | Candidate flags and required facets are specified in Part 17 §10.1. Remaining work is API/version availability and behavior qualification against the exact pinned PyMuPDF/MuPDF runtime, then freezing the profile and per-facet coverage. | Capture owner / P1 implementation | Profile qualification gate |
| U-04 | **Runtime performance qualification** | Resource metrics, benchmark matrix and resource-limit dimensions are specified in Part 17 §10.2. Remaining work is to run benchmarks and derive numerical budgets; no concurrency winner or numeric limits are assumed. | Runtime owner / P1 implementation | Runtime/resource qualification gate |
| U-05 | **CanonicalDocumentMould implementation** | The design is decided in Parts 15–17: same mapper contract invoked independently from the same sealed observations to create separate A and B; A is deeply sealed with digest; B has independent mutable ownership. Remaining work is implementation and mutation/repeatability tests. | Model/contract owner / P1 implementation | A integrity and independent B initialization gate |
| U-06 | **P0 observability contract** | Map Part 16 §2.6 required stage events/metrics to existing facilities or define the minimal V1-owned typed event/metric contract: latency, queue depth, retries, page failures, memory/asset bytes, gate outcomes, unresolved claims, inventory coverage, relationship resolution and snapshot publication. | Pipeline/application owner / P0 exit | P0 exit gap |

**Resolved implementation direction — U-02 (element identity and transformation lineage):** Every element entering baseline A receives a deterministic origin ID. Each meaningful transformation at any later stage creates a new composite ID that carries the complete ancestry from the origin through every split, merge and subsequent operation. Split outputs have distinct stable child discriminators; merge outputs retain all parent lineages. The complete lineage DAG is canonically serialized and Base64URL-encoded (not replaced by a hash-only ID); structured transformation records remain available for query and validation. Run/process IDs remain provenance, not transformation identity inputs. The exact schema/serialization implementation and output-discriminator rules are P1/P0 contract implementation work, not an unresolved architecture choice.

**Resolved implementation direction — U-01 (mapper ↔ capture):** A is mapped from the exact typed observations in the single sealed capture archive. Capture owns all PyMuPDF extraction calls; the mapper must not independently reopen the PDF or repeat extraction APIs. A is accompanied by a mapping-fidelity report that links each observation covered by the declared mapper contract to zero, one or multiple canonical elements and records explicit dispositions. The archive-derived source observation inventory remains separate. The implementation gap is to change the current mapper to consume archive-backed observations and to implement/test this mapping report. This is a P1 implementation requirement, not an owner decision.

**Not unresolved / not requested for approval:**
- Two CanonicalDocuments, one V1 model, dumb builder, immutable source evidence, capture-to-A mapping fidelity, direct B-to-A reconciliation, lineage-complete element identity, V1 isolation, OCR exclusion, deferred Book/migration, hybrid concurrency, and opt-in diagnostics are settled.
- The builder's minimal implementation is an assembly prerequisite for P4, not a reason to build it in P0.
- P2's family matrix and identity-level accounting rules are established by Part 18. Exact family terminal-unit/cardinality qualification belongs to P2.
- Text/paragraphs as the first integrated slice and tables as the first complex slice are already selected.
- P7 owns independent adjudication and held-out corpus qualification.
- P6 owns the diagnostic backing-store decision after inspecting actual storage needs.

---

## 8. Source-document inconsistencies and editorial corrections

The following stale passages were identified in the governing set. These are documentation consistency fixes, not architecture decisions to reopen:

1. **Part 14 decision-update paragraph — still needs correction:** its final sentence says canonical container/content composition remains open. README, Part 15's 2026-12-08 update, Part 16's update and the current V1 model say it is resolved. Replace that stale sentence with a reference to the resolved typed hierarchy.
2. **Part 16 G9/G10 — still need correction:** Book-consumer mapping and production rollout/rollback gates conflict with the README/Part 15 scope updates. Mark them superseded/not applicable to V1 P0–P7, or rewrite the gate matrix to align with the stated scope.
3. **Part 15 §11 mapper ownership/input — corrected:** the target tree now uses `mapper/` (matching the V1 mapper location), and the mapper consumes the exact typed observations from the sealed archive rather than a live `fitz.Document`. Capture owns PyMuPDF access/extraction; capture-to-A mapping fidelity is separately measured.
4. **Parts 16 §4 and 17 §3 compatibility re-exports — corrected:** the older move-with-compatibility-re-exports alternative has been removed. Both now specify V1-owned adapter/recreation boundaries without compatibility re-exports or legacy-module edits.

Parts 15–18 and this audit have been updated together to make the capture-to-A fidelity contract explicit. U-02 is now resolved as the lineage-complete identity contract; the implementation remains to be built and qualified. The remaining editorial corrections are items 1 and 2; they are independent of identity and mapper/capture decisions.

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


### Mapper and mould implementation update (2026-12-09)

The live-PyMuPDF mapper was replaced with a pure mapper over `CaptureObservationDocument`. The mapper returns a CanonicalDocument and `BaselineMappingReport`; it can be invoked directly using deterministic in-memory fixtures. The new `CanonicalDocumentMould` independently invokes the mapper to create a serialized, digest-sealed A and a separate working B. Unit tests now exercise mapper determinism, source mapping, reverse lookup, and A/B object independence. This does not yet complete production integration: a V1 archive adapter must still translate the sealed archive's full typed observations into the mapper input contract, and the contract must be expanded/qualified for all required capture facets. The mapper currently uses UUID5 origin IDs; the lineage-complete Base64URL transformation identity remains a model/contract implementation gap.

# PDF Extraction Integrity Remediation Specification

**Date:** 2026-11-29  
**Specification:** `pdf-extraction-integrity-remediation-29112026.md`  
**Repository:** `balajit/learning_platform`  
**Target branch:** `feat/pdf-extraction-integrity-reconstruction`  
**Reference baseline:** `183afd456ca88704d89b1cd8eff1db522b5620bb`  
**Baseline commit:** `183afd4 feat: close table reconstruction contracts`  
**Preceding implementation commits:** `43a5054`, `c2f8cad`  
**Document status:** Proposed remediation specification; not implementation authorization by itself.

---

## 1. Purpose

Define a bounded, evidence-driven remediation programme for the PDF document extraction pipeline in:

`src/learning_platform/pipeline/document`

The objective is to make the existing extraction pipeline reliably demonstrate that:

1. Native PDF observations are captured and retained.
2. OCR observations are schema-valid, persisted, and traceable.
3. Resource limits prevent unsafe work before expensive operations occur.
4. Document-level and page-level extraction evidence are assembled through one authoritative lifecycle.
5. Source observations survive table candidate reconciliation and canonical emission.
6. Completeness claims are supported by reconciled inventories across extraction, archive, normalized layout, and canonical output.
7. The production pipeline has one clearly defined behavior for the supported entry points.
8. Qualification evidence is reproducible against an exact source revision.

This specification does **not** authorize a wholesale rewrite, broad feature expansion, or weakening of existing acceptance criteria.

## 2. Baseline and governing rules

### 2.1 Immutable review baseline

All findings in the originating code review refer to commit:

`183afd456ca88704d89b1cd8eff1db522b5620bb`

The implementation commits preceding that baseline are:

- `c2f8cad` — begin P0 completeness certification.
- `43a5054` — complete PDF extraction integrity qualification.
- `183afd4` — close table reconstruction contracts.

The baseline is a review reference, not a claim that the current branch HEAD has not moved. Before implementation begins, record the branch HEAD and verify that the baseline is an ancestor of the implementation HEAD. If it is not, rebase the review findings against the actual HEAD and record any changed or resolved findings.

### 2.2 Non-negotiable engineering constraints

- Preserve the existing architecture unless a specific finding demonstrates that a boundary must change.
- Do not introduce a second competing extraction lifecycle.
- Do not silently discard source observations, extraction failures, unsupported structures, or resource-limit outcomes.
- Do not represent missing evidence as zero observations.
- Do not certify completeness when required independent evidence is unavailable.
- Do not convert unresolved or unsupported content into apparently valid canonical content.
- Preserve deterministic identifiers, ordering, serialization, provenance, and archive integrity.
- Preserve existing public contracts unless a deliberate, documented contract change is approved.
- Do not weaken, delete, xfail, skip, or broadly loosen tests to obtain a green suite.
- Do not alter the owner-approved immutable failure baseline without explicit approval and evidence.
- Do not add compatibility branches merely to preserve obsolete internal behavior. Follow the repository's current compatibility policy.
- No unrelated learning-platform changes, schema migrations, data migrations, or broad refactoring.
- Any new dependency requires an explicit justification and approval.
- Do not claim production qualification from isolated helper tests or mocked provider tests.

### 2.3 Evidence classification

Every implementation claim must be labelled as one of:

- **Implemented:** code exists.
- **Unit verified:** isolated behavior is tested.
- **Production-path verified:** the real pipeline entry point exercises the behavior.
- **Failure-injection verified:** failure behavior and evidence retention are tested.
- **Corpus qualified:** representative fixtures exercise the requirement.
- **Independently reproduced:** a clean, documented procedure reproduces the result at the pinned revision.

A phase is not complete merely because its code has been written.

---

## 3. Findings addressed

The following findings were identified by source inspection at the reference baseline. They must be rechecked against the implementation HEAD before remediation.

| ID | Severity | Finding | Primary areas |
|---|---|---|---|
| F-01 | Critical | OCR provider outcomes can contain fields rejected by the strict `OcrRegionOutcome` schema. | `detect.py`, `extraction/models.py`, `runner.py` |
| F-02 | Critical | OCR outcomes are attached to the page context rather than the nested persisted page evidence. | `runner.py`, `extraction/models.py` |
| F-03 | Critical | Completeness inventories are reported without sufficient cross-layer reconciliation; unavailable native census can degrade to zero counts and still proceed. | `completeness.py`, `structure.py` |
| F-04 | Critical | Multiple resource limits are checked after expensive extraction/materialization, and the normal runner does not consistently enforce document page limits. | `capture.py`, `detect.py`, `runner.py`, `segment.py` |
| F-05 | High | Document-level capture is not integrated into the production archive construction lifecycle. | `capture.py`, `structure.py`, `runner.py` |
| F-06 | High | Detector candidate evidence is not consistently carried into the authoritative topology attached to canonical blocks. | `segment.py`, `table_topology.py`, `tables.py` |
| F-07 | High | Table detection is repeated independently across capture, segment, detect, and resolve stages. | `capture.py`, `segment.py`, `detect.py`, `resolve.py`, `tables.py` |
| F-08 | Medium | OCR eligibility is decided at whole-figure granularity and can omit rasterized text in a partially native-text-backed figure. | `detect.py` |

Severity is a prioritization assessment, not a substitute for impact analysis. If a finding is disproven or already fixed at the current HEAD, document the evidence and close it without reintroducing a change.

---

## 4. Target architecture and invariants

The desired flow is a single evidence lifecycle:

```text
PDF input
  |
  v
Document admission and document-level capture
  |
  +--> Document metadata / outline / attachments / security / optional content
  |
  v
Page admission and page-scoped native capture
  |
  +--> Text / spans / images / drawings / links / annotations / widgets
  +--> Native table observations and source references
  |
  v
Page-scoped extraction evidence
  |
  +--> OCR admission, execution, reconciliation, and outcomes
  +--> Resource-limit and provider-failure outcomes
  |
  v
Evidence archive and integrity manifest
  |
  v
Normalized page layout
  |
  +--> Detector observations
  +--> Structural candidates
  +--> Table and mathematics candidates
  |
  v
Reconciliation and ownership
  |
  +--> Source observation disposition
  +--> Candidate identity and evidence lineage
  +--> Explicit unresolved / unsupported / resource-unsafe outcomes
  |
  v
Canonical document emission
  |
  v
Cross-layer completeness verification
  |
  v
Qualification report
```

The implementation may retain existing internal stage ordering where necessary, but it must establish the following invariants.

### 4.1 Evidence conservation

Every source observation admitted into the extraction lifecycle must have exactly one explicit disposition at each applicable transition:

- represented in the next layer;
- intentionally excluded under a documented policy;
- unresolved;
- unsupported;
- rejected;
- failed;
- refused due to a resource limit.

An observation must not disappear because a transformation, adapter, serializer, or exception handler omitted it.

### 4.2 Evidence identity and provenance

- Stable source references must remain stable across serialization and normalization.
- Derived observations must identify their source observations.
- OCR text must remain distinguishable from native text.
- Table candidates must retain candidate IDs, source methods, geometry, and boundary evidence.
- Merges and inferred structures must retain their evidence and inference provenance.
- Missing evidence must not be fabricated to make a contract pass.

### 4.3 Deterministic output

For identical input bytes, configuration, provider versions, and execution policy:

- stable IDs must be reproducible;
- evidence ordering must be deterministic;
- serialized archive manifests must be deterministic;
- topology and reconciliation results must be deterministic;
- unresolved outcomes must be stable and explainable.

Where provider nondeterminism cannot be eliminated, record the provider/version and the relevant nondeterministic observation explicitly.

### 4.4 Fail-closed certification

A completeness result must distinguish at least:

- complete;
- complete with explicitly accepted unresolved content, if policy permits;
- incomplete;
- unavailable/not certified;
- invalid evidence;
- resource unsafe.

A missing native census, unavailable archive, failed provider, or absent required inventory must never be interpreted as an empty source document.

---

## 5. Work packages

## WP-01 — OCR contract and persistence integrity

**Addresses:** F-01, F-02  
**Priority:** P0  
**Primary files:**

- `src/learning_platform/pipeline/document/detect.py`
- `src/learning_platform/pipeline/document/extraction/models.py`
- `src/learning_platform/pipeline/document/runner.py`
- Relevant extraction archive and serialization modules.

### 5.1 Required implementation

1. Inventory every producer of OCR outcome dictionaries/objects.
2. Compare the producer fields with `OcrRegionOutcome` and the enclosing evidence model.
3. Resolve the contract mismatch deliberately:
   - add supported fields to the typed model where they are part of the evidence contract; or
   - normalize producer output to the approved model contract.
4. Retain strict validation. Do not change `extra="forbid"` to permissive validation as a shortcut.
5. Attach OCR outcomes to the nested `PageExtraction` evidence object.
6. Preserve all existing native evidence when updating nested immutable models.
7. Ensure `extraction_dict()`, archive serialization, archive reload, and completeness verification observe the same OCR outcome set.
8. Record provider identity/version, source image reference/digest, region geometry, coordinate system, native text, OCR text, confidence, policy decisions, and transformations where available under the approved schema.
9. Distinguish success, empty result, low confidence, provider failure, skipped/not eligible, and resource refusal. Do not encode all non-success cases as an empty successful result.

### 5.2 Required tests

- Real OCR reconciliation function returns an outcome accepted by the production schema.
- Successful OCR with non-empty text.
- Successful OCR with empty text.
- Low-confidence result and policy disposition.
- Provider exception and timeout/failure path.
- OCR skipped because native text fully covers the region.
- OCR resource-limit refusal.
- Multiple OCR regions on one page.
- Native text plus OCR text coexist without accidental overwrite or duplicate canonical emission.
- Nested evidence update preserves all original page fields.
- Serialize, archive, reload, and verify OCR outcome equality.
- Completeness verifier counts OCR outcomes from the reloaded archive.
- Run all of the above through the actual `run_pipeline()` path; do not rely only on a mocked `detect_page`.

### 5.3 Acceptance criteria

- No provider-produced OCR outcome fails validation because of an undocumented field.
- No OCR outcome is stored on an object that is not serialized.
- Archive reload reproduces the same OCR outcomes and provenance.
- OCR failure does not silently discard an otherwise processable page/document.
- Every OCR region has an explicit outcome or disposition.
- Existing native evidence and deterministic archive behavior remain intact.

---

## WP-02 — Completeness certification and cross-layer reconciliation

**Addresses:** F-03  
**Priority:** P0  
**Primary files:**

- `src/learning_platform/pipeline/document/completeness.py`
- `src/learning_platform/pipeline/document/structure.py`
- `src/learning_platform/pipeline/document/extraction/models.py`
- `src/learning_platform/pipeline/document/emit.py`
- Related source-reference and archive modules.

### 5.4 Required implementation

Define explicit inventory contracts for these layers:

1. Native source census.
2. Captured extraction archive.
3. Normalized page layout.
4. Canonical document representation.

For each layer, define what is counted, the identity key, applicable exclusions, and the disposition vocabulary. Do not compare raw counts where one-to-many or many-to-one transformations are valid.

Implement reconciliation by stable identity and lineage:

- Native observations must be represented in the archive or have an explicit exclusion/failure disposition.
- Archived observations must be represented in normalized layout or have an explicit disposition.
- Normalized structures must be represented in canonical output or have an explicit disposition.
- Derived OCR, table, and mathematical observations must retain links to their source evidence.
- Duplicate representations must be detected without treating legitimate multiple references as duplicate source objects.
- Unresolved and unsupported observations must remain visible in the report.

Native census availability must be a first-class input state. Distinguish:
- census succeeded with zero observations;
- census succeeded with observations;
- census failed;
- census not run;
- census unsupported.

If the census is required for a certification tier and is unavailable, the result must be not-certified/unavailable or incomplete according to the contract. It must not become zero counts.

### 5.5 Required tests

Create focused fixtures for each transition:

- Native observation omitted from archive.
- Archive record omitted from normalized layout.
- Normalized node omitted from canonical output.
- Duplicate source reference.
- Duplicate canonical representation.
- One source observation represented by multiple legitimate canonical nodes.
- Multiple source observations represented by one canonical structure.
- Explicitly excluded content with valid reason.
- Unsupported structure.
- Unresolved structure.
- Extraction failure.
- Native census returns zero.
- Native census raises an exception.
- Native census is absent/not run.
- Archive digest valid but source observation missing.
- All inventories present and reconciled.

Include adversarial mutation tests that delete one record at a time from each layer and assert that certification fails or reports the correct explicit disposition.

### 5.6 Acceptance criteria

- Completeness is established by identity/lineage reconciliation, not by archive digest or count equality alone.
- Required independent evidence is mandatory for the certification tier.
- Missing evidence cannot be represented as zero observations.
- Every mismatch produces a stable finding code and actionable location/reference.
- Reports distinguish complete, incomplete, unresolved, unsupported, failed, and not-certified states.
- Existing approved unresolved-content policy is preserved and explicit.
- A clean archive with intentionally omitted source content cannot pass completeness verification.

---

## WP-03 — Resource admission and bounded execution

**Addresses:** F-04  
**Priority:** P0  
**Primary files:**

- `src/learning_platform/pipeline/document/extraction/capture.py`
- `src/learning_platform/pipeline/document/extraction/limits.py`
- `src/learning_platform/pipeline/document/runner.py`
- `src/learning_platform/pipeline/document/detect.py`
- `src/learning_platform/pipeline/document/segment.py`
- `src/learning_platform/pipeline/document/tables.py`

### 5.7 Required implementation

For every configured limit, document:

- the resource being bounded;
- the unit;
- the exact admission boundary;
- whether the check is pre-allocation, pre-provider-call, incremental, or post-operation;
- the refusal behavior;
- the evidence recorded;
- whether processing can safely continue.

Move checks to the earliest boundary that can enforce them.

At minimum review:

| Resource | Required enforcement point |
|---|---|
| Document pages | Before scheduling/processing pages in the production runner |
| Text characters | Before or incrementally during materialization of text output, where provider APIs permit |
| Image count | Before materializing image payloads |
| Image bytes | Before base64 encoding or retaining payloads; use bounded/incremental reads where supported |
| Drawing count/bytes | Before retaining an unbounded drawing collection, or incrementally while traversing |
| Table candidates | Before candidate reconciliation and expensive topology construction |
| Table cells | Before constructing/retaining an excessive cell matrix |
| OCR regions | Before rendering/OCR provider invocation |
| OCR image pixels/bytes | Before allocating rendered image buffers where feasible |
| Mathematical reconstruction inputs | Before expensive parser/reconstruction operations where a bounded input contract exists |

If PyMuPDF exposes an API that materializes a complete collection, do not describe a later count check as pre-allocation enforcement. Either use a bounded access strategy, define a defensible provider-level maximum, or classify the limitation honestly and isolate it with process/resource controls.

Define whether limits are document-wide, page-wide, per processing unit, or per provider call. Avoid inconsistent interpretations between helper functions and the production runner.

A refusal must create a deterministic resource outcome with:
- resource name;
- configured limit;
- observed value or lower bound;
- processing stage;
- recoverability;
- affected page/region/candidate;
- whether partial evidence is retained.

### 5.8 Required tests

- Below, exact, and above each limit.
- Production `run_pipeline()` path for page limits.
- Multiple processing units whose combined page count exceeds a document-wide limit.
- Assert the prohibited provider call is not made after an admission refusal.
- Assert image payloads are not encoded/retained after an image-byte refusal.
- Assert OCR renderer/provider is not called when region admission refuses.
- Assert table topology construction is not started after candidate/cell admission refuses.
- Verify partial evidence is deterministic and explicit.
- Verify a resource refusal cannot be reported as successful complete extraction.
- Exercise malformed, negative, zero, and extreme limit configurations.

### 5.9 Acceptance criteria

- Every limit has a documented scope and enforcement boundary.
- Tests prove that expensive downstream operations do not execute after refusal.
- The production runner enforces document-wide page policy.
- No unbounded materialization is falsely described as bounded.
- Resource-unsafe pages/documents remain explicitly marked and cannot receive a clean completeness certification.
- Memory/time behavior is measured on adversarial fixtures, not inferred from configured limits.

---

## WP-04 — One authoritative document/page capture lifecycle

**Addresses:** F-05 and the page-limit aspect of F-04  
**Priority:** P1  
**Primary files:**

- `src/learning_platform/pipeline/document/extraction/capture.py`
- `src/learning_platform/pipeline/document/runner.py`
- `src/learning_platform/pipeline/document/structure.py`
- `src/learning_platform/pipeline/document/extraction/models.py`

### 5.10 Required implementation

1. Map the complete lifecycle of `capture_document()`, `capture_page()`, `extract_page_layout()`, `_process_unit_pages()`, `_archive_binding()`, and `attach_book()`.
2. Identify which lifecycle is used by every public production entry point.
3. Define one authoritative document extraction aggregate that owns document-level and page-level evidence.
4. Integrate document-level facets into the production archive path, including supported metadata, table of contents, embedded files, named destinations, optional content, and security information.
5. Preserve page-level evidence and page processing outcomes in the same aggregate.
6. Avoid capturing the same expensive page/document facets twice.
7. Define partial-document behavior when one page or one document-level provider operation fails.
8. Ensure all public entry points use the same limits, evidence models, and archive serialization contracts.
9. Keep optional/unsupported document facets explicit; do not invent values when PyMuPDF cannot provide them.
10. Ensure the archive manifest describes which document-level facets were captured, skipped, unavailable, or failed.

### 5.11 Required tests

- Production runner produces document-level and page-level evidence.
- Document with zero pages/invalid page count is handled explicitly.
- Document-level facet succeeds/fails independently of page extraction.
- One page fails while remaining pages retain valid evidence, according to policy.
- Archive reload preserves document and page facets.
- All supported entry points produce equivalent evidence for equivalent configuration.
- Page-limit enforcement is consistent across all entry points.
- No duplicate document/page capture calls for the same source.
- Existing archive digest and source-reference guarantees remain valid.

### 5.12 Acceptance criteria

- There is one documented authoritative production lifecycle.
- Production archives contain all supported document-level and page-level facets.
- Unsupported and failed facets are explicit.
- Limits and evidence semantics do not vary by entry point.
- No parallel extraction implementation is introduced.

---

## WP-05 — Table candidate evidence continuity and canonical authority

**Addresses:** F-06  
**Priority:** P1  
**Primary files:**

- `src/learning_platform/pipeline/document/segment.py`
- `src/learning_platform/pipeline/document/table_topology.py`
- `src/learning_platform/pipeline/document/table_contracts.py`
- `src/learning_platform/pipeline/document/tables.py`
- `src/learning_platform/pipeline/document/emit.py`

### 5.13 Required implementation

1. Trace detector observations from their creation in segmentation through candidate reconciliation and canonical block attachment.
2. Preserve the original candidate ID and source references. Do not synthesize a replacement candidate with a zero bounding box when real geometry exists.
3. Carry boundary evidence, source methods, geometry, dimensions, and detector findings into the topology that is actually attached to the canonical block.
4. Establish an explicit association between detected candidates and native/compatibility table structures.
5. Handle ambiguous candidate matches as unresolved; do not arbitrarily choose one candidate.
6. Ensure every accepted topology passes the shared reconciliation and topology contract validators.
7. Ensure rejected, unresolved, unsupported, and resource-unsafe candidates retain their observations and findings.
8. Establish the canonical emitter's policy for each topology outcome. It must not silently emit an invalid topology as a valid canonical table.
9. Preserve native merge observations separately from inferred/compatibility span proposals.
10. Preserve physical-to-logical cell mapping and exactly-once source ownership.

### 5.14 Required tests

- Detector candidate evidence survives to canonical topology.
- Native table candidate with non-zero geometry retains the exact geometry.
- Boundary evidence is retained and linked to source references.
- Candidate ID is stable across repeated runs.
- Multiple candidates compete for one table.
- One candidate overlaps multiple table blocks.
- Equal-scoring candidates remain unresolved.
- Native and compatibility observations disagree.
- Compatibility spans are not falsely asserted as native merges.
- Invalid topology cannot be emitted as accepted canonical table.
- Resource-unsafe topology remains visible and non-authoritative.
- Source observation ownership is exactly once.
- Serialization and reload preserve all candidate evidence.

### 5.15 Acceptance criteria

- The topology attached to a canonical block contains the actual evidence used to produce it.
- No synthetic zero geometry replaces known candidate geometry.
- Ambiguity is explicit and deterministic.
- Canonical table emission is governed by validated topology outcome.
- Existing physical/logical mapping and ownership contracts remain enforced.

---

## WP-06 — Page-scoped table detection reuse

**Addresses:** F-07  
**Priority:** P1  
**Primary files:**

- `src/learning_platform/pipeline/document/extraction/capture.py`
- `src/learning_platform/pipeline/document/segment.py`
- `src/learning_platform/pipeline/document/detect.py`
- `src/learning_platform/pipeline/document/resolve.py`
- `src/learning_platform/pipeline/document/tables.py`

### 5.16 Required implementation

1. Inventory all calls to PyMuPDF `Page.find_tables()` and wrappers around it.
2. Establish a page-scoped table observation result containing the required strategy outputs, geometry, cells, source references, provider metadata, and failure outcomes.
3. Compute the observation once per page/configuration where possible.
4. Pass the observation through capture, segmentation, detection, resolution, and topology reconciliation.
5. Preserve strategy identity (for example, strict-line versus text strategy) and do not merge incompatible strategy outputs without an explicit reconciliation rule.
6. Define cache lifetime and invalidation. Do not introduce global mutable caches or cross-document leakage.
7. Ensure a failed strategy does not erase a successful observation from another strategy.
8. Instrument provider invocation counts so tests can establish reuse.
9. Keep deterministic ordering and candidate identity.

### 5.17 Required tests

- A page with no tables.
- One table detected by one strategy.
- One table detected by both strategies.
- Conflicting strategy outputs.
- Provider exception in one strategy.
- Repeated downstream consumers reuse the page-scoped result.
- Separate pages/documents do not share observations.
- Configuration changes invalidate or distinguish cached observations.
- Deterministic candidate ordering and IDs.

### 5.18 Acceptance criteria

- Repeated downstream consumers do not independently rediscover the same table for an unchanged page/configuration.
- Strategy-specific evidence remains available.
- No global cache or cross-document contamination is introduced.
- Provider invocation reduction is measured and documented.

---

## WP-07 — Partial native/OCR coverage

**Addresses:** F-08  
**Priority:** P2  
**Primary files:**

- `src/learning_platform/pipeline/document/detect.py`
- `src/learning_platform/pipeline/document/extraction/models.py`
- Relevant image-region and canonical emission modules.

### 5.19 Required implementation

Replace whole-figure OCR eligibility with a coverage-aware policy where feasible.

The policy must distinguish:
- region fully covered by native text;
- region partially covered by native text;
- region containing no native text;
- region whose native coverage cannot be determined.

Where partial coverage exists, OCR must target uncovered image areas or retain an explicit unresolved disposition if reliable sub-region extraction is not supported. Do not OCR the whole image and blindly append all OCR text, which can duplicate native text.

Preserve geometry and coordinate transformations between PDF page coordinates, rendered image coordinates, and OCR region coordinates.

### 5.20 Required tests

- Native caption plus rasterized text.
- Native labels plus rasterized annotations.
- Partial overlap of native text and image.
- Native text fully covers image content.
- No native text in image region.
- Multiple disjoint uncovered areas.
- Coordinate transformation and clipping boundaries.
- Duplicate suppression with provenance preservation.
- Unknown native coverage results in an explicit disposition.

### 5.21 Acceptance criteria

- Partially native-backed figures do not cause uncovered raster text to be silently skipped.
- OCR does not duplicate native content without an explicit duplicate relationship.
- Coordinate mapping is tested and deterministic.
- Unsupported partial-region OCR is reported rather than silently treated as complete.

---

## 6. Cross-cutting qualification requirements

These requirements apply to all work packages.

### 6.1 Production-path qualification

Every corrected behavior must have at least one test through the actual production pipeline entry point. A helper-level test is supplementary, not sufficient.

Tests that mock the exact behavior under review cannot be the only evidence for that behavior.

### 6.2 Failure injection

Inject failures at:
- document open/capture;
- page capture;
- text/image/drawing extraction;
- table discovery;
- OCR render/provider/reconciliation;
- archive serialization/write/reload;
- normalization;
- table reconciliation;
- canonical emission;
- completeness verification.

For each failure, verify:
- the exception/failure is classified;
- partial evidence is preserved when safe;
- the affected scope is identified;
- no false successful completeness result is produced;
- retry behavior, if any, is bounded and deterministic.

### 6.3 Determinism

Run repeated extraction and serialization for the same fixture/configuration. Compare:
- stable IDs;
- evidence ordering;
- archive manifests/digests;
- OCR outcome ordering;
- table candidate ordering;
- topology JSON;
- canonical output;
- completeness findings.

### 6.4 Corpus requirements

Use the existing approved fixtures and add focused adversarial fixtures for the gaps above. The corpus must include:

- text-native PDF;
- scanned/image-only PDF;
- mixed native and scanned content;
- image with native caption and raster text;
- dense tables;
- ruled and borderless tables;
- ambiguous table candidates;
- merged cells;
- empty and extraction-failed cells;
- mathematical notation and mixed text/math;
- malformed or adversarial resource-heavy PDFs;
- documents with attachments/outline/metadata facets;
- multi-page and unsupported structures, to verify explicit dispositions.

Do not claim general PDF completeness from a narrow fixture corpus. State corpus coverage and exclusions explicitly.

### 6.5 Performance and resource measurements

Measure at minimum:
- wall-clock duration;
- peak memory/RSS where the test environment supports it;
- number of PyMuPDF table-finder invocations;
- number/bytes of image payloads materialized;
- number of OCR provider invocations;
- number of extracted text characters/drawing records/table cells;
- archive size;
- canonical output size.

Compare before/after at the same pinned environment and fixture set. Performance improvements must not come from silently skipping evidence.

### 6.6 Static and dynamic checks

Run the repository's applicable:
- formatting/lint checks;
- type checks, if configured;
- focused unit tests;
- production-path integration tests;
- full test suite;
- fixture integrity checks;
- archive verification;
- deterministic replay;
- performance qualification.

Record exact commands, environment versions, exit codes, and test counts. Do not fabricate results or infer success from a prior phase report.

---

## 7. Execution order and gates

| Sequence | Work package | Gate |
|---|---|---|
| 0 | Revalidate findings at current HEAD | Findings confirmed, resolved, or superseded with evidence |
| 1 | WP-01 OCR contract/persistence | OCR schema and archive round-trip verified |
| 2 | WP-02 completeness reconciliation | Missing-source mutation cannot certify complete |
| 3 | WP-03 resource admission | Over-limit work is refused before expensive operations |
| 4 | WP-04 authoritative capture lifecycle | Production document/page evidence is unified |
| 5 | WP-05 table evidence continuity | Canonical topology retains detector evidence |
| 6 | WP-06 table observation reuse | Provider-call reuse and deterministic strategy reconciliation verified |
| 7 | WP-07 partial OCR coverage | Mixed-content OCR fixtures pass |
| 8 | Full requalification | All gates pass at pinned revision |

A work package may be split into smaller implementation commits, but its gate must not be declared complete until its acceptance criteria and evidence are satisfied.

### Gate 0 — Baseline verification

Before changing source:
- record `git rev-parse HEAD`;
- record branch and working-tree status;
- verify the reference commit is an ancestor or explain divergence;
- run focused existing tests for each finding;
- record any finding already resolved at HEAD;
- preserve the current approved test-failure baseline.

### Gate 1 — Correctness before optimization

WP-01 through WP-05 must be completed before treating table-detection reuse or performance improvements as release readiness. Avoid optimizing an evidence flow whose correctness is not established.

### Gate 2 — Requalification

Requalification must run from a clean checkout or reproducible worktree at the exact candidate commit. Pin Python, PyMuPDF, Pydantic, OS/runtime, and relevant provider versions.

---

## 8. Deliverables

The implementation agent must produce:

1. A finding disposition matrix for F-01 through F-08.
2. A source-change inventory with file/function references.
3. Updated typed contracts and lifecycle diagrams where behavior changes.
4. Focused tests and production-path tests.
5. Adversarial fixtures and fixture integrity metadata.
6. Failure-injection results.
7. Determinism comparison results.
8. Resource and performance measurements.
9. Full-suite test report.
10. Reproducibility manifest containing commit SHA, environment, commands, inputs/fixture digests, and outputs.
11. Updated architecture/implementation documentation.
12. A final qualification report that distinguishes implemented, unit verified, production-path verified, corpus qualified, and independently reproduced claims.

All reports must identify unresolved limitations and unsupported cases.

---

## 9. Explicit out of scope

Unless separately approved, do not include:

- wholesale rewrite of the document pipeline;
- migration to a different PDF extraction library;
- broad Docling integration;
- new OCR provider selection or provider procurement;
- new table-recognition algorithms unrelated to evidence continuity;
- cross-page table reconstruction;
- nested-table reconstruction;
- general-purpose PDF repair;
- changes to learning-domain models unrelated to canonical document correctness;
- changes to unrelated application packages;
- removal or weakening of existing qualification tests;
- changing the owner-approved failure exception set;
- declaring unsupported structures supported without fixtures and qualification.

The specification is intended to close correctness and evidence-integrity gaps in the existing PyMuPDF-based implementation.

---

## 10. Definition of done

The remediation programme is complete only when all of the following are true:

- [ ] F-01 through F-08 are each confirmed, corrected, or closed with source-backed rationale.
- [ ] OCR outcomes validate against strict typed contracts.
- [ ] OCR outcomes survive nested model updates, archive serialization, reload, and completeness verification.
- [ ] Completeness uses cross-layer identity/lineage reconciliation.
- [ ] Missing native census or other required evidence cannot be interpreted as zero observations.
- [ ] Resource limits are enforced at documented admission boundaries.
- [ ] The production runner enforces document-wide page policy.
- [ ] Document-level and page-level capture share one authoritative lifecycle.
- [ ] Table detector evidence survives to the topology attached to canonical output.
- [ ] Table candidates are not redundantly rediscovered by independent downstream stages for the same page/configuration.
- [ ] Partial native/OCR coverage has an explicit, tested policy.
- [ ] Failure injection, determinism, corpus, and resource tests pass.
- [ ] The full suite and approved fixture gates are executed at the exact candidate revision.
- [ ] Any pre-existing approved failures remain unchanged unless separately authorized.
- [ ] Reproducibility artifacts are complete and independently replayable.
- [ ] Final qualification claims do not exceed the evidence.

A READY designation may be used only for the explicitly defined qualification scope. Any deferred or unsupported requirement must remain visible in the final report.

---

## 11. Implementation agent instructions

Act as a principal engineer implementing a narrowly scoped remediation in an established Python PDF extraction pipeline.

Before editing:
1. Read this specification in full.
2. Inspect the actual repository HEAD and working tree.
3. Re-open every referenced source file and test.
4. Verify each finding against current code.
5. Read the relevant existing design, phase, and qualification documents.
6. Produce a concise implementation plan with dependencies and test strategy.
7. Identify any conflict between this specification and newer repository contracts. Stop and report material conflicts instead of silently choosing one.

During implementation:
- Work in small, reviewable commits.
- Preserve existing contracts and architecture.
- Make the smallest change that closes each verified defect.
- Add tests before or alongside the fix.
- Do not modify unrelated files.
- Do not weaken tests or qualification rules.
- Do not claim a gate passed without executing its evidence-producing commands.
- Keep a finding-to-change-to-test traceability matrix.

At completion:
- Report exact commit SHA(s).
- Report files/functions changed.
- Report commands and actual results.
- Report all unresolved findings and limitations.
- Report whether each acceptance criterion passed.
- Do not declare overall READY if any mandatory gate remains incomplete.

**This document is a remediation specification. It does not itself authorize implementation, deployment, or a change to the approved qualification scope.**

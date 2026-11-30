# PDF Extraction Integrity Certification Remediation Plan

**Status:** Revised proposed plan; PIR implementation remains unauthorized pending explicit owner approval of the relevant gate.

**Repository:** `learning_platform`

**Branch:** `feat/pdf-extraction-integrity-post-implementation`

**Planning HEAD:** `8c0db9e2a5138266eca3f774e46455bc4fdeba85`

**Authority:** `docs/chatgpt/reviews/pdf-extraction-integrity-certification-remediation-prompt-20261129.md`, `docs/chatgpt/reviews/pdf-extraction-integrity-post-implementation-review-20261129.md`, `docs/chatgpt/designs/pdf-extraction-integrity-certification-remediation-design-20261129.md`, repository instructions, and the current ledgers.

## 1. Planning disposition

I studied the complete certification-remediation prompt, proposed design, finding-authority review, idea ledger, and engineering recommendations ledger. The objective is certification soundness, not merely additional diagnostics: no missing source content may receive a success-shaped disposition, every required failure must affect certification, resource boundaries must be honestly qualified, and every processed PDF must retain a durable terminal extraction outcome even when canonical learning content is empty.

The reviewed design is a target contract, not implementation authorization. Work must proceed as separately reviewable gates. Each gate stops for owner review before the next gate begins. No implementation, commit, push, dependency addition, migration, or schema change is authorized by this plan alone.

This is the existing repository plan for the prompt; it is being revised in place rather than duplicated. The prompt, post-implementation review, remediation design, repository instructions, and ledgers remain authoritative.

## 2. Current-state boundary

The review authority inspected `b27e78c`, while the current branch is now at `8c0db9e`. The first action is therefore revalidation, not assuming every reviewed defect still reproduces. The current working tree contains the recommendations-ledger update associated with this plan revision; no PIR source implementation is authorized by this planning task.

Preserve the following existing decisions and evidence:

- Immutable native evidence remains the source boundary.
- Mutable layout and canonical learning projection remain downstream representations.
- RV-01–RV-10 table/source-ownership work and its explicit unsupported scope remain intact.
- Nested, cross-page, shaded/no-stroke, scanned-image-only, mixed native/OCR subregion, and R5 boundaries remain non-success or separately gated.
- The accepted R0 failure-count interpretation and historical qualification manifests are not rewritten.
- Provider-internal PyMuPDF materialization is not claimed to be bounded by application limits.
- `max_pages` remains a per-part processing bound; every part must be processed.
- The current source-atom/canonical-row implementation is a prerequisite baseline, not a substitute for PIR-01–PIR-13 acceptance evidence.
- The current full-suite result is tier-labelled evidence, but it does not prove census reconciliation, OCR provenance, resource admission, archive lifecycle, manifest reproducibility, or supported-PDF scope.

## 3. Requirement provenance and completion model

| Requirement class | Source | Treatment |
|---|---|---|
| Original gate/finding requirements | Owner prompt, PIR-01–PIR-13 | Must be implemented or explicitly owner-approved as deferred/non-goal. |
| Target contracts | Certification design I-01–I-10 and sections 4–9 | Drive architecture and acceptance tests; not authorization by themselves. |
| Existing decisions | Ledgers, AGENTS.md, prior RV/TDR evidence | Preserve unless the owner explicitly changes them. |
| Derived requirements | Needed for production seam, archive reload, completeness, and certification proof | Add to the gate inventory with derivation and evidence. |
| Recommendations | Review improvements beyond PIR acceptance | Record separately; do not silently promote into mandatory implementation. |

Gate statuses are `NOT_STARTED`, `IN_PROGRESS`, `IMPLEMENTED`, `VERIFIED`, `BLOCKED`, `DEFERRED`, and `OUT_OF_SCOPE`. A gate is not `VERIFIED` from unit tests alone: it requires production-seam evidence, archive round-trip evidence, completeness/certification mutation rejection, and synchronized documentation/ledgers.

## 3.1 Prompt-to-plan traceability

| Prompt obligation | Planned treatment | Verification artifact |
|---|---|---|
| Revalidate the actual current HEAD before source changes | Gate 0 current-tree inventory and PIR reproduction matrix | Current-head manifest, exact node IDs, raw-output hashes |
| Separate implementation into Gates A–E | Sections 5–9; each gate has dependencies and an owner stop | Gate disposition report and ledger status |
| Preserve immutable evidence and exactly-once source ownership | Gate A PIR-01/PIR-02 plus existing `TextRunAtom` baseline | Production flow, archive reload, deletion/duplicate/foreign mutation tests |
| Make item failures affect certification | Gate A PIR-03/PIR-04/PIR-07/PIR-08 | Completeness findings, page accounting, certification mutation matrix |
| Establish OCR source/image lineage | Gate B PIR-05/PIR-06 | Real multi-image PDF, worker-to-archive replay, identity mutation evidence |
| Enforce honest resource boundaries and zero-node lifecycle | Gate C PIR-09/PIR-10 | Provider/allocation spies, zero-node archive fixtures, terminal outcomes |
| Pin effective configuration and supported scope | Gate D PIR-11/PIR-12 | Manifest identity mutation and machine-readable PDF support matrix |
| Qualify the exact current head | Gate E PIR-13 | Fast, all-non-server/slow, and server manifests with exact populations |
| Do not weaken assertions, fixtures, or historical evidence | Cross-gate policy | Diff review, preserved historical manifests, owner-approved scope decisions |

## 4. Gate 0 — Revalidation and baseline capture

**Purpose:** Establish current behavior at `8c0db9e` before any PIR source implementation.

### Current baseline already available

The current branch has a completed broad qualification baseline, but it is not a substitute for Gate 0's PIR-specific evidence:

- Full configured population with marker exclusions disabled: `1800 passed, 9 skipped, 14 warnings`.
- PostgreSQL server population: `12 passed` against the dedicated local PostgreSQL 16 test service.
- Focused source-atom, archive/reload, ownership, completeness, and production-seam tests passed during the preceding implementation slice.
- The branch contains the provider-neutral `TextRunAtom` baseline and no synthetic ordinary-flow fallback, but PIR-01/PIR-03/PIR-04/PIR-05/PIR-06/PIR-07/PIR-08/PIR-09/PIR-10/PIR-11/PIR-12 still require finding-specific reproduction or closure evidence.

Gate 0 must preserve these results as entry evidence and add exact PIR-focused commands, node IDs, raw outputs, environment metadata, and hashes. It must not relabel the aggregate result as PIR closure.

### Actions

1. Confirm branch, HEAD, working tree, remote relationship, Python/Pytest/xdist versions, dependency/lock metadata, and applicable AGENTS instructions.
2. Read current implementations and callers for `completeness.py`, `structure.py`, `table_contracts.py`, `capture.py`, `detect.py`, `extraction/models.py`, `extraction/archive.py`, `limits.py`, `emit.py`, and `runner.py`.
3. Revalidate each PIR against current code; mark findings `REPRODUCED`, `CHANGED`, `NOT_REPRODUCED`, or `BLOCKED` with exact file/function evidence.
4. Discover exact focused test nodes for each affected population. Do not copy historical counts as current evidence.
5. Run pre-change focused selections and retain raw outputs, exact node IDs, collection/execution counts, exit status, environment versions, and SHA-256 digests.

### Exit evidence

- Current-head revalidation report under `docs/chatgpt/validation/`.
- Machine-readable pre-change manifest under `verification/fixtures/phase4/`.
- PIR-by-PIR reproduction matrix.
- Owner decision list for any finding that no longer reproduces or requires a contract choice.

No source implementation begins until the owner authorizes Gate A.

## 5. Gate A — Certification soundness P1s

**Findings:** PIR-01, PIR-02, PIR-03, PIR-04, PIR-07, PIR-08.

**Dependency:** Gate 0.

**Exit condition:** A census, source-flow, item failure, glyph, or empty-OCR mutation cannot produce `CERTIFIED`; every outcome is explicit and identity-backed. Current execution verifies PIR-01, PIR-02, PIR-03, PIR-04, PIR-07, and PIR-08 for the authorized and exercised production/archive scope.

### PIR-01 — Native census reconciliation

**Inspect/change:** `src/learning_platform/pipeline/document/completeness.py`, native census production, inventory helpers, `structure.py`, and completeness tests.

**Plan:** Define a category mapping between native census, immutable archive, normalized/layout, and semantic/canonical inventories. Use identity reconciliation where possible and typed count-only discrepancies where identity mapping is impossible. Distinguish expected parent/child mappings, alternate views, exclusions, unsupported elements, missing elements, and failures. Feed discrepancy findings into the certification predicate.

**Tests/evidence:** Mutate census count, census identity, archive presence, normalized presence, and semantic target identity independently. Prove successful census availability alone cannot certify. Retain a reconciliation manifest containing category, expected/observed values, mapping policy, and finding disposition.

### PIR-02 — Source-flow proof

**Inspect/change:** `table_contracts.py`, `structure.py::_production_document_flow`, canonical emission provenance, layout source-backed ordinary flow, and completeness validation.

**Plan:** Remove synthetic ordinary-flow fallback for unowned atoms. Define the authoritative atom hierarchy and parent/child/alternate-view mappings before implementation: page/block/line/span/character/word, image resource/occurrence, table physical/logical evidence, and canonical targets. Ordinary-flow assignments must point to retained source-backed layout objects. Unmapped atoms become unresolved, unsupported, or extraction failure with a reason.

**Tests/evidence:** Delete a source line between capture and emission; delete a canonical node; introduce duplicate, foreign, orphan, targetless, wrong-document, and invalid-parent assignments. Prove certification fails and the raw source-flow report identifies the atom and reason. Add a positive one-to-many/many-to-one mapping test where the mapping is explicitly permitted.

### PIR-03 — Table failure propagation

**Inspect/change:** `extraction/capture.py`, table evidence models, `completeness.py`, table archive serialization, and table capture tests.

**Plan:** Promote table extraction exceptions, malformed/short grids, missing cell geometry, required-cell failures, and provider failures into page/document failure collections consumed by certification. Preserve legitimate empty cells as distinct observed-absent evidence. Ensure table coverage is failed/partial when required extraction fails, not merely observed because a candidate exists.

**Tests/evidence:** Raise `table.extract()`, return malformed/short grids, omit geometry, return required-cell failure, return legitimate empty cells, serialize/reload, and run completeness. Assert every required failure blocks certification and survives archive reload.

### PIR-04 — Image occurrence failure propagation

**Inspect/change:** `extraction/capture.py`, image/resource models, page accounting, completeness, and image tests.

**Plan:** Reconcile every occurrence to a resource and valid placement when required. Promote missing resources, invalid/empty placement, provider exceptions, and occurrence failures to typed non-success coverage and certification findings. Preserve inline images, xref-zero images, repeated resources, and multiple placements as distinct cases.

**Tests/evidence:** Exercise missing resource, empty placement without exception, provider exception, inline/xref-zero, repeated xref, multiple placements, invalid geometry, and archive reload. Prove non-empty occurrence count cannot imply representation success.

### PIR-07 — Glyph mapping fidelity

**Inspect/change:** extraction text representation, `segment.py`, canonical span metadata, completeness reference resolution, and glyph tests.

**Plan:** Classify direct/lossless mapping, known-font mapping, reversible normalization, heuristic recovery, and destructive/unknown loss. Make unresolved/lossy mapping a certification blocker unless an owner-approved policy explicitly accepts that class. Preserve transformation identity without treating resolution as semantic success.

**Tests/evidence:** Unknown PUA before/between/after valid text, symbol-font and Pi-font mappings, lossy deletion, transformation ID resolution, archive reload, and certification mutation.

### PIR-08 — Empty OCR semantics

**Inspect/change:** OCR producer/reconciliation in `detect.py`, OCR models, completeness, and OCR tests.

**Plan:** Separate verified non-text image evidence from provider-empty output and provider failure. Empty OCR for an unclassified or text-bearing required region becomes unresolved/non-success; it cannot be labeled successful `ocr_only`.

**Tests/evidence:** Decorative blank image with independent non-text evidence, scanned text missed by OCR, low-contrast text, provider empty, provider exception, low confidence, archive reload, and certification mutation.

### Gate A artifacts

- PIR-01–PIR-04/PIR-07/PIR-08 implementation report and disposition table.
- Certification reconciliation manifest and raw test outputs.
- Archive/reload mutation evidence.
- Updated completeness/certification contract documentation and both ledgers.

Current artifacts: `docs/chatgpt/validation/gate-a-pdf-extraction-integrity-validation-20261130.md`, `verification/fixtures/phase4/pir0_20261129/gate_a_result_manifest.json`, and `verification/fixtures/phase4/pir0_20261129/gate_a_full_current.txt`. Gate A is **VERIFIED and owner-approved**; Gates B–E remain unauthorized.

Stop and obtain owner review before Gate B.

## 6. Gate B — OCR provenance P1s

**Findings:** PIR-05, PIR-06.

**Dependencies:** Gate A source/disposition and failure contracts stable; existing OCR deferral authorization must be confirmed for this gate.

**Exit condition:** Every OCR canonical span resolves to the exact OCR evidence record and source image occurrence/resource, or remains explicit unresolved/non-success.

### PIR-05 — OCR image occurrence identity

**Inspect/change:** `detect.py`, captured `RawImageOccurrence`/resource identity, OCR region construction, and OCR integration tests.

**Plan:** Replace first-xref selection with unique bbox/source-observation matching to captured image occurrence, then resource and digest. Preserve repeated resource/multiple occurrence identity. Ambiguous or absent matches remain unresolved.

**Tests/evidence:** Real PDF with two distinct page images and OCR on both; repeated xref with different occurrences; overlapping/ambiguous regions; wrong-xref mutation; archive reload. Assert exact occurrence/resource/digest linkage.

### PIR-06 — OCR lineage

**Inspect/change:** OCR evidence models, `detect.py`, extraction `reference_index()`, canonical emission provenance, archive validation, completeness, and OCR tests.

**Plan:** Define stable OCR region and recognized-output identities. Link OCR span → recognized line/token → OCR region → rendered crop → image occurrence/resource. Index OCR outcomes and transformations. Preserve provider/model/version/confidence/render settings without labeling OCR as native.

**Tests/evidence:** Real worker → canonical emission → archive write/reload → completeness path; wrong region ID, wrong image digest, missing transformation, provider/model drift, and confidence/policy mutation tests.

Stop and obtain owner review before Gate C.

Current Gate B artifacts: `docs/chatgpt/validation/gate-b-pdf-extraction-integrity-validation-20261130.md`, `verification/fixtures/phase4/pir0_20261129/gate_b_result_manifest.json`, and `verification/fixtures/phase4/pir0_20261129/gate_b_full_current.txt`. Gate B is **VERIFIED and owner-approved**; Gate C is now authorized, while Gates D–E remain unauthorized.

## 7. Gate C — Resource safety and archive lifecycle P1s

**Findings:** PIR-09, PIR-10.

**Dependencies:** Gate A failure/disposition contract; existing owner `max_pages` per-part decision; no provider-bound claims beyond demonstrated boundaries.

**Exit condition:** Declared hard limits refuse before the protected application-controlled work; every processed PDF produces a durable archive/terminal outcome even with zero canonical nodes.

### PIR-09 — Resource admission

**Inspect/change:** `extraction/limits.py`, `capture.py`, `detect.py`, OCR rendering/provider boundary, table discovery/reconstruction limits, and resource tests.

**Plan:** Inventory every limit with unit, scope, enforcement owner, earliest practical boundary, provider-internal exception, refusal behavior, and persisted evidence. Move application-controlled checks before expensive work where possible. Add OCR pixel/decoded-byte bounds before Pixmap allocation. Retain honest documentation for provider-internal PyMuPDF materialization.

**Tests/evidence:** Below/exact/over limits with provider-call and allocation spies; OCR oversized crop rejected before rendering; text/image/drawing/table/OCR limits; per-part max-pages processing of all parts; structured refusal persists through archive reload and cannot produce partial success.

### PIR-10 — Zero-node archive lifecycle

**Inspect/change:** `structure.py::attach_book`, archive binding, terminal outcome persistence, invalid-node handling, caller contract, and integration tests.

**Plan:** Separate capture/archive/completeness persistence from learning-unit assembly. Preserve invalid-node failures when all nodes fail validation. Distinguish blank source, image-only source, OCR-empty source, all-invalid projection, extraction failure, and zero-page input. Reuse immutable evidence and avoid a duplicate PDF capture. If changing the integer return contract is necessary, stop for owner approval before changing the public caller contract.

**Tests/evidence:** Blank PDF, image-only PDF, OCR-empty PDF, all-invalid emitted nodes, zero-page document, archive creation failure, archive reload, completeness report, durable terminal outcome and caller-visible disposition.

Stop and obtain owner review before Gate D.

Current Gate C artifacts: `docs/chatgpt/validation/gate-c-pdf-extraction-integrity-validation-20261130.md`, `verification/fixtures/phase4/pir0_20261129/gate_c_result_manifest.json`, and `verification/fixtures/phase4/pir0_20261129/gate_c_full_current.txt`. Gate C is **VERIFIED and owner-approved**; Gate D is now authorized, while Gate E remains unauthorized.

## 8. Gate D — P2 reproducibility and supported scope

**Findings:** PIR-11, PIR-12.

**Dependencies:** Gates A–C stable; no new capability promotion without separate approval.

### PIR-11 — Effective configuration

**Inspect/change:** `structure.py` archive binding, archive manifest/model serialization, limits/configuration models, OCR/table strategy metadata, and archive tests.

**Plan:** Persist normalized effective limits, table limits/strategy fingerprints, provider/engine versions, OCR provider/model/digests where available, render/confidence policy, algorithm/normalization/reconstruction versions, Python/runtime versions where behavior-affecting, and policy versions. Exclude secrets, absolute paths, and nondeterministic transient values. Include behavior-affecting configuration in manifest identity.

**Tests/evidence:** Same PDF with one behavior-affecting configuration change produces distinct manifest identity; canonical JSON remains deterministic; secrets and machine paths are absent; archive reload preserves configuration.

### PIR-12 — Supported PDF matrix

**Inspect/change:** existing fixture matrix, extraction fixture infrastructure, review/design docs, completeness dispositions, and validation manifests.

**Plan:** Inventory malformed/truncated, encrypted/credentialed, tagged/structured, signed, page-label, XFA/widget, unusual color-space/transparency, embedded-file, and large-object-graph cases. Classify each as supported, unsupported, unresolved, or unqualified. Add fixtures only where safe and authorized. Unsupported/unknown required content remains explicit non-success and cannot disappear from completeness.

**Tests/evidence:** Machine-readable supported-PDF matrix, representative source fixtures or explicit blocked/unavailable entries, source capture outcome, archive outcome, completeness/certification disposition, and no new success claims for unsupported table/OCR scope.

Stop and obtain owner review before Gate E.

Current Gate D artifacts: `docs/chatgpt/validation/gate-d-pdf-extraction-integrity-validation-20261130.md`, `verification/fixtures/phase4/pir0_20261129/gate_d_result_manifest.json`, `verification/fixtures/phase4/pir0_20261129/gate_d_full_current.txt`, and `verification/fixtures/phase4/pir0_20261129/gate_d_supported_pdf_matrix.json`. Gate D is **VERIFIED and owner-approved**; Gate E is now authorized.

## 9. Gate E — P2 current-head qualification

**Finding:** PIR-13.

**Dependencies:** All authorized implementation gates complete or explicitly dispositioned.

**Plan:** Revalidate actual HEAD after all gate work. Record exact focused, fast non-server, all-non-server/slow, and server populations separately. Capture Python/Pytest/xdist versions, marker expressions, collection/execution/pass/fail/skip/deselection counts, exact node IDs, raw output hashes, exit statuses, and available GitHub status records. Empty status is recorded as no status, never pass. Compare failure IDs against the approved baseline under identical population rules; do not rewrite historical manifests.

**Evidence:** Current-head machine-readable manifest, raw outputs, baseline comparison, environment metadata, and validation report. This gate qualifies the implementation; it does not replace correctness gates.

Current Gate E artifacts: `docs/chatgpt/validation/gate-e-pdf-extraction-integrity-validation-20261130.md`, `verification/fixtures/phase4/pir0_20261129/gate_e_result_manifest.json`, `verification/fixtures/phase4/pir0_20261129/gate_e_20261130/`, and `verification/fixtures/phase4/pir0_20261129/gate_e_20261130/gate_e_baseline_comparison.json`. Local qualification, serial/xdist equivalence, and GitHub API status evidence are verified; approved-baseline comparison remains blocked.

## 10. Cross-gate test and evidence policy

Every implementation gate must include:

1. Focused unit/contract tests.
2. Production-seam integration tests using real or deterministically generated PyMuPDF PDFs.
3. Archive write/reload tests.
4. Mutation tests that invalidate identity, ownership, failure, resource, or configuration assumptions.
5. Exact commands and node IDs.
6. Raw output and SHA-256 evidence.
7. JSON/schema validation for every manifest.
8. Static/compile/type/lint checks applicable to the changed files.
9. A finding disposition table: fixed, partially fixed, not reproduced, deferred, blocked, or out of scope.

No test expectation, assertion, or approved baseline is weakened to obtain green results. Historical evidence is not relabeled as current-head execution.

## 11. Owner decisions and authorization boundaries

1. **Completed:** Gate A implementation, focused qualification, and Gate A closure were authorized/approved by the owner; Gate B remains separately gated.
2. Confirm whether Gate B OCR provenance is authorized now or remains sequenced after native certification soundness.
3. Approve any public/caller contract change required by PIR-10’s typed terminal result; no schema migration is assumed.
4. Confirm the acceptable supported-PDF matrix scope for PIR-12, especially encrypted/credentialed, signed, XFA/widget, and large-object-graph fixtures.
5. Confirm whether server-tier qualification is available for Gate E; absence must be reported, not treated as pass.
6. Confirm whether current uncommitted ledger documentation is owner work to preserve; do not commit it without separate commit approval.

## 12. Closure gate

Overall certification-remediation status may be `COMPLETE` only when every authorized gate is verified, every PIR has an accurate disposition, all required archive/completeness mutations fail closed, current-head evidence is reproducible, and both ledgers/documents agree. Otherwise report `PARTIAL`, `BLOCKED`, or `DEFERRED` with the exact remaining gate and owner decision.

Gate B–E source implementation remains unauthorized until the owner explicitly approves the next gate. No commit or push of the current Gate A working-tree changes is authorized without separate owner approval.

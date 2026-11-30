# Coding-Agent Prompt — Remediate PDF Extraction Integrity Findings PIR-01–PIR-13

You are the principal engineer responsible for a bounded, adversarial remediation of the PDF extraction integrity implementation in \`balajit/learning_platform\`.

## 1. Mandatory source documents

Read these complete files before touching code:

1. \`AGENTS.md\` and all applicable repository instructions.
2. \`docs/chatgpt/reviews/pdf-extraction-integrity-post-implementation-review-20261129.md\`
3. \`docs/chatgpt/designs/pdf-extraction-integrity-certification-remediation-design-20261129.md\`
4. \`docs/chatgpt/ideas/ledger.md\`
5. \`docs/learning_platform_Arch_Eng_Recommendations.md\`
6. Existing extraction foundation, R1–R4 residual-gap plan, table topology/source-ownership design, OCR sample contract, and current validation manifests referenced by those documents.

The design is the proposed target contract. The review is the finding authority. Existing owner decisions and repository instructions remain controlling.

## 2. Baseline and authorization boundary

The review inspected branch \`feat/pdf-extraction-integrity-reconstruction\` at \`b27e78c4f8a4933601b88e9bf4de6e48d0265acd\`. Before implementation:

- Confirm the actual current branch, HEAD, working tree, and latest commits. Do not assume the review SHA is still HEAD.
- Read current source and tests; revalidate every finding against the current tree. A later commit may have changed a reviewed defect.
- Preserve existing changes and uncommitted user work. Do not reset, checkout, clean, stash, or overwrite user changes.
- Establish focused pre-change baselines for every affected test population.
- Record exact test node IDs, command, marker expression, Python/Pytest versions, and raw output hashes.
- Do not treat historical test counts as current execution evidence.
- Do not commit or push.

**Do not begin source implementation until the owner explicitly authorizes the relevant gate.** If authorization is absent, produce a revalidation report, a file-by-file implementation plan, test plan, and list of decisions required. Do not infer authorization from this prompt's existence.

## 3. Scope and sequencing

Execute as separately reviewable gates:

### Gate A — Certification soundness
PIR-01, PIR-02, PIR-03, PIR-04, PIR-07, PIR-08.

### Gate B — OCR provenance
PIR-05, PIR-06.

### Gate C — Resource safety and archive lifecycle
PIR-09, PIR-10.

### Gate D — Reproducibility and supported PDF scope
PIR-11, PIR-12.

### Gate E — Current-head qualification
PIR-13.

Do not start a later gate before its dependencies are stable. Gate E is qualification, not a substitute for the correctness gates.

## 4. Required invariants

1. Native evidence remains immutable and separate from mutable layout/canonical projection.
2. Every source atom has exactly one evidence-backed final disposition.
3. No unowned atom may receive a synthetic ordinary-flow disposition.
4. A census being available is not equivalent to successful reconciliation.
5. Every item-level failure affects completeness/certification.
6. Unknown, unsupported, unresolved, absent, empty, failed, and intentionally excluded remain distinct.
7. Source references and transformation references must resolve to the correct document/page/evidence type.
8. OCR is never mislabeled as native extraction.
9. Geometry alone is not semantic content completeness.
10. Resource limits are enforced at explicit, earliest practical boundaries; post-capture checks are not advertised as hard admission.
11. The owner-defined max_pages behavior remains per-part: process every bounded part; do not silently drop or refuse remaining pages.
12. Zero canonical nodes does not bypass durable archive and terminal extraction outcome persistence.
13. Effective behavior configuration is pinned in archive metadata without secrets or machine-specific paths.
14. Unsupported table/PDF classes remain explicit non-success until separately approved and qualified.
15. No assertions or expected fixture results may be weakened to make tests pass.

## 5. Detailed work instructions

### PIR-01 — Census reconciliation
- Trace \`verify_completeness()\`, native census production, inventory helpers, and all production callers.
- Define comparable categories and mapping semantics. Do not compare unrelated counts naïvely.
- Implement typed discrepancy findings and feed them into certification.
- Add mutation tests for census count and identity drift.

### PIR-02 — Source-flow proof
- Inspect \`inventory_from_document_extraction()\`, \`_production_document_flow()\`, and \`validate_document_flow()\`.
- Remove fallback assignment to synthetic ordinary flow.
- Build explicit source-backed ownership from retained layout and canonical objects.
- Model valid parent/child and alternate-view mappings.
- Detect dropped, duplicate, foreign, orphan, and targetless atoms.
- Prove a production source-line deletion prevents certification.

### PIR-03 — Table failures
- Propagate table extraction exceptions and required cell failures into typed coverage and completeness failure collections.
- Preserve valid empty cells distinctly.
- Test exception, malformed grid, short grid, missing geometry, empty cell, archive reload, and certification.

### PIR-04 — Image occurrence failures
- Reconcile every occurrence with a resource and valid placement as applicable.
- Propagate \`extraction_failure\` into page/document completeness.
- Test missing resource, empty placement without exception, provider exception, inline/xref-zero, repeated xref, multiple placements, and archive reload.

### PIR-05 — OCR image identity
- Replace first-xref selection with captured occurrence-to-figure matching.
- Require unique match or explicit ambiguity.
- Preserve occurrence/resource/digest identity.
- Test two or more different images on one page and verify exact mapping.

### PIR-06 — OCR lineage
- Introduce stable OCR region and recognized-output identities consistent with existing source-reference contracts.
- Connect OCR span -> OCR line/region -> rendered crop -> image occurrence/resource.
- Index OCR evidence and transformations for canonical provenance validation.
- Preserve provider/model/version/confidence and relevant rendering settings.
- Test end-to-end worker -> canonical emission -> archive write/reload -> completeness, plus identity mutations.

### PIR-07 — Glyph fidelity
- Make unresolved/lossy mapping status visible to completeness.
- Do not treat reference resolution as proof of semantic recovery.
- Define accepted mapping classes and ensure unresolved glyph loss blocks certification.
- Test unknown PUA, symbol fonts, Pi-font mappings, and lossy transformations.

### PIR-08 — OCR empty result
- Separate verified non-text region from OCR provider returning empty output.
- Correct contradictory \`ocr_only\` classification when OCR text is empty.
- Empty/unclassified required regions remain unresolved.
- Test blank decorative images and scanned text missed by OCR.

### PIR-09 — Resource safety
- Inventory each \`ExtractionLimits\` field and the actual admission boundary.
- Do not claim provider-internal PyMuPDF materialization is controlled unless demonstrated.
- Move application-controlled limits before expensive work where possible.
- Add OCR pixel/byte bounds before Pixmap allocation.
- Use provider-call/allocation spies to prove refusal occurs before protected work.
- Test below/exact/over and persist structured refusal evidence.

### PIR-10 — Archive lifecycle
- Refactor the attach/assembly flow so extraction archive and terminal completeness evidence do not depend on non-empty canonical units.
- Preserve invalid-node failures even if all nodes are rejected.
- Add blank, image-only, OCR-empty, all-invalid-node, and zero-page cases.
- Avoid duplicate PDF capture; reuse immutable evidence.

### PIR-11 — Effective configuration
- Persist effective limits, provider/engine and OCR model identities/digests where available, render/confidence policy, table strategy identity, and algorithm versions.
- Ensure behavior-affecting config participates in manifest identity.
- Never store secrets, absolute local paths, or machine-specific transient values.

### PIR-12 — Supported PDF matrix
- Inspect existing supported/unsupported statements before adding claims.
- Create explicit fixture and disposition rows for malformed, encrypted, tagged, signed, page-label, XFA/widget, unusual color-space/transparency, embedded-file, and large-object-graph PDFs.
- Unsupported scope must remain non-success and cannot be silently omitted from completeness.

### PIR-13 — Current-head qualification
- Run exact current-head focused and tiered test selections.
- Keep fast, all-non-server/slow, and server populations distinct.
- Preserve approved residual failure IDs and compare only under documented baseline population rules.
- Record exact node IDs, raw output hashes, command, environment, collection/execution counts, and exit status.
- Empty GitHub status results are “no status records,” never a pass.

## 6. Architecture constraints

- Extend existing models and boundaries; do not create duplicate evidence, OCR, table-topology, or completeness modules.
- Keep native capture, semantic projection, and canonical persistence responsibilities separate.
- Do not alter the owner-approved table acceptance policy or unsupported nested/cross-page/shaded/scanned scope.
- Do not add Docling, PyMuPDF Layout, new OCR dependencies, or other dependencies without explicit approval.
- Do not introduce migrations or persisted schema changes without approval.
- Preserve deterministic IDs, canonical serialization, archive content addressing, and existing source identity semantics.
- Avoid mutable page-object caches as the only transport for observations/evidence.

## 7. Required deliverables

For each authorized gate, produce:

1. Updated source and focused tests.
2. A concise implementation report listing files changed and design choices.
3. A finding-by-finding disposition table: fixed, partially fixed, not reproduced, deferred, or blocked.
4. Exact test commands and results, including exact failure node IDs.
5. Real-PDF integration evidence for production seams; synthetic model tests alone are insufficient.
6. Archive write/reload and mutation-test evidence.
7. Updated design/review/validation documents under \`docs/chatgpt/\`.
8. Updated \`docs/learning_platform_Arch_Eng_Recommendations.md\` and \`docs/chatgpt/ideas/ledger.md\` with accurate status and evidence.
9. Explicit residual risk and owner decisions required.

## 8. Prohibited shortcuts

- No blanket exception swallowing or converting failures to absent.
- No assigning missing source atoms to ordinary flow by default.
- No count-only “pass” where identity or mapping is required.
- No success status for empty OCR without independent non-text evidence.
- No choosing the first image/xref when matching is ambiguous.
- No treating unresolved glyph removal as a successful transformation.
- No resource limit checked only after the expensive allocation while still claiming admission protection.
- No early return that discards extraction evidence when canonical units are empty.
- No fixture expectation edits to hide source defects.
- No broad refactor or unrelated cleanup.

## 9. Completion criteria

A gate is complete only when its exact acceptance criteria are demonstrated by tests at the production seam, the archive round-trip preserves the evidence, the completeness report consumes all failure/disposition records, and the corresponding documentation/ledgers agree.

After each gate, stop and report:
- exact HEAD and working-tree state;
- files changed;
- finding IDs closed/open;
- focused and regression test results;
- residual risks;
- next gate recommendation.

Wait for explicit owner authorization before moving to the next gate. Do not commit or push without separate explicit approval.

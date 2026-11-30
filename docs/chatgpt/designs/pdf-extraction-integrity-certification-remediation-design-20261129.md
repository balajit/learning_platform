# PDF Extraction Integrity Certification Remediation Design

**Status:** Proposed design; requires owner approval before implementation  
**Review baseline:** \`b27e78c4f8a4933601b88e9bf4de6e48d0265acd\`  
**Review:** \`docs/chatgpt/reviews/pdf-extraction-integrity-post-implementation-review-20261129.md\`

## 1. Purpose

Close the post-implementation integrity findings PIR-01 through PIR-13 without replacing the existing document pipeline, creating parallel extraction models, weakening fail-closed table/OCR behavior, or changing accepted historical qualification results.

The existing immutable native evidence remains the source evidence boundary. The mutable layout and canonical learning-document projection remain downstream representations. This design strengthens the contracts that reconcile those representations and ensures that every required failure participates in the final certification decision.

This document is a design proposal, not authorization to change production code, tests, schemas, dependencies, or commit/push.

## 2. Design principles and invariants

### I-01 — Evidence and projection are distinct

Native PDF evidence is immutable and authoritative for what the provider observed. Normalized layout and canonical nodes are projections. A projection must never silently replace or redefine the source evidence.

### I-02 — Every source atom receives an evidence-backed disposition

Every atom in the authoritative source inventory must have exactly one final disposition:
- represented by a concrete canonical/layout target;
- represented through an explicit, validated parent/child or one-to-many/many-to-one mapping;
- intentionally excluded by a named policy and supported evidence;
- unsupported with an explicit non-success outcome;
- unresolved because evidence is ambiguous or incomplete; or
- extraction failure.

No generic ordinary-flow assignment may be manufactured solely because an atom was not referenced by a canonical node.

### I-03 — Certification consumes reconciliation, not availability

A successful census invocation is not a successful census reconciliation. Certification requires validated source-to-archive, archive-to-layout, and layout-to-canonical dispositions. Count-only comparisons are allowed only where identity mapping is unavailable and the comparison semantics are documented.

### I-04 — Item failures are first-class failures

An item-level failure (table cell, image resource/occurrence, OCR region, text mapping, archive asset, or canonical node) must enter the completeness result. An accounting row with outcome=failed is not sufficient unless the certification derivation consumes it.

### I-05 — Unknown is not absent; empty is not success

Unsupported, unavailable, failed, unresolved, intentionally excluded, and observed-absent are distinct states. A provider returning an empty result does not prove that the source contains no relevant content.

### I-06 — Limits protect work at explicit boundaries

Every configured resource limit has a declared admission boundary, unit, scope (document/page/part/region), enforcement owner, and refusal behavior. Post-materialization diagnostics must not be described as hard admission controls.

### I-07 — Every canonical transformation is traceable

Every canonical text span, including OCR-derived text and recovered glyphs, must resolve to immutable evidence and transformation records. A valid source reference does not by itself prove semantic fidelity.

### I-08 — Every processed source gets a terminal extraction result

Archive creation and extraction/completeness persistence must not depend on successful canonical learning-unit construction. Zero canonical nodes is a valid terminal outcome that still requires durable evidence and a reason.

### I-09 — Deterministic replay requires effective configuration

The archive manifest must identify the effective extraction/reconstruction configuration that can affect behavior, including limits, strategies, algorithms, provider/model identities and versions, and relevant policy values. Secrets and machine-specific paths must not be stored.

### I-10 — Preserve approved scope and historical evidence

Do not promote nested/cross-page/shaded/scanned table cases or mixed native/OCR subregions to success without separate evidence and approval. Do not rewrite historical reports, approved baseline failure sets, or package dispositions.

## 3. Target flow

\`\`\`text
PDF source bytes
  |
  +--> source digest + bounded document admission
  |
  +--> PyMuPDF document capture
  |      |
  |      +--> page/document facets + immutable native evidence
  |      +--> typed per-element failures/coverage
  |      +--> content-addressed binary assets
  |
  +--> immutable extraction archive + effective configuration manifest
  |
  +--> native census
  |
  +--> source atom inventory
  |
  +--> existing segmentation / detection / resolution / verification
  |      |
  |      +--> native and OCR source-backed layout spans
  |      +--> table topology and source ownership
  |
  +--> canonical emission (may legitimately emit zero nodes)
  |
  +--> explicit source-to-layout-to-canonical reconciliation
  |
  +--> completeness report
         |
         +--> extraction status
         +--> projection status
         +--> certification status
         +--> per-page and per-atom accounting
         +--> unresolved / unsupported / excluded / failed details
\`\`\`

The archive and terminal extraction result must be created before or independently of the branch that returns when no canonical units can be built. Do not introduce a second extraction pass merely to produce the archive; reuse the existing captured evidence wherever available.

## 4. Proposed contract model

Reuse the existing \`DocumentExtraction\`, \`PageExtraction\`, \`SourceReference\`, \`ExtractionCoverage\`, \`ExtractionFailure\`, \`OcrRegionOutcome\`, \`ExtractionArchive\`, \`DocumentSourceAtom\`, \`FlowAssignment\`, and \`CompletenessReport\` contracts where possible.

Do not create duplicate models with overlapping ownership.

The reconciler should expose a deterministic result with:
- authoritative inventory identity and scope;
- one disposition per source atom;
- representation type and target identity;
- zero or more explicit mapping edges;
- evidence references supporting each edge;
- policy identifier/version for exclusions;
- status and typed finding codes;
- reconciliation version and deterministic digest.

The exact Pydantic/dataclass shape is an implementation detail to be resolved after inspecting current models. Preserve the current schema/version policy and do not introduce migrations without owner approval.

### 4.1 Source atom hierarchy

Define the inventory's atom semantics. The current inventory recursively walks native models and can include both aggregate and child objects. This creates legitimate overlap (e.g., a text block, its line, its span, its character, and a word representation). The validator must distinguish:
- independently required source atoms;
- child evidence represented by a parent projection;
- alternate views of the same source content (e.g., words vs spans);
- resource declarations versus page occurrences;
- table physical observations versus logical cells.

Do not use raw count equality to reconcile semantically different inventories.

### 4.2 Disposition validation

For each atom:
1. exactly one final disposition exists;
2. the target exists in the relevant immutable layout/canonical inventory when represented;
3. every mapping reference resolves to the same document and source page/scope;
4. mapping cardinality and direction are permitted by the typed mapping contract;
5. duplicate assignment IDs, duplicate final dispositions, foreign references, unknown atoms, orphan targets, and missing targets are rejected;
6. ordinary flow is supported by an actual retained source-backed layout object;
7. unsupported, unresolved, excluded, and failed outcomes remain non-success for certification when they concern required content.

Provisional table ownership assignments are not final document dispositions. The final document-level flow must be derived after canonical emission and validated against the complete source universe.

## 5. Certification predicate

Certification is allowed only when all required conditions hold:

1. source PDF identity and source digest are available and consistent with the archive manifest;
2. archive evidence digest and every referenced asset digest/size/path are valid;
3. all required document/page capture facets have a successful or explicitly absent outcome;
4. the native census was collected and reconciled with captured evidence under documented category semantics;
5. every required source atom has exactly one evidence-backed final disposition;
6. every canonical source reference and transformation reference resolves to the same document/page and the correct evidence type;
7. all required item-level failures have been promoted to the report's failed/unresolved collections;
8. required table cells, image resources/occurrences, OCR regions, and text mappings have non-success outcomes surfaced to certification;
9. there are no unexplained source/archive/layout/canonical discrepancies;
10. no resource refusal, unsupported required content, or unresolved ambiguity is represented as complete;
11. extraction and projection statuses are both COMPLETE under their own definitions.

\`COMPLETE_WITH_WARNINGS\` is not \`CERTIFIED\` unless a specific warning class is explicitly non-blocking by policy and the policy is versioned. Do not silently equate observed-absent with failed or unsupported with successful.

## 6. Finding-specific design requirements

### PIR-01 — Native census reconciliation

Define a mapping table for comparable census/archive/layout/canonical categories. Add discrepancy records with expected, observed, difference, category, page, identity evidence, and disposition. The certification predicate must consume the reconciliation result.

### PIR-02 — Source flow

Remove the synthetic ordinary-flow fallback for unowned atoms. Build ordinary-flow assignments from actual retained source-backed layout lines/blocks and canonical targets. Explicitly map children/alternate views to parent representations. Unmapped atoms remain unresolved/failed.

### PIR-03 — Table cells

A table candidate being observed does not mean its text was extracted. Propagate table extraction exceptions, malformed grids, missing required cell text, and cell-level failures into page coverage and completeness. Keep legitimate empty cells distinct from failed extraction.

### PIR-04 — Image occurrences

Validate occurrence-to-resource links and placement geometry. Any required occurrence with extraction_failure, missing resource, or missing/invalid placement gets a typed non-success disposition. Do not count all captured occurrences as represented unconditionally.

### PIR-05 — OCR source image identity

Resolve a figure/crop to the captured image occurrence using geometry and source observation identity, then to the image resource and digest. If multiple matches exist, preserve ambiguity. Never choose the first xref as a fallback.

### PIR-06 — OCR source lineage

Define stable OCR region and recognized-line/token identities. Link OCR spans to the region, image occurrence/resource, rendered crop parameters, provider/model, confidence, and transformation records. Include OCR evidence in reference indexing and archive validation. Preserve native-vs-OCR detector identity.

### PIR-07 — Glyph mapping fidelity

Completeness must inspect mapping status and transformation semantics. Distinguish lossless direct/known mappings from heuristic recovery and unresolved/lossy deletion. Define which statuses are acceptable by policy; unresolved source glyphs block certification.

### PIR-08 — Empty OCR

Distinguish a verified non-text region from a provider's empty recognition result. An empty provider response is not proof of no text. It remains unresolved unless independently classified as non-text by an approved evidence contract. Correct contradictory reconciliation labels.

### PIR-09 — Resource admission

For each limit, document:
- configured field and unit;
- scope (document, page-part, page, table, OCR region);
- earliest enforceable boundary;
- provider-internal work that cannot be bounded by the wrapper;
- refusal result and persisted evidence;
- exact-limit and over-limit behavior.

Add OCR max pixels/render bytes before Pixmap allocation. Preserve the owner decision that max_pages is a per-part bound and all document parts are processed. Do not silently refuse an entire document because it exceeds one part's page limit.

### PIR-10 — Zero-node archive lifecycle

Separate native archive/terminal extraction persistence from learning-unit assembly. When no canonical nodes exist, persist archive, page outcomes, completeness, and a typed no-content/failed-projection reason. Preserve invalid-node failures. Return a typed terminal result or otherwise ensure the existing caller can distinguish all outcomes.

### PIR-11 — Effective configuration

Persist normalized effective limits, provider/engine versions, OCR model identity and digest where available, render/confidence policy, table strategy fingerprints, normalization/reconstruction versions, and relevant runtime versions. Avoid secrets, absolute machine paths, and nondeterministic values. Ensure behavior-affecting configuration participates in manifest identity.

### PIR-12 — PDF support matrix

Define supported/unsupported/unqualified classes for malformed/truncated, encrypted, tagged/structured, signed, page-label, XFA/widget, unusual color-space/transparency, embedded-file, and adversarial object-graph PDFs. Keep non-success explicit until each capability is designed and tested.

### PIR-13 — Qualification

Run tests on the exact implementation HEAD, not only historical pre-commit revisions. Preserve the approved baseline failures and tier distinctions. Produce exact node-ID manifests and raw output hashes. No claim of CI success may be based on an empty GitHub status response.

## 7. Remediation sequencing

| Gate | Findings | Exit condition |
|---|---|---|
| A — Certification soundness | PIR-01–04, PIR-07, PIR-08 | Inventory, source flow, item failures, glyph fidelity, and OCR-empty behavior cannot yield false certification. |
| B — OCR provenance | PIR-05–06 | OCR crop, image occurrence, OCR evidence, canonical span, and archive references resolve end to end. |
| C — Resource/lifecycle | PIR-09–10 | Hard limits protect enforceable work; zero-node inputs still produce durable terminal evidence. |
| D — Reproducibility/scope | PIR-11–12 | Effective configuration and explicit supported-PDF matrix are recorded. |
| E — Current-head qualification | PIR-13 | Exact current-head test tiers and manifests are recorded and compared with approved baseline rules. |

Gate A precedes new feature expansion. Gate B can proceed after the source evidence contracts are stable. Gate C must preserve existing page-part and table-provider boundary decisions. Gate E runs after implementation packages, without rewriting historical qualification artifacts.

## 8. Required adversarial test matrix

At minimum, add deterministic tests for:

- Census count and identity mutation independently of archive evidence.
- Source line/span/node deletion between capture and emission.
- Duplicate, foreign, orphan, and synthetic target assignments.
- Table.extract exception; malformed/short grid; geometry-only cell; legitimate empty cell.
- Image occurrence with missing resource, empty placement, invalid bbox, repeated xref, multiple placements, inline image.
- Two distinct page images with OCR on both; ambiguous overlapping image regions.
- OCR output empty, OCR exception, low confidence, multi-line result, mixed native/image region.
- OCR region/reference/transformation mutation after archive creation.
- Unknown PUA glyph loss and heuristic mapping in canonical spans.
- Text/image/drawing/table resource limits below, exact, and over threshold with spies at the earliest enforceable boundary.
- Very large OCR crop rejected before pixmap/render allocation.
- Blank, image-only, OCR-empty, all-invalid-node, and zero-page input archive lifecycle.
- Manifest identity changes when effective behavior configuration changes.
- Malformed, encrypted, tagged, signed, page-label, form/widget, and unusual color-space fixtures, with explicit non-success outcomes where unsupported.

Every test must identify the production seam exercised. Synthetic contract tests are necessary but do not replace real PyMuPDF PDF fixtures and production-path integration.

## 9. Non-goals and constraints

- No Docling adoption or provider replacement.
- No duplicate extraction/evidence/topology model family.
- No schema migration or persisted contract change without owner approval.
- No broad table algorithm rewrite or unsupported table-class promotion.
- No relaxing strict validators, assertions, fixture expectations, or accepted fail-closed semantics to obtain green tests.
- No change to approved baseline failure interpretations.
- No claim that provider-internal PyMuPDF materialization is bounded by application-level limits unless measured and demonstrated.
- No source implementation, test changes, commit, or push authorized by this design alone.

## 10. Definition of done

The remediation is complete only when:
- every PIR finding has a code-level correction or explicit owner-approved non-goal disposition;
- tests prove each acceptance condition at the actual production seam;
- archive reload preserves all evidence and dispositions;
- completeness/certification mutations fail closed;
- current-head test evidence is reproducible and tier-labelled;
- documentation, recommendations ledger, and idea ledger agree on statuses;
- no historical report is rewritten to imply a test was run on a later commit.

## 11. Gate F post-gate residual dispositions

Gate F preserves the native/OCR lifecycle boundary: the native runner invokes `detect_page()` with no OCR provider, completes native capture/structure/verification/archive/completeness, and does not await downstream OCR. OCR is deferred until native PDF processing is complete; it is a downstream stage and must not be required for native extraction certification, native archive completion, or native canonical output. Gate F corrections strengthen census completeness, table failure classification, heuristic recovery semantics, enforceable resource boundaries, and source-flow referential integrity without moving OCR into the native path. Any later OCR-derived canonical enrichment must be represented as a separate, explicitly linked downstream result and must not silently mutate or overwrite the native canonical record.

F4 remains explicitly bounded where provider APIs materialize text/drawing collections before wrapper-level count checks. Gate F does not claim control over provider-internal allocation that the API does not expose.

### Gate F execution evidence interpretation

Most individual Gate F checks were executed serially. xdist was used only for final aggregate verification at the owner's request. Serial execution is the primary evidence for individual gate qualification; final xdist results are supplementary. Matching aggregate pass/skip/failure totals do not establish per-test equivalence. Do not rerun verified populations solely to resolve a documentation discrepancy; use the verified test reports as the source of truth and add targeted tests only for specific uncovered acceptance cases.

### Owner-directed F4 resource policy

Resource protection must not discard student-usable document content. When a page exceeds the configured drawing budget, processing partitions the page into deterministic spatial subpages. Each subpage retains the original PDF page identity, partition identity, spatial bounds, source references, and ordering needed to merge canonical output without duplication or loss.

Derived-table content-size controls are not refusal limits. `max_table_cells`, `max_table_rows`, and `max_table_columns` must not reject or truncate derived tables. Algorithmic watchdogs (`max_table_reconstruction_iterations` and `max_table_pairwise_comparisons`) remain protective controls; exhaustion produces explicit degraded/unresolved evidence and cannot be reported as complete.

Gate F implements the application-level portion of this policy through `PageSpatialPartition` records and removal of derived-table content-size refusal checks. Provider-level drawing enumeration remains an explicit limitation because the installed PyMuPDF API exposes no clipped/budgeted `get_drawings()` call.

The owner approved this PyMuPDF provider-materialization limitation as an explicit platform exception. The exception does not permit content loss, silent truncation, or false completeness; retained evidence, spatial partition metadata, and explicit watchdog outcomes remain mandatory.

# 27 — Pipeline V1 P4 Stage 4_M.1 Source and Neutral Evidence Qualification

**Branch:** `feat/dev_canonical_model_impl_p4`  
**Kickoff date:** 2026-12-15  
**Baseline commit before kickoff:** `2e669a4812d472eb3e610e1544f988142615cf22`  
**Kickoff documentation commit:** `72a0edc8daaee391054337a734de6e7848bf0440`  
**Status:** **M.1 is closed for the bounded source and neutral-evidence qualification scope recorded in §42.** M1-A primary source-atom ownership/disposition is adjudicated for all seven fixtures in §40: 23,328 atoms, 22,631 assigned to declared outcomes, 97 ambiguous, 600 excluded, and zero unresolved; the original diagnostic and capture archives remain immutable and the compact mapping is a SHA-256-pinned overlay. This closes primary ownership accounting, not downstream transcription, cell topology, chart inventory, or semantic interpretation. M1-B's nested neutral script hierarchy and bounded SD-05 raised-unit false-positive correction are complete for the agreed English-only scope; the owner's final regression is confirmed in §35 and the worker/evidence regression passed in Run #1085. The `0.5` neutral measurement/baseline-reference qualification is explicitly deferred by agreement, remains unqualified, and is not an M.1 exit blocker. Chinese or other-language support, native vertical-writing support, and bidi/multilingual qualification are out of scope; rotated English remains in scope. M1-C is closed for its bounded Phase 1 source-neutral geometry/paint-evidence contract in §36, without pixel-level visibility/occlusion, compositing, or arbitrary-PDF completeness claims. M1-D is closed: retain `pymupdf-native` v6, with synthetic v4/v5 compatibility and pre-v6 abstention coverage, and no profile v7. The final agreed M1-A/B/C replay and all push-enabled CI jobs passed at `a0121f53aa82dd765b096f2d1fbd825223e29959` (Run #1085; §41). **This is closure of M.1's source/neutral-evidence slice only; it does not close Stage 4_M notation reconstruction, downstream table/chart/equation/chemistry work, rendering, or Stage 4_T certification.**

## 1. Executive disposition

M.0 is closed under [Part 26](26-pipeline-v1-p4-stage-4m-m0-qualification-progress.md). M.1 starts the next delivery slice from [Part 24 §7 and §22](24-pipeline-v1-p4-stage-4m-mathematical-scientific-notation-design.md).

M.1 qualifies source and neutral geometric evidence. Its exit is deliberately narrower than notation recognition:

> Position and geometry are reproducible neutral facts; no exponent, fraction, radical or semantic role is asserted in this slice.

This work must reuse the sealed P1 archive, P2 source index/resolver, existing notation evidence modules and SD-18 page-layout map. It must not reopen PDFs, create a second extraction stream, mutate canonical ownership, or add semantic labels to neutral evidence.

## 2. Current-state assessment

### 2.1 Existing implementation

| Component | Verified current responsibility | M.1 treatment |
|---|---|---|
| `capture/pymupdf/profile.py` | Versioned `pymupdf-native` profile v6, runtime versions, declared API calls and required/optional/unsupported facets | Final M1-D decision retains v6; qualify actual per-page facet outcomes |
| `capture/pymupdf/page_capture.py` | RAWDICT text, span/line metadata, page boxes/rotation, extended drawings, layered bbox log, images and optional text trace | Preserve provider evidence, exact facet status and missing-evidence distinctions |
| `capture/contracts.py` | Immutable profile/runtime/page/facet result contracts | Reuse; avoid a second capability schema unless a demonstrated gap requires it |
| `inventory/source_observation_index.py` | Archive-backed source identities, evidence locations, reverse resolution and facet coverage | Preserve exact P2 parent identities and nested paths |
| `specialists/notation_evidence.py` | Deterministic page-scoped `PageSpatialMap` over reconciled P1/P2 observations | Extend only to close demonstrated neutral-evidence gaps |
| `specialists/notation_relationships.py` | Owner attribution/scope, line-direction projection, script-position measurements and geometric relationship candidates | Qualify SD-06 and neutral SD-07 behavior; no semantic role |
| `specialists/page_layout.py` | Deterministic page-layout map, region/column hypotheses, traversal, relationships and accounting | Consume exact SD-18 inventory/context; do not build another page map |

### 2.2 Verified current limitations

- Capture profile v6 records page rectangle, MediaBox, CropBox, rotation and text coordinate-space labels, but does not capture the complete PDF/MuPDF/page-rotation/derotation transformation chain.
- `PageFrameEvidence.transform_chain_status` is explicitly `not_captured`.
- Drawing capture uses `Page.get_drawings(extended=True)` and preserves clip/group context records. The separate C4 association is limited to exact vector-path paint-sequence matches; it does not establish clipping effects, visibility or pixel compositing.
- Text trace and bbox-log are optional facets. Their availability and status vary by page.
- RAWDICT characters and drawing path components are nested within parent P2 source observations. They are not independent P1 SourceAddresses.
- Text trace and RAWDICT have different grouping/cardinality. Correlation by list index is invalid.
- TextPage superscript flags are span-level evidence. Text-trace flags are not the same flag set. No general native subscript classifier exists.
- SD-18/page-layout and C1/C2 geometry are qualified only for the bounded Phase 1 contracts in §36; row hypotheses and local geometry candidates are not semantic table/equation structures.
- The qualified C1/C2 relation families are bounded local/page-relative geometry evidence, not an exhaustive SD-07 relation inventory or semantic structure graph.
- The seven real-PDF fixtures have the visual-review and primary source-atom disposition record in §§34 and 40. Downstream transcription, exact cell topology and semantic interpretation remain outside M1-A.

## 3. Workstream tracking

| ID | Workstream | Status | Evidence still required |
|---|---|---|---|
| M1-A | P1/P2 source-facet qualification | **Primary source-atom ownership/disposition adjudicated for all seven fixtures in §40: 23,328 atoms accounted for, zero unresolved, with exact P2 provenance retained through the diagnostic-pinned compact overlay.** | Downstream transcription, exact cell topology/atom-to-cell mapping, periodic-chart inventory/topology, chemistry/equation interpretation and other semantic outputs remain with their owning specialists; do not reopen primary ownership or optimize rectangle boundaries absent a concrete defect |
| M1-B | SD-06 neutral script-position and nested-script candidate qualification | **Nested neutral script hierarchy and SD-05 raised-unit false-positive correction implemented; owner reports the final regression was run. The `0.5` measurement/baseline-reference qualification is deferred by agreement, not active work. Current support scope is English-only; no Chinese/other-language, native vertical-writing, or bidi support is claimed. Rotated English remains in scope.** | Preserve the deferred measurement decision as an explicit follow-up outside the current scope; retain the current regression record without inventing an exact command, count, or tested SHA not supplied by the owner |
| M1-C | SD-07 Phase 1 neutral geometry qualification | **Closed for the bounded Phase 1 contract by §36; no pixel-level visibility/occlusion or arbitrary-PDF completeness claim** | Reopen only for a concrete defect against the qualified contract or an explicit scope expansion |
| M1-D | P1 profile gap decision and final replay | **Closed at §41:** no extension; retain `pymupdf-native` v6. Focused compatibility and final M1-A/B/C replay passed at `a0121f53`; all push-enabled CI jobs passed. | Reopen only for a concrete v6 evidence gap under §39.3 or a regression against the qualified M1-A/B/C contracts; preserve M1-B's deferred `0.5` qualification and M1-C's bounded non-claims |

“Baseline inspected” is not a passing qualification status.

## 4. Candidate source corpus

Use the candidate PDFs named in Part 24 §9.2:

- `e_equations.pdf` — equation/prose boundaries and display-layout controls.
- `chem_p12.pdf` — chemistry notation; first visually identify the relevant regions.
- `t_quantities.pdf` — quantity/unit notation and superscripted-unit negative controls.
- `bigler_p314.pdf` — framed-panel and table-rule/underline/fraction-bar negative controls.
- `t_periodic.pdf` — locally rotated/discontiguous chart content and graphic ownership controls.
- `a2_p09.pdf` and `a2_p19.pdf` — table-bearing pages for cell-owner evidence, without treating native table candidates as cell truth.

The original PDF bytes remain authoritative. Descriptive transcriptions and previous table adjudications are discovery aids, not automatic geometry oracles. A qualification manifest must compute SHA-256 from the fixture bytes; Git object IDs are not file SHA-256 values.

Controlled/generated PDFs should supply exact rotated-text, vertical-writing, bidirectional, mixed-font and missing-evidence cases when the real corpus does not provide independently adjudicated examples.

## 5. Acceptance strategy

### 5.1 P1/P2 source facts

For each selected page, record:

- source-file SHA-256 and physical page number;
- capture profile ID/version and Python/PyMuPDF/MuPDF versions;
- P1 page outcome and per-facet status;
- P2 source-index digest and archive identity;
- observation kind, exact P2 identity key, archive evidence location and nested path;
- original text, origin, bbox, coordinate-space label, source order and available style/direction/wmode facts;
- drawing/image payload facts and the actual API/capture options used;
- texttrace/bboxlog availability, record counts and explicit limitations.

Do not assert a facet is absent when it was unavailable, unsupported, failed or not checked. Keep these dispositions distinct.

### 5.2 SD-06 neutral script position

Validate the local writing-direction basis and normal using captured line direction/wmode. Preserve original geometry and record derived projections separately.

Keep these observations distinct:
1. native TextPage span superscript flag;
2. measured raised/lowered position;
3. candidate attachment to a source-backed base/group;
4. semantic role, which M.1 does not emit.

The test matrix must include horizontal, rotated text, vertical writing, mixed font/size, bidirectional ordering, multi-character bases, ambiguous attachment, native superscript footnote/ordinal negatives and missing/contradictory baseline/direction. If progression cannot be established, preserve the source geometry and abstain.

### 5.3 SD-07 Phase 1 neutral geometry

Build/qualify the page-wide inventory and neutral relationship evidence over the existing P1/P2 observations. Retain source identity, modality, raw content, coordinate frame, geometry, direction/wmode, style, provider grouping and paint facts where captured.

Required relationship evidence includes source sequence, writing-direction adjacency, above/below, overlap/intersection, alignment, enclosure/containment and candidate LOS/non-LOS relationships where supported by the actual inputs. Retain intervening observations and occlusion evidence. LOS is neither mandatory nor proof of attachment.

Neutral phase output must not label fraction bars, radicals, vector accents, delimiters, matrices, equations, chemical structures or other mathematical roles. Candidate-bound structure reconstruction belongs to the later SD-07 phase and later M.1/M.2 boundaries as specified by Part 24.

### 5.4 Determinism and source accounting

- Same archive, P2 index, profile and producer/rule versions must reproduce stable map/graph identities and measurements.
- Every source-derived observation retains an exact P2 locator; nested observations retain parent identity plus nested path.
- Source inventory is not consumed, rewritten or reassigned by neutral evidence construction.
- Page identity and established canonical owner boundaries are hard scope. Region/column hypotheses are spatial context, not semantic partitions.
- Work/relationship limits must be explicit. No silent truncation or partial graph presented as complete.

## 6. Principal engineering risks and decisions

| Risk | Decision |
|---|---|
| Treating geometry as mathematical meaning | Keep neutral measurement and semantic interpretation in separate producers/contracts |
| Mixing coordinate frames | Compare only declared compatible frames; preserve original coordinates and abstain when transform evidence is missing |
| Joining RAWDICT/texttrace by index | Prohibited; retain independent source identities and only use documented correspondence |
| Overstating drawing visibility | Current non-extended drawing capture does not qualify full clip/group visibility |
| Premature threshold tuning | Do not start with distance/ratio thresholds or aggregate scores; collect annotated failure cases first |
| Unnecessary P1 profile change | Extend capture only after a named M.1 capability is demonstrably impossible with archived evidence; version and replay-test any extension |
| Turning candidate PDFs into golden oracles | Require independent visual adjudication of exact regions and source atoms before strict assertions |

## 7. Next execution steps

1. **M1-A visual/source-atom adjudication:** independently render all seven candidate PDFs and identify exact target regions/source atoms; retain whole-page capture results as provenance evidence, not as geometry oracles.
2. Add a targeted negative test proving texttrace records and RAWDICT characters are not correlated by collection index; preserve their independent identity/cardinality.
3. Reconcile the generated-corpus archive/evidence identity expectation after the profile-v5 change through a reviewed deterministic regeneration, preserving strict identity checks.
4. Fix the stale layout-list test double to accept and assert `use_ocr=False`; rerun the focused P1 worker/layout-list/specialist suite.
5. Rerun the slow real-PDF smoke and full CI after the focused failures are resolved.
6. Extend SD-06 tests for rotated/vertical/bidirectional/mixed-font and missing-evidence behavior, keeping all outputs neutral.
7. Run the focused `test_notation_relationships.py` and `test_page_layout.py` specialist suites on the selected branch head; inspect warnings and generated-PDF evidence. C1/C2 implementation is now present, but remains unqualified until owner-run validation. C3/C4 paint/compositing capture and occlusion qualification remain open.
8. Decide on further P1 capture changes only from measured evidence gaps.

## 8. Exit status

**M.1 is closed for the bounded source and neutral-evidence qualification scope recorded in §42.** M1-A primary source-atom ownership/disposition is complete for the seven pinned fixtures (see §40), with downstream transcription, exact cell topology, periodic-chart inventory/topology and semantic interpretation explicitly left to their owning specialists. M1-B's nested neutral script hierarchy and bounded SD-05 raised-unit false-positive correction are complete for the current English-only scope (see §35); the `0.5` measurement/baseline-reference qualification is explicitly deferred by agreement and remains unqualified. Chinese/other-language, native vertical-writing and bidi/multilingual support remain out of scope, while rotated English remains in scope. M1-C is closed for its bounded Phase 1 source-neutral geometry/paint-evidence contract (see §36), without pixel-level visibility/occlusion, compositing or arbitrary-PDF completeness claims. M1-D's v6 no-change decision, compatibility tests, final M1-A/B/C replay and push-enabled CI are complete at §41. No parser, notation-family recognition, display-layout inference, renderer parity, owner composition, or Stage 4_T certification is qualified here.


## 9. Appendix update — detailed M.1 execution playbook

Part 24 now contains **§23, Appendix A — M.1 source and neutral evidence qualification playbook**. It expands the kickoff assessment into the detailed execution contract for M1-A through M1-D:

- M1-A: per-fixture/page/facet capture ledger, archive reload, P2 top-level and nested locator verification, and explicit facet dispositions.
- M1-B: independent SD-06 position evidence for horizontal, rotated, vertical, mixed-font, bidirectional and multi-character-base cases, with semantic-role abstention.
- M1-C: SD-07 Phase 1 neutral inventory/relationship completeness, compatible-frame geometry, LOS/non-LOS, occlusion, SD-18 integration, accounting and deterministic replay.
- M1-D: evidence-based P1 profile decision, profile versioning/backward compatibility if needed, archive/P2/downstream replay and final CI.

The appendix also defines the dependency-aware execution order, expected artifacts, acceptance criteria, cross-cutting test discipline and M.1 closure checklist. This is a documentation refinement only: **M.1 implementation and qualification remain unclaimed and open.**


## 10. M1-A execution update — 2026-12-15

### 10.1 Disposition and evidence boundary

M1-A's capture/provenance sub-milestone is **qualified**; overall M1-A remains **partially complete**. The fixture-byte inventory and relevant P1/P2 paths have been inspected, and the required end-to-end proof for this sub-milestone—normal P1 capture, sealed archive reload, P2 index construction, top-level and nested resolution, per-page facet outcomes and deterministic replay—passed for all seven candidate fixtures in CI Run #779. Exact visual-region/source-atom adjudication and a dedicated positional-join negative control remain open.

This distinction is intentional. A fixture hash and a profile declaration establish input identity and declared capability; neither proves that a particular page was captured, that a facet was preserved, or that an archived observation resolves through P2.

### 10.2 Candidate fixture/page inventory

The following seven files are the candidate corpus named by Part 24 §9.2. The byte lengths and SHA-256 values below identify the repository fixture bytes, not Git blob/object IDs. Each candidate PDF has one physical PDF page, so the candidate physical page is page 1 in every case. The filename suffixes in `chem_p12` and `bigler_p314` refer to source-document page labels, not physical page numbers in these one-page fixture PDFs.

| Fixture | Bytes | SHA-256 | Physical page(s) | Candidate evidence purpose | Exact region adjudication |
|---|---:|---|---:|---|---|
| `e_equations.pdf` | 366,753 | `780f457a53fc6fad960002f33cd1cf4742cbfa6ec8ffdbdfcdaaf86ad84409a7` | 1 | Equation/prose boundaries and display-layout controls | Pending visual selection |
| `chem_p12.pdf` | 311,854 | `24700179f5a8697015399ca20d06fb38f97ee5395c89abdb64d4b52cf08da0d1` | 1 | Chemistry notation | Pending visual selection |
| `t_quantities.pdf` | 436,824 | `e42e4a0d4dc8a13a471225c92d148725b666de2a6e81d6bfc6d7b127d56f8767` | 1 | Quantity/unit notation and superscripted-unit negative controls | Pending visual selection |
| `bigler_p314.pdf` | 384,719 | `7ecf2699a73d859799af1feb4e1cfbe43bcfc18227a59d131726367f11f85e43` | 1 | Framed panels; table-rule, underline and fraction-bar negative controls | Pending visual selection |
| `t_periodic.pdf` | 260,384 | `dfd48fcd06cf7488669cf64a7c7016834ceb11191e7190b7e9a8b607410b066d` | 1 | Locally rotated/discontiguous chart content and graphic-ownership controls | Pending visual selection |
| `a2_p09.pdf` | 438,277 | `2cf64007efb498af9ffb6d99022a352ff8c0edd9b435d079bbd8d45f95d54a11` | 1 | Table-bearing page and cell-owner evidence | Pending visual selection |
| `a2_p19.pdf` | 226,617 | `c4f232dd0c780a468e431a67594547e3408ef1cc5e8147158d605a6d791dcea4` | 1 | Table-bearing page and cell-owner evidence | Pending visual selection |

**Inventory result:** all seven fixture byte identities and physical page numbers are recorded. This is not yet the required M1-A fixture/page/facet ledger: no successful P1 archive identity, P2 index digest, page-facet count/status or nested locator has been recorded for these seven pages. The purpose labels above are candidate selection guidance from the design; they do not assert that a specific visual region has been inspected or adjudicated.

### 10.3 Verified P1 capture-profile contract

The inspected implementation is:

- `src/learning_platform/pipeline/v1/capture/pymupdf/profile.py`
- `src/learning_platform/pipeline/v1/capture/pymupdf/page_capture.py`
- `src/learning_platform/pipeline/v1/capture/contracts.py`

The profile factory now declares `profile_id="pymupdf-native"`, `profile_version="5"`, sequential execution, unsorted RAWDICT text capture, no normalization, and no TextPage reuse. Profile v5 also explicitly invokes `Document.to_chunks(use_ocr=False)` for layout-list metadata so that optional list extraction cannot start an implicit OCR pipeline. The required page facets are `geometry` and `text`. Optional facets are `layout_lists`, `metadata`, `navigation`, `page_labels`, `images`, `drawings`, `links`, `annotations`, `widgets`, `texttrace`, `bboxlog` and `tables`. OCR is explicitly unsupported.

The declared calls include page rectangle/MediaBox/CropBox/rotation, `Page.get_text("rawdict", sort=False)`, image resources and extraction, `Page.get_drawings()`, links, annotations, widgets, text trace, bbox log and table attempts. Drawing capture currently uses `Page.get_drawings()` without the extended clip/group hierarchy; no complete clipping, grouping or visibility claim is supported by that call.

The repository requires Python `>=3.13` and declares PyMuPDF `>=2.2,<2.3`; the lockfile pins PyMuPDF `2.2`. The inspected CI job used CPython `3.13.18`. A successful M1-A capture recorded Python `3.13.18`, PyMuPDF `2.2` and MuPDF `1.28.6` in `CaptureRuntime` (see §11).

### 10.4 Facet disposition semantics observed in the implementation

The implementation emits explicit `CapturedFacetOutcome` records rather than relying on empty collections alone. The following are code-path semantics, **not per-fixture observations**:

| Facet | Current capture behavior relevant to M1-A |
|---|---|
| Geometry | Observed when page frame facts are captured; required for page capture |
| Text | Observed when RAWDICT text blocks exist; checked absent when no text blocks exist; capture failure is explicit. If there is no native text but image evidence exists and OCR is out of scope, text is changed to unavailable rather than checked absent. |
| Images | Observed when image evidence is present; checked absent when no image resources are found; partial when resource/payload capture is incomplete or bounded; capture failure is explicit. |
| Drawings | Observed when drawings exist; checked absent when none exist; partial when the configured drawing limit is exceeded; capture failure is explicit. |
| Links, annotations, widgets | Observed or checked absent when the corresponding API returns; unsupported when the API is not callable; capture failure on exception. |
| Texttrace, bboxlog | Independent optional facets; observed or checked absent when callable; unsupported when unavailable as an API; capture failure on exception. Their grouping/cardinality is independent of RAWDICT. |
| Tables | Uses the table-attempt result/status, including partial and capture-failed outcomes; a zero table result is not evidence that no visual table exists. |
| OCR | Unsupported by the profile. |

The P2 coverage contract is profile-relative. A missing facet outcome is an integrity finding, not proof of absence. The progress ledger must preserve the distinction between observed, checked absent, partial, unavailable, unsupported, capture failed and not checked/not requested where those dispositions apply.

### 10.5 Verified P1/P2 execution path and existing harness

The existing normal-path sequence used by the integration harness is:

1. `capture_pdf_to_archive(...)`
2. `load_capture_archive(...)`
3. `build_source_observation_index(archive)`
4. `ArchiveToMapperAdapter().to_mapper_input(archive)`
5. `build_page_spatial_map(archive, source_index, page_number)`

The P2 implementation builds a canonical source-index digest, profile-relative facet coverage and archive evidence locations, and exposes a fail-closed resolver. RAWDICT characters and drawing path components are nested members of parent observations: a derived member must retain the parent P2 identity plus its exact nested path, not be assigned a fabricated independent P1 SourceAddress. Texttrace and bboxlog are separate collections with independent identity/cardinality; matching them to RAWDICT by list index is invalid.

The existing `tests/integration/test_notation_pdf_generator_e2e.py` exercises this normal path for the generated adversarial corpus and has a separate slow real-PDF smoke using `tests/unit/fixtures/pdfs/AP_Physics_1_Review2.pdf`. Its evidence ledger records archive identity, source-index SHA-256, P2 identity key, evidence location and nested path. It does **not** currently run the seven M1-A candidate PDFs as a per-fixture archive/reload/facet qualification suite. Existing unit coverage in `test_notation_evidence.py` and `test_notation_relationships.py` is not a substitute for that corpus ledger.

### 10.6 Historical CI failure and subsequent worker-lifecycle correction

The CI run associated with commit `28096330630b34d8d1a56a511950f63be2d9a1a3` is Run **#773**, run ID `49432715417`, on `feat/dev_canonical_model_impl_p4`. The job `Stage 4_M M.0 generator and evidence qualification` completed with **failure**:

- Generator unit tests and the JSON generation CLI/schema step passed.
- The generated-corpus P1/P2 integration step failed. Both pages in the generated two-page case were marked failed with `worker_exit_timeout: page worker published its result but did not exit`.
- The slow real-PDF capture smoke was skipped after the integration failure.
- The notation evidence/relationship unit-test step reported **13 failed, 52 passed**. The first spatial-map capture test also failed because capture returned a failed page; subsequent empty-page/index and single-spatial-page errors are downstream symptoms of those failed capture fixtures and should not yet be treated as independent neutral-geometry defects.
- The job emitted a FastMCP import warning and fell back to `MCPServer`; this is recorded as a warning, not established as the cause of the capture failure.

The worker-exit failure was subsequently addressed in commit `8f7e07215f0d92b7576d1e4778ad8b73cbdda7ec`: after flushing/fsyncing the result and atomically publishing its completion marker, the disposable page worker calls `os._exit(0)` rather than entering interpreter finalization that could wait on native/OCR thread pools. The layout-list capture now calls `Document.to_chunks(use_ocr=False)`, and the capture profile was bumped from v4 to v5. The M1-A test then passed. This establishes the behavior under the CI runtime; it does not by itself prove that all shutdown behavior is safe on every platform or process start method.

The original Run #773 did not produce a successful seven-fixture ledger. The subsequent Run #779 includes the explicit M1-A integration step and did produce the qualified ledger/artifact described in §11. The failed M.0 generated-corpus and unit-test steps in Run #779 are separate failures and do not negate the independently passing M1-A test.

Run #779 is the first CI run with the seven-fixture qualification step. Its M1-A step passed and published the artifact `notation-m1a-seven-fixture-source-facet-ledger` (artifact ID `16831987689`).
### 10.7 M1-A completion matrix

| M1-A requirement | Current result | Qualification status |
|---|---|---|
| Fixture byte SHA-256, byte length and physical page | Recorded for all seven candidates | Complete |
| Candidate purpose and exact region | Purpose recorded from Part 24; exact visual regions not yet adjudicated | Partial |
| Capture profile and declared facet contract | Profile v5 and facet declarations recorded in all 14 capture manifests | Complete for this corpus/profile |
| Exact Python/PyMuPDF/MuPDF runtime identity | Python 3.13.18, PyMuPDF 2.2, MuPDF 1.28.6 recorded in each capture runtime | Complete |
| P1 page outcome and per-facet status/counts | Captured outcomes and page-facet status/counts recorded for both deterministic runs of all seven candidates | Complete for this corpus/profile |
| Sealed archive identity and reload stability | 14 sealed archives (two captures per fixture) reloaded and verified; archive identities stable across each pair | Complete |
| P2 index digest and profile-relative facet coverage | P2 index digest and profile-relative coverage recorded for all 14 reloaded archives; no findings on captured pages | Complete |
| Top-level source observation resolution | Every P2 entry resolved; resolved-entry count equals entry count for both captures of every fixture | Complete |
| Nested RAWDICT character and drawing-component resolution | Nested paths resolved and value-checked; corpus contains 15,918 text-character and 7,239 drawing-component locators across the seven fixtures (per first capture) | Complete for captured nested evidence |
| Texttrace/bboxlog independent identity/cardinality | Independent record/character/event counts recorded for all fixtures; explicit negative positional-join regression still outstanding | Partial |
| Deterministic capture/reload replay | Both captures per fixture produced identical archive/manifest/evidence/P2/facet/replay identities | Complete |
| Evidence-gap list for M1-D | Remaining transform-chain, drawing clip/group hierarchy and any region-specific missing evidence are identified; final classification follows visual adjudication | Partial |

**M1-A exit decision:** the seven-fixture capture/archive-reload/P2-ledger sub-milestone has passed. Do not mark overall M1-A closed yet: exact visual-region/source-atom adjudication and the explicit negative positional-join regression remain outstanding. Profile v5 is now the recorded capture contract. No additional P1 profile extension is justified by the successful ledger alone; any further extension must answer a named evidence gap.

### 10.8 Related 18-page AP Physics exploration — discovery context, not M1-A fixture evidence

The uploaded exploration notes concern a separate source PDF, `tests/unit/fixtures/pdfs/AP_Physics_1_Review2.pdf`, with 18 physical pages. They are useful discovery context for later spatial/region qualification, but they are **not** observations from the seven one-page M1-A candidate PDFs and must not be mixed into their facet ledger.

The exploration reported these layout patterns:

| Pages | Discovery observation |
|---|---|
| 1–2 | Predominantly text with some graphical content |
| 3 | Two large image regions and almost no meaningful extractable text |
| 4–5 | Image-heavy explanatory material with text and equations |
| 6–9 | Text-dense instruction, equations and illustrations |
| 10 | Three vertically stacked image regions and almost no meaningful text |
| 11–14 | Dense text, fragmented equations, diagrams and images |
| 15 | Four vertically stacked image regions forming a visually structured layout |
| 16–17 | Text/equations interleaved with right-side illustrations and larger image regions |
| 18 | Mixed text and graphical content |

Specific discovery findings to preserve:

- On page 6, an average-velocity expression is split among the introductory text/equation prefix, numerator and denominator blocks; acceleration has similar fragmentation. Page 17 has comparable density and pressure fragmentation. Provider extraction blocks therefore cannot automatically be treated as independent canonical elements.
- Page 10 has three vertically arranged image occurrences; page 15 has four image occurrences occupying much of the central page; page 16 has four image occurrences, several beside explanatory text. Image identity and geometry must survive any later grouping.
- Page 5 and page 17 demonstrate that paint/emission order is not reader order. Unsorted extraction, sorted blocks, texttrace and paint-order evidence should remain separate observations; none alone establishes reading order.
- Page 15's table finder reports zero tables despite the four image regions forming a visually structured layout. Table detection is not a structural boundary or proof of visual-table absence.
- The exploration reported substantial vector drawing counts: page 4 (210), page 5 (186), page 6 (215), page 8 (256), page 11 (265), page 13 (362), page 14 (240) and page 16 (320). Image extraction alone therefore cannot represent all graphical content, but a low-level drawing record is not automatically a meaningful independent visual element.
- Grouping and ordering should be investigated separately. Spatial proximity, alignment or shared region membership can be evidence for grouping without proving semantic relation or complete reading sequence; avoid forcing the page into one global coordinate sort.
- The exploration JSON preserved metadata, coordinates and binary hashes, not rendered page pixels. Its illustrative thumbnails were not source-page renders. The exact visual page/region must be rendered and independently adjudicated before it becomes a strict geometry oracle.

The five proposed discovery pages remain pages 3 (image-dominant), 6 (fragmented equations), 10 (sequential image regions), 15 (image-based structure) and 16 (mixed layout). The exploration command recorded in the notes is:

```bash
uv run python scripts/explore_pymupdf_document.py \
  tests/unit/fixtures/pdfs/AP_Physics_1_Review2.pdf \
  --profile full \
  --render-pages
```

This is contextual research for the neutral spatial model, not proof that M1-A candidate fixtures have been visually inspected or captured.

### 10.9 Immediate next actions

1. Render and independently adjudicate the exact target regions/source atoms in all seven PDFs; keep visual region selection separate from provider capture counts and table-finder results.
2. Add an explicit negative test that texttrace records and RAWDICT characters are never correlated by list index.
3. Reconcile the generated-corpus expected archive/evidence identity baseline for profile v5 through reviewed deterministic regeneration; do not weaken identity assertions.
4. Fix the stale layout-list test double and rerun the focused worker/layout-list/specialist batch.
5. Rerun the slow real-PDF smoke and full CI after the focused failures are resolved.
6. After M1-A closes, proceed to SD-06 position evidence qualification (M1-B), then SD-07/SD-18 neutral geometry qualification (M1-C). Avoid further P1 profile expansion unless new evidence demonstrates a concrete capture gap.



### 11. M1-A capture/archive-reload/P2 qualification result — 2026-12-15

#### 11.1 CI execution and artifact

The branch head for this qualification was commit `8f7e07215f0d92b7576d1e4778ad8b73cbdda7ec` (`fix(capture): disable implicit OCR and exit workers after publication`). CI Run **#779**, run ID `49437651183`, executed:

```bash
uv run pytest tests/integration/test_m1a_source_facet_qualification.py \
  -m "integration and not slow" -q
```

Result: **1 passed in 114.99s**. The test captured every candidate twice through the normal P1 path, loaded and verified each sealed archive, built/resolved the P2 source-observation index, built the page spatial map, checked nested locators and wrote the deterministic ledger.

Published artifact:
- Name: `notation-m1a-seven-fixture-source-facet-ledger`
- Artifact ID: `16831987689`
- Run: [CI #779](https://github.com/balajit/learning_platform/actions/runs/49437651183)
- Artifact ZIP SHA-256: `6e840078526167e9c124158062cf13a766c411fd301b11c768cec728601f6ce5`
- Artifact size: 12,702,424 bytes.
- The artifact contains the 95,690,499-byte JSON ledger and 14 sealed archives (two captures for each of seven fixtures), including manifests, evidence payloads and content-addressed assets.

Ledger summary: `status=passed`, `qualified_fixture_count=7`, `failed_fixture_count=0`, `failures=[]`. All seven source byte lengths and SHA-256 values matched the pinned inventory. Both captures per fixture had page outcome `captured`; each P2 index had zero findings; every P2 entry resolved (`resolved_entry_count == entry_count)); and both runs had matching archive ID, manifest ID, evidence digest, P2 index digest, facet records and canonical replay digest.

#### 11.2 Runtime and profile identity

All 14 capture records report:
- Python `3.13.18`
- PyMuPDF `2.2`
- MuPDF `1.28.6`
- Capture profile `pymupdf-native` version `5`.

Profile v5 records the explicit `Document.to_chunks(use_ocr=False)` call for layout-list metadata. The page worker publishes the result and completion marker durably, then calls `os._exit(0)` so the disposable child does not block on interpreter finalization. The profile version bump is required because the capture API/options changed; v4 archives remain identifiable as v4 rather than being silently reinterpreted.

#### 11.3 Per-fixture P1/P2 result

The table reports first-capture counts; the second capture reproduced the same counts and identities.

| Fixture | Page | Archive ID (prefix) | P2 entries / resolved | P2 findings | Spatial observations | Nested text chars | Nested drawing components | Native table candidates |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| `e_equations.pdf` | 1 | `43e775e8253e` | 344 / 344 | 0 | 4,442 | 1,882 | 42 | 0 |
| `chem_p12.pdf` | 1 | `1a38a0b29f83` | 1,434 / 1,434 | 0 | 15,479 | 3,825 | 5,162 | 0 |
| `t_quantities.pdf` | 1 | `3259b92813c1` | 1,104 / 1,104 | 0 | 6,252 | 1,741 | 556 | 1 |
| `bigler_p314.pdf` | 1 | `5bc57aaa8bf4` | 237 / 237 | 0 | 4,201 | 1,861 | 13 | 0 |
| `t_periodic.pdf` | 1 | `54c7bf0ee7a4` | 899 / 899 | 0 | 6,366 | 2,229 | 340 | 1 |
| `a2_p09.pdf` | 1 | `faf3f111a829` | 1,212 / 1,212 | 0 | 6,521 | 1,919 | 466 | 2 |
| `a2_p19.pdf` | 1 | `9ae27e407648` | 1,295 / 1,295 | 0 | 8,638 | 2,461 | 660 | 1 |

Across the first capture of each fixture, the ledger records 15,918 nested RAWDICT character locators, 7,239 nested drawing-component locators, 15,823 independent texttrace character records and 6,476 bbox-log events. These are provider/capture counts, not counts of canonical semantic elements. The source index resolved all P2 entries for all fixtures, including nested character and drawing-component values checked against their archived parent evidence.

Per-page facets explicitly recorded `observed` or `checked_absent` dispositions and counts. For example, image facets are `checked_absent` for `t_periodic.pdf` and `a2_p19.pdf`; this means the profile's native image-resource capture found no image resources, not that the pages contain no visual graphical content. Table-finder results include zero candidates on several fixtures and are not visual table truth. No OCR evidence was produced or inferred.
#### 11.4 Qualification boundary and outstanding CI failures

This result closes the requested **seven-fixture capture/reload/P2-ledger milestone**. It does not adjudicate exact visual regions or prove that the named candidate purpose exists in a particular region. The ledger explicitly records `visual_region_adjudication=not performed` and each fixture as `visual_region_status=not_adjudicated`. A full-page capture/provenance ledger must not be misrepresented as a visual geometry oracle.

Run #779 was not fully green:
- The earlier generated-corpus P1/P2 integration failed at its expected archive/source-index identity comparison. The observed differing digest values are `a898c2a8f22fa7cf770275adbae031b03d179b3aeff8c218e7c1cdd9aa20c202` and `a30cd0a9def5ea5bedb6f85ec0d33db7d9c726f12e0d88102aff4d214430152a`. This must be reconciled with the v5 profile/archive identity change without weakening the assertion.
- The focused unit-test batch reported **82 passed, 1 failed**. The failure is `test_layout_list_metadata_is_sealed_and_reverse_resolvable`: its local `Document.to_chunks` monkeypatch still accepts only the document argument, while production now calls it with `use_ocr=False`. Update the test double to accept/assert the keyword and rerun.
- The slow real-PDF smoke was skipped because the earlier integration step failed.
- The FastMCP import fallback warning remains a warning, not an established cause of M1-A failure.

These failures do not invalidate the independent M1-A test result, but the branch must not be described as fully green or as having completed M.1.

#### 11.5 Remaining M1-A work and next milestone

1. Render and independently adjudicate the exact target regions/source atoms in all seven PDFs. Keep visual region selection separate from provider capture counts and table-finder results.
2. Add an explicit negative test that texttrace records and RAWDICT characters are not correlated by list index; retain independent identity/cardinality.
3. Repair the generated-corpus expected evidence/archive identity baseline for profile v5 through a reviewed deterministic regeneration, preserving strict identity checks.
4. Fix the stale layout-list test double and rerun the focused test batch, then rerun the slow real-PDF smoke and full CI.
5. After M1-A closes, proceed to the SD-06 position evidence qualification (M1-B), then SD-07/SD-18 neutral geometry qualification (M1-C). Do not start M1-D profile expansion unless the new evidence names a concrete missing capture capability.


### 12. M1-A visual-review preparation and positional-join negative control — 2026-12-15

The next M1-A increment adds two independent checks without changing the capture profile:

1. `scripts/render_m1a_fixture_previews.py` renders the seven SHA-256-pinned, one-page fixture PDFs to PNG at 2x scale for human visual review. It verifies source byte length, SHA-256 and physical page count before rendering. The script labels its output as a review aid only; it does not feed images back into P1/P2, create OCR evidence, or claim that a region has been adjudicated.
2. `test_texttrace_and_rawdict_character_locators_are_not_positionally_joined` constructs the invalid positional pairing as a negative control and verifies that RAWDICT character members resolve through parent `source` P2 identities and `("chars", index)` nested paths, while texttrace characters resolve through the independent page `texttrace` facet identity and `(trace_index, "chars", index)` paths. The paired observations have different P2 identities and archive evidence locations; reversing RAWDICT observation order leaves both locator sets unchanged.

The CI workflow now publishes a separate `notation-m1a-visual-review-previews` artifact. The new test and preview-rendering workflow have been committed but their CI execution and artifact inspection are pending. **No visual region is yet marked adjudicated.** The preview renderer must pass and the actual rendered pages must be inspected before adding region rectangles/source-atom expectations.

#### 12.1 M1-B implementation baseline inspected (not yet qualified)

The existing implementation in `specialists/notation_relationships.py` emits `ScriptPositionEvidence` for source-backed RAWDICT characters. It projects character origins and bounds onto a normalized line direction, records the line writing mode, retains the TextPage span flags at span scope, and computes a per-line normal reference from the median of the character-origin normal coordinates. Missing line direction, origin or bounds causes affected characters to be recorded as unmeasured.

The resolver's current script-attachment rule is narrower than the full SD-06 design: it requires a recognized SD-05 script/juxtaposition candidate, consistent non-baseline displacement for all characters in a script token, and exactly one same-owner provider-sequence predecessor for the first script character. It then attaches the script token to the predecessor's token. This does not establish that every SD-06 case family is supported. In particular, the current implementation has not yet been independently qualified for rotated/vertical writing, mixed-font baselines, bidi ordering, multi-character base groups, typographic footnote/ordinal/unit negatives, ambiguous candidates or missing/contradictory direction and baseline evidence.

The median-origin baseline is a measurable implementation choice, not an SD-06 design oracle. It must be challenged with independent controlled cases, especially mixed-font/multiple-script lines, before being accepted as a stable baseline estimator. The current `ScriptPositionEvidence` model is neutral: it records direction, mode, projections, baseline reference, displacement and span flags; semantic exponent/subscript/charge/isotope roles remain outside M.1.

No M1-B implementation change or pass is claimed in this update.

### 13. M1-A CI completion update — 2026-12-15

**CI Run #791 is fully green** on commit `2c522c4fa290df3625841a59da7a3d4378a6a14f` (`test(pipeline): rebuild source evidence baseline from CI ledger`):
- Run: https://github.com/balajit/learning_platform/actions/runs/49455004684
- P1/P2 generated-corpus integration: passed, including the strict detailed source-evidence identity/locator comparison against the regenerated profile-v5 baseline.
- M1-A seven-fixture capture, archive reload and P2 qualification: passed.
- M1-A source-facet ledger and sealed archives: published successfully.
- Hash-pinned visual-review preview rendering and artifact publication: passed.
- Slow real-PDF capture smoke: passed.
- P1 worker, layout-list and notation evidence unit tests: passed.
- Overall workflow conclusion: success.

The detailed expected source-evidence gzip baseline was rebuilt from the observed P1/P2 evidence ledger published by Run #790. It retains 22 cases and 69 evidence observations. The generated gzip was fully decompressed and CRC-verified before commit; the Git blob SHA was checked against the locally generated bytes. Run #791's P1/P2 integration then passed the substantive strict comparison. This closes the baseline-refresh incident; do not revisit or regenerate this baseline without new evidence.

The positional-join negative-control test introduced earlier in §12 passed as part of the final unit-test step. It verifies that RAWDICT character locators resolve through parent P2 source identities and nested paths, while texttrace characters resolve through the independent page texttrace facet identity and trace-index paths. Positional pairing by collection index is explicitly rejected.

**M1-A status must remain precisely scoped:** the seven-fixture P1/P2 capture/archive-reload/source-facet qualification and positional-join negative control are complete and CI-qualified. Preview generation alone was not visual adjudication; the user's independent visual review is now recorded in §34. The remaining gate is not to perfect page-sized rectangles. It is to define the intended structured outcome for each fixture, then establish exact source-atom membership, provenance and accounting for that outcome. Do not repeat the completed capture, archive, P2-locator or positional-negative-control work as if it were still pending.

**Next workstream:** M1-B, SD-06 neutral script-position qualification. Start from the existing implementation baseline in §12.1; first build/inspect controlled cases with the existing M0 PDF generator, then qualify supported horizontal/rotated and other in-scope cases plus negative/missing-evidence controls before changing mapper behavior. Keep evidence neutral and do not add semantic role classification. Do not add Japanese language/font/script coverage; it is outside platform scope.

### 14. M1-B / SD-06 qualification kickoff — 2026-12-15

#### 14.1 Verified implementation baseline

Inspection of `specialists/notation_relationships.py` at the M1-B kickoff found:

- `_line_metadata` reads each captured RAWDICT line's direction and writing mode, normalizes the direction vector, and retains an integer writing mode when present.
- `_project_point` and `_project_bounds` project original character origins and all four bbox corners onto the line-local along/normal axes.
- `build_notation_relationship_graph` measures source-backed RAWDICT `text_character` observations only. It records original coordinate-space labels and span-level TextPage flags; texttrace characters are not substituted for RAWDICT characters.
- The current reference normal is the median of all measured character-origin normal coordinates grouped by canonical owner, provider block, provider line and coordinate space. Every character in that group receives a numeric offset from this single reference.
- Provider-sequence edges are built from provider source order. Geometric writing-direction adjacency is separately ordered by projected along-origin. The current script resolver additionally requires an SD-05 script/juxtaposition grammar candidate and a unique same-owner predecessor; this is not an independent SD-06 attachment qualification.
- Missing line metadata, origin, bbox or source order is represented through `unmeasured_character_ids`; there is not yet a distinct baseline-reference disposition for ambiguous or unavailable baselines.

#### 14.2 Principal assessment and hypotheses to test

The local-axis projection is a sound starting point: it uses the captured line direction rather than assuming horizontal text, and it preserves the provider writing mode. It is not yet qualified for rotated/vertical runs or mixed typography.

The median-origin reference is an unproven heuristic, not a source-declared baseline. It can be pulled toward a raised/lowered group when that group contributes a sufficiently large share of the characters; it can also hide multiple baseline populations in a mixed-font or mixed-run line. A single numeric reference may therefore imply more certainty than the source evidence supports. Do not replace it with another threshold, size-ratio or nearest-neighbour heuristic before controlled observations establish what the provider actually supplies.

SD-06's design contract requires independent neutral position evidence and neutral base/group candidates without depending on SD-05. Position, candidate attachment and semantic role remain separate. In particular, no exponent/subscript/charge/isotope meaning may be emitted here.

#### 14.3 First controlled qualification increment — M0-generated rotated Latin fixtures

Commit c717c8528c5cfbae1b305dfd27bb4c6ee626ec60 adds tests/fixtures/notation_pdf_generator/m1b_sd06_controlled_suite.json, suite m1b-sd06-rotated-latin-v1, with 90° and 270° Latin cases. Commit 568324842c8d5abe33a4c1e4ffcb1315ccec1f69 adds test_sd06_preserves_rotated_latin_writing_direction_and_local_axes, which invokes the existing M0 PDF generator and then exercises normal admission, P1 capture, archive reload, P2 source observation indexing, spatial/layout maps and notation graph construction.

The test asserts that the two rotations preserve opposite writing-direction vectors, that script-position observations are measured, that writing direction/mode and coordinate-space evidence are retained, that projected along/normal bounds are ordered, and that native span flags retain their captured optional disposition. It does not assert script attachment or semantic role. This is a geometry-basis qualification only: rotated Latin text is not native vertical-writing qualification, and the test does not qualify bidi ordering or independent SD-06 base/group attachment.

CI Run #796 passed on commit 568324842c8d5abe33a4c1e4ffcb1315ccec1f69: https://github.com/balajit/learning_platform/actions/runs/49457151417. The Stage 4_M M.0 generator and evidence qualification job completed successfully with no failed steps. The run included generator tests, JSON generation CLI/schema, generated-PDF publication, generated-corpus P1/P2 integration and evidence-ledger publication, M1-A seven-fixture capture/archive reload/P2 qualification, M1-A ledger/archive publication, visual-preview rendering/publication, slow real-PDF capture smoke, and P1 worker/layout-list/notation evidence unit tests.

#### 14.4 Current M1-B disposition

**M1-B remains in progress.** CI #796 qualifies the rotated-Latin local geometry basis described above, but it does not qualify the full SD-06 measurement and candidate-attachment contract. No production algorithm change, P1 profile extension, or semantic classification is made. The median-origin baseline remains an unproven hypothesis pending controlled cases. The next qualification sequence is recorded in §15.2.

### 15. Consolidated M.1 review and next qualification plan — 2026-12-15

This section records the review of the remaining M.1 workstreams after CI Run #796. It is the current execution guidance and supersedes conflicting kickoff-era status and next-step statements in §§3, 7, 8 and 14. Earlier entries remain as historical records of what was known at their respective points in time.

#### 15.1 Current disposition after CI #796

| Workstream | Current assessment | Remaining qualification |
|---|---|---|
| M1-A — P1/P2 provenance | The seven-fixture capture/archive-reload/P2 ledger and positional-join negative control are complete and CI-qualified. Preview generation/publication is complete. Overall M1-A remains partial until exact visual-region/source-atom adjudication is independently performed and recorded. | Adjudicate the selected visual regions/source atoms; do not repeat the completed provenance, archive, P2-locator or positional-join work. |
| M1-B — SD-06 position | The M0-generated 90°/270° rotated-Latin test passed in CI #796. This qualifies preservation of opposite local writing-direction bases and the tested projection/evidence path only. | Complete the controlled measurement cases in §15.2, then independently qualify neutral base/group candidates and ambiguity/owner-boundary abstention. |
| M1-C — SD-07 Phase 1 geometry | Existing page-spatial/layout maps, source accounting, owner scope and relationship candidates are a useful deterministic foundation. The current region hypotheses and relation vocabulary do not yet demonstrate the complete design inventory. | Define and qualify the relation-family matrix in §15.3; test SD-18 integration and explicit unresolved behavior. |
| M1-D — capture-profile decision | Not started. The current branch and M1-A qualification use pymupdf-native profile v5. | Make an evidence-backed no-change/change decision after M1-B/C identify concrete capture gaps. |

Run #796 was fully successful. It is evidence for the listed CI workflow steps, not proof that all M.1 workstreams are complete. M1-A's visual adjudication remains distinct from automated preview generation.

#### 15.2 M1-B / SD-06 proposed controlled qualification order

The following is the proposed qualification order. It is a test dependency/order, not a production implementation sequence. Each case must be generated through the existing M0 PDF generator where its schema supports the required controls, and expected measurements must be independently derived from the controlled source geometry rather than inferred from fixture labels.

#### M1-B first increment: horizontal baseline measurement contract

Implemented on `feat/dev_canonical_model_impl_p4` as an initial controlled increment (CI status pending at the time of this note):

- Added the M0 generator's constrained `inline_text` element. The generated case `horizontal_baseline_raised_lowered` contains ordinary Latin characters, a raised character and a lowered character in one inline paragraph.
- Added a generator unit test that inspects the generated PDF's RAWDICT and requires the fixture's characters to be emitted in one line.
- Added an SD-06 capture-to-graph test that independently requires the selected ordinary/raised/lowered character observations to share the same provider block and line identifiers. A split across provider lines fails the test before any measurement assertion.
- The test also requires one canonical owner path and one coordinate space, and requires every selected captured character to retain an origin and bounding box.
- The expected baseline is independently computed as the median projected normal origin of the ordinary source characters only. Raised/lowered characters are excluded from that reference calculation.
- For every selected character, the test checks projected origin and bbox bounds against the captured source geometry, checks the graph's line reference against the ordinary-only baseline, and checks the signed normal offset against the independently calculated reference. Raised characters must have a negative normal offset; lowered characters must have a positive normal offset in the horizontal local frame.

The horizontal contract is now supplemented by generated M1-B fixtures and SD-06 tests for mixed font sizes on a shared baseline, multi-character raised/lowered groups, a deliberately skewed raised population, both rotated directions, missing geometry/direction evidence, semantic negative controls, ambiguous base predecessors and owner-boundary abstention. The skew test characterizes the current median's movement when displaced characters dominate; it is not a claim that the estimator is correct under that adversarial population.

Three categories are explicit strict expected failures rather than silently accepted behavior: conflicting direction records (the current line metadata collector overwrites duplicate keys); internally contradictory origin/bbox evidence (finite but inconsistent values are currently measured); and a raised unit numeral (the current SD-05 juxtaposition rule can accept it as a script attachment without unit semantics). Footnote and ordinal controls separately require no script attachment. These are tracked as concrete qualification gaps, not passed behavior. The remaining tests are acceptance assertions over M0-generated PDFs and captured P1/P2 evidence. CI must complete before reporting which assertions pass.


1. **Horizontal baseline and raised/lowered position measurements.** Establish the simplest local-axis measurement contract and expected signed normal offsets before adding typography or rotation complexity.
2. **Mixed font sizes sharing a baseline.** Determine whether font-size variation is kept distinct from baseline position and whether the same baseline is recoverable across different glyph sizes.
3. **Multi-character raised/lowered groups that challenge the median reference.** Test whether the current median-origin reference moves when raised/lowered groups contribute multiple characters, and whether multiple baseline populations must be represented as unresolved rather than collapsed to one number.
4. **Rotated text in both directions.** Extend beyond the current 90°/270° direction-basis check to assert independently expected local positions and projections in both directions. Do not equate rotated Latin with native vertical writing.
5. **Missing or contradictory direction, origin and bbox evidence.** Verify distinct, explicit dispositions for unavailable, malformed or contradictory inputs. Do not silently synthesize a direction, origin, bbox or baseline.
6. **Footnote, ordinal and unit-style negative controls.** Demonstrate that raised geometry and native span flags are neutral evidence, not proof of exponent/subscript meaning or attachment. In particular, a superscripted unit must not be promoted to a mathematical script role.
7. **Ambiguous base candidates and owner-boundary controls.** Qualify neutral base/group candidate generation independently of SD-05 recognition; preserve multiple plausible candidates or abstain, and never create an attachment across canonical owner boundaries.

The current unmeasured_character_ids disposition does not distinguish all causes such as missing direction, missing origin, missing bbox and unavailable/ambiguous baseline reference. The controlled tests should establish whether the measurement contract needs reason-specific dispositions. Do not replace the median with size ratios, thresholds or nearest-neighbour rules before the controlled evidence demonstrates the failure mode and a defensible alternative.

The existing script resolver depends on an SD-05 script/juxtaposition candidate and a unique same-owner provider-sequence predecessor. That implementation is not independent SD-06 base/group qualification. Position measurement, neutral candidate attachment and semantic role must remain separate. M.1 emits no exponent, subscript, charge, isotope or other semantic role. No Japanese text, font, script or language coverage is in scope.

The M0 generator now has a constrained `inline_text` element for controlled same-line runs. Each run carries escaped text, an optional font size and an explicit baseline shift in points; the generator emits the runs inside one HTML paragraph rather than inserting each glyph independently. This enables same-provider-line geometry fixtures without making arbitrary HTML part of the suite schema. The existing `glyphs` element remains for independently positioned glyphs. The generator still does not expose native writing-mode or bidi-level controls. Do not claim native vertical-writing or bidi qualification from rotated Latin.

#### 15.3 M1-C / SD-07 Phase 1 neutral-geometry qualification

**Audit disposition — 2026-12-15.** The source-level audit is complete for the four M1-C kickoff items: relation-family coverage, LOS/obstruction behavior, the drawing-component tolerance, and SD-18 integration. The implementation/test increment below is authored, but has not been run by the assistant. M1-C is not qualified until the owner runs the focused tests and reviews the resulting evidence. This section records current capabilities and deliberate non-claims rather than treating every design family as implemented.

**Verified source boundary.**

- specialists/notation_evidence.py builds a page-scoped view from the sealed P1 archive and P2 index. Every SpatialObservation retains a P2 identity key, exact evidence location and nested path. RAWDICT characters and drawing components are nested members of their parent source observations, not new P1 SourceAddresses.
- specialists/page_layout.py (PAGE_LAYOUT_RULE_VERSION = 3.2) builds source-hierarchy region candidates, exact-edge column hypotheses, traversal entries/unresolved region IDs, observation accounting and region-component bounds relations. Its region groupings are not independent geometry-derived region hypotheses.
- specialists/notation_relationships.py now uses RELATIONSHIP_RULE_VERSION = 2.5. Its graph candidates carry observation IDs; the corresponding exact P2 locators are resolved through the same input PageSpatialMap. The graph does not create a second source identity or replace the source map.
- The graph builder verifies archive/index/page identity, exact equality of the layout-map and spatial-map observation inventories, and page-frame equality. Candidate endpoints must have the same established canonical owner path. Region/column membership remains context, not ownership.
- Geometric comparisons are partitioned by declared coordinate-space labels. No implicit transform is applied. PageFrameEvidence.transform_chain_status remains not_captured, so comparisons across different coordinate spaces or unproven transforms abstain.

**Relation-family coverage matrix.**

| Relation family | Required source evidence and frame | Neutral measurement / output kind | Current implementation and qualification disposition |
|---|---|---|---|
| Provider/source sequence | RAWDICT character observations, exact P2 locators and complete (block, line, span, character) source order; same page and canonical owner. Geometry/frame are not prerequisites. | Directed provider_sequence candidate; no geometric measurement. | Implemented in rule v2.5 independently of glyph geometry. A character with missing geometry remains in the source sequence. A line with incomplete source order is withheld rather than bridging across the unorderable character; if the line itself cannot be identified, sequence candidates are withheld for that owner. Positive, missing-geometry and incomplete-order controls are authored. |
| Writing-direction adjacency / LOS | Valid character origin/bounds; one unambiguous captured line direction/wmode; same provider line, owner and coordinate space. | along_origin_delta plus a center-to-center segment test; visibility = clear/blocked; exact IDs of intervening observations. This is a candidate relation, not an attachment. | Implemented for adjacent measured characters. The blocker inventory is page-wide within the same declared coordinate space and can include an observation owned by another paragraph; candidate endpoints still cannot cross canonical owners. Clear-path, one-blocker, multiple-blocker and cross-owner blocker controls are authored. |
| Cross-line projection overlap / non-LOS | Valid character geometry, same canonical owner, same coordinate space and same captured local writing-direction basis. | Projected along-axis interval overlap and signed local-normal origin delta; non_line_of_sight_geometry candidate with visibility not_evaluated. | Implemented as a plausible geometric candidate. It is not a page-above/below label, not a direct-visibility claim and not proof of attachment. A control places a separate glyph between the endpoint centers while retaining the projection candidate. |
| General bounds-overlap candidate | Bounded non-aggregate observations with the same owner and coordinate space. | Page-x/page-y overlap values; non_line_of_sight_geometry candidate. | Implemented at observation level. The current sweep retains zero-overlap contact candidates as well as positive overlap; it is not a semantic relationship. |
| Bounds intersection | Component bounds in different source-hierarchy region candidates and the same coordinate space. | Positive overlap on both page axes; region-component relation. | Implemented by SD-18 PageLayoutMap. Positive intersection is asserted in the controlled layout fixture. It does not imply semantic grouping. |
| Enclosure / containment | Component bounds in different source-hierarchy region candidates and the same coordinate space. | Directional rectangle containment; region-component relation. | Implemented as bounds_contains. The direction is validated against the original component bounds. Containment is not canonical ownership or semantic enclosure. |
| Shared-edge / contact | Same-frame component bounds with exactly zero overlap on at least one axis. | bounds_touch with raw overlap_x and overlap_y. | Implemented for exact contact. New controls distinguish a shared-edge contact (one overlap axis positive) from a corner contact (both zero). The type name still groups both; no proximity epsilon is introduced. |
| Column alignment | Text-region bounds and exact repeated shared-left/shared-right edge in one coordinate space, with captured horizontal page direction. | SD-18 column hypothesis; exact alignment coordinate and member region IDs. | Implemented as contextual column hypotheses, not a generic notation-graph alignment edge. It uses exact equality, not fuzzy alignment. Two-column and spanning-band controls are authored. |
| Page-relative above/below | Same-frame bounds plus a proven page-axis orientation/transform contract. | A directed page-y separation relation with explicit gap. | At the §15.3 audit point it was not emitted. C1 now emits a page-wide nearest vertical-neighbor relation in the captured unrotated page text frame; see §29.1. No transform to displayed-page coordinates is inferred. |
| Generic alignment / edge proximity | Same-frame edges/centers and independently justified precision/uncertainty bounds. | Candidate alignment axes and signed edge/center deltas. | At the §15.3 audit point it was not emitted. C1 now emits page-wide local nearest-neighbor measurements without a distance threshold; see §29.2. |
| Row hypotheses | Same-frame component/region evidence and independent row controls. | Candidate row membership/order. | At the §15.3 audit point it was not implemented. C2 now emits page-wide maximal interval-overlap cliques with competing-membership and owner-scope status; see §29.3. |

**P2 locator and source-accounting rule.** Every candidate endpoint and every LOS intervening ID must resolve by observation ID through the exact PageSpatialMap supplied to the graph builder. The resolved observation must retain its P2 identity_key, evidence_location and nested path (for example, a RAWDICT character's ("chars", index) path or a drawing component's ("payload", "items", index) path). The graph's IDs are not independent source addresses. The new controls assert this crosswalk for endpoints and intervening observations. Page-layout accounting continues to account for the full spatial-map observation inventory, including unassigned observations.

**LOS and obstruction qualification.**

- The current LOS predicate is a segment-versus-axis-aligned-bounds slab test between the centers of adjacent measured characters in the local writing direction. It has no distance tolerance.
- Intervening observations are selected from the same declared coordinate space, excluding the two endpoints and aggregate text block/span observations. Texttrace and bboxlog records are not treated as RAWDICT blockers.
- A blocked result means only that one or more captured observation bounds intersect the tested segment. It is not proof of visible occlusion: current capture does not establish the complete clipping/group hierarchy or complete paint/visibility order.
- A clear result is also not proof of attachment. A visible segment can connect unrelated content.
- Cross-owner observations may be retained as blockers, but graph endpoints remain within one canonical owner. A non-LOS projection candidate is not deleted because a different segment is obstructed; its visibility remains not_evaluated. The system does not infer a path or attachment from that obstruction.
- The authored controls cover a clear path, one and multiple intervening observations, an intervening observation owned by a different paragraph, and a plausible cross-line projection candidate whose direct center segment intersects another captured glyph.

**Drawing-component tolerance disposition.**

The former abs(bounds.y1 - bounds.y0) <= 0.25 condition was not a captured coordinate-precision or stroke-width uncertainty bound. notation_evidence._drawing_component_bounds() derives a line component's bounds from its captured endpoints; the parent drawing record separately retains style fields such as stroke width. The old condition also required positive page-x extent, so it acted as a page-axis orientation filter and excluded vertical/rotated line primitives. There is no evidence supporting 0.25 as a universal structural boundary.

The condition and positive-x-extent gate have therefore been removed. Rule version advanced to 2.5. Provider line components with valid bounds and a declared coordinate space remain raw geometry and may contribute neutral projected-overlap candidates regardless of page-axis orientation. The candidate records both projected along-axis and normal-axis extents; no primitive orientation or mathematical role is inferred. A generated vertical-line control has zero page-x extent and a 30-page-unit normal extent. This is a deliberate removal of an unqualified threshold, not a claim that a new tolerance has been calibrated.

**SD-18 integration disposition.**

- The graph consumes the exact PageLayoutMap supplied by the caller; it does not rediscover columns or traversal.
- Existing validation checks the exact page/archive/index identity, observation inventory and page frame. Candidate page-region references carry the same region IDs, traversal indices and column IDs from that map.
- The new two-column/spanning-band control verifies two column hypotheses, an ordered spanning-band traversal, graph reuse of the exact map ID, accounting parity, and region references for both column members and the spanning region.
- Existing tests cover unresolved traversal as context rather than a graph gate, incompatible coordinate spaces, exact layout inventory/frame mismatch, cross-region candidates within one owner, and column/spanning-region traversal. The rotated-Latin tests now also assert that the graph retains the exact layout-map ID and traversal disposition.
- The negative-x column test has been renamed to describe its actual scope: a captured negative-x line-direction vector and shared-right-edge column ordering. It is not a bidirectional-language or multilingual test. M1-C remains English-only; no general bidi or non-English support is added.

**Four M1-C kickoff items — completion status.**

1. Relation-family coverage matrix: authored above, including evidence, frame preconditions, measurements, candidate/relation distinction, existing coverage and explicit unsupported families.
2. LOS/non-LOS and obstruction controls: authored for clear, single/multiple blocker, cross-owner blocker and plausible non-LOS projection; exact P2 locator crosswalk is asserted.
3. Drawing-component tolerance: the unqualified 0.25 page-unit filter is removed and the rule version is advanced; vertical primitive geometry is covered by a generated control. No replacement threshold is introduced.
4. SD-18 integration: multi-column/spanning-band graph integration is covered, with existing unresolved-traversal, incompatible-frame and rotated-English tests retained.

**Remaining M1-C qualification gates.** C1 and C2 are now implemented as neutral geometry-only evidence in relationship rule version 2.6 (see §29), but remain authored pending owner-run validation. The page-relative family abstains unless observation coordinates match the captured page text coordinate frame; the implementation deliberately does not convert unrotated text coordinates into displayed-page coordinates. Page geometry candidates and row hypotheses are page-wide and preserve endpoint owner attribution without weakening the separate owner-bounded equation candidate edges. Alignment/proximity emits bounded nearest-neighbor candidates, not an exhaustive all-pairs graph. Row output is a set of overlap-clique hypotheses with explicit owner-scope and competing-membership status, not a semantic row assignment. C3/C4 remain open: no extended paint-event, clipping/group, transparency/mask or full visual-occlusion evidence is claimed. No M1-C closure or full SD-07 Phase 1 completeness is claimed.


### 16. M1-B implementation increment 1 — local baseline and evidence abstention

**Branch:** `feat/dev_canonical_model_impl_p4`  
**Production implementation commits:** `2c73d0e368d49b82d8d1775d099f60905796f26a`, `67b97e56d8c87c5f07a02dde0d983de58d568e01`, `0cde4857ea2563f5d16974375377f79fc8b57bab`  
**Acceptance-test commit:** `3b48f22206163cc51f2964c4c0a82442b7cfa220`  
**Status:** implemented; focused SD-06 owner-run validation passed on commit `8dd725e0df7840d3a7e7d596758a732e26004ccb` (see §17).

This increment makes three narrowly scoped production changes in `specialists/notation_relationships.py`:

1. **Conflicting line metadata abstains.** Repeated identical direction/writing-mode records remain harmless. Conflicting records for the same provider block/line now make that line's writing basis unavailable; the affected characters remain in `unmeasured_character_ids`. The previous last-record-wins behavior is removed.
2. **Contradictory character geometry abstains.** A character is not measured when its origin is absent, non-finite, outside its captured bounds, or paired with reversed bounds. Invalid character bounds are also excluded from owner-local overlap candidates. No coordinate is repaired or synthesized.
3. **The controlled baseline-skew case now uses captured span typography.** The controlled M1-B suite demonstrates that an all-character median moves when a raised group outnumbers the ordinary run. When valid TextPage span sizes exist, the reference is now calculated from the characters in the largest captured span-size group. This is source typography evidence only; it emits no semantic role. If span sizes are unavailable, the existing all-character median remains the explicit fallback.

The relationship rule version was advanced from `2.2` to `2.3` because the graph's derived position values can change under the revised reference population.

The corresponding strict expected-failure markers were removed from the conflicting-direction and contradictory-geometry tests. The former median-skew characterization was converted into an acceptance assertion that the ordinary-size reference remains stable when the displaced group dominates by character count.

**Important qualification boundary:** this is evidence from the current controlled generated cases, not a corpus-calibrated universal baseline detector. Largest span size is a deliberately limited first estimator. Mixed-size same-baseline, rotated, and multi-character cases must pass together before it is accepted for this increment. Cases without usable span-size evidence still use the legacy fallback and remain a known limitation. Native vertical writing and bidi remain unqualified.

**Not yet implemented in this increment:** candidate-agnostic neutral base/group attachment generation. The existing resolver's script-attachment path still depends on SD-05 grammar candidates; that dependency must be removed or isolated in a later M1-B increment. No exponent, subscript, charge, isotope or other semantic role is added.

A follow-up tightened the fail-closed boundary: malformed/missing line-direction records for a known line index now invalidate that line even if another duplicate record is valid; invalid character bounds are excluded from geometric blocker/overlap calculations, while valid bounds remain usable independently of origin availability. The origin-within-bounds requirement applies specifically to script-position measurement.

Owner validation command:

```bash
pytest -q tests/unit/pipeline/v1/specialists/test_notation_relationships.py -k sd06
```

No local test execution is claimed. The earlier two-node result on commit `5c0d44a59146b347e90237b546ebd2fbb7a1a0f7` predates this production increment and is not used as its validation. See §17 for the owner's subsequent focused SD-06 run.


### 17. M1-B implementation increment 1 — owner validation result

The owner reran the focused SD-06 suite after commit `8dd725e0df7840d3a7e7d596758a732e26004ccb` (which corrected the malformed-bounds fixture boundary described below):

```text
18 passed, 26 deselected, 1 xfailed, 6 warnings in 143.86s (0:02:23)
```

The run validates the selected SD-06 tests for this increment, including the malformed/reversed-bounds case. The fixture now builds its `PageLayoutMap` from the original valid spatial map, then passes the deliberately malformed changed map to `build_notation_relationship_graph`. This keeps the test at the notation-relationship boundary: the page-layout schema's separate invariant that component bounds must be finite and ordered is not weakened.

The single expected failure remains the known unit-style negative control: SD-05's current juxtaposition grammar can still admit a raised unit numeral without unit semantics. It is not counted as a pass and remains open. The 26 deselected tests were not exercised by this command. Six warnings were reported; their contents were not included in the supplied result.

**Disposition:** implementation increment 1 is validated against the selected SD-06 suite. This does not qualify all M1-B cases, native vertical writing, bidi behavior, or independent candidate-agnostic base/group attachment. Independent neutral base/group candidate generation is now implemented in §18 and awaits owner-run validation; it preserves ambiguity and canonical-owner boundaries.


### 18. M1-B implementation increment 2 — grammar-independent neutral base/group candidates

**Branch:** `feat/dev_canonical_model_impl_p4`  
**Implementation commits:** `43abe996196badbc840706e0dd1d04bbb5e7ce8d`, `89dfa3ba48cb3f752be13f003a521e891d28ad7a`, `33d6f2997ce45e813ebb06ada3e4a28469328b1c`, `a5920175262b0d3a502c06cdb57dd15df8bf5b2c`  
**Acceptance-test commits:** `d3aae6e8bef557fb15997bc127ee0160be93e8aa`, `4880687b2fd1f53ab4abbf1f74d801d71c1d8723`, `de895e235cba35e82d31b8c6e83626ae2c37e1a3`, `18bdf9deff5974e36927b54cf23575ab034c942f`  
**Status:** implemented; focused owner-run validation recorded in §19; broader M1-B qualification remains open.

This increment adds a distinct neutral evidence output to `specialists/notation_resolver.py`:

- `NeutralScriptAttachmentCandidate` records the script token group, measured raised/lowered position, canonical owner, coordinate space, local writing direction/mode, disposition and reason.
- `NeutralScriptBaseCandidate` records each possible base token group, exact source-observation references, the provider-sequence edge that supports adjacency, and local-axis measurements (along-axis gap, base/script widths and normal-origin delta).
- `NotationResolutionResult.script_attachment_candidates` carries these candidates separately from `structures` and `decisions`. A disposition of `candidate` means exactly one geometric/source candidate remains; it is not an accepted structure or semantic interpretation.

**Candidate generation is independent of SD-05 grammar.** The generator consumes the source-addressed tokens, measured script positions and existing provider-sequence graph edges. It does not inspect `NotationCandidateSet.candidates`, grammar production IDs, or recognized/pattern-only outcomes. The new acceptance test removes all SD-05 grammar candidates, recomputes the candidate-set identity, and verifies that a multi-character raised group still receives a neutral base-group candidate.

Adjacent script tokens with a consistent signed displacement are grouped using provider-sequence edges, including across provider spans. For a measured script group, the resolver considers same-owner baseline tokens ending at its immediate provider predecessor. Contiguous baseline suffix groups are retained as alternatives rather than forcing a character-level or expression-level base. More than one alternative produces `ambiguous`; no supported predecessor, inconsistent/incomplete script geometry, or an exceeded alternative bound produces `unresolved`. The generator does not cross whitespace to find a more distant base.

The baseline band is currently `0.5` coordinate units, matching the ordinary-run tolerance exercised by the controlled M1-B fixtures. This is an implementation parameter only; neither the controlled fixtures nor a finite real-PDF/held-out corpus can establish it as a valid measurement threshold for an arbitrary-document target population. The resolver caps alternatives at 256 per script group and emits an unresolved result rather than silently truncating an over-limit set. Candidate IDs and the resolution identity include the neutral output and resolver rule version (advanced to `1.2`).

The new output is validated against the input token inventory and graph: token groups must retain their exact source observations and owner; each base edge must be an existing provider-sequence edge whose source is the base group's final observation and whose target is the script group's first observation. The existing SD-05-backed structure path remains separate and unchanged: accepted script structures still require grammar evidence. No exponent, subscript, charge, isotope or other semantic role is added.

Acceptance coverage added or strengthened:

1. Grammar-free resolution still emits a neutral multi-character base/group candidate, with source IDs and coordinate basis retained, and deterministic candidate output.
2. The ambiguous-predecessor fixture retains both plausible base alternatives in the neutral candidate output.
3. The owner-boundary fixture does not create a neutral candidate joining observations attributed to different canonical owners.

**Qualification limits:** this increment does not select among multiple base groups, infer semantic roles, qualify nested-script attachment, or establish universal gap/size thresholds. Native vertical writing and bidi remain unqualified; rotated Latin evidence does not substitute for those cases. The validity of the `0.5` baseline band remains an open measurement-model question; increasing or holding out a finite PDF corpus is not a path to establishing a universal threshold for arbitrary documents.

Owner validation command:

```bash
pytest -q tests/unit/pipeline/v1/specialists/test_notation_relationships.py -k sd06
```

The focused owner-run validation is recorded in §19. It validates the selected SD-06 tests for this increment only; broader M1-B qualification remains open.

### 19. M1-B implementation increment 2 — owner validation result

The owner ran the focused SD-06 suite after the grammar-independent neutral base/group candidate implementation:

**Date:** 2026-12-15

**Exact command:**

```bash
uv run pytest -q tests/unit/pipeline/v1/specialists/test_notation_relationships.py -k sd06
```

**Result:**

```text
19 passed, 26 deselected, 1 xfailed, 6 warnings in 107.86s (0:01:47)
```

The 19 passing tests include the selected SD-06 coverage for neutral candidate generation without SD-05 grammar candidates, multi-character base-group provenance and deterministic output, ambiguous base alternatives, and canonical-owner boundary protection. The one strict expected failure remains the unit-style negative control: a raised unit numeral can still be admitted by the current SD-05 juxtaposition grammar without unit semantics. The six warnings were reported in the run summary; their details were not supplied.

**Disposition:** this run validates the selected focused tests for implementation increment 2. The 26 deselected tests were not exercised. It does not close M1-B or qualify native vertical writing, bidi ordering, nested scripts, the validity of the `0.5` baseline band, or the remaining evidence-quality matrix. The `0.5` baseline band remains an implementation parameter, not a validated measurement standard.

### 20. M1-B evidence-quality follow-up — incomplete token geometry and baseline-band boundary

After the focused run in §19, code inspection identified an evidence-quality gap in neutral base/group classification: when a token had missing position measurements, the resolver could classify it as `baseline` if its remaining measured offsets were within the baseline band. A token with no measured offsets could also fall through to `baseline`. That allowed incomplete geometry to be used as evidence for a base candidate.

The resolver now classifies any partially measured or wholly unmeasured token as `unresolved`. It does not synthesize a baseline state from absent measurements. The resolver rule version was advanced from `1.2` to `1.3` so derived neutral candidate identities reflect the changed rule.

Two focused regression/qualification tests were added:

1. Remove one character position from a multi-character ordinary base token and assert that the missing source observation cannot appear in any neutral base candidate for the raised `123` group.
2. Exercise offsets at `-0.5`, `+0.5`, and just outside both boundaries (`-0.500001`, `+0.500001`) to make the current inclusive baseline-band boundary explicit.

**Implementation commits:** `134ba63b10f5b23193fb3520bce6cec0aa563b00` (incomplete-evidence abstention), `cbb529a5ef316cb840557a39ff9272cf5084a594` (resolver rule version 1.3).  
**Acceptance-test commits:** `00f5299b98099c47df9cb24063e3497ee10ebebd`, `bb4194d78548e21f7dfe1baa62a1570b5213db7a` (formatting only).  
**Validation status at the time of implementation:** the new tests had not yet been run; the earlier push workflow runs 836–838 were cancelled. The owner has since reported a focused SD-06 run of `24 passed, 26 deselected, 1 xfailed, 6 warnings in 130.96s (0:02:10)` on 2026-12-15. The exact command and tested commit were not included with that result, so this record treats it as owner-reported focused-suite evidence, not commit-pinned CI evidence. The incomplete-token and boundary follow-up is therefore no longer marked as wholly unrun, but its precise commit association and warning details remain unverified. This result does not calibrate the `0.5` band, qualify native vertical writing or bidi, or close M1-B.


### 21. P4 math closure carry-forward — investigate the `0.5` baseline band

**Status:** open; must be addressed before P4 math is closed.

The `0.5` baseline band used by M1-B neutral script-position/base-group candidate generation is not to be treated as a qualified measurement threshold. Its appearance in controlled fixtures and the inclusive-boundary regression test establish only current implementation behavior. They do not establish that the value measures baseline displacement correctly across an arbitrary target population of documents.

**Required work before P4 math closure:**

1. Revisit the measurement contract that produces the offset consumed by the resolver. Trace its units, normalization (if any), coordinate frame, baseline/reference construction, writing-direction basis, and dependence on captured font/span geometry. Do not assume that “coordinate units” are comparable across documents until the source implementation proves what they mean.
2. Determine whether a baseline-vs-raised/lowered decision can be derived from source-supported, document-relative geometry and an explicit measurement-uncertainty/error model, rather than a universal fixed band. Keep raw geometry, derived measurements, and uncertainty/provenance distinct.
3. Define the conditions under which the available evidence is sufficient to classify a token as baseline, raised, or lowered. If the measurement model cannot establish the distinction, the resolver must abstain or preserve an indeterminate/unresolved disposition; it must not convert missing or incomparable evidence into baseline evidence.
4. Reassess whether the fixed `0.5` band should remain as a narrowly scoped implementation parameter, be replaced by a principled bound derived from the measurement model, or be removed in favor of abstention where no defensible bound exists. Any chosen behavior must have an explicit contract and versioned derived identities.
5. Update the implementation, tests, and design/progress documentation to reflect the resulting measurement contract before declaring the P4 mathematical-notation work complete.

**Evidence principle:** no finite collection of PDFs, however carefully selected or held out, can prove a universal threshold for arbitrary documents. Real and generated documents may be useful to expose counterexamples, exercise known coordinate/typography conditions, and falsify assumptions; they must not be presented as establishing universal validity. The objective is a defensible measurement model with explicit limits and abstention—not tuning `0.5` to make a sample corpus pass.

This item is a P4 math closure dependency, not a request to expand the corpus until the fixed value appears stable. It does not itself qualify the current implementation or close M1-B.


### 22. M1-B remaining work and closure plan — updated 2026-12-15

**Current disposition (superseded by §35):** nested neutral script hierarchy and the SD-05 raised-unit false-positive correction are implemented, and the owner reports that the final regression was run. The `0.5` measurement/baseline-reference qualification is deferred by agreement. The current M1-B support claim is English-only; Chinese and other languages, native vertical writing, and bidi/multilingual behavior are out of scope. Rotated English remains in scope. See §35 for the current decision and evidence boundary.

#### 22.1 Current implementation facts and verified progress

- The graph builder projects character origins and bounding boxes into a local along/normal frame using the captured line direction. It retains the declared coordinate-space string, writing direction and optional writing mode.
- The current line reference is the median normal origin of characters belonging to the largest captured TextPage span-font-size cohort. If no valid span sizes are available, it falls back to the median of all measured characters.
- The neutral base-candidate generator retains `0.5` only as a provisional grouping heuristic and labels its output `measurement_status="unqualified"`. The accepted SD-05-backed script-structure path now abstains unless the position classification and measurement uncertainty are qualified. The inclusive-boundary test documents provisional grouping only.
- Missing/partial token positions now abstain from baseline membership. The resolver rule version is `1.3`.
- Grammar-independent neutral base/group candidate generation is implemented. It preserves competing contiguous same-owner predecessor groups, validates source/edge lineage and refuses cross-owner attachment.
- The latest owner-reported focused run remains `24 passed, 26 deselected, 1 xfailed, 6 warnings in 130.96s (0:02:10)`. It predates the latest code/test edits. The raised-unit-numeral xfail marker has since been removed in test code because the new resolver measurement gate should abstain; this has not yet been executed. The six warning details and exact tested commit remain unknown.

#### 22.2 Historical M1-B activities (status superseded by §35)

1. **Replace the unqualified baseline-band measurement contract.** Trace and document the meaning/units of every input to `normal_offset_from_line_reference`. The current values are projected coordinates in the captured PyMuPDF text coordinate frame; the code does not normalize them by font size or character height. The line reference is an inferred largest-span-size cohort median, not a provider-declared baseline. The capture contract currently supplies no explicit coordinate error/precision bound. Do not tune `0.5` against any finite PDF set. Define a source-supported reference/uncertainty contract; if no defensible error bound or baseline reference exists, preserve the raw measurement and abstain from baseline/raised/lowered classification. The SD-06 solution design was amended in commit `bd4b21d28b6c4d0176f2144a9ab1bc2285c57b3f` to make this constraint explicit.

2. **Remove unsupported fallback certainty.** Reassess the all-character-median fallback when span font-size evidence is unavailable. It can mix baseline and displaced populations and produce a plausible-looking reference without supporting evidence. The replacement must expose reference provenance and an explicit unavailable/ambiguous outcome rather than silently synthesizing a baseline.

3. **Make baseline/reference provenance and measurement disposition auditable.** The current graph exposes a flat `unmeasured_character_ids` collection, which does not explain whether a character was unmeasured because of missing source order, missing/conflicting line direction, missing origin, missing/invalid bounds, missing coordinate space, unavailable baseline reference or unsupported writing progression. Add reason-specific dispositions (or an equivalently explicit typed contract), preserve exact observation IDs and include the new evidence in graph identity/versioning.

4. **Qualify native vertical writing.** The current implementation retains `writing_mode`, but the current controlled generator does not expose a native vertical-writing control. Rotated Latin is not a substitute. Add a real captured vertical-writing case with independently inspected source geometry, verify the local progression/normal basis for the captured `wmode`, and abstain if the transform or progression is not established. This is a specific behavior qualification, not a claim of universal document coverage.

5. **Qualify bidirectional text and logical attachment order.** The current SD-06 fixtures do not control bidi levels or mixed-direction runs. Add a source-backed bidi case and verify that base search follows the established logical/source sequence rather than visual left/right proximity. Do not join RAWDICT and text-trace collections by array index; any text-trace correlation must use documented source/sequence evidence and retain independent identities.

6. **Qualify nested script groups.** The SD-06 design explicitly permits a script to become the base of another script only when source geometry supports nesting. The current M1-B tests cover multi-character groups and ambiguous predecessor groups, but not nested scripts. Add positive, negative and ambiguous nested-script cases; preserve alternatives and abstain when the hierarchy is not uniquely supported.

7. **Separate neutral SD-06 success from the SD-05 unit false positive.** Keep the unit-style negative control. The prior owner run recorded an xfail because SD-05 admitted a raised unit numeral as a script structure without unit semantics. The new resolver gate blocks acceptance while measurement uncertainty is unavailable, and the test marker has been changed to an ordinary assertion; this is not yet validated. The underlying SD-05 grammar acceptance remains separately tracked and must be resolved or explicitly dispositioned before end-to-end mathematical notation closure.

8. **Complete the evidence-quality matrix.** Retain the already implemented cases for horizontal and both rotated directions, mixed font sizes, multi-character raised/lowered groups, skewed displaced populations, incomplete token geometry, invalid/missing origin and bounds, conflicting direction records, footnote/ordinal/unit negatives, ambiguous base alternatives, deterministic output and owner-boundary abstention. Add explicit coverage for reference unavailability/ambiguity, reason-specific abstention, vertical writing, bidi and nested scripts. Ensure native span superscript flags remain distinct from measured position and semantic role.

9. **Reconcile scope and versions.** Any changed reference method, disposition schema, resolver behavior or candidate identity must advance the appropriate producer/rule version and be represented in deterministic graph/resolver identities. Preserve existing P2 source locators, nested paths, canonical owner boundaries and backward-readable historical evidence. No P1 profile extension is justified unless the new measurement contract demonstrates a specific archived-evidence gap that cannot be handled by abstention.

#### 22.3 Historical testing and closure gates (status superseded by §35)

Testing is held pending the owner's explicit approval. Once approved, the validation sequence should be:

1. Run the focused SD-06 selection in `tests/unit/pipeline/v1/specialists/test_notation_relationships.py`; inspect all six warning details and verify the unit-style negative control now passes without an xfail marker.
2. Run the complete `test_notation_relationships.py` module, not only the `-k sd06` subset, to detect interactions with SD-05 candidate and structure behavior.
3. Run the relevant notation evidence/resolver specialist tests affected by any changed graph or resolver contract.
4. Run the targeted controlled-PDF capture/archive/reload tests for each newly added vertical, bidi and nested-script fixture.
5. Run the repository CI workflow for the final implementation commit and inspect the exact commit, job results and artifacts.

M1-B closure requires all of the following: (a) the baseline/reference and uncertainty contract is explicit and does not depend on a universal fixed tolerance; (b) unsupported/missing/contradictory evidence produces reasoned abstention; (c) horizontal, rotated, native vertical and bidi progression are qualified only within their demonstrated scope; (d) multi-character, ambiguous and nested base/group alternatives preserve exact source lineage and owner boundaries; (e) semantic negative controls remain neutral at SD-06 and the SD-05 unit false positive is tracked separately; (f) deterministic identities/versioning and source accounting pass; and (g) the approved test/CI evidence is recorded against the exact tested commit.

**No test command or CI run was executed for this update.** M1-B remains open pending implementation of the above items and the owner's approval to test.


## Addendum A — M1-B remaining activities, implementation scope and closure gates

**Added:** 2026-12-15  
**Status:** implementation work in progress; test execution remains subject to the owner's explicit approval. This addendum supersedes any implication in earlier increment notes that the existing `0.5` band or largest-span-size reference is an accepted measurement contract.

### A.1 Remaining activities and required outcomes

1. **Baseline displacement measurement contract (`0.5`).** Do not use the fixed `0.5` value to emit a qualified baseline/raised/lowered classification. It may remain temporarily as a provisional candidate-grouping heuristic only if every resulting candidate is explicitly marked unqualified and blocked from accepted semantic structures. Preserve raw local-axis offsets; qualify a position only when a source/provider contract supplies a defensible measurement-uncertainty bound and a baseline reference with traceable provenance. The current P1/P2 capture path supplies floating-point origins/bounds and span style, but no declared coordinate precision/error bound. Do not infer such a bound from float decimal places, font size, observed character spread, or a finite PDF corpus. If the contract remains unavailable, the resolver must abstain.

2. **Baseline-reference provenance.** The current largest-span-font-size cohort median is a hypothesis, not a provider-declared baseline. The previous all-character-median fallback is not admissible as a substitute when span sizes are missing. Retain the method and exact source members for any reference hypothesis; if no defensible reference exists, report it unavailable rather than manufacture one.

3. **Reason-specific abstention.** Replace the opaque-only `unmeasured_character_ids` interpretation with an identity-bound per-character disposition distinguishing at least: missing source order, missing coordinate space, missing origin, missing/invalid bounds, missing line metadata, missing/invalid direction, conflicting line metadata, unsupported writing mode, unavailable baseline reference and unavailable measurement uncertainty. Preserve the legacy ID inventory only as a derived compatibility view, and include dispositions in graph identity/versioning.

4. **Native vertical writing.** Retain the source `wmode` and direction and use their declared local basis only when the evidence establishes it. Add an actual captured native-vertical source case before claiming qualification. The current generator has no native vertical-writing control and rotated Latin is not equivalent. Where source evidence cannot establish the writing progression, abstain.

5. **Bidirectional and mixed-direction text.** Do not infer logical base order from visual x/y proximity. The current capture-to-spatial evidence path does not expose a validated bidi-level/logical-run contract for SD-06. Add source-backed bidi evidence/capture only after establishing the provider's exact fields and ordering semantics. Until then, preserve source order and abstain from attachment when visual and logical order may differ. Never positional-join RAWDICT and text-trace arrays.

6. **Nested scripts.** Extend neutral candidate generation so a script group may be a possible base for another script only when a source-supported position hierarchy and adjacency lineage establish that relation. Preserve alternatives and source lineage; do not infer nesting from sequence alone. Add positive, negative and ambiguous cases once the position classification contract can distinguish the levels.

7. **SD-05 unit false positive.** Keep the raised-unit-numeral negative control. The previous xfail marker is removed in the current test changes because the resolver now abstains before accepting script structures when measurement uncertainty is unavailable. This fail-closed guard is not a grammar fix: the SD-05 grammar acceptance remains separately tracked and must be fixed or explicitly dispositioned.

8. **Evidence-quality and deterministic replay matrix.** Retain existing horizontal, mixed-font, multi-character, rotated, missing/contradictory geometry, semantic negative, ambiguous predecessor and owner-boundary cases. Add reason-specific disposition, missing reference/uncertainty, native vertical, bidi and nested-script cases where the source contract can support them. Verify graph/resolver identity changes, exact P2 lineage, archive reload and deterministic replay.

### A.2 Implementation order

- First implement typed measurement/reference provenance and reason-specific abstention. Remove the fixed threshold from qualified positional classification; any temporary heuristic may generate only explicitly unqualified candidates. Until an explicit uncertainty bound exists, raw projections remain measurements only and cannot become accepted baseline/raised/lowered evidence.
- Next inspect the installed PyMuPDF version/API and archived capture contracts for native vertical and bidi fields. Add source-backed capture/model support only for fields actually available and semantically defined. Do not invent synthetic provider metadata and then call it qualification.
- Then extend nested neutral attachment alternatives against the resulting explicit position hierarchy.
- Separately resolve the SD-05 unit false positive at the grammar/production boundary.
- Advance producer/rule versions and deterministic identities whenever the measurement, disposition, capture or resolver contract changes. Preserve historical source locators and avoid destructive archive rewrites.

### A.3 Approval-gated validation

No test command, test suite, or CI workflow is to be run until the owner explicitly approves test execution. Test code may be authored and reviewed in the meantime. When approved, run the focused SD-06 selection, the full notation-relationship module, affected notation evidence/resolver tests, controlled capture/archive/reload tests, and final CI against the exact commit. Record command, commit, result, warning details and all expected failures.

### A.4 Closure criteria

For the current English-only scope, M1-B acceptance covers the implemented neutral nested-script candidate hierarchy, source-lineage/owner-boundary and ambiguity controls, the SD-05 raised-unit false-positive correction, and owner-reported final regression. The `0.5` measurement/baseline-reference qualification is explicitly deferred by agreement and is not represented as solved. Chinese and other languages, native vertical writing, and bidi/multilingual behavior are excluded from the current support claim; rotated English remains in scope. Any future expansion of scope must reopen the corresponding evidence and qualification work.

**Important:** the current source does not provide a coordinate measurement-error bound or a bidi-level contract. If those remain unavailable, correct implementation is explicit abstention and a documented qualification boundary—not invented evidence. Such an abstention-safe implementation may still leave M1-B open; this addendum is not itself a closure declaration.


### A.5 Implementation and test-authoring progress (not yet executed)

The following changes have been committed on `feat/dev_canonical_model_impl_p4` after this addendum was recorded:

- **Graph evidence provenance:** `notation_relationships.py` now records the baseline-reference method and exact reference observation IDs on every script-position measurement. It explicitly labels the current measurement uncertainty as unavailable and the position classification as unqualified. The all-character median fallback is retained only as an explicitly unqualified reference hypothesis; it is no longer silently represented as a baseline fact.
- **Reason-specific abstention:** the graph now carries `measurement_dispositions` for unmeasured characters and validates that this inventory exactly matches the legacy `unmeasured_character_ids` view. Missing source order, coordinate space, origin, bounds, invalid geometry and unavailable/conflicting line basis have distinct reasons. These dispositions participate in graph identity. Relationship producer rule version advanced to `2.4`.
- **Writing-mode precondition:** line projection now requires an explicit supported PyMuPDF writing mode (`0` or `1`) as well as a valid direction vector. Missing/unsupported writing mode fails closed. A synthetic local-axis test checks the `wmode=1` projection arithmetic; it is explicitly not native-vertical PDF qualification.
- **Resolver fail-closed gate:** accepted SD-05-backed script structures now require a qualified position classification and a bounded source-supported measurement uncertainty. The current capture contract supplies neither, so script structures remain unresolved. Resolver rule version advanced to `1.4`.
- **Provisional neutral hypotheses:** the legacy `0.5` value is named/documented as a provisional grouping heuristic only. Neutral base candidates carry `measurement_status="unqualified"`; they are not accepted structures. The heuristic remains open for replacement/removal under the measurement-contract investigation.
- **SD-05 unit negative control:** the strict xfail marker was removed because the resolver now abstains before accepting a script structure when measurement uncertainty is unavailable. This is a fail-closed integration guard, not proof that the SD-05 grammar itself has been corrected.
- **Tests authored/updated:** reason-specific geometry-abstention cases; reference-method/provenance assertions; explicit vertical-basis arithmetic; resolver abstention for unqualified measurements; the equation-corpus assertion changed from accepting script structures to preserving unresolved source evidence; and the unit negative control is now an ordinary passing expectation once tests are run.

**Implementation commits:** `d0995d5f0b32e4bb30ec94ee8a4efb7be6ee6ffc` (graph provenance/dispositions), `cd15969249d1affd2a8a5da6901f16e7c4a26ef2` (resolver fail-closed gate), `44391eb13673f6834cef7a65e013963ebcf32974` (explicit writing mode), `03f85cb75f83e41b97d802a59604f8da270a25d0` (provisional heuristic labeling).

**Test commits:** `c0a680e82cb1285d5ebc5946115c5b41b53f8dd0`, `e5a8eacefed2436c9185a25c871ea8dc463e608d`, `b51f88c9ecd482f3214a8ec9c89cafc83a594439`, `2756c3608ec9f746e2f209026d63dbd016abef42`, `cb660484471a4ce02f8299ed47bae19ca0dd3802`, `0604328c8f962bfb7bbbb91f925094e39de28397`, `9c9b494a6bd2228d11625f68ffa6e3d2a2d52116`.

**Validation status:** the earlier implementation/test state was validated by the owner in §23. The subsequent nested-script and SD-05 unit-grammar changes recorded in §§24–25 have not yet been executed; the §23 run does not cover them.

**Remaining hard blockers:** the repository's current capture contract still has no declared coordinate measurement-error bound; no native vertical PDF fixture/capture control has been added; and no validated bidi-level/logical-run contract is present. Nested neutral candidate hierarchy is now implemented but awaits owner validation. The new synthetic `wmode=1` test validates projection arithmetic only. The current state is safer because it abstains from accepted script structures, but it is not M1-B closure and does not establish a universal replacement for `0.5`.

### 23. M1-B full notation-relationships module validation — owner-reported result

**Date:** 2026-12-15  
**Tested implementation commit:** `0aa808cb621eaccc2eb376b7266fdc6375f4441d`  
**Exact command:**

```bash
uv run pytest -q tests/unit/pipeline/v1/specialists/test_notation_relationships.py
```

**Owner-reported result:**

```text
59 passed, 6 warnings in 719.71 seconds (11:59); exit code 0
```

The owner reported that no files were changed by this test run. This is a successful full-module validation of the committed notation-relationships test file, including the corrected SD-06 ambiguous-base and owner-boundary specifications. It supersedes the earlier statement that the latest test changes were unexecuted.

**Evidence boundary:** this run validates the module at the stated commit. It does not establish M1-B closure, qualify the provisional `0.5` grouping band, prove a source-supported baseline/measurement-uncertainty contract, qualify native vertical or bidi writing, or implement nested script hierarchy. The six warning details were not provided and remain unreviewed.

**Next implementation priorities, retaining the existing M1-B scope:**

1. Implement neutral nested-script candidate hierarchy with source-order adjacency, geometry-backed parent/child alternatives, exact token/observation/edge lineage, same-owner constraints, deterministic identities, and positive/negative/ambiguous cases. Do not assign exponent/subscript semantics or convert unqualified geometry into accepted structures.
2. Correct the SD-05 raised-unit-numeral false positive at the grammar/production boundary. Preserve legitimate juxtaposition controls; do not treat the resolver's fail-closed measurement gate as the grammar correction.
3. Keep the `0.5` measurement question open for P4 math closure. Native vertical and bidi remain explicitly unqualified until their provider evidence contracts and controlled captures are established.

No tests or CI were initiated by this documentation update.

### 24. M1-B nested neutral script hierarchy — implementation authored, validation pending

**Status:** implementation and controlled tests committed; no post-change test execution is recorded.

The neutral resolver now represents nested script attachments as an explicit candidate hierarchy rather than flattening all adjacent raised/lowered tokens into one group or restricting every base to the ordinary baseline.

**Implementation behavior:**

- Adjacent script tokens remain one provisional group only when their measured normal offsets remain within the existing provisional grouping band and a provider-sequence edge establishes adjacency.
- A distinct normal displacement level may form a separate nested script candidate. Its immediate predecessor may itself be a raised/lowered script group when same-owner, same-line provider sequence and distinct local normal displacement support that alternative.
- Each base alternative records its relative raised/lowered position and, when the base is itself a prior script candidate, the exact parent attachment candidate identity.
- Parent references are checked against the candidate set for exact token-group/source-observation identity, same canonical owner, and strict source-order precedence. Candidate identity includes the hierarchy and the resolver rule version advanced to `1.5`.
- The geometry remains explicitly unqualified. These are neutral alternatives only; no exponent/subscript semantic role or accepted structure is emitted. The provisional `0.5` grouping band remains unqualified and is not promoted to a measurement standard.

**Controlled cases authored:**

1. Parent and child scripts on the same side of the line reference, with the child at a distinct normal level.
2. Parent and child scripts on opposite sides of the line reference.
3. Adjacent raised tokens at the same level remain one multi-character script group, not a nested hierarchy.
4. A competing predecessor is retained as an alternative alongside the nested parent candidate; no parent is selected.
5. Nested parent references are rejected when base and child tokens belong to separate canonical owners.
6. Existing general canonical-owner boundary and deterministic replay coverage remains in force.

**Implementation commits:** `3eee73fb4035104674fd737504493cb520eb6a14`, `d498a116a890cdc7954a6f8b90ef3e77d0fa3a2d`, `ebbb47b54143ff29f0ad1a1250dd5eae167a18d8`, `8ed3bbcc0018e37f547d8fb3de3d4bba383eb79d`.  
**Fixture/test commits:** `03d475d2c145a20684120874f1b00029da42e1b1`, `facfefc74b6fc9d73da8e721c9072e4589f113c2`, `90b06c835546e74f22136e7189e0b575ec0da243`, `3531205299e1f7ffdfb11354a34c0ea9b01042d4`, `339b99fd91a8ff903c425ff01e16ee86ab6b8383`.

**Qualification limit:** a difference between two measured offsets is still interpreted through an unqualified provisional grouping rule. The new hierarchy preserves possible structure and lineage; it does not qualify that hierarchy as a true mathematical nesting decision. Native vertical and bidi remain outside the demonstrated support.

### 25. M1-B SD-05 raised-unit false-positive correction — implementation authored, validation pending

**Status:** targeted grammar correction and positive/negative tests committed; no post-change test execution is recorded.

The SD-05 candidate builder now preserves a V1-owned, explicitly versioned, bounded unit vocabulary (`UNIT_VOCABULARY_VERSION="1.0"`) as a non-exclusive `unit_candidate` lexical alternative. It does not import the legacy `pipeline/document` implementation or treat the bounded list as a complete SI registry.

For tokens with a unit alternative, the generic single-symbol-plus-number juxtaposition rule and generic script-attachment production are withheld. This prevents recognized unit forms such as `m2`, `m²` and `kg2` from being promoted to generic variable multiplication or generic script attachment solely by adjacency. Other lexical alternatives remain preserved, so a unit symbol is not declared semantically to be a unit in every context.

The existing positive `y23` juxtaposition control remains recognized. When a unit alternative blocks generic productions and no configured quantity/unit production matches, the candidate remains `insufficient_evidence` with an explicit diagnostic that the unit lexical alternative was preserved. The candidate/token rule versions advanced to `1.2` and `1.1`, respectively; the unit vocabulary version is included in the lexical alternative rule ID and therefore in deterministic candidate identity.

**Scope limit:** this is a targeted false-positive guard for the bounded V1 unit vocabulary, not a complete quantity/unit grammar or dimensional interpretation. Unit symbols outside the declared vocabulary remain an open lexical-profile gap and must not be assumed covered.

**Implementation commits:** `b53171dd8a26835357a9b2e58e9460c2366a2f90`, `6fb861f000dc08d8846784b0b4163e546a21689a`, `d0b1e79c5301ed3348293ca2188f80d2dd90c136`.  
**Test commits:** `2a9036cd2decaae2dc6f5e860e60b56306bc8264`, `9488fd5a97112e77d94d8532d7bd2b8123e13204`, `4b51292c99d0a3ee8a970d18f94fb1aef61edf36`.

**Validation still required:** run the targeted nested-script, SD-05 grammar and unit-negative-control tests, then the full notation-relationships module and affected notation candidate/resolver suites. Review the six warnings from the prior §23 run when their details are available. No tests were executed for §§24–25 during this implementation.


### 26. SD-06 ambiguity and canonical-owner test-oracle correction

**Status:** test and controlled-fixture corrections committed; execution pending owner approval.

Two SD-06 test contracts were tightened without changing resolver production behavior:

1. The ambiguous-predecessor test now scopes its `NotationRelationDecision` assertion to the raised numeral's source observation. The resolver's source-supported measurement gate emits an **unresolved** decision before it evaluates predecessor-edge ambiguity. Competing base alternatives are represented independently by the neutral `script_attachment_candidates` collection, where the test continues to require an ambiguous candidate preserving both `x` and `y`. The test no longer conflates neutral geometric alternatives with semantic relation decisions.
2. The owner-boundary test now uses a dedicated controlled PDF case containing two separate `inline_text` provider elements: the baseline text `x y` and the raised numeral `2`. This gives the capture path distinct provider block/line positions for canonical owner construction. The test uses the normal block/line owner grouping path rather than forcing separate span owners within one inline text line. It then verifies distinct source-address ownership, absence of a cross-owner provider-sequence edge, and absence of any neutral base candidate attaching `2` to `y`.

No resolver logic, position qualification, candidate semantics, or production rule versions were changed. These are corrections to the test oracle and its source fixture, not evidence that the unqualified measurement contract has been solved.

**Validation:** no pytest command or CI workflow was run for this update. The owner must run the two corrected tests first, then the full notation-relationships module, and report results against the resulting commit. M1-B remains open.
### 27. SD-06 owner-boundary and same-level tokenization test-oracle correction

**Status:** test and controlled-fixture corrections committed; execution pending owner approval.

Two further failures reported from the full notation-relationships module at `6e0c71f7` were caused by fixture/tokenization assumptions, not by evidence of a resolver production defect. The corrections are limited to the test oracle and controlled fixture:

1. **Nested script owner boundary:** the previous test combined `separate_span_owners=True` with a fixture whose base and each script character were emitted as separate provider spans. That arrangement gave the script characters different canonical owners, so no multi-character script group could exist. A new controlled case, `nested_script_owner_boundary_negative`, uses two provider blocks/owners. The external baseline symbol `x` belongs to the first owner. The second (script-owning) block contains ordinary baseline text `yz ` followed by raised `ab`; the ordinary text establishes the local line reference, and the whitespace prevents `yz` from becoming the immediate base predecessor. The test checks that `x` and `ab` have different owner paths while `yz` and `ab` share an owner, then requires the `ab` script group with no base candidates and no accepted structure. This tests that script grouping can be established within an owner without allowing a base from another owner. The preceding fixture revision incorrectly placed all baseline evidence in a different owner from the script, but position references are owner-scoped; the raised-only script owner therefore had no baseline reference and produced no script group. The current fixture corrects that ownership/reference mismatch.

2. **Same-level adjacent scripts:** the candidate tokenizer intentionally treats adjacent alphabetic characters as one whole token. The observed group `("ab",)` is therefore the expected representation; the prior `("a", "b")` assertion incorrectly prescribed character-level tokenization. The test now asserts the single `ab` token group and excludes separate `a` and `b` groups, while retaining the no-nested-parent assertion.

No resolver implementation, candidate semantics, qualification contract, or production rule versions changed. The changes align the controlled fixture and assertions with the existing provider-span ownership and tokenizer contracts.

**Validation:** the fixture JSON and committed source content were statically checked after the updates. No pytest command or CI workflow was run. The owner should run these two tests first, then the full notation-relationships module, against the final commit. M1-B remains open.

### 28. M1-C implementation and controlled qualification increment — 2026-12-15

**Status:** implementation and test authoring committed; owner-run validation pending. No pytest command was run by the assistant.

**Production changes.**

- src/learning_platform/pipeline/v1/specialists/notation_relationships.py
  - Advanced RELATIONSHIP_RULE_VERSION from 2.4 to 2.5.
  - Decoupled provider_sequence from glyph geometry and coordinate-space qualification. Source-order adjacency now retains a character whose bounds/origin are unavailable. If source order is incomplete for a known provider line, sequence candidates for that line are withheld; if the line cannot be identified, sequence candidates for that owner are withheld rather than bridging an unknown position.
  - Removed the fixed 0.25 page-y-extent and positive-page-x-extent gate for provider line drawing components. All valid, frame-addressed provider line primitives can contribute neutral projection candidates. Added drawing_along_extent beside drawing_normal_extent; no primitive orientation or mathematical role is inferred.
- No P1 capture profile, P2 source-index/resolver, canonical owner, or SD-18 production contract was changed.

**Controlled tests authored.**

- tests/unit/pipeline/v1/specialists/test_notation_relationships.py
  - Clear LOS and one-/multiple-intervening-observation cases.
  - Cross-owner obstruction while keeping candidate endpoints within one canonical owner.
  - Exact P2 locator crosswalk for candidate endpoints and intervening observations.
  - Non-LOS cross-line projection candidate retained when a captured glyph lies between endpoint centers; visibility remains not_evaluated.
  - Provider sequence retained with missing glyph geometry and withheld when source order for the line is incomplete.
  - Vertical drawing primitive with zero page-x extent and a 30-page-unit normal extent remains available as neutral projection evidence.
  - Two-column/spanning-band SD-18 map reuse, traversal/column references and accounting parity.
  - Rotated-English graph test asserts exact layout-map identity and traversal disposition.
- tests/unit/pipeline/v1/specialists/test_page_layout.py
  - Positive bounds intersection and containment assertions.
  - Exact edge-contact versus corner-contact measurement controls.
  - Renamed the negative-x line-direction column test so it cannot be mistaken for bidirectional-language coverage.

**Validation boundary.** These are authored acceptance controls, not passing test results. The owner must run at least:

    uv run pytest -q tests/unit/pipeline/v1/specialists/test_page_layout.py tests/unit/pipeline/v1/specialists/test_notation_relationships.py

Then inspect all warnings and failures, especially the generated LOS blocker geometry, the expected two-column spanning traversal, and the vertical drawing-component projection. If a generated control does not capture the expected provider blocks/lines or exact geometry, correct the fixture/test oracle before changing production behavior. Do not mark M1-C qualified solely because tests pass: the unsupported above/below, generic alignment/edge-proximity and row relation families remain explicit scope gaps pending a separate evidence-backed decision.

**Changed-file identities at authoring time.**

| File | Blob SHA |
|---|---|
| src/learning_platform/pipeline/v1/specialists/notation_relationships.py | 53718df816451372b941d56f58638bbf2b005e38 |
| tests/unit/pipeline/v1/specialists/test_notation_relationships.py | 432842ff50da6272596b281ea8604fbb1591b59e |
| tests/unit/pipeline/v1/specialists/test_page_layout.py | c685cadfa93c2913eb25c2628538690d0f278dab |

### 29. M1-C C1/C2 — geometry-only relations and row hypotheses — 2026-12-15

**Branch:** `feat/dev_canonical_model_impl_p4`  
**Implementation status:** authored; owner-run validation pending.  
**Relationship producer:** `notation_relationships`, rule version `2.6`.  
**Capture compatibility:** no P1 profile, archive, P2 source-index/resolver, canonical owner or SD-18 production contract change.

This increment closes the design-to-code gap for C1 and C2 without introducing semantic equation interpretation or paint/visibility inference. It consumes the existing `PageSpatialMap` and exact `PageLayoutMap` passed by the caller. Every emitted candidate endpoint and row member is an existing spatial observation; P2 identity and nested locator remain on that observation and are not regenerated.

#### 29.1 C1 — page-relative above/below

The new `page_above_below` relation is stored in the separate page-wide `page_geometry_candidates` collection, not in the owner-bounded notation/equation candidate edges. It is based on the explicitly qualified captured y-down page text coordinate frame, never on the text writing-direction vector. It is emitted only when `PageFrameEvidence.text_coordinate_space` is exactly `mupdf-top-left-y-down-unrotated`, the observation coordinate-space label matches it, and a displayed page rectangle is present. Other or unknown axis conventions abstain. Page-y therefore means the y axis of that declared unrotated page text frame, not the rotated/displayed page rectangle frame. A missing frame or mismatched coordinate-space label produces abstention for this relation family; no transform is inferred from page rotation, CropBox, MediaBox or text direction. Each endpoint retains its owner-attribution status and owner path, but the page geometry relation may cross canonical owners.

The producer uses a nearest vertical-neighbor sweep. Candidate endpoints must have horizontal interval overlap or exact horizontal contact, and their page-y centers must differ. The upper observation is the source and the lower observation is the target. Measurements preserve page-y center displacement, vertical interval gap/overlap and horizontal interval overlap. Overlapping bounds and exact contact are measurements, not forced into a positive-gap classification. This is a local candidate relation, not an exhaustive all-pairs ordering of every observation on the page.

#### 29.2 C1 — generic alignment and edge proximity

The new `alignment_edge_proximity` relation is stored in the separate page-wide `page_geometry_candidates` collection. It is emitted between local nearest neighbors found by horizontal/vertical projection sweeps and a separate diagonal-corner sweep for pairs with positive gaps on both axes. Comparisons require a shared declared coordinate-space label, but do not require a shared canonical owner. Both endpoints retain their exact owner-attribution status/path so later consumers can apply their own ownership gates without losing page context. No font-size, page-size, fixed-point, ratio or learned distance threshold is introduced. The nearest neighbor may be distant; its separation remains a measured value rather than a pass/fail decision.

Each candidate records:

- signed x-min/x-max/y-min/y-max edge offsets and x/y center displacement, without assigning screen-left/screen-right or visual-top/visual-bottom semantics;
- horizontal and vertical interval overlap, including negative overlap values for disjoint intervals;
- non-negative horizontal/vertical gaps and minimum rectangle separation;
- exact x-min/x-max/y-min/y-max edge-coincidence flags;
- a nearest-edge-pair descriptor, including directional edge pairs and corner cases.

The projection sweeps group observations by primary-axis center, then use a binary search over orthogonal-axis centers to find the nearest interval-overlapping neighbor in each direction. A separate diagonal sweep finds local corner-separated neighbors whose x and y intervals are both disjoint. Exact coincident-center pairs are retained as a bounded adjacent chain. It emits a bounded local-neighbor graph, not every pair of observations. This is deliberate: a full all-pairs proximity graph on a long text line grows quadratically and would turn a neutral evidence stage into an unbounded workload. The graph builder now accepts `max_geometry_comparisons` (default 1,000,000), bounding nearest-neighbor checks, row membership expansion and distinct interval-group pair measurements; exceeding this budget or the shared candidate-edge limit raises and returns no partial graph.

#### 29.3 C2 — overlap-based row hypotheses

The new `RowHypothesis` output is separate from `PageLayoutMap` regions/columns and from notation semantic structures. It is generated from bounded text-character, drawing-component and image-occurrence observations that share the declared page text coordinate frame. It is page-wide and does not require one canonical owner.

The producer sweeps page-y intervals across all eligible page observations in the same declared page text frame and emits maximal cliques: each hypothesis contains members whose vertical intervals have positive pairwise overlap. Exact vertical edge contact has zero overlap and is retained by C1 geometry, but is not sufficient to merge observations into one row hypothesis. Hypotheses may include observations from different canonical owners or observations without canonical owner attribution; `owner_scope` records `single_owner`, `cross_owner` or `contains_unattributed`. Exact observations sharing an identical vertical interval are compressed into `RowIntervalGroup` records. Pairwise overlap/gap measurements are retained between distinct interval groups; within-group pair measurements are exactly derivable from the group’s shared top/bottom interval. This avoids materializing a quadratic number of identical per-character pairs for a long text row while preserving exact member IDs and exact geometry. A tall observation may occur in multiple maximal cliques. The producer counts these memberships and marks affected hypotheses `competing_memberships`; it does not choose one row or force a single membership. A row hypothesis is not a numerator, denominator, matrix row, baseline, equation line or reading-order assertion.

The interval sweep preserves mixed-size observations because it uses captured bounds rather than center-distance or font-size thresholds. Zero-height intervals are excluded, and an exact edge touch does not qualify as row co-membership. It does not require font-size equality. Distinct interval-group pair measurements, rather than redundant per-character pair expansion, are included in the geometry-comparison budget; exceeding the budget fails closed.

#### 29.4 Identity, ownership and compatibility

- `RELATIONSHIP_RULE_VERSION` advanced from 2.5 to 2.6.
- Candidate identity includes the new relation kind; candidate payload identity includes all numeric measurements and string measurement labels.
- Row hypothesis IDs are deterministic from archive ID, P2 index digest, page, coordinate space, member observation IDs and rule version.
- The graph identity includes the complete sorted page-geometry-candidate and row-hypothesis payloads. Page geometry candidate endpoints must resolve to the graph’s exact owner-attribution records; unlike equation candidate edges, they may have different owners or be unattributed. Row membership and `owner_scope` must agree with those same attribution records, and ambiguity status must agree with cross-hypothesis membership counts.
- Existing page/layout identity checks, observation-inventory parity, canonical-owner boundaries, P2 nested locators and source accounting remain in force.
- Existing archives remain readable. No capture profile bump or archive migration is required for C1/C2 because these outputs are derived solely from already archived geometry.

#### 29.5 Controlled acceptance tests authored

Seven new tests were added to `tests/unit/pipeline/v1/specialists/test_notation_relationships.py`:

1. `test_c1_emits_page_relative_and_continuous_alignment_candidates_with_p2_provenance` — verifies relation families, measured offsets/separation, frame labels and exact P2 locator crosswalks.
2. `test_c1_abstains_page_relative_relations_when_page_frame_is_incompatible` — verifies frame mismatch suppresses page-relative relations while same-space neutral alignment candidates remain available.
3. `test_c1_edge_contact_and_diagonal_corner_proximity_keep_exact_measurements` — verifies exact shared-edge contact and positive-gap corner separation without a distance threshold.
4. `test_c1_page_relative_relations_use_page_axes_for_rotated_english_text` — verifies the page-y relation uses the captured page frame rather than the rotated text writing direction.
5. `test_c2_row_hypotheses_preserve_mixed_size_bridge_membership_and_pairwise_geometry` — generated PDF with small and large text plus a tall captured drawing component; verifies the bridge appears in competing row hypotheses and exact interval-group measurements are retained.
6. `test_c1_c2_geometry_comparison_budget_fails_without_partial_graph` — verifies the new geometry work budget fails closed.
7. `test_c1_c2_page_geometry_and_row_hypotheses_preserve_page_context_across_owners` — verifies page-wide candidates and row hypotheses can span owners while the existing equation candidate edges remain owner-bounded.

These tests are authored controls, not passing results. The owner must verify actual PyMuPDF capture of the generated rectangle and text geometry. The existing relationship and page-layout tests remain part of the regression surface.

#### 29.6 Owner-run validation commands

Run the new C1/C2 tests first:

```bash
uv run pytest -q tests/unit/pipeline/v1/specialists/test_notation_relationships.py -k 'c1 or c2'
```

Then run both complete focused specialist modules:

```bash
uv run pytest -q tests/unit/pipeline/v1/specialists/test_page_layout.py tests/unit/pipeline/v1/specialists/test_notation_relationships.py
```

Review warnings and failures. In particular, confirm that the generated mixed-size bridge PDF captures the rectangle as a bounded drawing component, that the page-frame coordinate labels match in the positive C1 fixture, and that the comparison-budget control raises before graph construction returns. No test command was run by the assistant.

#### 29.7 Explicit non-claims and next gates

C1/C2 do not implement C4. They do not infer paint visibility or occlusion. The existing LOS/blocker result remains geometric segment intersection, not visual occlusion. No full visual-occlusion or arbitrary-PDF completeness claim is made. C3 capture is now authored in §30; it preserves extended drawing and layered paint observations but does not evaluate compositing. M1-C remains open pending C3 owner-run validation, C4 qualification and further evidence/corpus review.



### 30. M1-C C3 — extended drawing context and layered paint evidence — 2026-12-15

**Status:** production changes and a controlled archive/P2 test are authored; owner-run validation is pending. C4 is not implemented.

#### 30.1 Current-state finding and rationale

The profile-v5 capture path called `Page.get_drawings()` and `Page.get_bboxlog()` without extended context/layer options. The archive already retained the bbox log and text trace as independent raw-facet collections, and retained each basic drawing record as a P1 native object/P2 source observation. The PageSpatialMap exposed bbox-log event type and bounds but discarded the optional-content layer value. It did not expose clip/group records as a distinct neutral observation kind.

This is a demonstrated evidence gap for later paint-order/occlusion qualification, not a reason to infer visibility from existing geometry. C3 therefore extends capture and neutral projection only; it does not classify visible or occluded content.

#### 30.2 Production changes

- `capture/pymupdf/profile.py`
  - Advanced the capture profile from v5 to v6.
  - Declares the exact calls `Page.get_drawings(extended=True)` and `Page.get_bboxlog(layers=True)`.
  - Drawing and bbox-log facets remain optional. A failed or unsupported facet remains explicitly unavailable/failed; no silent fallback to the old call is represented as a v6 success.
- `capture/pymupdf/page_capture.py`
  - Captures the complete extended drawing-record sequence within the existing per-page drawing-record budget.
  - Retains clip records' scissor bounds when no ordinary path rectangle exists.
  - Captures bbox-log event type, bounds and layer tuple using the layered API.
  - Does not flatten clip/group records into ordinary painted path primitives.
- `specialists/notation_evidence.py`
  - Adds neutral `drawing_context` observations for extended `clip` and `group` records.
  - Each context observation retains the exact parent drawing P2 identity and a nested `("payload",)` locator. It preserves the exposed context type, hierarchy level, layer, scissor/rect, isolation, knockout, blend mode and opacity fields.
  - Painted path items continue to produce `drawing_component` observations; clip/group path items are not reclassified as painted components.
  - Bbox-log events retain their independent event-index locator and source order, and now preserve the optional layer value plus an explicit `paint_sequence` index. Older two-field bbox-log records remain parseable with no layer attribute.
- No canonical ownership, SD-18 production contract, notation candidate semantics or C1/C2 geometry algorithm changed. No PDF is reopened by P4.

#### 30.3 Evidence and interpretation boundaries

- Extended drawing records are not all painted primitives: `clip` and `group` are context records. Their counts must not be reported as visible vector-object counts.
- A clip's scissor rectangle is context, not proof that every path inside it is visible. The raw clipping path items remain in the archived parent payload.
- Group opacity, blend mode, isolation and knockout are preserved as provider facts; this increment does not evaluate their effect on final pixels.
- Bbox-log index is retained as the paint-event sequence coordinate. Drawing `seqno` and text-trace `seqno` may be compared with that index only under the provider's documented correspondence and the same captured page/profile. Paint order is not reading order.
- The bbox log is not a complete semantic object inventory. Fill-shade and other paint operations can exist without a matching `get_drawings()` path. Image resource/occurrence identities remain separate from `fill-image` events.
- C3 does not emit an occlusion result, visibility status, semantic grouping or attachment. C4 must define those as bounded candidates with explicit abstention and visual-adjudication controls.

#### 30.4 Controlled acceptance test authored

`tests/unit/pipeline/v1/test_pymupdf_capture.py` adds `test_extended_drawing_context_and_layered_paint_log_survive_archive_reload` over the existing `docs/chatgpt/testdata/a2_p09.pdf` fixture. The test checks:

1. Extended capture retains clip, group, fill and stroke record types.
2. Layered bbox-log records survive archive reload with the three-field event shape.
3. For this independently explored fixture, fill/stroke drawing `seqno` values resolve to the matching bbox-log event indexes and event types.
4. P2 index construction and PageSpatialMap projection retain clip/group context observations with exact parent P2 identity and nested payload locators.
5. Every projected bbox-log event retains event type, layer, paint sequence and exact nested event index.

The fixture's expected extended record and paint-event families are documented in SD-17. These assertions are fixture-specific controls, not universal claims about every PDF's drawing/paint-log correspondence.

#### 30.5 Compatibility and migration

- Profile v6 produces a new capture identity, as required when provider API options change.
- Existing profile-v5 archives remain immutable and readable. The PageSpatialMap parser accepts legacy two-field bbox-log events; those events simply have no captured layer value.
- P2 continues to index the existing `drawings` source-address family and the existing `bboxlog` facet collection. No new P2 identity family or archive schema migration is introduced.
- The existing `max_drawings_per_page` budget now applies to the extended record count, including clip/group records. Exceeding it remains an explicit partial drawings facet; it must not be treated as a complete drawing inventory.

#### 30.6 Owner-run validation

Run the focused capture/archive/P2 test first:

```bash
uv run pytest -q tests/unit/pipeline/v1/test_pymupdf_capture.py -k 'extended_drawing_context_and_layered_paint_log_survive_archive_reload'
```

Then run the complete capture and notation-evidence regression surfaces:

```bash
uv run pytest -q tests/unit/pipeline/v1/test_capture_contracts.py tests/unit/pipeline/v1/test_pymupdf_capture.py
uv run pytest -q tests/unit/pipeline/v1/specialists/test_notation_evidence.py tests/unit/pipeline/v1/specialists/test_notation_relationships.py tests/unit/pipeline/v1/specialists/test_page_layout.py
```

Review resource-limit outcomes on the extended record count, archive/P2 identity parity, fixture paint-sequence correspondence and warnings. Do not mark C3 qualified until the owner-run tests pass and the preserved clip/group/layer evidence is reviewed. C4 remains open.


### 31. M1-C C3 focused owner-run validation — 2026-12-15

**Branch:** `feat/dev_canonical_model_impl_p4`

**Exact command:**

```bash
uv run pytest -q tests/unit/pipeline/v1/test_pymupdf_capture.py -k 'extended_drawing_context_and_layered_paint_log_survive_archive_reload'
```

**Owner-reported result:**

```text
1 passed, 24 deselected, 6 warnings in 14.02s
```

The focused C3 test passed. This verifies the fixture-specific extended drawing-context and layered paint-log capture/archive-reload/P2 projection assertions in §30.4, including the corrected access path for successful captured-page native objects through `loaded.evidence.mapper_input["pages"][0]["native_objects"]`; supplemental `page_observations` are not the successful page's native-object collection.

**Qualification boundary:** this is one focused test, not the full capture-contract or downstream specialist regression surface. C3 remains pending owner validation until the following commands pass and their evidence is reviewed:

```bash
uv run pytest -q tests/unit/pipeline/v1/test_capture_contracts.py tests/unit/pipeline/v1/test_pymupdf_capture.py
uv run pytest -q tests/unit/pipeline/v1/specialists/test_notation_evidence.py tests/unit/pipeline/v1/specialists/test_notation_relationships.py tests/unit/pipeline/v1/specialists/test_page_layout.py
```

No C4 visibility/occlusion qualification is implied. No warnings are attributed to this implementation by this entry.


#### 31.1 C3 broader owner-run regression — 2026-12-15

**Branch:** `feat/dev_canonical_model_impl_p4`

The owner reported both broader C3 regression commands passing:

**Capture/archive contracts and PyMuPDF capture**

```bash
uv run pytest -q tests/unit/pipeline/v1/test_capture_contracts.py tests/unit/pipeline/v1/test_pymupdf_capture.py
```

**Owner-reported result:**

```text
34 passed, 8 warnings in 242.78s (0:04:02)
```

**Downstream notation-evidence and geometry specialists**

```bash
uv run pytest -q tests/unit/pipeline/v1/specialists/test_notation_evidence.py tests/unit/pipeline/v1/specialists/test_page_layout.py tests/unit/pipeline/v1/specialists/test_notation_relationships.py
```

**Owner-reported result:**

```text
110 passed, 6 warnings in 725.70s (0:12:05)
```

Together with the focused C3 test in §31 (1 passed, 24 deselected), these results establish the reported C3 capture/archive regression and downstream specialist regression coverage on this branch. The two broader runs account for 144 passing tests. The warnings are recorded only as part of the owner's raw test summaries; they are not treated as implementation regressions or attributed to this work.

**Qualification boundary:** this closes the specified C3 code-level regression gate. It does not establish full visual occlusion, clip/group-to-paint-event scope resolution, compositing correctness, arbitrary-PDF paint completeness, or M1-C completion. C4's dedicated test module and downstream suite remain pending owner-run validation, as do independent visual adjudication and corpus review.


### 32. M1-C C4 — bounded paint-order overlap candidates — 2026-12-15

**Branch:** `feat/dev_canonical_model_impl_p4`  
**Status:** first conservative candidate-generation increment authored; owner-run validation pending. C3's broader regression run is independently pending.

#### 32.1 Current-state assessment

C3 provides profile-v6 extended drawing records, clip/group context, and layered bbox-log observations. `PageSpatialMap` retains each bbox-log event's event type, bounds, layer when supplied, paint sequence index, and exact P2 facet locator. The current capture/projection contract does not establish which clip/group record scopes a given paint event, evaluate optional-content state, or calculate final composited pixels.

Accordingly, C4 does not attempt to reconstruct clip/group scope or infer visible/occluded state. It derives only a bounded candidate relation between two ordered paint-log events whose captured axis-aligned bounds have positive-area intersection.

#### 32.2 Production design and implementation

New specialist module: `src/learning_platform/pipeline/v1/specialists/page_paint_relationships.py`.

- Adds immutable `PagePaintOverlapCandidate` and `PagePaintRelationshipMap` contracts. The initial rule version was `1.0`; the follow-up contract hardening in §32.7 advances it to `1.1`.
- Consumes the existing `PageSpatialMap`; it does not reopen a PDF, call PyMuPDF, create P1 source observations, or change P2 indexing.
- Requires a captured page and capture profile version `6`. Missing/older capture profile, failed page, absent bbox-log events, or no usable events produces an explicit abstention rather than a guessed result.
- Considers bbox-log events with a non-empty event type, exact non-negative `paint_sequence`, and finite positive-area bounds. Events without those facts remain listed by observation ID in `unresolved_event_ids`.
- Emits a candidate only when two eligible event rectangles have strictly positive-area intersection. Exact edge contact alone is not a candidate.
- Candidate direction follows the exact bbox-log event sequence: earlier paint event to later paint event. It is not reading order, semantic order, or proof that the later event hides the earlier event.
- Preserves event types, original bounds, intersection bounds/area, sequence positions/delta, available layer values, and exact page-scoped P2 `("facet", "page", str(page_number), "bboxlog")` locators whose nested indexes must match the paint sequence.
- Layer relation is descriptive only (`same`, `different`, or `unavailable`). It does not infer optional-content visibility or layer compositing.
- Uses an x-interval sweep to avoid unconditional all-pairs work. `max_geometry_comparisons` is enforced fail-closed; exceeding it raises without returning a partial map.
- Candidate identity is deterministic from archive identity, P2 index digest, page, rule version, and the two source observation IDs.
- Render adjudication remains explicitly `not_performed`. No `visible`, `occluded`, semantic attachment, or compositing disposition is emitted.

The specialist is separate from `NotationRelationshipGraph`: paint relationships do not become equation/notation edges or weaken canonical-owner boundaries.

#### 32.3 Validation controls authored

New test module: `tests/unit/pipeline/v1/specialists/test_page_paint_relationships.py`.

1. Synthetic ordered events verify positive-area overlap, non-overlap exclusion, event direction, layer comparison, intersection measurements, and exact P2 nested locators.
2. Deterministic replay and Pydantic serialization/reload are checked.
3. Profile-v5 and failed-page inputs abstain explicitly.
4. Events without usable bounds remain auditable and do not receive fabricated geometry.
5. Comparison-budget overflow fails without returning a partial map.
6. A generated PDF with overlapping vector and text paint is captured through normal P1 capture, archive reload, P2 index construction and PageSpatialMap projection; the test checks that emitted candidates retain exact P2 bbox-log identities.

These tests are authored controls, not passing results. They do not visually adjudicate the generated PDF or establish actual pixel occlusion.

#### 32.4 Compatibility and scope

- No capture-profile, P1 archive, P2 source-index, PageSpatialMap, canonical-owner, SD-18, notation candidate, or existing relationship-rule version changes are made by C4.
- Existing profile-v5 archives remain readable by existing projection code, but this C4 producer abstains on them because the current increment requires profile v6.
- C4 does not establish complete paint inventory for arbitrary PDFs. Unsupported bbox-log events remain source observations; missing or unusable bounds are not reconstructed from drawing paths.
- This candidate relation is not a replacement for the existing line-of-sight segment/bounds test. LOS and paint-order overlap answer different geometric questions.
- Full clip/group scope resolution, transparency/knockout evaluation, optional-content state, shading reconstruction, image/text object correlation, and final pixel-level visual adjudication remain open.

#### 32.5 Owner-run validation

Run the new C4 controls:

```bash
uv run pytest -q tests/unit/pipeline/v1/specialists/test_page_paint_relationships.py
```

Then run the downstream specialist regression surface:

```bash
uv run pytest -q tests/unit/pipeline/v1/specialists/test_notation_evidence.py tests/unit/pipeline/v1/specialists/test_page_paint_relationships.py tests/unit/pipeline/v1/specialists/test_notation_relationships.py tests/unit/pipeline/v1/specialists/test_page_layout.py
```

#### 32.6 Initial owner-run failure and locator-contract correction — 2026-12-15

The first focused owner run reported a failure in
`test_paint_overlap_candidates_use_captured_archive_and_exact_p2_event_locators`.
Pydantic rejected a candidate because the C4 validator expected the abbreviated identity
`("facet", "bboxlog")`. The actual P2 facet-collection identity is page-scoped:
`("facet", "page", "1", "bboxlog")` for physical page 1, with the identity evidence
location `page_observations:/0/bboxlog`.

The producer validator was corrected to require the complete identity derived from the
candidate's page number, the exact `page_observations` section, the page-specific
`/{page_number - 1}/bboxlog` identity path, and the `identity` location role. The
synthetic test locators were corrected to use the same canonical P2 shape. The event
nested-path checks remain exact and sequence-indexed.

**Correction commits:**
- Production validator: `de4a0a7983039276e2ffc96693c6b7df58e2f81a`
- Synthetic locator fixtures: `d53f3fbdb66fe9863dd6b18d44ff43275a00b9e1`

This was a producer/test contract mismatch; the P2 index contract was not changed or
weakened. The next focused owner run reported **7 passed and 1 failed** in
`test_paint_overlap_candidates_preserve_sequence_layers_and_p2_locators`. The
remaining failure was a stale assertion in the synthetic test that still expected
`("facet", "bboxlog")`, even though its fixture locator and the production validator
now use the canonical page-scoped identity. The assertion was corrected to expect
`("facet", "page", "1", "bboxlog")`; no production behavior or P2 contract was changed.

**Follow-up test correction commit:** `2abdabfb4a2e9cfbe7759af3d9c759c229f0cab0`.

The focused C4 suite must be rerun after this assertion correction. C4 qualification
therefore remains pending.


C3's owner-run capture/archive and downstream specialist regression commands in §31 have passed. Do not interpret a passing C4 unit suite as visual-occlusion qualification. M1-C remains open pending C4 owner-run validation, independently adjudicated visual controls, and corpus review.


#### 32.7 Explicit clip/group association boundary — 2026-12-15

A follow-up contract hardening makes the unresolved context boundary machine-readable on every emitted candidate:

- `PagePaintOverlapCandidate.clip_group_association_status` is fixed to `not_attempted`. This is intentionally distinct from a successful or failed association: C4 has no qualified algorithm that maps a bbox-log event to the applicable extended-drawing clip/group records.
- This reflects the current source model: `drawing_context` observations are projected from drawing source records with their own source locators, while `bboxlog_event` observations are projected from the separate page bbox-log facet with event-index locators. The projection preserves both evidence families but creates no event-to-context crosswalk.
- `render_adjudication_status` remains `not_performed`; geometric overlap is not pixel-level visibility evidence.
- The paint-relationship rule version advances from `1.0` to `1.1`, so deterministic candidate identities reflect the changed rule contract.
- Focused assertions require the explicit status for both synthetic and captured-archive candidates.

This is a contract clarification, not clip/group scope resolution. No association is inferred from drawing sequence proximity, hierarchy level, layer equality, or bounding boxes. The generated-PDF regression that was already in progress exercises the prior `1.0` revision; rerun the focused C4 module against `1.1` after that run completes.


#### 32.8 Provider hierarchy follow-up review — 2026-12-15

The repository pins PyMuPDF `2.2` in `uv.lock` (with the compatible `>=2.2,<2.3` project constraint). The official PyMuPDF 2.2 documentation describes two relevant provider contracts:

- `Page.get_drawings(extended=True)` emits `clip` and `group` records. Their `level` values define a hierarchy: a context applies to subsequent paths at greater levels; lower-level paths end preceding scopes, and a same-level clip/group of the same kind ends the prior scope. See [Page: vector graphics](https://pymupdf.readthedocs.io/en/latest/classes/page/drawings.html).
- `Page.get_bboxlog()` preserves paint-command order, and its item index equals `seqno` in dictionaries returned by `Page.get_drawings()` and `Page.get_texttrace()`. See [Functions — Page.get_bboxlog](https://pymupdf.readthedocs.io/en/latest/functions.html).

This is a useful provider-defined basis for a future, narrowly qualified context resolver; it means the hierarchy is not inherently unknowable. However, it does not justify assigning every bbox-log event a clip/group context without further controls. `get_drawings()` is the vector-graphics projection, whereas bbox-log events also include text, images and shading. The capture currently projects context records and bbox-log events as separate observations and does not create their crosswalk. The next implementation should therefore prove exact event-family matching and nested-scope behavior against the pinned runtime before emitting associations. Unknown or unmatched events must remain explicitly unresolved; no nearest-sequence or bounds-based guess is acceptable.

The `1.1` candidate status remains `not_attempted` until that follow-on resolver and its generated-PDF controls are implemented and owner-validated. The future scope is not pixel-level compositing or visibility adjudication.


#### 32.9 C4 — separate vector-path clip/group context association — 2026-12-15

**Status:** implementation and controls authored; owner-run validation pending.

A separate specialist now associates only qualified vector-path bbox-log events with archived extended-drawing clip/group scopes:

- Production module: `src/learning_platform/pipeline/v1/specialists/page_paint_context_associations.py`.
- Test module: `tests/unit/pipeline/v1/specialists/test_page_paint_context_associations.py`.
- Entry point: `build_page_paint_context_association_map(PageSpatialMap)`.
- The existing `build_page_paint_relationship_map` overlap generator is unchanged. Its candidate-level `clip_group_association_status` remains `not_attempted` because that producer does not execute this step. Context association is a separate result; consumers can correlate it to overlap candidates by the shared bbox-log event observation IDs without changing overlap candidate semantics.

**Exact event-to-path match**

- A bbox-log event is eligible only for `fill-path` or `stroke-path`.
- Its non-negative `paint_sequence` must exactly equal one and only one archived drawing record's `seqno`.
- The drawing record's provider `type` must agree: `f` for `fill-path`, `s` for `stroke-path`.
- Combined fill/stroke records (`fs`), duplicate bbox-log sequence positions, duplicate drawing sequence matches, missing records, mismatched event types, malformed sequence locators, or incomplete drawing hierarchy remain unresolved. There is no nearest-sequence, source-order-proximity, layer, or bounds-based fallback.
- The event retains its exact page-scoped bboxlog P2 facet locator and event-index nested path. The matched drawing retains its source-address P2 locator. Every active clip/group reference retains the context drawing's source-address P2 locator and exact `("payload",)` nested path.

**Provider hierarchy**

The resolver processes archived `drawing` and `drawing_context` observations in their captured source order:

- A clip/group context applies only to subsequent path records whose `level` is strictly greater than the context's level.
- A path at an equal or lower level ends active contexts at that level or deeper.
- A new context at a level ends active scopes at that level or deeper; same-level same-kind records therefore replace the prior scope, while lower-level enclosing contexts remain active.
- Context references are returned outer-to-inner by hierarchy level and source order.
- A missing/invalid level or ambiguous drawing source order prevents later associations whose context stack would depend on that incomplete hierarchy.
- The resolver requires complete page-level `drawings` and `bboxlog` facet outcomes (`observed` or `checked_absent`). Partial, failed, unsupported, or missing coverage causes explicit abstention for the page's paint events.

This follows the pinned provider's extended-drawing level and scope rules and its documented `seqno`/bbox-log index correspondence. See [PyMuPDF Page: vector graphics](https://pymupdf.readthedocs.io/en/latest/classes/page/drawings.html) and [PyMuPDF Functions: Page.get_bboxlog](https://pymupdf.readthedocs.io/en/latest/functions.html).

**Explicit unresolved families and interpretation boundary**

- Text (`fill-text`, `stroke-text`, `ignore-text`), image (`fill-image`), shading (`fill-shade`), and any other non-vector-path event families remain in the unresolved-event ledger. This increment does not attempt a text-trace or image-occurrence crosswalk.
- Events with incomplete capture, missing sequence, unmatched/ambiguous drawing records, unsupported drawing types, invalid P2 locators, or incomplete hierarchy remain individually auditable as unresolved.
- An association means only that a vector path's provider sequence identity is matched to the clip/group records active under the provider's hierarchy. It is not a visibility, clipping-effect, opacity, knockout, blend-mode, occlusion, semantic-attachment, or pixel-compositing assertion.
- No PDF is reopened by the specialist; no P1/P2 identity family, capture profile, archive schema, or existing overlap candidate algorithm is changed.

**Controls authored**

The focused suite includes:
1. Synthetic hierarchy controls for nested clip/group contexts, same-level same-kind scope replacement, and lower/equal-level path scope termination.
2. Exact P2 locator assertions for event, drawing, and every associated context.
3. Explicit unresolved text, image, and shading event families.
4. Ambiguous `seqno`, unsupported combined `fs`, and incomplete-facet abstention controls.
5. A generated PDF with nested clipping paths, nested transparency-group Form XObjects, paths after nested and outer scope endings, plus text, image, and shading paint events. The test exercises normal capture, archive reload, P2 index construction, PageSpatialMap projection, association, and serialization round-trip.

**Owner-run validation**

Run the focused new suite:

```bash
uv run pytest -q tests/unit/pipeline/v1/specialists/test_page_paint_context_associations.py
```

Then run the C4 and downstream specialist surface:

```bash
uv run pytest -q tests/unit/pipeline/v1/specialists/test_page_paint_relationships.py tests/unit/pipeline/v1/specialists/test_page_paint_context_associations.py tests/unit/pipeline/v1/specialists/test_notation_evidence.py tests/unit/pipeline/v1/specialists/test_notation_relationships.py tests/unit/pipeline/v1/specialists/test_page_layout.py
```

These tests are authored controls, not passing results. The generated-PDF assertions must be reviewed against the repository's pinned PyMuPDF 2.2 runtime. No tests were run as part of this change. C4 and M1-C remain unqualified pending owner-run validation and independent visual/corpus review.


### 33. M1-D — P1 capture-profile gap decision and final replay — kickoff review (2026-12-15)

**Status:** Initial profile-gap review completed; no additional P1 change is currently justified. Final M1-D acceptance and replay remain open.

#### 33.1 Current profile verified at branch head

The branch head reviewed for this decision is `a02784145e526428e916c261b850f50f1288a224`.

The current implementation is already on **`pymupdf-native` profile version `6`**, not the profile-v4 baseline described in the original M1-D planning text. The profile declares these relevant capture operations:

- `Page.get_text("rawdict", sort=False)` with the configured preserve-whitespace, preserve-ligatures and preserve-images flags;
- `Document.to_chunks(use_ocr=False)` for provider layout-list metadata;
- `Page.get_drawings(extended=True)` for drawing records, including provider clip/group hierarchy;
- `Page.get_texttrace()`;
- `Page.get_bboxlog(layers=True)`;
- page rectangle, MediaBox, CropBox and rotation;
- image resources/occurrences and the existing optional navigation, annotation, widget, link and table facets.

The profile requires geometry and text, declares the other listed facets optional, and declares OCR unsupported. The page worker records per-facet outcomes rather than treating an empty result as equivalent to an unavailable or failed capture. Texttrace and bbox-log remain independent evidence families; no positional join between their collections and RAWDICT is permitted.

#### 33.2 Evidence-gap classification

| Evidence area | Current archived evidence | M1-D classification |
|---|---|---|
| Text atoms and local writing direction | RAWDICT blocks/lines/spans/characters, character geometry, line direction and writing mode, span style/flags, exact parent/nested P2 locators | Available for the current neutral SD-06 work. A downstream indexing or consumer defect is not grounds for a P1 extension. |
| Extended drawing hierarchy | Profile v6 captures `get_drawings(extended=True)`; drawing records preserve provider fields such as type, sequence and hierarchy level under archive-backed source identities | Available for the bounded C3/C4 vector-path work. This is already the narrowly scoped P1 extension made in profile v6. It does not imply visibility or pixel-compositing evidence. |
| Ordered paint observations | Profile v6 captures `get_bboxlog(layers=True)`; the facet is independently indexed and has explicit per-page status | Available when the provider facet is observed. Missing/unsupported/failed outcomes must remain explicit; no global availability guarantee is made. |
| Text trace | Captured as its own optional raw facet with an independent P2 identity/cardinality | Available when observed. No collection-index correlation with RAWDICT is authorized. |
| Page coordinate metadata | Page rectangle, MediaBox, CropBox, rotation and declared coordinate-space labels are captured. Text/drawing geometry is retained in the declared unrotated MuPDF top-left/y-down frame. | Sufficient for comparisons restricted to compatible captured frames. |
| Complete transform chain | The PDF/MuPDF/display/rotation/derotation transformation chain is not captured as a complete typed record. | Genuine known limitation, but no current accepted M1-A/B/C requirement has been shown to need cross-frame transformation. Consumers must preserve raw coordinates and abstain from cross-frame comparisons. No P1 extension is justified yet. |
| Page raster/source crop fallback | No archived page raster/crop fallback is established by this profile. | Unavailable and outside this M1-D change decision. Do not reopen the PDF in P4 or claim renderer/source-image parity. |
| OCR | Explicitly unsupported by the profile | Out of scope; no OCR capture extension is proposed. |

#### 33.3 Initial P1 decision

**Decision: no additional P1 profile change for M1-D at this point.**

Rationale:

1. The profile is already version 6 and includes the concrete capture additions needed by the current M1-C paint-context increment: extended drawing hierarchy and layered bbox-log observations.
2. The current SD-06 and SD-07 consumers can preserve and compare geometry within the declared common coordinate frame. A complete PDF/display transform chain would be useful only for a separately named cross-frame requirement; none has been demonstrated as a failing M1-A/B/C acceptance case in the evidence reviewed.
3. Optional texttrace/bbox-log facets already distinguish observed, checked-absent, unsupported, unavailable and failed outcomes. A page where an optional provider facet is absent is not evidence that the profile declaration should make it required.
4. The page-raster/crop fallback and OCR are not current M1 acceptance requirements. Adding them would broaden P1 capture without a demonstrated consumer requirement.
5. Where a required fact is already in the sealed archive but a P2 locator or downstream consumer cannot use it, the correction belongs in the index/resolver/consumer, not in P1.

This is a **provisional no-change decision**, not M1-D closure. Reopen it only if an M1-A/B/C acceptance criterion produces a concrete gap record naming the fixture/page, missing fact, facet outcome, downstream consumer, and why the existing v6 archive cannot support the required behavior. Any proposed extension must identify the exact PyMuPDF API/option and payload, resource cost, limits, failure semantics, profile version, and backward-compatibility tests before implementation.

#### 33.4 Backward compatibility and replay requirements

- Preserve each archive's original `profile_id` and `profile_version`; do not reinterpret a v5 or earlier archive as though it contained v6 extended-drawing or layered bbox-log evidence.
- Keep capture identity profile-versioned. A future profile change must create a new version and new capture identity rather than mutating prior archive meaning.
- Existing legacy-profile identity handling in `CaptureProfile.capture_identity_configuration()` must remain unchanged unless a separately justified compatibility defect is found.
- If a future extension is approved, add tests for capture, archive serialization/reload, exact P2 indexing/resolution, and downstream replay for both the new profile and supported historical archives. Do not rewrite historical archives.
- Final replay must use the sealed archive path and P2 resolver; no PDF reopening or second extraction pass is permitted in P4.

#### 33.5 Remaining M1-D execution and acceptance

M1-D cannot close merely because the profile decision is documented. The remaining gate is:

1. Complete the still-open M1-A visual/source-atom adjudication and any remaining evidence review.
2. Complete M1-B's accepted support-scope and neutral-measurement qualification, or explicitly exclude unsupported writing modes/cases from the M1 capability claim.
3. Complete M1-C's combined C4/downstream regression and independent visual/corpus review, or explicitly qualify only the bounded evidence behavior actually demonstrated.
4. Re-run the applicable capture/archive/reload and P2-resolution suites against the final profile decision; compare exact identities, nested locators, facet statuses and deterministic replay.
5. Run the repository's required full CI workflow on the exact final commit and inspect the produced artifacts. Record commands, exact commit, results and known limitations. Owner-run test results are recorded as owner-reported; no test execution is claimed by this kickoff entry.

**Current disposition:** profile-gap review recommends **no further P1 extension**. M1-D final replay, full CI and M.1 closure remain pending the upstream evidence gates above.


### 34. M1-A visual review recorded; outcome-first fixture qualification — 2026-12-15

**Status:** The user's independent visual review of all seven fixtures is recorded. Four fixture selections were approved as reviewed; three have specific boundary corrections. This closes the *review-input collection* gap, not the M1-A source-atom qualification gate.

#### 34.1 Recorded visual-review decisions

| Fixture | User's review decision | Recorded observation |
|---|---|---|
| `chem_p12.pdf` | Approved | All five reviewed regions are acceptable; region 3 includes an image. |
| `t_quantities.pdf` | Approved | The selected region covers the whole table. |
| `e_equations.pdf` | Approved | The reviewed content is text, one figure and equations; the selected region is acceptable. |
| `bigler_p314.pdf` | Approved | The reviewed region selection is acceptable. |
| `t_periodic.pdf` | Correction | The selected area omits a small portion toward the left / lower part of the chart. The omitted portion is around the left side when viewed in the chart's vertical orientation, or the bottom row in that orientation. |
| `a2_p09.pdf` | Correction | The right column of Table N is being selected by the region for Table O. These table contents must not be conflated. |
| `a2_p19.pdf` | Correction | Region 3 extends left into region 1 / Table JJ even though there is visible separation; the reviewed selection should not merge those tables. |

The three corrections are preserved as visual-review findings. They are **not** an instruction to make rectangle-boundary adjustment the next implementation objective.

#### 34.2 Outcome-first decision

The review changes the M1-A acceptance approach:

- Keep the seven original PDFs as pinned regression fixtures.
- Do not use the size, count or apparent accuracy of large page rectangles as a proxy for document understanding.
- Define the intended downstream content/result for each fixture first. Then determine which source observations and geometric relationships are actually necessary to produce that result.
- Treat any region as a revisable spatial hypothesis or navigation aid, never as a semantic owner or a hard partition. This follows Part 24 §§3–4.
- Assert useful structured output, exact source provenance and source-atom accounting. Geometry is asserted only where it is a necessary, independently supported input to that output.
- Reuse the sealed P1 archive and P2 source index. Do not reopen PDFs or create a second extraction stream to build the expected output.

This distinction is important for stage ownership. M1-A qualifies neutral source evidence and its provenance; it does not implement chemistry interpretation, equation parsing, periodic-table semantics or table certification. The fixture outcome contracts below are downstream acceptance targets that M1-A must be able to trace back to source evidence. The owning notation, figure/chart or table specialist remains responsible for producing its structured result.

#### 34.3 Fixture outcome contracts and evidence obligations

| Fixture | Intended downstream outcome (not a rectangle oracle) | Evidence and qualification boundary |
|---|---|---|
| `t_periodic.pdf` | A structured periodic-chart result with element records, their page/chart positions and traceable source evidence. Preserve the main grid and the two detached series as distinct source-backed components until their logical membership is established. | The existing table-adjudication ledger describes an 18-group × 7-period main grid and detached 14-element lanthanide and actinide series, but records their topology/orientation and grouping as only partial or unresolved. The user's visual correction identifies omitted left/lower content. Each emitted field and position must resolve to exact P2 source observations; do not invent fields or infer missing element values. Decide table versus structured chart versus figure-owned grid from the downstream contract, not from a bounding rectangle. |
| `a2_p09.pdf` | Four distinct table results (Tables M, N, O and P), with formula, color-code and vector-circuit-symbol content retained by the correct table/cell owner. | Existing adjudication records M as 3×3, N as 14×3, O as four logical columns with row grouping still requiring transcription, and P as 4×3. Prevent Table O from acquiring Table N's right-column atoms. Exact cell content, vector-symbol ownership and remaining topology must be adjudicated; native table candidates are not truth. |
| `a2_p19.pdf` | Three distinct table results (Tables JJ, KK and LL), not one merged table candidate. | Existing adjudication says exact cell topology is pending. The user's review confirms that the reviewed region 3 must not extend into region 1 / Table JJ. Establish each table's source atoms and cell ownership independently; do not promote the native over-merged candidate. |
| `t_quantities.pdf` | A structured Table C with quantity/unit content, five logical columns, and explicit shared-unit / merged-cell relationships. | The user's review approves whole-table selection. Existing adjudication records five logical columns but leaves native placement reconciliation, row-level spans, exact text ownership and empty-slot dispositions partial. A full-table rectangle is not a substitute for those table/cell results. |
| `e_equations.pdf` | Preserve the page's text, equations and one figure as distinct but composable source-backed content. Equation reconstruction and prose/equation composition belong to the notation pipeline. | The user's review approves the selected content. Existing table adjudication identifies the framed two-column worksheet panel as ambiguous between a worksheet layout and a one-row table; do not promote it to a table from geometry alone. Exact equation count/transcription and source-atom membership have not yet been supplied by this review. |
| `chem_p12.pdf` | Preserve the five reviewed content regions as source-backed content; retain the image in region 3 as image evidence while chemistry notation is processed only from supported source observations. | The user's review approves all five regions and explicitly identifies the image in region 3. Existing table adjudication treats the page as a negative table control. The review does not yet provide a chemistry-expression transcription or exact source-atom list; do not infer image contents or notation semantics from region membership. |
| `bigler_p314.pdf` | Preserve the reviewed instructional content and graphic evidence while retaining this fixture as a negative control against false table promotion. | The user's review approves the selection. Existing table adjudication classifies the framed panel as a non-table and rejects the native 1×2 false-positive candidate. Preserve that negative expectation; do not convert the frame into a table merely because it encloses aligned content. |

The existing source for the table-specific facts above is `docs/chatgpt/testdata/p4_stage4_table_adjudication.json`. Its own qualification boundary remains in force: it does not certify every cell's source ownership or every mixed-content child relationship.

#### 34.4 M1-A acceptance gates after this review

1. **Outcome contract:** record the intended downstream result and its owning specialist for each fixture. Where exact cell transcription, notation transcription or chart field inventory is not yet available, leave it explicitly pending rather than inventing a golden result.
2. **Source-atom map:** for each adjudicated output component/field/cell, identify the exact P2 source observation and nested locator. Text characters and drawing components remain members of their parent observations; image occurrences/resources retain their own existing source identities.
3. **Ownership and non-crossing controls:** prove that atoms assigned to one table/chart/figure/equation owner are not silently assigned to a neighboring owner. In particular, preserve the N/O and JJ/KK/LL separations.
4. **Complete accounting:** every in-scope source atom is represented exactly once or has an explicit unresolved, ambiguous, unsupported, unavailable, excluded or failed disposition. Do not treat a region envelope as atom accounting.
5. **Geometry only when required:** retain original component bounds and coordinate-space labels where position is part of the target output. For the periodic chart, chart-local group/period or detached-series placement must be tied to source-backed evidence; a corrected outer rectangle alone does not qualify this.
6. **Deterministic replay:** the same pinned archive, P2 index and producer/rule versions must reproduce the same output identities, source references and dispositions.
7. **No scope leakage:** M1-A remains neutral evidence qualification. Table topology/cell composition, notation grammar/structure and chart/figure semantic interpretation remain with their owning downstream stages. If a required source fact is absent from the sealed profile, record a concrete gap for M1-D rather than reopening the PDF.

#### 34.5 Immediate implementation direction

- Do **not** add strict regression assertions for the three rectangle-boundary corrections as the M1-A success criterion.
- First add/complete the fixture outcome and source-atom expectation artifacts. Reuse the existing table-adjudication ledger where it already has independent topology facts; do not overwrite its pending/partial statuses with assumptions.
- Then extend the M1-A integration evidence so each target outcome can be traced to the archived P1/P2 source atoms and accounted for. Keep geometry checks limited to the relationships needed by that outcome.
- Add fixture-specific structured-output assertions only after exact expected fields/cells/atoms are independently transcribed. For unresolved fields, assert explicit abstention/accounting rather than a guessed value.
- No tests were run and no implementation pass is claimed by this documentation update.

**M1-A disposition:** visual review is recorded for all seven fixtures; source-atom-to-outcome qualification remains open. The next engineering increment is the outcome/source-atom contract, not rectangle tuning.


### 35. M1-B scope and status correction — owner decisions recorded (2026-12-15)

**This addendum supersedes conflicting M1-B pending-work statements in §§20–27 and the original M1-B row/summary above.** Earlier entries remain as a chronological record of what was planned and what was unvalidated at the time; they are not the current execution plan.

#### 35.1 Neutral measurement and baseline-reference qualification — deferred

By explicit agreement, the work to establish a source-supported measurement-uncertainty and baseline-reference contract is **deferred**. The current `0.5` grouping heuristic remains provisional and unqualified. This is a conscious scope decision, not an assertion that the heuristic is correct, calibrated, or safe as a semantic threshold.

- Do not tune or promote `0.5` as a qualified baseline/raised/lowered threshold.
- Preserve the existing distinction between unqualified neutral candidate hypotheses and accepted semantic structures.
- Do not schedule additional measurement-model implementation or corpus calibration as an M1-B blocker in the current scope.
- Reopen this item only through an explicit future scope decision.

#### 35.2 Language and writing-mode support boundary

The current M1-B support scope is **English only**.

- Chinese and all other non-English language support are out of scope; no language-specific capture, parsing, script-position, or qualification work is required.
- Native vertical-writing support and bidi/multilingual logical-run support are not claimed or required for this scope.
- Rotated English text remains in scope and is distinct from native vertical writing.
- Unsupported language/writing-mode inputs must not be used to imply broader support.

This records a product/scope boundary. It is not a claim that the implementation has been qualified for those excluded cases.

#### 35.3 Nested neutral script hierarchy — completed for the current scope

The nested-script candidate hierarchy work recorded in §24, together with the fixture and test-oracle corrections in §§26–27, is considered complete for the current English-only scope. The qualification target is the **neutral candidate hierarchy and its evidence constraints**, including:

- positive nested-parent/child alternatives at distinct displacement levels;
- same-side and opposite-side displacement cases;
- same-level adjacent script tokens remaining one group rather than a false nested hierarchy;
- preservation of competing predecessor alternatives without selecting a parent;
- same-owner and source-order constraints, including rejection of cross-owner parent attachment;
- exact token/source-observation/edge lineage and deterministic candidate identity.

This does not qualify the deferred `0.5` measurement model, nor does it assign exponent/subscript semantics or claim accepted mathematical structures from unqualified geometry.

#### 35.4 SD-05 raised-unit false-positive correction and final regression

The targeted SD-05 raised-unit false-positive correction recorded in §25 is considered implemented for the bounded V1 unit vocabulary described there. It preserves lexical alternatives and prevents the generic juxtaposition/script-attachment productions from promoting recognized unit forms solely by adjacency; it is not a complete SI registry or general dimensional-analysis grammar.

The owner confirms that the **final regression was run** after the nested-script and unit-guard work. This addendum records that execution as owner-reported. The exact command, tested commit SHA, test counts, and pass/fail summary were not included in the decision supplied for this update, so none are fabricated here. The historical “validation pending” statements in §§24–27 are superseded as current status by this owner confirmation. This is not a claim that the assistant ran tests.

#### 35.5 Current M1-B disposition

For the agreed current scope:

- Nested neutral script hierarchy: **complete**.
- Bounded SD-05 raised-unit false-positive correction: **implemented; included in the owner-reported final regression**.
- Final regression execution: **owner-confirmed run**; exact run metadata not supplied in this record.
- `0.5` measurement/baseline-reference qualification: **deferred by agreement; still unqualified**.
- Chinese/other-language, native vertical-writing, and bidi/multilingual support: **out of scope**.
- Rotated English: **in scope**.

M1-B must not be described as having open nested-script implementation or pending final regression execution. The deferred measurement item must remain visible as a consciously deferred limitation, not silently presented as completed. M.1 as a whole remains open for its independent M1-A, M1-C and M1-D gates.


### 36. M1-C closure — bounded source-neutral geometry and paint evidence (2026-12-16)

**Disposition: M1-C is closed for the bounded Phase 1 evidence contract described below.** This addendum supersedes earlier M1-C statements that C1/C2 validation, C3 validation, C4 regression, or a generic independent visual/corpus review remain pending. It does not close M1-A, M1-B, M1-D, SD-07 Phase 2, or any visual-occlusion/compositing capability.

#### 36.1 Closure basis and provenance

This closure reconciles the committed implementation with the owner-reported validation and the visual review already recorded in this document. No new production behavior or test result is invented here.

| Area | Evidence accepted for this closure | Result |
|---|---|---|
| C1/C2 — page geometry and row hypotheses | The implementation and seven controlled tests are recorded in §29. The owner-reported 110-test downstream run in §31.1 includes the complete `test_notation_relationships.py` and `test_page_layout.py` modules after C1/C2 were added. | Code-level regression gate complete for the recorded contracts. |
| C3 — extended drawing and layered paint evidence | The owner-reported capture/archive run (34 passed) and downstream specialist run (110 passed) are recorded in §31.1. The focused real-fixture control in §31 exercises `a2_p09.pdf` through capture, archive reload, P2 indexing and PageSpatialMap projection. | Capture, archive, P2 and downstream regression gates complete for the recorded profile-v6 behavior. |
| C4 — paint overlap and clip/group context association | The overlap producer and separate context-association producer, exact matching rules, generated-PDF controls and scope limits are recorded in §32. The owner explicitly confirmed on 2026-12-16 that **C4 regression is done**. The focused context-association result previously reported by the owner was 4 passed. | Owner-confirmed C4 regression complete. Exact command, commit SHA and full-run counts for the final C4 regression were not supplied; this is a provenance-detail omission, not a request to rerun it. |
| Real-PDF corpus review | The owner's visual review of all seven pinned one-page PDF fixtures is recorded in §34.1: four approved selections and three specific boundary corrections. The reviewed real corpus includes `a2_p09.pdf`, which is also the C3 capture/archive control. | Existing independent corpus review is accepted as the visual review input for this bounded evidence milestone. The three corrections remain recorded findings; they are not silently converted into rectangle-tuning requirements. |

The C1/C2 generated controls exercise page-frame gating, rotated English, exact edge/corner measurements, mixed-size bridge membership, cross-owner page context, source provenance and fail-closed comparison budgets (§29.5). The C3/C4 controls exercise actual profile-v6 capture/archive/P2 projection and generated nested clip/group, paint-event and overlap cases (§30.4, §32.3, §32.9). The regression evidence is therefore not limited to synthetic in-memory models.

The visual review in §34 is a corpus-level review of the seven real PDF pages and their selected content, not a claim that every emitted candidate edge was separately hand-labelled. C1/C2 are qualified as deterministic measurements and neutral hypotheses over captured source geometry; C3/C4 are qualified as preserved provider evidence and bounded relationships. The combination of the reviewed real-PDF corpus and the controlled generated-PDF cases is sufficient for this Phase 1 contract. No pixel-level rendering adjudication is claimed.

#### 36.2 Qualified C1/C2 contract

- C1 emits page-relative above/below candidates only in the exact captured `mupdf-top-left-y-down-unrotated` text frame. It does not infer transforms from rotation, CropBox, MediaBox or writing direction.
- C1 alignment/edge-proximity output is a bounded local-neighbor measurement graph. It records offsets, interval overlap/gaps, edge coincidence and separation without a learned, font-size, page-size or arbitrary distance threshold. It is not an exhaustive all-pairs proximity graph and does not establish semantic adjacency or reading order.
- C2 emits maximal cliques of observations with positive pairwise vertical-interval overlap. Mixed-size observations are retained; a bridge may belong to multiple hypotheses. Exact edge contact does not merge rows. Competing memberships remain explicit.
- C1/C2 candidates and row hypotheses retain existing source observations, exact P2 identities/nested locators, coordinate-space labels and owner attribution. Page-wide geometry may cross canonical owners; equation/notation candidate edges remain owner-bounded.
- Geometry-comparison and candidate limits fail closed without returning a partial graph.

A row hypothesis is only a geometric interval-overlap hypothesis. It is not a table row, matrix row, equation line, numerator/denominator grouping, baseline, reading order or semantic structure.

#### 36.3 Qualified C3/C4 contract

- Profile v6 preserves extended drawing records, clip/group context, layered bbox-log events and their independent source identities. Optional facet absence/failure remains explicit; no arbitrary-PDF completeness guarantee is made.
- C4 overlap candidates require positive-area intersection between usable ordered bbox-log event bounds. Candidate direction is paint sequence, not reading order. Overlap is not proof of occlusion.
- Clip/group association is a separate result from the overlap producer. It is limited to eligible `fill-path`/`stroke-path` events with an exact, unique paint-sequence-to-drawing-`seqno` match and a complete captured hierarchy. Active context references retain exact source locators and are ordered outer-to-inner.
- Text, image, shading and other non-vector-path paint events remain unresolved by the context association producer. Ambiguous, missing, mismatched or incomplete evidence abstains; there is no nearest-sequence, bounds or layer fallback.
- The overlap candidate's `clip_group_association_status="not_attempted"` remains correct: the overlap producer does not run the separate context-association producer. Consumers correlate the two outputs through their shared bbox-log event observation IDs.

#### 36.4 Explicit non-claims retained

M1-C does **not** qualify or emit:

- pixel visibility, occlusion, clipping effect, opacity effect, knockout, blend/compositing result or final rendered appearance;
- semantic attachment of a path/text/image to a formula, table, chart, row or canonical owner;
- exhaustive paint inventory or guaranteed availability of optional drawing/bbox-log facets on every PDF;
- cross-frame geometry where the complete transform chain was not captured;
- semantic equation, fraction, radical, matrix, chart, table or reading-order interpretation.

Profile-v5 and earlier archives are not reinterpreted as profile-v6 evidence. C4 abstains where its profile-v6 prerequisites are not met. No historical archive is rewritten.

#### 36.5 Final M1-C disposition

- C1 page-relative and local alignment/edge-proximity candidates: **closed for the bounded captured-frame contract**.
- C2 positive-interval-overlap row hypotheses, including bridge and competing membership: **closed for the bounded geometric contract**.
- C3 extended drawing, clip/group and layered paint evidence capture/projection: **closed for the profile-v6 capture/archive/P2 contract**.
- C4 paint-order overlap candidates and separate exact vector-path clip/group context association: **closed; owner confirms final C4 regression complete**.
- Real-PDF corpus review: **accepted from the seven-fixture visual review in §34**, with its three corrections retained as findings.
- Pixel-level visibility/occlusion/compositing and arbitrary-PDF completeness: **not part of M1-C and remain unqualified**.

No additional M1-C production change, test run or corpus-wide visual sweep is required to close this bounded milestone. Reopen M1-C only for a concrete defect against one of the qualified contracts or an explicit scope expansion. M1-A source-observation-to-downstream-outcome accounting, M1-B's consciously deferred `0.5` measurement qualification, and M1-D final replay/CI remain separate M.1 gates.

### 37. M1-D kickoff — P1 profile decision and archive compatibility (2026-12-16)

**Owner correction and status:** M1-D had not started before this addendum. Earlier status language suggesting an initial M1-D profile-gap review was already completed is not execution evidence and is superseded here. This section records the first M1-D engineering increment; it does not claim M1-D closure.

#### 37.1 Verified profile history and current capture contract

The current branch uses `pymupdf-native` profile **v6**. The profile history establishes these relevant differences:

| Profile | Relevant declared capture behavior | M1-D compatibility consequence |
|---|---|---|
| v4 | `Document.to_chunks()`; default `Page.get_drawings` and `Page.get_bboxlog`; table capture attempts declared | Do not assume OCR was explicitly disabled by the chunks call; no extended drawing hierarchy or bboxlog layer field is declared |
| v5 | `Document.to_chunks(use_ocr=False)`; default `Page.get_drawings` and `Page.get_bboxlog`; table capture attempts declared | OCR is explicitly disabled for this capture; extended drawing hierarchy and bboxlog layer field are still not declared |
| v6 | `Document.to_chunks(use_ocr=False)`; `Page.get_drawings(extended=True)`; `Page.get_bboxlog(layers=True)` | Adds the extended clip/group drawing records and layered paint-log evidence used by bounded M1-C C3/C4 |

The v5-to-v6 profile declaration change is committed in `eefa1a0c25651608366a50b35204c800d524b004`. The page-capture changes are recorded in `152bbc8f3159391397e999a0c9b152840a7d7562` and `1e202786bf50f40410e07e3611f60e0e87588ed5`. The current `page_capture.py` implementation calls `get_drawings(extended=True)` and `get_bboxlog(layers=True)`; drawing records are retained as native observations and the bboxlog remains a separate raw page facet.

The capture profile version is included in the capture identity configuration. The archive manifest retains the profile/runtime and archive schema identity; `load_capture_archive` validates the manifest, evidence digest and asset digests. The archive loader does not reopen the PDF, regenerate missing v6 fields, or rewrite a v4/v5 archive. P2 derives facet coverage from the archived profile declarations and the actual archived facet outcomes. This is the correct compatibility boundary: an old archive remains an old-profile archive, even when read by newer code.

Both page-paint producers explicitly require capture profile v6. The overlap producer and the separate clip/group context-association producer abstain for profile v5 rather than treating old drawing/bboxlog data as if it contained v6 evidence. This gate is intentional and must remain in place.

#### 37.2 Initial P1 gap disposition (historical; superseded by §39)

**Historical kickoff disposition:** no profile v7 extension was justified by the M1-B and M1-C requirements then in scope. The conditional wording below is superseded by the final decision and rationale in §39.

- M1-C's bounded contract is now closed under §36 using the existing v6 capture. It explicitly avoids cross-frame geometry when the complete transform chain is unavailable, and it does not claim pixel visibility, occlusion, compositing or arbitrary-PDF optional-facet completeness.
- The complete PDF/MuPDF/page-rotation/derotation transform chain remains uncaptured. No currently accepted M1-C requirement needs cross-frame geometry; C1/C2 use only the exact captured unrotated text frame and abstain outside it.
- M1-B's `0.5` measurement/baseline-reference qualification is consciously deferred. It is not an active M1-D capture requirement and must not be used to justify an unbounded transform-capture extension.
- M1-A remains open for fixture-specific downstream outcomes and exact source-atom accounting. That work has not yet identified a concrete missing P1 field or facet. If its approved outcome contract demonstrates a required source fact absent from the archive, record the exact fixture/page, source fact, facet status, downstream consumer and failed acceptance requirement before reconsidering P1.
- Optional texttrace, bboxlog, drawing, image and other facets remain page/source dependent. Their explicit absence, partial, unavailable, unsupported and failure outcomes are preserved; v6 does not promise that every optional facet exists on every PDF.

The engineering rationale recorded at kickoff remains valid, but the conditional status is superseded by §39. Do not add transform-chain capture, broaden optional facets, or increment the profile speculatively. Reopen the decision only under the evidence threshold stated in §39.

#### 37.3 Backward-compatibility qualification increment

Two focused regression tests have been added:

- `tests/unit/pipeline/v1/test_source_observation_index.py`: synthetic v4 and v5 archives are written and reloaded, their original profile declarations are retained, the legacy two-field bboxlog collection resolves through P2, and inventory reconciliation is asserted against the archived facet outcomes.
- `tests/unit/pipeline/v1/specialists/test_page_paint_context_associations.py`: a profile-v5 page map must abstain with `capture_profile_v6_required` rather than emit clip/group associations.

The existing `tests/unit/pipeline/v1/specialists/test_page_paint_relationships.py` already has a pre-v6/profile-v5 abstention control for paint-overlap candidates.

The new compatibility tests use synthetic archive evidence. They prove the current schema/index path can preserve and resolve representative v4/v5-shaped evidence; they are **not** a claim that a corpus of historical production v4/v5 archives has been replayed. No real archived v4/v5 capture archive is currently part of the repository fixture tree.

Test-only commits:
- `90a9ce29d1871d5bf0dece9803a264fdb4aec706` — v4/v5 archive reload and P2 resolution.
- `eaef503aa032fb0660645bb2dcbd7b92b76a15f8` — pre-v6 clip/group context abstention.

No production capture, archive or P2 behavior changed in this increment. **The assistant did not run tests.** The added tests remain unexecuted pending the owner's validation sequence.

#### 37.4 Remaining M1-D work

1. The no-extension profile decision is complete under §39. M1-A outcome/source-atom qualification remains its own gate; reopen the profile decision only if that work identifies a required, source-backed P1 fact absent from the sealed archive.
2. Have the owner run the focused archive/P2 and pre-v6 abstention tests added above, then address any failures without weakening profile identity or legacy abstention.
3. Once M1-A's source requirements are stable, replay the agreed M1-A/B/C scope against the final profile decision and exact final branch head. Preserve M1-B's deferred measurement limitation and M1-C's bounded non-claims.
4. Run the required full CI workflow at the final head, inspect artifacts and relevant failures, and record exact commit, commands, counts and limitations. A green CI result does not replace the source/corpus evidence already required by each workstream.

**M1-D status at kickoff:** initial profile/backward-compatibility audit started; no profile extension was then justified; compatibility tests were added but not run. The final profile decision is now recorded in §39. Compatibility-test execution, final replay and push-enabled CI are closed by §41. M1-D is complete; M.1 closure review remains open.

### 38. M1-A implementation increment — fixture outcomes and P2-backed source-atom inventory (2026-12-16)

**Disposition:** The first outcome-first implementation increment is committed. It closes the gap between a prose-only fixture target and a reproducible source-atom inventory, but it does **not** yet qualify atom ownership or close M1-A. No PDF is reopened by the new accounting path; the integration test continues to use the sealed P1 capture archive and P2 resolver.

#### 38.1 Current-state assessment

The existing `tests/integration/test_m1a_source_facet_qualification.py` already:
- hash-pins the seven one-page fixture PDFs;
- captures each fixture twice through the current P1 profile;
- reloads and verifies both archives;
- builds P2 and resolves every indexed entry through its declared archive locations;
- builds the page-scoped neutral `PageSpatialMap` from that archive/index pair;
- verifies nested RAWDICT character and drawing-component locators against their archived parent observations; and
- compares archive, P2, coverage, locator and replay identities for determinism.

That is a strong provenance foundation. The gap was that the ledger primarily recorded aggregate counts and locators. It did not declare each fixture's downstream outcome, distinguish leaf content atoms from structural/corroborating observations, or require an explicit disposition for every in-scope atom. A successful capture/P2 replay therefore did not prove that the observations needed by a downstream result were identified, assigned to the correct owner, or accounted for.

#### 38.2 Fixture outcome contract

Added `docs/chatgpt/testdata/p4_m1a_fixture_outcome_contract.json` as the machine-readable companion to §34. It records all seven hash-pinned fixtures, their reviewed outcome targets, responsible downstream owner, visual-review status, known gaps and current source-atom mapping status.

The contract preserves the evidence boundary:
- `a2_p09.pdf`: distinct Tables M/N/O/P; Table O must not acquire Table N's right-column atoms; Table N's 14×3 source topology is not replaced by conflicting native candidates; Table O row grouping and vector-symbol ownership remain pending.
- `a2_p19.pdf`: distinct Tables JJ/KK/LL; the over-merged native candidate is not promoted; exact cell topology and atom-to-cell ownership remain pending.
- `t_quantities.pdf`: Table C has five logical columns and shared-unit/merged-cell relationships; the native 39×8 matrix is not canonical; row spans, text ownership and empty-slot dispositions remain partial.
- `t_periodic.pdf`: preserve the main grid and detached lanthanide/actinide series as distinct components; element inventory, exact atoms, orientation/topology and table-versus-chart-versus-figure family remain unresolved.
- `e_equations.pdf`: preserve prose, equations and one figure as composable source-backed content; exact equation transcription and figure membership remain pending; the worksheet panel remains ambiguous.
- `chem_p12.pdf`: preserve five reviewed regions and the image evidence in region 3; chemistry transcription and exact image/source-atom membership remain pending.
- `bigler_p314.pdf`: preserve instructional and graphic evidence; retain the framed-panel false-positive table negative control.

Existing hand transcriptions are linked where present: `expected_a2_p03.json` for Table C, `expected_a2_p09.json` for Tables M/N/O/P, and `expected_a2_p19.json` for Tables JJ/KK/LL. They are transcription references, not P2 source maps. Their notes about print-faithful values, human corrections, extractor omissions and zoom verification remain in force. No missing chemistry, equation or periodic-chart transcription has been invented.

#### 38.3 Source-atom inventory contract

The integration test now derives a deterministic leaf-atom inventory from the existing `PageSpatialMap`:

| Observation | Inventory treatment | Reason |
|---|---|---|
| RAWDICT `text_character` | Content atom | Exact nested character locator under its existing text-span SourceAddress |
| `text_span` with captured character children | Structural container | Avoid counting both parent span and its characters as separate content atoms |
| `text_span` without captured character children | Content atom, unresolved until adjudicated | Preserve a source-backed span where child-level character observations are unavailable |
| Drawing `drawing_component` | Content atom | Exact nested path-item locator under its existing drawing SourceAddress |
| Drawing `drawing` with captured components | Structural container | Avoid double-counting the drawing parent and its path items |
| Drawing `drawing` without captured components | Content atom, unresolved until adjudicated | Preserve the source record without inventing child geometry |
| `image_occurrence` and `image_resource` | Separate content atoms | Occurrence and reusable resource identities are not interchangeable |
| `drawing_context` | Contextual evidence | Clip/group context is retained but is not promoted to a content atom |
| `text_trace_character` and `bboxlog_event` | Corroborating facet evidence | Independent provider facets must not be double-counted as additional content atoms |

Every atom record carries its stable derived observation ID, exact P2 identity key, evidence location, nested path, parent SourceAddress where applicable, text or bounds when available, and an explicit initial `unresolved` disposition. All observations remain in the broader locator ledger; structural, contextual and corroborating evidence are counted separately.

This is intentionally a conservative inventory, not a semantic assignment. In particular, it does not infer table/cell ownership from native table candidates, infer figure membership from proximity, or infer chemistry/equation content from image pixels. An atom can later be changed to `assigned_to_outcome`, `ambiguous`, `unsupported`, `unavailable`, `excluded` or `failed` only with an evidence-backed reason. A source atom has one primary disposition/owner; additional relationships must reference the same identity rather than duplicate it.

#### 38.4 Integration-ledger behavior

The existing seven-fixture integration test now loads and validates the outcome contract, checks its source hashes against the pinned fixture hashes, validates referenced hand-transcription files, and includes the atom inventory in the archive/P2 replay digest. It records per-fixture atom counts, unresolved counts, structural/container counts, contextual/corroborating counts and exact atom locators in the generated ledger.

The ledger distinguishes:
- `capture_p2_status`: whether the existing capture/archive/P2/deterministic-replay gate passed;
- `source_atom_accounting_status`: whether the atom inventory is complete while owner mapping remains unresolved; and
- `outcome_mapped_fixture_count`: fixtures whose exact atom-to-outcome mapping has actually been qualified.

The overall integration-ledger status is explicitly `capture_p2_passed_outcome_mapping_pending` when capture/P2 succeeds but outcome mapping remains open. A capture/P2 pass can no longer be misread as full M1-A completion.

#### 38.5 Validation and remaining qualification

**No tests were run by the assistant.** The expanded seven-fixture integration test is committed but remains unexecuted. The owner-run ledger is required before its per-fixture atom counts, actual source locators and deterministic inventory can be assessed.

Run the focused integration test from the repository root and preserve both archives and the generated ledger:

```bash
LP_M1A_ARCHIVE_ROOT=artifacts/m1a-qualification-run/archives \
LP_M1A_LEDGER_PATH=artifacts/m1a-qualification-run/source-atom-ledger.json \
pytest -q tests/integration/test_m1a_source_facet_qualification.py::test_seven_candidate_fixtures_capture_reload_and_resolve_through_p2
```

Do not commit the generated archive directory or ledger as source changes. Share the generated `source-atom-ledger.json` (and retain the archive directory for exact P2 re-resolution) so the next increment can map the actual captured atom identities to the independently reviewed fixture outcomes.

After that ledger is available, the remaining work is concrete:

1. For each outcome component in the contract, assign the exact supporting P2 atoms and nested locators. Use transcription references only where the captured atoms independently match; do not infer ownership from transcription row order or native table matrix positions.
2. Add explicit non-crossing assertions for Table N/Table O and Tables JJ/KK/LL using those exact atom assignments.
3. Disposition every remaining in-scope atom exactly once. Keep ambiguous, unsupported, unavailable or failed atoms visible rather than silently dropping them.
4. Add structured-output assertions only for independently transcribed fields/cells. For chemistry, equations, the periodic chart and graphic membership, retain pending/abstaining expectations until their exact source inventory is independently supplied.
5. Compare the two deterministic captures' source-atom inventories and downstream mapping identities; retain the exact archive, P2 index and producer/rule versions in the ledger.
6. Revisit M1-D's provisional no-extension decision only if this source-atom work demonstrates a required fact missing from the sealed P1 archive. Record the fixture/page, missing fact, required consumer and failed acceptance condition before proposing a profile change.

**M1-A status:** fixture outcome contract authored; deterministic P2-backed leaf-atom inventory instrumentation committed; owner-run seven-fixture ledger and exact atom-to-outcome mapping still pending. The source/provenance foundation is not repeated, and the three visual boundary corrections are not converted into rectangle-tuning objectives. M1-A remains open.

#### 38.6 Compact diagnostic extract for owner review

The owner-run ledger can be large because each fixture retains two full capture records, including runtime/facet payloads and repeated spatial-map locator lists. The original ledger and its archive directory remain the authoritative evidence and must stay local and unchanged.

Added `scripts/extract_m1a_source_atom_diagnostic.py`, a standard-library-only utility for producing a smaller review artifact from ledger version `2.0`. It:

- validates the expected ledger version, required fixture structure, two-capture shape, atom identities and exact P2 locator fields;
- retains the fixture source hash, capture/P2/replay summaries, fixture outcome targets and known gaps;
- retains each source atom's complete record, including observation ID, kind, P2 identity key, evidence location, nested path, available text/bounds, disposition and disposition reason;
- retains compact contextual and corroborating observation records;
- compares the two captures' atom inventories and replay hashes and reports those comparisons per fixture; and
- omits the full duplicate capture payloads, repeated full locator lists, runtime/facet payloads and machine-local archive paths.

The script refuses to overwrite its input and does not modify or delete the source ledger or archives. It does not assign semantic owners or change any atom disposition.

From the repository root, run:

```bash
python scripts/extract_m1a_source_atom_diagnostic.py \
  artifacts/m1a-qualification-run/source-atom-ledger.json \
  --output artifacts/m1a-qualification-run/source-atom-ledger.diagnostic.json
```

PowerShell equivalent:

```powershell
python .\scripts\extract_m1a_source_atom_diagnostic.py `
  .\artifacts\m1a-qualification-run\source-atom-ledger.json `
  --output .\artifacts\m1a-qualification-run\source-atom-ledger.diagnostic.json
```

The script prints the output size, fixture count, atom count and unresolved count. Upload `source-atom-ledger.diagnostic.json` here for review. Keep `source-atom-ledger.json` and `archives/` locally; do not commit either the original ledger or the diagnostic extract. If the diagnostic is still too large to upload, report its printed size rather than manually truncating it.

**Validation status:** utility committed; the assistant did not run it against the owner's ledger because that ledger is not available in this session. No pytest suite was run. The first owner execution will validate the real generated ledger against the extractor's expected schema.



### 39. M1-D final P1 capture-profile decision — NO CHANGE (2026-12-16)

**Decision:** Retain the existing `pymupdf-native` capture profile **v6** for M.1. Do not introduce profile v7, add transform-chain capture, or broaden optional-facet capture as part of M1-D. This is the final profile-scope decision for the currently accepted M1-A/B/C requirements; it supersedes the provisional/conditional wording in §37.2.

#### 39.1 Evidence considered

- The seven-fixture P2-backed diagnostic records two captures per fixture, all using `pymupdf-native` v6. Its capture/P2 status is `passed`, with no fixture failures reported. The declared capture calls include RAWDICT text, `Document.to_chunks(use_ocr=False)`, extended drawings via `Page.get_drawings(extended=True)`, and layered paint evidence via `Page.get_bboxlog(layers=True)`, alongside the existing image, link, annotation, widget, text-trace and table-attempt facets.
- The v6 archive contract preserves profile/runtime/schema identity. Reloading an older v4/v5 archive does not reopen the PDF, synthesize v6 fields, or relabel the old archive. P2 coverage remains relative to the profile declared by that archive.
- The page-paint overlap and clip/group-context producers require v6 evidence and abstain on pre-v6 archives. That is the required compatibility behavior; old evidence must not be upgraded by assumption.
- The M1-A diagnostic is explicitly an inventory/capture-P2 artifact and does not, by itself, prove downstream semantic ownership or complete outcome mapping. This profile decision does not close M1-A or waive its independent source-atom/outcome acceptance gates.

#### 39.2 Why no profile extension is justified

1. **No demonstrated missing P1 fact:** The reviewed M1-A capture inventory and the accepted M1-B/M1-C scope have not established a required source fact that v6 fails to preserve. A theoretical capability gap is not sufficient grounds for a new profile version.
2. **Transform-chain capture is not an M1 requirement:** The complete PDF/MuPDF/page-rotation/derotation transform chain remains uncaptured. The qualified M1-C geometry contract uses compatible captured frames and abstains when the required frame relationship is unavailable; it does not require cross-frame reconstruction. Capturing a transform chain now would expand the contract without a demonstrated consumer or acceptance failure.
3. **Deferred work is not a profile blocker:** M1-B's `0.5` measurement/baseline-reference qualification is explicitly deferred by agreement. It is not an active M1-D requirement and cannot be used to justify speculative transform or calibration capture.
4. **Optional facets must remain honest:** Text trace, bboxlog, drawings, images and table evidence are source/page dependent. Their unavailable, unsupported, partial or failed states must remain explicit. Profile v6 does not promise every optional facet on every PDF, and a new profile must not be used to disguise provider absence.
5. **Versioning has a real compatibility cost:** A profile increment changes capture identity and requires versioned archive declarations, compatibility behavior, deterministic replay and downstream qualification. Without a named required fact that cannot be obtained from existing archives, that cost adds risk without closing an accepted M1 requirement.

#### 39.3 Reopen criteria

Reconsider this no-change decision only when a concrete M1 acceptance requirement is shown to fail because a specific P1 source fact is absent from the sealed archive. The change proposal must name all of the following before implementation:

- fixture and physical page;
- exact missing source fact and the facet/API expected to preserve it;
- current profile declaration and actual archived facet outcome;
- downstream consumer and the output/relationship it cannot construct;
- the exact acceptance criterion that fails;
- why existing archived evidence, P2 resolution, or a downstream derivation cannot satisfy the requirement; and
- the narrowest versioned capture change plus archive-compatibility and deterministic-replay tests.

A downstream transcription, cell-topology, notation-grammar or semantic-interpretation gap is not automatically a P1 capture gap. In particular, chemistry/equation transcription, Table C/JJ/KK/LL cell topology, periodic-chart inventory/topology, and figure/table semantic classification remain downstream qualification work unless their owners demonstrate a specific missing source fact under the criteria above.

#### 39.4 Scope and closeout status

This decision closes **the M1-D profile-decision subtask only**. It does not claim that M1-D or M.1 is complete. The following remain required:

1. Run the focused v4/v5 archive-reload/P2-resolution and pre-v6 paint-abstention compatibility tests, including the existing pre-v6 relationship control; record exact command, commit and results.
2. Replay the agreed M1-A/B/C scope against the final profile decision and exact final branch head. Preserve M1-B's English-only scope and deferred `0.5` limitation, and M1-C's bounded Phase 1 non-claims.
3. Run the repository's CI workflow at that final head, inspect failures/artifacts, and record the exact commit, command, counts and limitations. A green CI run does not replace fixture/source evidence.
4. Keep M1-A outcome/source-atom qualification and its artifact reconciliation as a separate acceptance gate; do not infer its completion from this profile decision.

**Final disposition:** `pymupdf-native` v6 retained; no profile v7 for M.1; explicit pre-v6 abstention and profile-relative facet coverage preserved; reopen only on a demonstrated missing P1 fact meeting §39.3.

### 40. M1-A source-atom adjudication reconciliation and M1-D compatibility test record (2026-12-16)

This section reconciles the §38 inventory-only diagnostic with the committed primary-disposition adjudication and records the owner's focused M1-D compatibility test run. It supersedes the pending M1-A ownership/disposition status in §§3 and 38. It does not rewrite the diagnostic, change the P1 profile decision in §39, or close the remaining M1-D replay/CI gate.

#### 40.1 Artifact authority and reconciliation

The authoritative adjudication artifacts are the four files committed at **bf97c2664fabe8eca4a4db7535fa79f853acdf6c**:

- docs/chatgpt/testdata/p4_m1a_source_atom_adjudication_compact.csv — 663 run-length mapping records.
- docs/chatgpt/testdata/p4_m1a_source_atom_adjudication_summary.json — schema 1.1 summary, diagnostic pins, per-fixture counts and validation report.
- docs/chatgpt/testdata/p4_m1a_source_atom_adjudication.md — adjudication rules, fixture decisions, validation procedure and downstream limitations.
- scripts/validate_m1a_source_atom_adjudication.py — standard-library validator/expander.

The mapping is a compact overlay on the immutable §38 diagnostic. It uses zero-based inclusive ranges into each fixture's source_atom_accounting.atoms array. The summary pins both the compressed diagnostic SHA-256 (14eff3c4cc7daeba35f7547c1b2b8328d5cde041617f3852c7777b537797dbff) and uncompressed diagnostic SHA-256 (82cd4bdcc1748c852e1f6bc6b99f707510d56af7fd2a6036701ecb092fc93ed0). The attached diagnostic matches both pins. The original diagnostic continues to report outcome_mapped_fixture_count=0 and complete_inventory_with_unresolved_owner_mapping; those fields describe the pre-adjudication inventory and are intentionally not rewritten. The later compact overlay supplies the reviewed dispositions and outcome IDs. Consumers must apply the pinned overlay to the pinned diagnostic rather than interpret the diagnostic's original unresolved dispositions as the final adjudication.

The adjudication summary reports validator status passed: 23,328 exact nested-locator checks across both captures, 14 capture-evidence hash checks, seven source-PDF hash checks, image-resource reference consistency, and non-crossing owner groups for M/N/O/P, JJ/KK/LL, and the main/lanthanide/actinide periodic components. The validator is an artifact-validation run, not a pytest or CI run. Independent checks in this review confirmed the uploaded diagnostic's compressed/uncompressed hashes and all seven source-PDF plus fourteen capture-evidence hashes against the uploaded archive. The assistant did not independently execute the committed validator or the pytest suite.

#### 40.2 Final primary-disposition accounting

| Fixture | Total atoms | Assigned | Ambiguous | Excluded | Unresolved |
|---|---:|---:|---:|---:|---:|
| e_equations.pdf | 1,956 | 1,939 | 16 | 1 | 0 |
| chem_p12.pdf | 9,011 | 9,005 | 0 | 6 | 0 |
| t_quantities.pdf | 2,329 | 2,115 | 0 | 214 | 0 |
| bigler_p314.pdf | 1,898 | 1,890 | 0 | 8 | 0 |
| t_periodic.pdf | 2,569 | 2,371 | 81 | 117 | 0 |
| a2_p09.pdf | 2,444 | 2,309 | 0 | 135 | 0 |
| a2_p19.pdf | 3,121 | 3,002 | 0 | 119 | 0 |
| **Total** | **23,328** | **22,631** | **97** | **600** | **0** |

Every atom has one primary disposition. Assigned atoms reference one declared fixture outcome; ambiguous and excluded atoms have no primary owner and remain in accounting. The fixture outcome atom counts in the summary reconcile to each fixture's assigned count. The three frame components of the Big Ideas / Details panel remain ambiguous; 13 shared image-resource records remain ambiguous; 81 periodic-series separator components remain ambiguous; 31 captured atomic-number characters at the actinide edge are assigned to the actinide series. The negative table control in the Bigler fixture owns no atoms. The table/chart/figure boundary groups remain non-crossing under the validator's recorded checks.

#### 40.3 Reconciliation of the earlier working ZIP

The separately uploaded m1a_atom_adjudication_revised_working.zip contains intermediate working CSVs, not the committed compact overlay:

- m1a_atom_adjudication_full_working.csv: 22,616 assigned, 84 ambiguous, 628 excluded; SHA-256 9661926a5ad296449a8822735dbafeedf7103c4c2b76682bff3364ea36ec064b.
- m1a_atom_adjudication_revised_working.csv: 22,619 assigned, zero ambiguous, 709 excluded; SHA-256 8d212b260976ef884d60f6fdf918abcb1cdbca3f06cab0ace45955a74fc7bd81.

Neither CSV matches the final committed summary's disposition counts or expanded-CSV hash. They are therefore superseded working artifacts and must not be used as the acceptance record. The committed compact mapping and its matching summary/validator are authoritative for this branch revision. This resolves the apparent count conflict without merging or averaging the intermediate results.

#### 40.4 M1-A acceptance boundary after adjudication

**M1-A primary source-atom ownership/disposition is complete for the seven pinned fixtures.** The source inventory is fully accounted for, and the mapping preserves exact observation identity and nested P2 provenance through the diagnostic-pinned overlay. This closes the ownership/disposition task described in §38.

It does not claim:
- equation transcription/count or equation-fragment reconstruction;
- chemistry-notation transcription;
- Table C five-column cell topology, row spans, shared-unit relationships or empty slots;
- exact Table O row grouping or vector-symbol-to-cell membership;
- exact JJ/KK/LL cell topology or atom-to-cell membership;
- full periodic-element inventory, component-local orientation/topology or table/chart/figure family classification; or
- semantic interpretation of image contents.

Those remain downstream qualifications with their existing owners. They do not reopen primary source-atom ownership absent a concrete evidence defect. No profile extension is justified by this adjudication; the no-change v6 decision in §39 remains in force.

#### 40.5 M1-D focused compatibility test execution

**Owner-reported tested revision:** bf97c2664fabe8eca4a4db7535fa79f853acdf6c.

**Exact command:**

~~~bash
uv run pytest -q \
  tests/unit/pipeline/v1/test_source_observation_index.py \
  tests/unit/pipeline/v1/specialists/test_page_paint_context_associations.py \
  tests/unit/pipeline/v1/specialists/test_page_paint_relationships.py
~~~

**Owner-reported result:**

~~~text
58 passed, 6 warnings in 10.76s
~~~

The owner confirmed that git rev-parse HEAD at test completion was bf97c2664fabe8eca4a4db7535fa79f853acdf6c. This is before the separate documentation-only commit 6f7b48853900fb234b1aa7534e24cc8d4b9f7209; the test result does not claim to cover that documentation revision. The tests exercise synthetic v4/v5 archive reload and P2 resolution plus pre-v6 paint-context and paint-relationship abstention. They do not establish replay of historical production v4/v5 archives. Six warnings were reported; their details have not yet been supplied or classified.

#### 40.6 Remaining M.1 closeout

1. Preserve §40's adjudication as the completed primary ownership/disposition record; do not reopen it for downstream topology or transcription work.
2. Replay the agreed M1-A/B/C scope against the final branch head and the retained v6 profile decision, recording exact tested SHA, commands, outputs and limitations. M1-A replay must consume the pinned diagnostic plus committed compact overlay.
3. Inspect and classify the six warnings from the focused compatibility run; rerun only if the warning review or later code changes require it.
4. Run the repository's required full CI workflow at the final branch head and inspect all relevant jobs and artifacts.
5. Keep M1-B's deferred 0.5 qualification and English-only scope, and M1-C's bounded Phase 1 non-claims, unchanged.

**Superseding execution record:** the compatibility, final replay and push-enabled CI gates above were completed at §41 on `a0121f53aa82dd765b096f2d1fbd825223e29959`. M1-D is closed; M.1 closure review remains the next step.


### 41. M1-D final replay and CI closeout — 2026-12-16

**Branch:** `feat/dev_canonical_model_impl_p4`  
**Exact tested commit:** `a0121f53aa82dd765b096f2d1fbd825223e29959`  
**Workflow:** [GitHub Actions Run #1085](https://github.com/balajit/learning_platform/actions/runs/49847505640)  
**Disposition:** **M1-D closed** for the profile-v6 no-change decision, compatibility behavior, final agreed M1-A/B/C replay, and all push-enabled CI jobs.

#### 41.1 Final profile decision and compatibility

The final decision remains the one recorded in §39: retain `pymupdf-native` v6; do not add profile v7, transform-chain capture, OCR, or broader optional-facet requirements. The compatibility lane ran:

```bash
uv run pytest \
  tests/unit/test_m1a_source_atom_adjudication_validator.py \
  tests/unit/pipeline/v1/test_source_observation_index.py \
  tests/unit/pipeline/v1/specialists/test_page_paint_context_associations.py \
  tests/unit/pipeline/v1/specialists/test_page_paint_relationships.py \
  -q --durations=15
```

**CI result:** `59 passed, 1 warning in 7.39s`.

This covers unit regressions for the adjudication-validator implementation, synthetic v4/v5 archive reload and P2 resolution, and pre-v6 abstention in both paint-context association and paint-overlap producers. The unit tests do not reapply the compact CSV overlay to the uploaded diagnostic; the owner-reported artifact-validation result and diagnostic pins remain the authority recorded in §40. These are synthetic compatibility fixtures; no historical production v4/v5 archive corpus is claimed. The warning is the existing FastMCP import compatibility fallback to `MCPServer`; it did not fail the suite.

#### 41.2 Agreed M1-A/B/C replay

The final branch-head workflow exercised the accepted workstream contracts as follows:

| Scope | CI evidence | Result |
|---|---|---|
| M1-A seven-fixture capture/provenance | `test_seven_candidate_fixtures_capture_reload_and_resolve_through_p2`; normal capture, double capture, archive reload, P2 indexing and nested locator replay; ledger and sealed archives uploaded as workflow artifacts | **1 passed in 116.67s** |
| M1-A primary disposition | Owner-reported artifact-validator result and immutable diagnostic pins in §40; this workflow separately runs unit regressions for the committed validator implementation | **Validator unit tests passed within the 59-test compatibility lane; no new overlay re-expansion is claimed by this run** |
| M1-B SD-06 / SD-05 | Worker/evidence lane included `test_notation_relationships.py`, `test_notation_recognition_alternatives.py` and `test_notation_composition_contract.py` | **139 passed, 1 warning in 541.93s** across the complete worker/evidence lane |
| M1-C C1/C2/C3/C4 bounded contracts | Worker/evidence lane covered page layout, notation evidence and notation relationships; compatibility lane covered paint-overlap and exact clip/group context association | **Covered by the passing 139-test worker lane and 59-test compatibility lane** |
| Capture/archive regression | `test_pymupdf_capture.py -m "capture and not slow"` | **23 passed, 3 deselected, 1 warning in 70.40s** |
| M.0 generated-corpus qualification | Generator unit tests, generated-corpus integration, seven-fixture M1-A integration and slow real-PDF smoke | **11 generator tests passed; each of the three integration/smoke steps passed (1 test each)** |

The worker/evidence lane's one pytest warning and the compatibility/capture warnings include the FastMCP import fallback described above. GitHub Actions also emitted its Node.js 20 deprecation notice during cleanup; it is an action-runtime warning, not a Python test failure.

#### 41.3 Workflow disposition

All push-enabled jobs in Run #1085 completed successfully:

- Stage 4_M M.0 generator and evidence qualification — **success**.
- PyMuPDF capture and archive regression — **success**.
- Spawn worker lifecycle and resource-boundary tests — **success**.
- M1-A adjudication validator and M1-D archive compatibility — **success**.

The separate slow capture-corpus job was **skipped by its configured condition on a branch push**. The M.0 job's slow real-PDF smoke did run and pass. The workflow published the seven-fixture source-facet ledger, sealed archives and visual-review previews. No failed or cancelled push-enabled job remains.

#### 41.4 M1-D closeout and remaining M.1 boundary

M1-D is **closed**. The evidence supports retaining profile v6 and the existing archive compatibility boundary; no production capture-profile change was necessary. The agreed M1-A/B/C implementation and regression scope replayed successfully at the exact branch head above.

This does not erase the accepted limitations:

- M1-B's `0.5` measurement/baseline-reference qualification remains explicitly deferred and unqualified by agreement.
- M1-B remains English-only; rotated English is in scope, while other languages, native vertical writing and bidi/multilingual support are not claimed.
- M1-C remains the bounded Phase 1 neutral geometry/paint-evidence contract; it does not claim pixel-level visibility/occlusion, compositing correctness or arbitrary-PDF completeness.
- M1-A's primary source-atom dispositions are complete, but downstream transcription, exact cell topology, periodic-chart inventory/topology and semantic interpretation remain with their owning specialists.

**Next decision:** proceed to the separate M.1 closure review. Do not expand M1-D or reopen profile v6 absent a concrete missing-P1-fact case meeting §39.3.

### 42. M.1 closure decision — bounded source and neutral-evidence qualification (2026-12-16)

**Decision: M.1 is closed for the agreed source and neutral-evidence qualification scope.** This decision is based on the workstream-specific acceptance records in §§35, 36, 40 and 41. It does not convert deferred or downstream work into completed work, and it does not authorize scope expansion.

#### 42.1 Exit review

| Workstream | Closure basis | Decision and retained boundary |
|---|---|---|
| M1-A — source-facet provenance and primary source-atom disposition | Seven-fixture capture/archive-reload/P2 qualification and positional-join negative control (§§11–13); independent visual review and outcome-first fixture decisions (§34); committed compact adjudication overlay and summary, with 23,328 unique atoms, 22,631 assigned, 97 ambiguous, 600 excluded and zero unresolved; 23,328 exact nested-locator checks, 14 capture-evidence hashes and seven source-PDF hashes (§40). The final replay and CI integration passed (§41). | **Closed for primary source-atom ownership/disposition and provenance.** The diagnostic and archives remain immutable; the overlay is SHA-256 pinned. Ambiguous and excluded atoms remain accounted for, not silently discarded. Downstream equation/chemistry transcription, exact table-cell topology and atom-to-cell mapping, periodic-chart inventory/topology/orientation, and semantic interpretation remain with their owning specialists. |
| M1-B — SD-06 neutral script-position and nested candidate scope | The current agreed scope and completion decisions are recorded in §35: nested neutral hierarchy and its same-owner/source-order/ambiguity/lineage controls are complete; the bounded V1 unit false-positive guard is implemented; the owner confirms the final regression was run. The worker/evidence lane in Run #1085 passed and includes the notation-relationship and related specialist regression modules (§41). | **Closed for the agreed English-only neutral-candidate scope.** The `0.5` measurement/baseline-reference qualification remains explicitly deferred and unqualified; it is not represented as calibrated or correct and is not an M.1 exit blocker. Rotated English remains in scope. Chinese/other languages, native vertical writing and bidi/multilingual behavior are excluded. No exponent/subscript/charge/isotope semantic role or accepted mathematical structure is claimed from unqualified geometry. |
| M1-C — SD-07 Phase 1 neutral geometry and paint evidence | The bounded C1/C2/C3/C4 contracts, owner-reported validation, seven-fixture visual review and explicit non-claims are consolidated in §36. The final worker and compatibility lanes passed in Run #1085 (§41). | **Closed for the bounded Phase 1 contract.** The output is captured-frame geometry, local alignment/proximity, overlap-based row hypotheses, preserved v6 drawing/paint evidence, bounded paint-order overlap candidates and exact eligible vector-path clip/group associations. No pixel visibility/occlusion, clipping effect, opacity/blend/knockout/compositing correctness, semantic attachment, exhaustive paint inventory, cross-frame transform, or arbitrary-PDF completeness claim is made. |
| M1-D — P1 capture-profile decision and archive compatibility | Final no-change decision and reopen criteria (§39); synthetic v4/v5 archive reload/P2 resolution and pre-v6 paint abstention; final compatibility lane passed (59 tests, one warning); final replay and push-enabled CI passed (§41). | **Closed.** Retain `pymupdf-native` profile v6. No profile v7, transform-chain capture, OCR, or broader optional-facet requirement is justified. Historical archives retain their original profile identity and are not upgraded by assumption. |

#### 42.2 Integrated validation and evidence limits

The integrated final replay was executed by GitHub Actions Run [#1085](https://github.com/balajit/learning_platform/actions/runs/49847505640) at source/test commit `a0121f53aa82dd765b096f2d1fbd825223e29959`. All push-enabled jobs passed:

- M1-A adjudication validator unit tests plus M1-D archive compatibility: **59 passed, 1 warning**. The compatibility fixtures are synthetic; no historical production v4/v5 archive corpus is claimed.
- Spawn worker lifecycle and evidence regression: **139 passed, 1 warning**; includes notation relationships, recognition alternatives, composition contracts, page layout and related evidence tests.
- PyMuPDF capture/archive regression: **23 passed, 3 deselected, 1 warning**.
- M.0 generator/evidence job: **11 generator tests passed**; generated-corpus integration, seven-fixture M1-A capture/archive/P2 qualification, and slow real-PDF smoke each passed.
- The separate slow capture-corpus job was skipped by its configured condition on a branch push.

The validator unit tests in Run #1085 do not re-expand/reapply the compact CSV overlay to the uploaded diagnostic. The overlay's artifact-validation authority remains the validator result and pinned hashes recorded in §40.1. CI is regression evidence, not a substitute for that artifact-validation run or for the independent visual review.

The latest documentation-only follow-up at `3597f026e0deea897c4285a362dc298f746e223b` changed only this progress document relative to the tested source/test commit; the comparison shows one modified Markdown file and no source/test changes. Its workflow Run #1087 was still in progress at the time this closure entry was authored. Therefore, the M.1 source/test acceptance is grounded in the completed Run #1085; the documentation-only follow-up workflow is tracked separately and is not misrepresented as already green.

#### 42.3 Explicitly deferred and downstream work — not M.1 blockers

The following remain open by design and are not silently absorbed into this closure:

1. M1-B's `0.5` measurement/baseline-reference uncertainty qualification and any future calibrated position model.
2. M1-A downstream transcription/reconstruction and semantic ownership: equation fragments/counts, chemistry notation, exact Table C/M/N/O/P/JJ/KK/LL cell topology and atom-to-cell membership, periodic-chart full inventory/topology/orientation, and figure/table/chart semantic classification.
3. M1-C pixel-level visibility/occlusion, full clip/group-to-all-paint-event mapping, compositing/rendered-appearance adjudication, cross-frame transform reconstruction, exhaustive paint completeness and arbitrary-PDF guarantees.
4. M1-B language and writing-mode expansion beyond the agreed English-only/rotated-English scope, including native vertical writing and bidi/multilingual behavior.
5. Later Stage 4_M notation recognition, global structure reconstruction, owner composition across standalone/paragraph/list/table contexts, rendering/fallback and certification; and Stage 4_T textbook mixed-content table certification.

These require their own owner contracts, acceptance evidence and explicit scope decisions. They are not defects in the bounded M.1 deliverable.

#### 42.4 Reopen criteria and final disposition

Reopen M.1 only for a reproducible defect against one of the qualified contracts in §§35, 36, 40 or 41, a demonstrated source/provenance integrity failure, or an explicit scope expansion approved by the owner. A new P1 profile change must continue to meet the evidence threshold in §39.3. Do not reopen M1-A primary ownership to solve downstream topology/transcription; do not promote the deferred `0.5` heuristic; do not reinterpret the M1-C non-claims as promised capabilities.

**Final disposition: M.1 CLOSED — bounded source and neutral-evidence qualification.** The closure preserves the deferred M1-B measurement work, M1-A downstream ownership boundaries, M1-C Phase 1 non-claims, and the v6 no-change capture decision. It does not certify Stage 4_M notation reconstruction or Stage 4_T textbook tables.

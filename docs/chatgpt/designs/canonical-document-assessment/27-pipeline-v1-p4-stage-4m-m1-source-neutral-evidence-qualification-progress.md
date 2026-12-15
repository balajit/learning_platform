# 27 — Pipeline V1 P4 Stage 4_M.1 Source and Neutral Evidence Qualification

**Branch:** `feat/dev_canonical_model_impl_p4`  
**Kickoff date:** 2026-12-15  
**Baseline commit before kickoff:** `2e669a4812d472eb3e610e1544f988142615cf22`  
**Kickoff documentation commit:** `72a0edc8daaee391054337a734de6e7848bf0440`  
**Status:** M.1 started; M1-A fixture inventory and source-contract assessment partially completed; archive-backed M1-A qualification is blocked by the current P1 page-worker exit failure. No M1-A pass or M.1 closure is claimed.

## 1. Executive disposition

M.0 is closed under [Part 26](26-pipeline-v1-p4-stage-4m-m0-qualification-progress.md). M.1 starts the next delivery slice from [Part 24 §7 and §22](24-pipeline-v1-p4-stage-4m-mathematical-scientific-notation-design.md).

M.1 qualifies source and neutral geometric evidence. Its exit is deliberately narrower than notation recognition:

> Position and geometry are reproducible neutral facts; no exponent, fraction, radical or semantic role is asserted in this slice.

This work must reuse the sealed P1 archive, P2 source index/resolver, existing notation evidence modules and SD-18 page-layout map. It must not reopen PDFs, create a second extraction stream, mutate canonical ownership, or add semantic labels to neutral evidence.

## 2. Current-state assessment

### 2.1 Existing implementation

| Component | Verified current responsibility | M.1 treatment |
|---|---|---|
| `capture/pymupdf/profile.py` | Versioned `pymupdf-native` profile (v4), runtime versions, declared API calls and required/optional/unsupported facets | Qualify actual profile/facet behavior per selected page |
| `capture/pymupdf/page_capture.py` | RAWDICT text, span/line metadata, page boxes/rotation, drawings, images, optional text trace and bbox log | Audit preservation, exact facet status and missing evidence |
| `capture/contracts.py` | Immutable profile/runtime/page/facet result contracts | Reuse; avoid a second capability schema unless a demonstrated gap requires it |
| `inventory/source_observation_index.py` | Archive-backed source identities, evidence locations, reverse resolution and facet coverage | Preserve exact P2 parent identities and nested paths |
| `specialists/notation_evidence.py` | Deterministic page-scoped `PageSpatialMap` over reconciled P1/P2 observations | Extend only to close demonstrated neutral-evidence gaps |
| `specialists/notation_relationships.py` | Owner attribution/scope, line-direction projection, script-position measurements and geometric relationship candidates | Qualify SD-06 and neutral SD-07 behavior; no semantic role |
| `specialists/page_layout.py` | Deterministic page-layout map, region/column hypotheses, traversal, relationships and accounting | Consume exact SD-18 inventory/context; do not build another page map |

### 2.2 Verified current limitations

- Capture profile v4 records page rectangle, MediaBox, CropBox, rotation and text coordinate-space labels, but does not capture the complete PDF/MuPDF/page-rotation/derotation transformation chain.
- `PageFrameEvidence.transform_chain_status` is explicitly `not_captured`.
- Drawing capture currently calls `Page.get_drawings()` without the extended clip/group hierarchy. Do not claim that full clipping/group visibility context is present.
- Text trace and bbox-log are optional facets. Their availability and status vary by page.
- RAWDICT characters and drawing path components are nested within parent P2 source observations. They are not independent P1 SourceAddresses.
- Text trace and RAWDICT have different grouping/cardinality. Correlation by list index is invalid.
- TextPage superscript flags are span-level evidence. Text-trace flags are not the same flag set. No general native subscript classifier exists.
- Current SD-18 layout is an initial coordinate-map/traversal baseline. Its own design records broader region discovery, table/figure region integration and non-zero rotation/CropBox qualification as open.
- Existing notation relationship types and tests are a foundation, not the complete SD-07 Phase 1 neutral relationship graph.
- The real-PDF fixtures in Part 24 §9.2 are candidates, not strict visual/geometry oracles until the exact regions and source atoms are independently adjudicated.

## 3. Workstream tracking

| ID | Workstream | Status | Evidence still required |
|---|---|---|---|
| M1-A | P1/P2 source-facet qualification | **In progress — inventory and code-path assessment complete; capture/reload qualification blocked** | Exact visual region adjudication; successful P1 capture/archive reload; per-page facet ledger; P2 index digest and top-level/nested locator resolution; deterministic replay |
| M1-B | SD-06 neutral script-position qualification | **Baseline inspected** | Passing horizontal, rotated-text, vertical, mixed-font, bidirectional, multi-character-base, footnote/ordinal and missing-evidence cases |
| M1-C | SD-07 Phase 1 neutral geometry qualification | **Baseline inspected** | Complete neutral inventory, compatible-frame comparisons, LOS/non-LOS and occlusion cases, owner/page scope, SD-18 integration, deterministic replay |
| M1-D | P1 profile gap decision and final replay | **Not started** | Evidence-backed decision on whether any narrowly scoped P1 extension is necessary; archive/replay and full CI |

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

1. **M1-A inventory (partially complete):** preserve the seven candidate fixture byte hashes, byte lengths and physical page numbers; exact visual regions remain to be independently adjudicated.
2. **Unblock P1 execution:** diagnose and fix the observed page-worker exit failure without weakening the process-lifecycle/resource guarantees; rerun the existing generated-corpus integration and focused specialist tests.
3. Add/run the seven-fixture archive-backed M1-A harness: capture through P1, reload the sealed archives, build P2 indexes, record profile/runtime/archive/index identities and every page-facet outcome.
4. Resolve representative top-level observations and nested RAWDICT character/drawing path-component locators through P2; prove stable identities/evidence locations after archive reload.
5. Record independent per-page facet counts/statuses and texttrace/bboxlog cardinalities; explicitly prohibit index-based joins to RAWDICT.
6. Extend SD-06 tests for rotated/vertical/bidirectional/mixed-font and missing-evidence behavior, keeping all outputs neutral.
7. Qualify SD-07 Phase 1 map/relationship completeness and exact SD-18 integration, including LOS/non-LOS and occlusion controls.
8. Decide on P1 capture changes only from measured evidence gaps.
9. Run focused and full CI, inspect the evidence artifacts, then update this progress record with actual results.

## 8. Exit status

**M.1 remains open.** M1-A has a deterministic fixture-byte/page inventory and a source-code/CI baseline assessment, but its archive-backed qualification has not passed: the current CI run fails during P1 worker shutdown before reliable page capture can be established. No successful M1-A archive/P2 ledger, visual region adjudication, or nested-locator replay is claimed. M1-B/C remain baseline-inspected only; M1-D remains not started. No parser, notation-family recognition, display-layout inference, renderer parity, owner composition, or Stage 4_T certification is qualified here.


## 9. Appendix update — detailed M.1 execution playbook

Part 24 now contains **§23, Appendix A — M.1 source and neutral evidence qualification playbook**. It expands the kickoff assessment into the detailed execution contract for M1-A through M1-D:

- M1-A: per-fixture/page/facet capture ledger, archive reload, P2 top-level and nested locator verification, and explicit facet dispositions.
- M1-B: independent SD-06 position evidence for horizontal, rotated, vertical, mixed-font, bidirectional and multi-character-base cases, with semantic-role abstention.
- M1-C: SD-07 Phase 1 neutral inventory/relationship completeness, compatible-frame geometry, LOS/non-LOS, occlusion, SD-18 integration, accounting and deterministic replay.
- M1-D: evidence-based P1 profile decision, profile versioning/backward compatibility if needed, archive/P2/downstream replay and final CI.

The appendix also defines the dependency-aware execution order, expected artifacts, acceptance criteria, cross-cutting test discipline and M.1 closure checklist. This is a documentation refinement only: **M.1 implementation and qualification remain unclaimed and open.**


## 10. M1-A execution update — 2026-12-15

### 10.1 Disposition and evidence boundary

M1-A is **partially completed, not qualified**. The fixture-byte inventory and the relevant P1/P2 implementation/test paths have been inspected. The required end-to-end proof—capture through the normal P1 path, sealed archive reload, P2 identity/index construction, exact top-level and nested resolution, per-page facet outcomes and deterministic replay—has not been completed.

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

The profile factory declares `profile_id="pymupdf-native"`, `profile_version="4"`, sequential execution, unsorted RAWDICT text capture, no normalization, and no TextPage reuse. The required page facets are `geometry` and `text`. Optional facets are `layout_lists`, `metadata`, `navigation`, `page_labels`, `images`, `drawings`, `links`, `annotations`, `widgets`, `texttrace`, `bboxlog` and `tables`. OCR is explicitly unsupported.

The declared calls include page rectangle/MediaBox/CropBox/rotation, `Page.get_text("rawdict", sort=False)`, image resources and extraction, `Page.get_drawings()`, links, annotations, widgets, text trace, bbox log and table attempts. Drawing capture currently uses `Page.get_drawings()` without the extended clip/group hierarchy; no complete clipping, grouping or visibility claim is supported by that call.

The repository requires Python `>=3.13` and declares PyMuPDF `>=2.2,<2.3`; the lockfile pins PyMuPDF `2.2`. The inspected CI job used CPython `3.13.18`. The exact MuPDF engine version must still be taken from a successful capture's `CaptureRuntime` record; it was not established by the failed capture run below.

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

### 10.6 CI result and current execution blocker

The CI run associated with commit `28096330630b34d8d1a56a511950f63be2d9a1a3` is Run **#773**, run ID `49432715417`, on `feat/dev_canonical_model_impl_p4`. The job `Stage 4_M M.0 generator and evidence qualification` completed with **failure**:

- Generator unit tests and the JSON generation CLI/schema step passed.
- The generated-corpus P1/P2 integration step failed. Both pages in the generated two-page case were marked failed with `worker_exit_timeout: page worker published its result but did not exit`.
- The slow real-PDF capture smoke was skipped after the integration failure.
- The notation evidence/relationship unit-test step reported **13 failed, 52 passed**. The first spatial-map capture test also failed because capture returned a failed page; subsequent empty-page/index and single-spatial-page errors are downstream symptoms of those failed capture fixtures and should not yet be treated as independent neutral-geometry defects.
- The job emitted a FastMCP import warning and fell back to `MCPServer`; this is recorded as a warning, not established as the cause of the capture failure.

The observed failure mechanism is in `src/learning_platform/pipeline/v1/capture/pymupdf/page_process.py`: after the completion marker and result file appear, the parent calls `join(timeout=0.5)`; if the worker is still alive, it sets `worker_exit_timeout` and enters the process-stop/reap path. The underlying reason the worker remains alive after publishing its result is **not yet established**. Increasing the timeout without diagnosing process shutdown would weaken the evidence rather than prove correctness. This failure currently blocks reliable M1-A archive capture and also invalidates the current CI evidence for dependent spatial-map tests.

No successful seven-fixture P1 archive or P2 index was produced by this work. The failed CI run is M.0 workflow evidence and must not be represented as an M1-A test run or as evidence that any candidate facet was absent.

A retry of the failed job in Run #773 was requested after inspecting the failure logs. At the time of this update, the rerun is queued/pending and has no result yet. Its outcome must be recorded separately; even a passing M.0 retry will not replace the missing seven-fixture M1-A ledger.

### 10.7 M1-A completion matrix

| M1-A requirement | Current result | Qualification status |
|---|---|---|
| Fixture byte SHA-256, byte length and physical page | Recorded for all seven candidates | Complete |
| Candidate purpose and exact region | Purpose recorded from Part 24; exact visual regions not yet adjudicated | Partial |
| Capture profile and declared facet contract | Profile v4 and facet declarations inspected | Complete as code inspection; not per-page qualification |
| Exact Python/PyMuPDF/MuPDF runtime identity | Python 3.13.18 and locked PyMuPDF 2.2 identified for CI; MuPDF engine runtime value not recorded from a successful archive | Partial |
| P1 page outcome and per-facet status/counts | No successful capture ledger for the seven candidates | Not complete |
| Sealed archive identity and reload stability | Not produced for the seven candidates | Not complete |
| P2 index digest and profile-relative facet coverage | Not produced for the seven candidates | Not complete |
| Top-level source observation resolution | Not demonstrated for the seven candidates | Not complete |
| Nested RAWDICT character and drawing-component resolution | Contract inspected; no M1-A fixture replay evidence | Not complete |
| Texttrace/bboxlog independent identity/cardinality | Contract inspected; no seven-fixture capture ledger or negative join test | Not complete |
| Deterministic capture/reload replay | Not run successfully | Not complete |
| Evidence-gap list for M1-D | Initial known gaps recorded in §§2.2, 6 and this update; final gap classification depends on successful capture | Partial |

**M1-A exit decision:** do not mark M1-A passed. The deterministic fixture inventory is complete, but the archive-backed qualification is blocked by the existing P1 worker-exit failure and by pending visual-region adjudication. Do not change the P1 profile based on this failure: it is currently a process-lifecycle/capture-execution failure, not demonstrated evidence that profile v4 lacks a required facet.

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

1. Diagnose why the isolated P1 page worker remains alive after atomically publishing its result. Preserve the current terminate/kill/reap and resource-limit guarantees; add a focused process-lifecycle regression test before changing timeout policy.
2. Re-run the failing generated-corpus P1/P2 integration and the two focused specialist test files. Only proceed when page capture is reliably reported as captured and the dependent tests fail, if at all, for independent reasons.
3. Independently render and adjudicate the exact target regions in all seven candidate PDFs. Record the visual selection method and expected source atoms; do not infer a region from a filename.
4. Add/run the seven-fixture M1-A archive-backed suite using the existing capture/archive/P2 path. Produce one deterministic ledger with fixture SHA, physical page, exact region reference, profile/runtime, page outcome, every facet status/count/reason, archive ID, P2 index digest, exact P2 identity/evidence location and nested locator.
5. Verify archive reload and repeated replay produce the same identities, evidence locations and facet dispositions. Add a negative test that forbids positional texttrace/RAWDICT joins.
6. Classify every remaining evidence gap for M1-D. Prefer no P1 profile change unless a named M1-A requirement cannot be satisfied from a successfully captured profile-v4 archive.


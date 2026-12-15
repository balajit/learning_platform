# 27 — Pipeline V1 P4 Stage 4_M.1 Source and Neutral Evidence Qualification

**Branch:** `feat/dev_canonical_model_impl_p4`  
**Kickoff date:** 2026-12-15  
**Baseline commit before kickoff:** `2e669a4812d472eb3e610e1544f988142615cf22`  
**Kickoff documentation commit:** `72a0edc8daaee391054337a734de6e7848bf0440`  
**Status:** M.1 started; source-code baseline inspected; no M.1 implementation/test qualification is claimed yet.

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
| M1-A | P1/P2 source-facet qualification | **Not started** | Per-page source/facet ledger, profile/runtime versions, archive/P2 locators, explicit absent/partial/unavailable cases |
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

1. Create a fixture/page/facet inventory and identify the exact visual adjudication work needed for each candidate PDF.
2. Add focused archive-backed tests for facet preservation, profile/runtime identity, nested P2 locators and coordinate-frame compatibility.
3. Extend SD-06 tests for rotated/vertical/bidirectional/mixed-font and missing-evidence behavior, keeping all outputs neutral.
4. Qualify SD-07 Phase 1 map/relationship completeness and exact SD-18 integration, including LOS/non-LOS and occlusion controls.
5. Decide on P1 capture changes only from measured evidence gaps.
6. Run focused and full CI, inspect the evidence artifacts, then update this progress record with actual results.

## 8. Exit status

**M.1 remains open.** No M.1 tests have been run or claimed by this kickoff record. No parser, notation-family recognition, display-layout inference, renderer parity, owner composition, or Stage 4_T certification is qualified here.


## 9. Appendix update — detailed M.1 execution playbook

Part 24 now contains **§23, Appendix A — M.1 source and neutral evidence qualification playbook**. It expands the kickoff assessment into the detailed execution contract for M1-A through M1-D:

- M1-A: per-fixture/page/facet capture ledger, archive reload, P2 top-level and nested locator verification, and explicit facet dispositions.
- M1-B: independent SD-06 position evidence for horizontal, rotated, vertical, mixed-font, bidirectional and multi-character-base cases, with semantic-role abstention.
- M1-C: SD-07 Phase 1 neutral inventory/relationship completeness, compatible-frame geometry, LOS/non-LOS, occlusion, SD-18 integration, accounting and deterministic replay.
- M1-D: evidence-based P1 profile decision, profile versioning/backward compatibility if needed, archive/P2/downstream replay and final CI.

The appendix also defines the dependency-aware execution order, expected artifacts, acceptance criteria, cross-cutting test discipline and M.1 closure checklist. This is a documentation refinement only: **M.1 implementation and qualification remain unclaimed and open.**

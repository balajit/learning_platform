# Final review of G01–G12 and dependency-ordered implementation plan

**Repository:** balajit/learning_platform  
**Branch:** feat/dev_canonical_model_impl_p4  
**Reviewed head:** 823fa359be726e4a44aa9f82fc72adcbbff88925  
**Scope:** G01–G12, native-PDF V1 notation pipeline, M2 implementation planning  
**Change type:** design/work-plan only; no application source or tests changed

## 1. Executive decision

The architecture is sufficiently established to move from isolated gap design into implementation. The remaining work is not twelve independent features. It is a directed evidence pipeline whose outputs become the inputs to later stages.

Implement in this order:

1. Freeze the remaining cross-gap contracts: G01, G02, G04, G06 and G08.
2. Complete source-evidence fidelity: G01 → G02 → G03. Record G04's unavailable-metrics boundary without building a font subsystem.
3. Establish canonical region/owner scope (G05), then neutral drawing evidence (G07).
4. In parallel after G02/G03, complete neutral script candidate generation (G06) and direct-versus-recursive ownership (G08).
5. Implement exact grammar production admission and materialization (G11) after its token, geometry, scope, script and ownership inputs are stable.
6. Integrate accent and radical hypothesis producers (G09/G10) after G05/G07/G08/G11.
7. Implement the G12 fixed-point resolver last, consuming all upstream hypotheses and parse evidence.
8. Hand the final immutable result to G15 composition; G16 independently qualifies recall, precision, abstention and fidelity.

The numeric gap labels are identifiers, not a safe implementation order. The dependency graph below is the implementation order.

## 2. Readiness: architecture versus runtime

The existing architecture already has the essential substrate: immutable P1/P2 capture and source identity, PageSpatialMap/SpatialObservation, page layout and owner attribution, neutral relationship candidates, notation tokens, bounded Earley/SPPF parsing, resolver decisions, and a joint reconstruction boundary. Preserve and extend these components. Do not create parallel capture, page-layout, geometry, drawing, grammar, ownership or semantic pipelines.

The active workspace contains implementation-ready amendments for G03, G05, G07, G09, G10, G11 and G12. Those are design completions, not runtime completions. The inspected branch still has material runtime gaps:

- **G01:** the ordered quadrilateral normalizer is absent. The current evidence helper handles line/cubic points but not the required exact four-corner qu representation.
- **G02:** ObservationCorrespondence and its exact many-to-many RAWDICT/texttrace matching are absent.
- **G03:** GlyphGeometryEvidence, recovered character quads, common writing frames and uncertainty-aware pair geometry are absent.
- **G04:** optional font metrics must remain unavailable unless already source-backed; no new font subsystem is justified.
- **G05:** existing PageLayoutMap, owner attribution and scope qualification are present, but the active amendment's overlapping region membership and propagation into geometry requests/joint nodes are not complete.
- **G06:** the resolver still contains the provisional 0.5-coordinate grouping gate; candidate completeness and deferred M1-B semantics are not implemented as specified.
- **G07:** generic drawing observations exist, but the exact qu preservation, owner-scoped neutral geometry candidate contract and full parent paint linkage are not complete.
- **G08:** current fraction exclusivity is based on shared component-token overlap. It does not distinguish direct ownership from legal transitive containment.
- **G09/G10:** current resolver structure kinds cover fraction and script attachment; accent/radical hypothesis and marker-role integration is absent.
- **G11:** the current grammar still declares sd05-compositional-1.18; the exact 1.19 admission registry and materializer 2.0 semantics are not implemented.
- **G12:** reconstruction still performs a one-pass geometry-seeded parse; parse evidence is not fed back through the resolver to a fixed point.

Five areas need final contract reconciliation before implementation because they do not yet have active working amendments:

- **G01:** reconcile exact ordered qu preservation with G03/G07 derived-geometry expectations.
- **G02:** make exact RAWDICT/texttrace correspondence and reversible lexical fidelity authoritative inputs to G03 and tokenization.
- **G04:** record the no-font-subsystem decision and default-policy behavior as a non-blocking contract.
- **G06:** reconcile script candidate completeness with the G11 1.19 manifest and G03 deferred M1-B qualification.
- **G08:** close direct-leaf ownership, recursive containment and acyclicity before nested structures are accepted.

This does not reopen completed G03/G05/G07/G09/G10/G11/G12 designs. Active amendments remain authoritative where they explicitly supersede baseline blocks; unchanged baseline clauses remain binding.

## 3. Dependency graph

Arrows mean that the upstream gap must provide a stable contract and verified output before downstream integration. Parallel branches are intentional.

~~~mermaid
flowchart TD
    G01["G01 Capture evidence preservation"] --> G02["G02 Exact correspondence and lexical fidelity"]
    G01 --> G07["G07 Neutral drawing evidence"]
    G02 --> G03["G03 Derived glyph geometry and local frames"]
    G03 --> G05["G05 Region hypotheses and canonical scope"]
    G03 --> G06["G06 Script candidate completeness"]
    G03 --> G07
    G02 --> G06
    G02 --> G11["G11 Grammar manifest, role maps and admission"]
    G05 --> G07
    G05 --> G11
    G05 --> G09["G09 Accent hypotheses"]
    G05 --> G10["G10 Radical hypotheses"]
    G06 --> G11
    G08["G08 Direct ownership and containment"] --> G11
    G08 --> G09
    G08 --> G10
    G07 --> G09
    G07 --> G10
    G11 --> G09
    G11 --> G10
    G03 --> G10
    G09 --> G12["G12 Bounded joint fixed-point solver"]
    G10 --> G12
    G11 --> G12
    G05 --> G12
    G06 --> G12
    G07 --> G12
    G08 --> G12
    G04["G04 Optional font metrics: unavailable by default"] -. "non-blocking policy input" .-> G03
    G12 --> G15["G15 Canonical artifact composition"]
    G15 --> G16["G16 Independent qualification"]
~~~

### Dependency interpretation

| Gap | Requires | Produces / downstream contract |
|---|---|---|
| G01 | Existing P1/P2 capture archive and source index | Exact native observations, including ordered qu vertices; no new capture flow |
| G02 | G01 identities and independent RAWDICT/trace streams | Reversible deterministic correspondence alternatives and faithful lexical alternatives |
| G03 | G01 + G02 | Derived glyph quads, pair-local frames, common writing frames, bounded measurements and uncertainty |
| G04 | Existing captured font metadata only | Optional metric evidence when genuinely source-backed; otherwise explicit unavailable/default policy; never blocks syntax |
| G05 | Existing PageLayoutMap/owner attribution plus G02 tokens and G03 relationships | Overlapping region hypotheses, exact owner/coordinate scope and separate region-coverage completeness |
| G06 | G02 lexical/script evidence + G03 geometry | Complete neutral script base/attachment alternatives; geometry alone remains unqualified under deferred M1-B |
| G07 | G01 primitive preservation + G03 measurements + G05 owner scope | Neutral source-addressed drawing candidates and exact parent paint context |
| G08 | Existing structure/component records and source-leaf identities | Direct role ownership, derived transitive coverage, acyclicity and typed ownership violations |
| G11 | G02 token semantics + G03 frames + G05 regions/rows + G06 script roles + G08 ownership schema | Grammar 1.19 manifest, exact RHS role maps, root/component/operand admission and materializer 2.0 |
| G09 | G05 + G07 + G08 + G11 | Bounded accent hypotheses; shape identity separated from semantic meaning |
| G10 | G03 + G05 + G07 + G08 + G11 | Bounded radical hypotheses; exact lexical sign/index roles and optional drawing evidence |
| G12 | All eligible upstream hypotheses, parse evidence, constraints and reports | One deterministic joint graph and immutable final resolution with explicit completeness/abstention |

G04 is deliberately not on the critical path. G01 and G02 are foundational. G05 is an explicit acceptance blocker for drawing-derived G07/G09/G10 structures. G11 must precede indexed-radical integration because it owns the exact RHS role mapping. G08 must precede any claim that nested structures are valid. G12 is the final consumer, not an early coordinator that upstream stages depend on.

## 4. Direction of data flow

Preserve these boundaries and pass references/identities, not copied or reconstructed source content.

1. **Capture and evidence identity (P1/P2 → G01).** Reuse the existing capture archive, source index and capture worker. Project existing RAWDICT characters, trace characters, drawing components, paint events and image locators into PageSpatialMap. Normalize qu to the exact ordered (ul, ur, ll, lr) points. Derive its AABB from those same points. Invalid geometry remains present with unavailable geometry. No new P1 facet, capture worker, OCR, text CTM recovery or image recognizer.
2. **Correspondence and lexical source (G01 → G02 → candidate set).** RAWDICT and texttrace remain independent source observations. Correspondence alternatives bind them only with exact page/coordinate/font/origin/text evidence and bounded contiguous runs. Never join by array index or glyph ID; never normalize away raw Unicode, null/PUA/control characters, ligatures or confusables. RAWDICT remains the tokenizer's lexical source; trace is supporting evidence.
3. **Derived geometry (G02 → G03).** Derive bounded character quads from archived v6 RAWDICT through the pinned recovery call. Keep the quad as derived evidence, not a captured CTM or exact glyph outline. Use a glyph-local frame only for pair measurements; use one common owner-line writing frame for cross-token rows/fractions. Direction-only and bounds-only fallbacks are explicitly labelled. Unsupported transforms, vertical writing, degenerate frames or unbounded uncertainty abstain.
4. **Scope and region hypotheses (G03 + PageLayoutMap → G05).** Combine page-region membership, row hypotheses, source observations and tokens as overlapping many-to-many context. Canonical owner path and coordinate space are hard boundaries; region membership is not ownership. A group can cross adjacent page regions only within one exact owner. Region coverage completeness is reported separately from global resolution eligibility.
5. **Neutral vector evidence (G01 + G03 + G05 → G07).** Link each primitive to its exact parent drawing observation and paint/style context. Retain line endpoints, cubic control-point envelopes, rectangle bounds and ordered quadrilateral vertices. Relationship kinds stay neutral; a line is not yet a fraction bar, accent or radical. Unowned/region-only drawings remain context or local blockers, never accepted marker evidence.
6. **Candidate producers (G02/G03/G05/G07 → G06/G09/G10).** Produce complete, bounded alternatives. Script geometry cannot accept a base attachment while M1-B remains deferred. Fraction/accent/radical geometry is evidence-only absent independent family qualification. Preserve competing non-math roles and all plausible groupings.
7. **Ownership and grammar (G08 + G11).** Each structure records direct consuming role edges to a token or child hypothesis; transitive leaf coverage is derived. A child has one direct consuming parent in an interpretation, containment is acyclic, and alternative interpretations may share leaves. Grammar admission uses an exact production registry and context/role map; every RHS position maps exactly once to a child, token or non-consuming marker role. Unknown prerequisites remain unknown, not false.
8. **Joint resolution (G12).** Seed from every eligible hypothesis, including candidate and ambiguous hypotheses, not just accepted structures. Parse only ordered text-token intervals; geometry observations remain linked evidence, never synthetic grammar tokens. Feed typed parse evidence back into the pure resolver until the agenda is empty and all required candidate families are complete, or a recorded budget/frontier prevents convergence. A cap hit is incomplete, never unique.
9. **Canonical output (G15).** Only after the final immutable joint result is frozen should existing NotationArtifact/EquationPayload composition project source-backed syntax, structure, interpretations, source ranges and residual ambiguity for student presentation.

## 5. Implementation waves and exit gates

### Wave 0 — Contract lock (no application code)

**Completed contract amendment:** [Wave 0 G01/G02/G04/G06/G08 contract reconciliation](WAVE-0-CONTRACT-RECONCILIATION-G01-G02-G04-G06-G08.md). This amendment is authoritative for the reconciled interfaces and supersedes only the conflicts/ambiguities it names; the immutable decomposed baseline remains unchanged.

The freeze fixes: G01's one-normalizer ordered-qu/AABB contract; G02's RAWDICT-only lexical authority, exact reversible correspondence alternatives, graph-level unmatched accounting and shared-budget atomic publication; G04's explicit default policy with unavailable metrics and no font subsystem; G06's geometry-nonpromotion boundary and 256-per-script-group pre-allocation cap with retained frontier; and G08's direct-component ownership ledger, derived recursive leaf coverage, versioned structure-kind registry and acyclic validator. G03/G05/G07/G11 retain authority over their respective producer/consumer contracts. G04 is non-blocking.

**Exit:** one authoritative producer/consumer contract per gap; exact identity ownership and digest inputs; no duplicate correspondence, geometry, policy, script-grouping or ownership authority; deterministic budget/failure semantics; explicit test ownership; directional dependency edges frozen. Runtime implementation and tests remain later-wave gates.

### Wave 1 — Evidence foundation: G01 → G02 → G03; G04 alongside

- G01: implement qu point normalization and matching AABB derivation in existing evidence extraction.
- G02: add frozen correspondence records to the existing relationship graph and deterministic exact/contiguous-run matching; retain unmatched observations and raw lexical provenance.
- G03: add the single approved derived GlyphGeometryEvidence contract; implement local/common frames, row intervals, pair metrics, propagated intervals and deterministic bounded candidate enumeration.
- G04: ensure missing/unverified font identity maps to the default math policy and metrics remain explicitly unavailable. No new loader, download or metric model family.

**Exit:** source archive/index identities unchanged; shuffled input produces identical correspondence and geometry IDs; no invented text or transform; rotation/scale metamorphic tests pass for claimed classes; unsupported classes abstain; geometry budget exhaustion records an exact frontier and incomplete status.

### Wave 2 — Scope and neutral geometry: G05 + G07

Implement G05 region membership and geometry-seed propagation on existing PageLayoutMap, NotationPageRegionReference, PageGeometryCandidate, RowHypothesis and NotationJointGraph. Preserve overlapping regions and multiple memberships. Then implement G07's exact primitive/parent linkage and neutral candidate measurements. G05 owner attribution and local-blocker propagation must be verified before drawing-derived structures can be accepted.

**Exit:** multi-region expressions and matrices remain possible within one owner; no cross-owner joins; unowned drawings create local blockers; exact parent style/paint provenance resolves; malformed primitives remain source-present but geometrically unavailable; all candidate enumeration is bounded and deterministic.

### Wave 3 — Script and ownership foundations: G06 + G08

G06 removes the 0.5 coordinate-unit gate from candidate inclusion, same-level grouping and nested eligibility. Keep it only as a baseline diagnostic. Enumerate left/right, upper/lower, composite, parent-script, same-size and multi-token alternatives. Preserve the 256 per-script cap with pre-allocation charging and explicit truncation. Do not promote geometry-only attachments while M1-B is deferred.

G08 replaces token-set overlap as the ownership authority with _validate_structure_ownership and the versioned structure schema registry. Validate direct roles, leaf disjointness, child parentage, cycles and legal ancestor/descendant containment. Keep alternative interpretations independent.

**Exit:** nested fraction/structure cases pass in both directions; legal ancestor/descendant leaf coverage is accepted; sibling competing structures remain ambiguous; cycles, same-leaf direct conflicts and partial overlap produce typed failures; geometry-only script attachment remains unresolved.

**Wave 3 execution status — 2026-12-20, committed locally and not pushed:** G06 and G08 are implemented and their scoped behavioral checks pass. G06 now retains lexical/marker and geometry-supported source-order alternatives without the former coordinate band, enforces the per-group 256 emitted-base cap before allocating the overflow alternative, and retains the emitted prefix with a deterministic report frontier. Geometry-only attachment decisions remain unresolved under deferred M1-B. G08 now carries typed direct token/child ownership, exact P3 claim intersections, a frozen in-scope schema registry, one recursive ownership validator, and joint-graph direct/recursive/marker/frontier projections. The accepted structure projection remains separate from the retained hypothesis ledger. Repeated source observations for one consuming text marker count as one token/role/ordinal owner for cardinality and leaf checks while every observation remains independently checked for provenance, owner, and coordinate consistency. Text-marker references carry no drawing-geometry identity; drawing-component markers point to their exact component observation. A same-owner script regression confirms candidates in conflicting coordinate spaces are not grouped across lines while their individually supported attachments remain. Joint graphs may carry same-page, same-owner cross-candidate structure context while artifact interpretation tokens remain candidate-local; graph evidence must still resolve through the artifact's P2 source references. No production resolver caller exists in the inspected tree; when the verified P3 claim-stage result is not supplied, ownership hypotheses remain incomplete and no structure is projected as accepted.

**Scoped evidence:** `uv run --python 3.13 --group dev pytest -q tests/unit/pipeline/v1/specialists/test_notation_relationships.py` — final rerun: 118 passed, 6 warnings. Its initial full run had 117 passed and one `footnote_negative_control` setup failure caused by an empty captured page list; the isolated case passed, and the full rerun passed. `uv run --python 3.13 --group dev pytest -q tests/unit/pipeline/v1/specialists/test_notation_reconstruction.py` — 6 passed, 6 warnings. The three focused mixed-coordinate, repeated-marker, and nested-ownership regressions passed. The relationship suite also covers the 255/256/257 script-cap cases, P3-bound fraction ownership, nested legal containment, direct-leaf conflict, competing parents, cycle, missing-child, incomplete enumeration, owner/page/coordinate mismatch, serialization, and joint-graph edge direction. Ruff checks, Python compilation, and `git diff --check` pass on the follow-up.

**Historical qualification checkpoint:** The broader Wave 3 notation specialist batch passed 113 tests and failed 7: one partial-root candidate-contract fixture, two Earley relation-production expectations, and four grammar/operator/physics-pattern expectations. No G11/G01–G05/G07 code changes had been made at that checkpoint. The later G11 segmented notation qualification passes the complete 278-test population, including those seven cases, without weakening their assertions. Ruff format check still reports 13 touched files would be reformatted and would introduce unrelated surrounding churn; no whole-file formatting rewrite was applied. The historical Wave 3 snapshot remains preserved; broader branch formatting and strict-mypy cleanup remain separate qualification work.

### Wave 4 — Grammar and admission: G11

**Implementation and scoped qualification — 2026-12-20:** Runtime declarations match the active 174-entry manifest; conventions remain 1.14, Earley parser 1.6, materializer 2.0, and admission/RHS role registries 1.1. Exact admission contexts, parent/RHS role authorization, tri-state prerequisite diagnostics, complete-only depth-keyed caching, bounded combination/expansion accounting, source-preserving prime multiplicity, and ordered limit events are implemented. The G08 bridge dispatches only the three owner-authorized prime production identities in addition to the existing script root. Complete RHS maps govern base/list/function roles and marker projection; per-observation source ranges and multiplicities are retained while repeated observations of one token deduplicate for ownership. ASCII apostrophes require mathematical evidence; prose-unit alternatives alone do not promote a quote. No derivative semantics are inferred. Resolver rule version is 1.18, candidate rule version is 1.17, and the structure-kind schema registry is v3. Captured-PDF source-to-reconstruction coverage includes single/double/triple marks, repeated prime tokens and repeated codepoints within one token, powers, subscripts, f′(x), and mathematical-versus-prose apostrophe contexts. Exact unauthorized production/role-map rejection and existing script-root regressions pass. Geometry parsing still requires an exact valid grammar-root parent and RHS request; geometry-only fractions and unqualified raised numerals remain unavailable. M1-B/PHY-01, G09/G10 consumer integration, G12, G15 and G16 remain deferred. All 278 tests passed across the complete notation population: 135 + 25 + (116 relationship cases + 2 cases rerun in isolation after the 4 GB capture RSS guard). The monolithic command's 228-pass/48-failure result was resource-limited; neither the limit nor assertions were weakened. Ruff check, compileall and `git diff --check` pass. Mypy reports 12 errors in pre-existing candidate/resolver typing regions; `ruff format --check` would reformat 13 touched files with broad churn, so no formatting rewrite was applied. This is scoped G11 verification, not production readiness.

**Exit:** 174/174 active production entries (171 baseline + 3 prime extension); every RHS position mapped exactly once; component-only roots cannot become document roots; unknown prerequisites stay unknown; transparent wrappers preserve provenance; materializer never turns an incomplete subtree/frontier into a complete root; prime multiplicity/source ownership is preserved without derivative inference; all grammar and domain regression suites pass.

**G11 baseline and version decisions — 2026-12-20:** At starting commit `44d96c53`, the grammar source contained 152 declarations despite its 1.19 label. The active target is the immutable 171-row manifest plus three owner-authorized prime entries (174 total); no immutable decomposed baseline was edited. Preserve `sd05-conventions-1.14`, introduced by `a1f61930` for committed unit-lexical admission, rather than downgrading to the stale 1.13 target. Grammar/manifest are 1.20; admission/RHS-role registries are 1.1; parser is 1.6; materializer is 2.0; resolver is 1.18; candidate rules are 1.17; and the G08 structure-kind registry is v3. All active versions participate in result, candidate, diagnostic and producer identities; no aliases or dual-version fallback were introduced. The pre-change command completed with 237 passed and 7 failed in 355.30s: one partial-root candidate-contract fixture; two Earley equality/relation expectations; one system/equality grammar expectation; two equality-bodied operator expectations; and one physics quantity-relation expectation. All seven failure groups pass in the final 278-test segmented qualification, with existing assertions retained. Prime markup remains a syntax/structure candidate and never implies differentiation.

**Equality-chain disposition:** the two historical, unmanifested `sd05.equation.chain.left.v1` / `.right.v1` declarations are not part of the approved immutable 171-row target or the authorized three-production prime extension. They are not restored as aliases or additional runtime productions. The active grammar keeps `=` on the equality/equation path; any future requirement for chained equality needs an explicit target-manifest extension and owner authorization.

### Wave 5 — Family hypothesis producers: G09 and G10

Implement G09 and G10 on top of G05/G07/G08/G11. G09 handles exact combining-mark codepoint ownership and eligible native drawing marker alternatives; it does not invent TeX macro tokens. G10 handles lexical radical roots and exact indexed-radical roles, plus optional exact-owner drawing hook/vinculum alternatives. Neither producer adds a shape recognizer or treats geometry as qualified semantics.

**Exit:** complete deterministic alternatives and source references; no nearest-only attachment; no 0.15-em weld rule or radicand bbox-containment rule; radical vinculum remains optional; degree-versus-preceding-power ambiguity survives; family policies remain evidence-only where qualification is absent; budget exhaustion prohibits uniqueness.

### Wave 6 — Joint fixed point: G12

Upgrade the existing reconstruct_notation_jointly function, not a new orchestration pipeline. Keep resolve_notation_candidates pure. Add typed geometry-parse evidence, seed from all eligible hypotheses, deduplicate by complete request identity, lazily enumerate requests, feed accumulated evidence into the resolver, and rebuild the final joint graph from all hypotheses and frontiers. Use the approved bounds: 128 unique geometry requests, 64 tokens/request, 4,096 graph nodes and 16,384 graph edges; at most 129 resolver passes including final convergence confirmation.

**Exit:** new parse roots can add competing hypotheses; a new alternative can downgrade a previously accepted projection; same evidence produces identical IDs/statuses; unknown hard constraints never pass; common projections may survive residual ambiguity; any incomplete upstream stage or frontier makes aggregate completeness false; no second graph/AST/semantic pipeline.

### Wave 7 — Presentation integration and qualification handoff

Integrate through G15's existing artifact/payload boundary. Verify the final representation preserves source order, grouping, equation/array/matrix structure, notation markers, page/region context, provenance and ambiguity. Then use G16's independent held-out source oracle and qualification infrastructure. Do not use implementation fixtures as both tuning and qualification evidence.

**Exit:** source-to-artifact traceability is complete; student-facing output is faithful to source material; candidate recall, final precision, abstention, unsupported coverage and resource-limit rates are reported separately. No empirical recognition claim is made from unit tests alone.

## 6. Non-negotiable implementation rules

- Extend existing P1/P2 evidence, PageSpatialMap, relationship graph, candidate set, SPPF, structure hypotheses, joint graph and NotationArtifact. No parallel pipeline or duplicate authority.
- Preserve original source bytes/codepoints, source addresses, P2/P3 identities and archive digests. Derived geometry and correspondence are separately versioned evidence.
- Owner path and coordinate space are hard boundaries. Region, font, style and semantic context are not substitutes for ownership.
- Keep source syntax, spatial structure and mathematical interpretation separate. Semantic context can rank source-supported alternatives; it cannot create missing source evidence.
- No unqualified numeric threshold can reject candidates or accept a semantic structure. M1-B remains deferred; the old 0.5 script gate and 0.15-em radical weld are not acceptance rules.
- Charge enumeration budgets before tuple/object construction. Preserve emitted alternatives and exact frontiers. Incomplete enumeration, parser projection or joint resolution can never prove uniqueness.
- Unknown is not violated. Unavailable is not zero. A missing metric is not fabricated evidence.
- Preserve G13/G14 exclusion: no new OCR/recognizer, raster-math pipeline or multimodal fusion.
- Do not change historical baseline files or claim design closure as runtime implementation or empirical qualification.

## 7. Verification strategy

Each wave is a small commit with its own unit tests and deterministic identity checks. Run focused specialist tests first, then the full V1 notation specialist suite, source-oracle/fixture integration tests, and finally qualification suites. Keep tests aligned to the owning producer: capture/evidence, correspondence/candidates, relationships/geometry, resolver/ownership, grammar/materializer, reconstruction, composition and qualification.

Cross-cutting adversarial fixtures must include shuffled provider order; missing/duplicated trace records; ligatures and confusables; rotated, sheared and vertical text; mixed owners/columns/table cells; overlapping region membership; malformed drawing primitives; nested and sibling fractions; same-size/nested scripts; combining marks and composite accents; disconnected/overhanging radicals; degree/power ambiguity; shared SPPF subtrees at different remaining depths; active cycles and missing forest references; all budget boundaries; and one newly discovered competing hypothesis that downgrades a prior acceptance.

No tests were run for this review because the deliverable changes design documentation only. Runtime exit gates above are required before the corresponding implementation wave can be called complete.

## 8. Final recommendation

Start implementation with Wave 0 contract lock, then Wave 1. Do not begin G09/G10 or G12 while G01/G02/G03/G05/G07/G08/G11 are still moving. This ordering minimizes rework because it stabilizes source identity and geometry first, scope and ownership second, grammar roles third, structure producers fourth, and joint adjudication last.

The target is a faithful source reconstruction with explicit uncertainty—not the largest possible set of recognized symbols. When evidence is insufficient, preserving the original material and exposing an honest unresolved state is more faithful than guessing.

## 9. Wave 2 execution update — 2026-12-19

G05 was committed first as `d00f5564b44e0f6eede77267e224a4aa6193f93b`. G07 is implemented in the current separate change set: exact component-parent provenance, parent paint references, neutral primitive measurements, and bounded deterministic candidates. Local tests pass: relationship suite (**108 passed, 6 warnings**), reconstruction suite (**4 passed, 6 warnings**), G01 quadrilateral evidence (**7 passed, 10 deselected, 6 warnings**), and paint-context/paint-relationship suites (**13 passed, 6 warnings**). Ruff, compile checks, and `git diff --check` pass. Mypy remains red (102 errors across 12 specialist files), and remote CI is pending because the change set has not been pushed. Production drawing-owner binding, G16 held-out qualification, and broader Wave 2 qualification remain open; no production readiness or G16 closure is claimed. G07 is committed as a separate follow-on before further work begins.

## 10. R1 execution update — optional drawing ownership — 2026-12-19

R1 makes drawing ownership an explicit optional result rather than an implicit consequence of page geometry. `NotationRelationshipGraph.drawing_owner_bindings` and `JointNotationReconstructionResult.drawing_owner_bindings` preserve one deterministic record per drawing `SourceAddress`, including all parent/component observation IDs, `bound`/`unbound`/`multiple`/`conflicting` status, a stable reason code, and an owner path only for a unique exact canonical source-address link. Binding identity checks the archived drawing identity against its P2-backed observation locator, page/document scope, and provider-native position. Conflicting identities and multiple owner paths remain page-local. Table-reconstruction assignments are explicitly rejected as owner authority because that producer uses geometric containment; no geometric, region, proximity, z-order, sequence, or iteration-order join is used.

The production path is `PyMuPDF Page.get_drawings(extended=True)` → drawing `SourceAddress`/nested P2 evidence → `SourceObservationIndex`/resolver → `PageSpatialMap` drawing and component observations → text/list/table canonical owner construction → relationship graph → joint reconstruction. The baseline mapper retains native drawings as unsupported source observations; text-flow/list owners are sourced from text spans, and the table composer’s drawing-to-cell assignment is geometry-derived. The locked PyMuPDF 2.2 [`get_drawings` documentation](https://github.com/pymupdf/PyMuPDF/blob/2.2/docs/page.rst#L1593-L1680) and [`rawdict` schema](https://github.com/pymupdf/PyMuPDF/blob/2.2/docs/textpage.rst#L165-L400) document no direct drawing-to-text/owner identity; the separate Docling bridge has parent references among Docling items but no crosswalk to V1 drawing source identities. Therefore current extraction-produced native PDFs remain explicitly unbound unless an exact canonical source-address association is supplied. Tagged-PDF low-level structure parsing remains unverified; no such association is fabricated.

**R1 verification:** `uv run pytest -q tests/unit/pipeline/v1/specialists/test_notation_relationships.py` — **112 passed, 6 warnings**; `uv run pytest -q tests/unit/pipeline/v1/specialists/test_notation_reconstruction.py` — **5 passed, 6 warnings**; `uv run pytest -q tests/unit/pipeline/v1/specialists/test_notation_evidence.py -k quadrilateral` — **7 passed, 10 deselected, 6 warnings**; `uv run pytest -q tests/unit/pipeline/v1/specialists/test_page_paint_context_associations.py tests/unit/pipeline/v1/specialists/test_page_paint_relationships.py` — **13 passed, 6 warnings**. Ruff, compile checks, and `git diff --check` pass. `uv run mypy src/learning_platform/pipeline/v1/specialists/notation_relationships.py src/learning_platform/pipeline/v1/specialists/notation_reconstruction.py` remains red with **67 errors across those two files**; no errors point to the new binding model/propagation code, but this is not a clean type-check gate. The relationship/reconstruction suites include unique exact binding, missing/multiple/conflicting results, overlapping-owner geometry, shuffled inputs, nested component locators, and unowned result serialization/preservation. This does not qualify a production PDF owner-association producer, G16, or semantic drawing interpretation; overall R1 qualification remains partial for native PDFs.

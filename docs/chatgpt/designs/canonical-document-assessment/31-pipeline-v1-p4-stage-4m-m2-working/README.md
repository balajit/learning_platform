# M2 active design workspace

[Immutable decomposed baseline](../31-pipeline-v1-p4-stage-4m-m2/README.md) — decomposition commit `b4c288ac`.

The baseline is generated and integrity checked. Do not edit its files or place working files inside its directory: the build utility rejects unexpected files and verifies document hashes. This sibling directory contains active design amendments only.

## Wave 0 — G01/G02/G04/G06/G08 contract reconciliation

**Contract freeze complete — documentation only.** This amendment closes the five cross-gap interfaces before Wave 1 implementation. It preserves the immutable decomposed baseline and does not claim runtime implementation or qualification.

| Artifact | Purpose |
|---|---|
| [Wave 0 — G01/G02/G04/G06/G08 contract reconciliation](WAVE-0-CONTRACT-RECONCILIATION-G01-G02-G04-G06-G08.md) | Exact evidence/correspondence, unavailable-metrics policy, script-candidate completeness, direct ownership, data flow, identity/budget semantics and acceptance contracts |

**Key decisions:** RAWDICT remains the sole lexical source; trace correspondence is exact and reversible; quadrilateral points and bounds share one normalizer; missing font metrics remain unavailable; geometry-only scripts remain unresolved under deferred M1-B; recursive containment is derived from direct role ownership. G04 is non-blocking.

**Verification boundary:** repository source was inspected at the Wave 0 review head. The GitHub connection supports repository reads and commits but the execution environment could not clone the repository, so Python tests and the decomposition verifier were not run. No application source or tests were changed.

## G03 — bounded geometry

**Design complete — bounded M2 scope.**\n\nLatest G03 contract commit: `ab1a03a51b184586553c9dfcb1a4387b7e2c1e61`. Latest adversarial review commit: `8790a068ffe8de33119e8fb7715d5fd0f01744e2`.

| Artifact | Purpose |
|---|---|
| [01 — Bounded geometry contract](G03/01-bounded-geometry-contract.md) | Repository findings, precedence decisions, P4 quad derivation, local frames, row model, pair metrics, scale/uncertainty and acceptance criteria |
| [02 — Adversarial review and acceptance](G03/02-adversarial-review-and-acceptance.md) | Numerical implementation sketches, worked tests, adversarial findings, corrected pair enumeration boundary and acceptance matrix |

**Baseline status:** G03 is marked Partial in the immutable source matrix. The two amendments supersede the G03 design contract for bounded M2 geometry and make that bounded design implementation-ready. They do not rewrite the historical source status. M1-B, provider-error qualification and unsupported transform classes remain explicit gates; design closure does not mean application implementation or empirical qualification.

## G05 — region hypotheses and owner scope

**Design complete — bounded M2 scope.**  
Latest G05 contract commit: `8c2580ec992e85a5dfbb6dda2f7e59e65cf9614e`. Latest G05 adversarial review is included in the same commit. They supersede the immutable G05 source blocks only where explicitly identified; the historical source status remains Partial.

| Artifact | Purpose |
|---|---|
| [01 — Region hypotheses, admission and owner scope](G05/01-region-scope-contract.md) | Repository findings, ownership/region semantics, model extensions, bounded propagation algorithm, coverage disposition and worked examples |
| [02 — Adversarial review and acceptance](G05/02-adversarial-review-and-acceptance.md) | Counterexamples, repository-aligned code sketches, test contracts and acceptance matrix |

**Key decision:** page traversal/region coverage is not a global parse gate. Preserve the existing unresolved-traversal behavior; report incomplete region coverage separately. Canonical owner path and coordinate space remain hard boundaries.

**Runtime status (2026-12-19):** G05 region/row provenance, separate coverage disposition, strict owner/coordinate request admission, deterministic request/node identity, and budget-frontier preservation are implemented in the existing pipelines. The relationship specialist file passes locally (**99 passed, 6 warnings**); the reconstruction specialist file passes locally (**4 passed, 6 warnings**) after correcting the stale `=` production expectation to `sd05.equation.equality.v1`. Ruff, compile checks, and `git diff --check` pass. Mypy remains red at 106 errors across 12 specialist files, and remote CI is pending. This does not claim G16, empirical owner qualification, or production readiness; G07 implementation remains gated on a separate G05 commit.

## Amendment contract

Each amendment identifies baseline block IDs and exact contracts superseded, source commit inspected, implementation changes, executable acceptance cases, and unresolved qualification gates. Unchanged baseline contracts remain authoritative. An amendment becomes authoritative only when committed and indexed here as accepted design; conflicting amendments must be reconciled before acceptance. Design completion does not imply implementation or empirical qualification.

## Bounded retrieval

Start with the [G03 entry point](../31-pipeline-v1-p4-stage-4m-m2/gaps/G03-rotation-aware-pair-geometry-local-scale-and-uncertainty.md) and [quad evidence](../31-pipeline-v1-p4-stage-4m-m2/gaps/G03-part-01-affine-and-native-shape-evidence.md). Retrieve shared sections by anchor or source block ID only when needed. Query the JSON manifest programmatically; do not load it into model context. The reviewed implementation baseline is `879bc6dca5546033852727afce9aa798dc057b5a`. Numerical examples were independently recalculated. Repository tests were not run because this deliverable changes design documentation only. No application source files or generated baseline documents were modified.


## G07 — drawing observations and neutral rule evidence

**Design complete — bounded native-PDF candidate-evidence scope.**  
G07 closes the drawing-observation reuse, exact parent paint-context, primitive-measurement, neutral candidate, owner-boundary and adversarial acceptance contracts. It supersedes the G07 source block only where explicitly stated. It does not promote semantic marker roles or geometry thresholds.

| Artifact | Purpose |
|---|---|
| [01 — Drawing-rule evidence contract](G07/01-drawing-rule-evidence-contract.md) | Repository findings, exact parent/primitive linkage, measurements, owner/coordinate admission, worked numerical example and failure semantics |
| [02 — Adversarial review and acceptance](G07/02-adversarial-review-and-acceptance.md) | Counterexamples, repository-aligned code sketch, worked numerical attacks, representative tests and acceptance matrix |

**Runtime status (2026-12-19):** G07 parent provenance and primitive-specific neutral measurements are implemented in the existing relationship/page-geometry candidates; the component remains separate from its exact P2 parent, and no sequence number is used to establish that link. Local specialist tests pass: relationship suite **108 passed**, reconstruction **4 passed**, G01 quadrilateral evidence **7 passed**, and paint-context/paint-relationship suites **13 passed**. Ruff and compile checks pass. Mypy remains red at 102 errors across 12 specialist files, and remote CI is pending. **Remaining gates:** production canonical owner binding for drawing source addresses and G16 held-out marker/family qualification; unowned drawings remain context-only. No semantic role selection or production qualification is claimed.

## R1 — optional drawing-owner binding outcomes

**Runtime status (2026-12-19):** Drawing observations now have deterministic binding results in the relationship graph and reconstruction output. A unique exact canonical `SourceAddress` link can bind the parent drawing and its nested component observations; missing links, conflicting identities, and multiple owner paths remain page-local with machine-readable reasons. Geometry-derived table assignments are not accepted as owner evidence. Binding records survive result serialization and identify the exact source observation IDs, so downstream consumers can distinguish owned from page-level drawing evidence without losing either.

**Production-source limitation:** the V1 capture provider is PyMuPDF 2.2. It preserves drawing identities and nested component locators but exposes no documented drawing-to-canonical-owner relation. The active text/list producers create owners from text-span identities; the table producer’s drawing assignment is geometric and is rejected. Docling parent references are not crosswalked to V1 drawing identities. Thus ordinary capture-produced PDF drawings currently remain unbound; tests exercise the explicit association contract, not a production producer. Tagged-PDF structure parsing and its coverage remain unqualified. R1 is not claimed complete for production PDF owner association; G16 and semantic drawing interpretation remain out of scope.

**Local verification:** relationship suite **112 passed**, reconstruction suite **5 passed**, quadrilateral evidence **7 passed, 10 deselected**, and paint-context/paint-relationship suites **13 passed**; Ruff, compile checks, and `git diff --check` pass. Targeted mypy remains red with **67 errors across the two modified specialist modules**; no clean type-check claim is made.


## G09 — accent hypotheses and marker models

**Design complete — bounded native-PDF accent-hypothesis scope.**  
This amendment supersedes G09 source blocks B0016 and B0104 only where explicitly stated and extends the existing registered m2.accent.attachment_hypothesis.v1 input/validator contract and adds a restricted source-token Expression leaf rule required by the shared accent_base=Expression schema. It closes separate-token Unicode marker identity, complete base enumeration, neutral drawing-marker evidence, bounded hypothesis generation, and shape/meaning separation. It does not qualify geometry-derived recognition.

| Artifact | Purpose |
|---|---|
| [01 — Accent marker and base-hypothesis contract](G09/01-accent-hypothesis-contract.md) | Repository findings, source marker model, Unicode rules, exact owner/frame admission, complete base enumeration, feature schema and numerical example |
| [02 — Adversarial review and acceptance](G09/02-adversarial-review-and-acceptance.md) | Counterexamples, repository-aligned algorithms, worked numerical attacks, representative behavioral tests and acceptance matrix |

**Remaining gates:** G05 exact drawing-owner association and its independent tests; G03/G07 geometry/pair runtime implementation; G16 independent held-out marker/family qualification. Native drawing accents remain candidate/evidence-only. Unicode combining marks may establish exact syntactic decoration under the allow-list, but semantic interpretation remains separate. No application source files or tests were changed/run in this documentation-only amendment.

## G10 — radical scope and marker evidence

**Design complete — bounded native-PDF radical-hypothesis scope.**  
This amendment supersedes G10 source blocks B0017 and B0105 only where explicitly stated. It resolves the radical grammar/marker contract, direct radicand ownership, optional index and vinculum roles, exact drawing-owner admission, competing degree/power and extent hypotheses, feature provenance, deterministic bounded enumeration, and fail-closed behavior. It does not add a shape recognizer, a new pipeline stage, or application-source changes.

| Artifact | Purpose |
|---|---|
| [01 — Radical scope and marker-evidence contract](G10/01-radical-scope-contract.md) | Verified repository findings, grammar/role mapping, exact owner and source contracts, hypothesis enumeration, feature schema, worked numerical examples and implementation sketches |
| [02 — Adversarial review and acceptance](G10/02-adversarial-review-and-acceptance.md) | Counterexamples, failure analysis, representative tests, acceptance matrix and explicit qualification gates |

**Key decisions:** the radical-sign text token and grammar root establish lexical radical syntax; a visible vinculum is optional. Drawing-derived hook/vinculum observations remain source-preserving candidate evidence and cannot independently establish radical meaning. Radicand containment is not required. The fixed 0.15-em weld rule is removed. The 100,000 tuple budget is charged before each tuple is constructed; exhaustion prohibits unique/accepted output.

**Remaining gates:** G03's common-frame geometry/pair contract, G05's canonical drawing-owner association and local-blocker propagation, G07's exact drawing-parent/primitive evidence, G11's indexed-radical RHS role mapping, and G16's independent held-out qualification must be implemented and verified before drawing-derived radical hypotheses can be accepted. This amendment changes design documentation only; no application source code or tests were changed/run.

## G11 — grammar manifest, role mapping and production admission

**Design complete — bounded SD-05 grammar/admission scope.**  
This amendment supersedes G11 source blocks B0089–B0091 and B0094–B0111 only where explicitly stated. It specifies the 1.19 target manifest, exact RHS role partition, root/component/operand admission contexts, tri-state prerequisites, depth-safe SPPF materialization, recursive domain grammar and the G10 indexed-radical integration. It does not claim runtime implementation.

| Artifact | Purpose |
|---|---|
| [01 — Grammar manifest and admission contract](G11/01-grammar-manifest-and-admission-contract.md) | Verified findings, version decisions, registry, RHS mapping, admission algorithm, materializer semantics, domain contracts and implementation sketch |
| [02 — Adversarial review and acceptance](G11/02-adversarial-review-and-acceptance.md) | Failure attacks, worked examples, representative tests, 16 acceptance criteria and qualification gates |

**Key decisions:** target grammar 1.19 has 171 exact production entries; Earley parser remains 1.6; materializer becomes 2.0. Replace prefix admission and `allow_single_atom_operands` with exact registry/context admission. Every RHS position is mapped once to a child, token or marker role. SPPF expansion memoizes only complete results by `(node_id, remaining_depth)`; incomplete frontiers remain explicit.

**Remaining gates:** G03 writing-frame row geometry, G06 ScriptOperand runtime, G10 radical hypothesis consumer, G12 joint ambiguity/source accounting, G15 composition and G16 independent qualification. No application source code or tests were changed/run in this documentation-only amendment.

## G12 — joint hypothesis feedback and fixed-point reconstruction

**Design complete — bounded existing-graph joint-solver scope.**  
This amendment supersedes G12 source block B0019 and continuation blocks B0065–B0068 only where explicitly stated. It closes the missing resolver-feedback loop, all-hypothesis agenda seeding, parse-evidence/hypothesis contracts, deterministic lazy enumeration, three-valued hard constraints, common-projection abstention and fail-closed fixed-point completeness. It does not claim runtime implementation.

| Artifact | Purpose |
|---|---|
| [01 — Joint hypothesis feedback and fixed-point contract](G12/01-joint-hypothesis-feedback-contract.md) | Repository findings, model contracts, hard/soft evidence semantics, agenda algorithm, worked examples and implementation sketch |
| [02 — Adversarial review and acceptance](G12/02-adversarial-review-and-acceptance.md) | Failure attacks, numerical boundary checks, 22 representative test contracts and 20 acceptance criteria |

**Key decisions:** keep the agenda inside reconstruct_notation_jointly; keep resolve_notation_candidates pure. Feed accumulated typed geometry-parse evidence back into the resolver. Seed from all eligible candidate/ambiguous hypotheses, not only accepted structures. Request identity includes parent roles, admission context, policy and producer versions. Lazy enumeration plus the 128-request bound proves a maximum of 129 resolver passes. Unknown hard constraints remain unresolved; incomplete frontiers prohibit uniqueness.

**Remaining gates:** G03 geometry, G05 owner attribution, G06 ScriptOperand, G08 direct ownership/acyclicity, G09/G10 marker hypotheses, G11 grammar admission/role maps, shared family policy, G15 composition and G16 independent qualification. No application source code or tests were changed/run in this documentation-only amendment.

## G13 — recognizer admission exclusion and unsupported-content boundary

**Design complete — explicitly excluded from M2 implementation, acceptance gates and estimates.** This records the binding native-PDF-only owner decision. It does not authorize OCR, a new recognizer, raster crop/render, image-to-math reconstruction or multimodal fusion.

| Artifact | Purpose |
|---|---|
| [01 — Recognizer exclusion and reporting boundary](G13/01-recognizer-exclusion-and-reporting-boundary.md) | Verified repository behavior, native/OCR evidence boundary, exact exclusions, truthful unsupported reporting and counterexamples |
| [02 — Adversarial review and exclusion acceptance](G13/02-adversarial-review-and-exclusion-acceptance.md) | Scope-bypass attacks, verified source contracts, reporting cases and 12 exclusion-conformance statements |

**Key decisions:** preserve the existing general document OCR subsystem unchanged, but do not integrate its output into V1 notation tokens. V1 notation candidates currently admit attributed native text_character observations; image/drawing observations remain separate. An image occurrence alone cannot establish mathematical content. If an equation-bearing image region is independently identified by authoritative context, report non-success without reconstruction; otherwise report only that image content was not assessed by notation recognition.

**Verified limitation:** current notation artifacts are constructed from text candidates. The existing unsupported status enum does not prove that every image-only equation receives a notation artifact. This is recorded as a reporting-boundary limitation, not a reason to add an out-of-scope recognizer. No application source or tests were changed/run.


## Final integrated review — G01 through G12

[Final review and dependency-ordered implementation plan](FINAL-REVIEW-G01-G12-IMPLEMENTATION-PLAN.md)

**Decision:** implement by directional data flow, not gap number. Stabilize G01/G02 source evidence, then G03 geometry; establish G05 scope and G07 neutral drawing evidence; complete G06 script alternatives and G08 ownership; implement G11 grammar admission; integrate G09/G10 family hypotheses; and finish with G12 fixed-point resolution. G04 is a non-blocking unavailable-metrics policy boundary. G13/G14 remain excluded.

The plan records current runtime gaps, design-amendment readiness, dependency edges, data-flow contracts, wave exit criteria and qualification handoff. It changes documentation only; no application source or tests were changed/run.

<!-- GENERATED NAVIGATION METADATA: relationships are extracted from the source and are not new design decisions. -->
# Explicit gap relationships and roadmap groupings

This matrix distinguishes source-stated blockers/uses from shared role allocation and roadmap grouping. It does not infer dependencies from proximity or topic similarity.

| Relationship type | Gap IDs | Source section | Note |
|---|---|---|---|
| non-directional cross-gap contract | G01, G02, G03, G04, G05, G06, G07, G08, G09, G10, G11, G12, G13, G14, G15, G16 | [§4 — 4. Gap register and implementation contracts](../00-shared-context.md#src-b0006) | Source §4 states the shared role allocation; this is not converted into directional edges. |
| uses evidence from | G06, G03 | [§G06 — G06 — Script candidate completeness, evidence-only geometry and deferred M1-B qualification (P0, X/Q)](../gaps/G06-script-candidate-completeness-and-evidence-only-geometry.md#src-b0013) | G06 explicitly says to use G03-derived quad/local-scale features. |
| evidence preservation reference | G07, G01 | [§G07 — G07 — Reuse drawing observations and neutral geometry candidates for rule evidence (P1, X)](../gaps/G07-reuse-drawing-observations-and-neutral-geometry-candidates.md#src-b0014) | G07 explicitly states that ordered qu points are added under G01. |
| acceptance blocker | G05, G07, G09, G10 | [§8.3 — 8.3 Per-gap design completeness matrix](../status/01-implementation-sequence-and-readiness.md#src-b0127) | §8.3 explicitly says G05 blocks acceptance of drawing-derived G07/G09/G10 structures. |
| implementation-readiness gate | G05, G07, G09, G10 | [§8.4 — 8.4 Implementation-readiness decision](../status/01-implementation-sequence-and-readiness.md#src-b0128) | §8.4 explicitly gates end-to-end accepted notation on G05 and affected G07/G09/G10 closure. |
| qualification gate | G11 | [§8.3 — 8.3 Per-gap design completeness matrix](../status/01-implementation-sequence-and-readiness.md#src-b0127) | §8.3 explicitly says the target admission registry is not implemented and must not be claimed in code. |
| qualification gate | G16 | [§8.3 — 8.3 Per-gap design completeness matrix](../status/01-implementation-sequence-and-readiness.md#src-b0127) | §8.3 explicitly says held-out labels and CI execution remain blockers to qualification. |
| roadmap grouping; not a directional dependency | G16, G01, G02, G03, G04, G05, G06, G07, G11, G08, G09, G10, G12, G15 | [§7.1 — 7.1 Engineering implementation order within Steps 1–4](../status/01-implementation-sequence-and-readiness.md#src-b0122) | §7.1 groups work packages by approved step; the source does not define every grouping as a dependency edge. |

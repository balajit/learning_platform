<!-- GENERATED NAVIGATION METADATA: this entry point is not source design content. -->
# G08 entry point

[Master index](../README.md)

Existing §8.3 design status: **Specified**. The unchanged status-matrix block is linked below.

## Reading manifest (generated navigation metadata)

<!-- GENERATED NAVIGATION METADATA: this manifest is an index, not source design content. -->
## Reading manifest (generated navigation metadata)

- **Gap:** G08; existing §8.3 status: **Specified**.
- **Primary source section:** [§G08 — G08 — Recursive containment versus direct ownership (P0, X)](G08-recursive-containment-versus-direct-ownership.md#src-b0015) (source lines 182–191).
- **Required shared reading from the explicit §4 cross-gap contract:**
  - [§4 — 4. Gap register and implementation contracts](../00-shared-context.md#src-b0006)
  - [§5.1 — 5.1 Family policy and adaptive calibration design](../shared/01-family-policy-and-thresholds.md#src-b0026) (the source states §§5.1–5.3 govern empirical decisions).
- **Explicit source mentions (not automatically dependencies):**
- [§3 — 3. Existing architecture and capability mapping](../00-shared-context.md#src-b0005) (source lines 36–64).
- [§4 — 4. Gap register and implementation contracts](../00-shared-context.md#src-b0006) (source lines 65–68).
- [§7 — 7. Implementation sequence aligned to the approved five-step roadmap](../status/01-implementation-sequence-and-readiness.md#src-b0121) (source lines 2953–2964).
- [§8.3 — 8.3 Per-gap design completeness matrix](../status/01-implementation-sequence-and-readiness.md#src-b0127) (source lines 3010–3034).
- **Title-based associations (not dependency claims):**
- [§5.6.7 — 5.6.7 Nested structure enumeration and recursion](../shared/03-bounded-candidate-enumeration.md#src-b0052) (source lines 757–762).
- [§5.9.3 — 5.9.3 Hypothesis structure and direct-versus-recursive ownership](../shared/05-structure-and-synthesis-registries.md#src-b0060) (source lines 868–892).
- [§6.5.3.8 — 6.5.3.8 Fraction hypothesis enumeration and feature schema](G08-part-01-fraction-hypothesis-enumeration.md#src-b0103) (source lines 2414–2462).
- **Explicit cross-gap relationships:**
- **non-directional cross-gap contract** with G01, G02, G03, G04, G05, G06, G07, G09, G10, G11, G12, G13, G14, G15, G16 — [§4 — 4. Gap register and implementation contracts](../00-shared-context.md#src-b0006). Source §4 states the shared role allocation; this is not converted into directional edges.
- **roadmap grouping; not a directional dependency** with G16, G01, G02, G03, G04, G05, G06, G07, G11, G09, G10, G12, G15 — [§7.1 — 7.1 Engineering implementation order within Steps 1–4](../status/01-implementation-sequence-and-readiness.md#src-b0122). §7.1 groups work packages by approved step; the source does not define every grouping as a dependency edge.
- **Existing acceptance/test sections:**
- [§G08 — G08 — Recursive containment versus direct ownership (P0, X)](G08-recursive-containment-versus-direct-ownership.md#src-b0015) (source lines 182–191).
- [§6.5.3.8 — 6.5.3.8 Fraction hypothesis enumeration and feature schema](G08-part-01-fraction-hypothesis-enumeration.md#src-b0103) (source lines 2414–2462).
- [§8.3 — 8.3 Per-gap design completeness matrix](../status/01-implementation-sequence-and-readiness.md#src-b0127) (source lines 3010–3034).
- **Existing adversarial/review sections:**
- [§5.3 — 5.3 Adversarial code findings and mandatory migration](../shared/01-family-policy-and-thresholds.md#src-b0032) (source lines 446–466).
- [§5.10 — 5.10 External notation artifact boundary — adversarial contract correction](G15-part-01-external-artifact-boundary.md#src-b0064) (source lines 971–1133).
- **Existing status and qualification gates:**
- [§8.3 — 8.3 Per-gap design completeness matrix](../status/01-implementation-sequence-and-readiness.md#src-b0127) (source lines 3010–3034).
- [§8.4 — 8.4 Implementation-readiness decision](../status/01-implementation-sequence-and-readiness.md#src-b0128) (source lines 3035–3038).
- **Source code references extracted from the listed source blocks:**
  - None found.
  - Tests: `tests/qualification`

## Dedicated parts and shared references

- [gaps/G08-part-01-fraction-hypothesis-enumeration.md](G08-part-01-fraction-hypothesis-enumeration.md)

Shared/status documents referenced by this manifest:

- [00-shared-context.md](../00-shared-context.md)
- [shared/01-family-policy-and-thresholds.md](../shared/01-family-policy-and-thresholds.md)
- [shared/03-bounded-candidate-enumeration.md](../shared/03-bounded-candidate-enumeration.md)
- [shared/05-structure-and-synthesis-registries.md](../shared/05-structure-and-synthesis-registries.md)
- [status/01-implementation-sequence-and-readiness.md](../status/01-implementation-sequence-and-readiness.md)

## Original source blocks

<a id="src-b0015"></a>
<!-- SOURCE_BLOCK_START id="B0015" sha256="7bc7ad8eaeaeb41555e6ce9f4106e23d15580a1f0b41da44c8f18e7b75bd4136" -->
### G08 — Recursive containment versus direct ownership (P0, X)

**Cause:** directly inspected `_resolve_fraction_component_exclusivity` (1429–1481) indexes `component_token_ids` by fraction structure and marks every structure sharing a token ambiguous, removing conflicting accepted structures. This is conservative for competing bars, but cannot distinguish a legal ancestor/descendant overlap if component lists include descendants. This is a contract gap, not proof every nested fraction currently fails.

**Change:** extend existing `ResolvedNotationStructure`, `NotationRelationDecision`, `_resolve_fraction_component_exclusivity`, `_geometry_seed_specs`, `_build_joint_graph` and the proposed `NotationStructureHypothesis`/`NotationDirectComponentReference`/`NotationComponentRoleAssignment` records. Do not add parallel `StructureComponentReference` or `StructureContainmentConstraint` models. Add one private `_validate_structure_ownership` validator in `notation_resolver.py`, driven by the versioned `STRUCTURE_KIND_SCHEMAS` registry; it returns typed violations/incompleteness and never mutates the source graph.

Each interpretation has direct role edges (numerator/denominator/etc.) to a token or child hypothesis; transitive token coverage is derived separately. A leaf has one direct consuming parent per interpretation (non-consuming evidence may be shared); a child structure has one consuming parent; containment is acyclic. Alternative interpretations may share leaves. Two incomparable consuming structures claiming the same leaf conflict. Nested example outer frac(inner frac(a,b),c): b belongs directly to inner denominator, transitively to outer numerator; valid. Do not select shortest span to break conflicts; preserve alternatives. Scope constraints must not confuse canonical owner paths with mathematical containment.

**Acceptance:** nested fractions both directions, continued fractions, sibling competing bars, shared rule evidence, cycles, partial overlap, same token in both roles, serialization/reload; verify legitimate nesting accepted when evidence qualified and competing interpretations remain ambiguous.

<!-- SOURCE_BLOCK_END id="B0015" -->

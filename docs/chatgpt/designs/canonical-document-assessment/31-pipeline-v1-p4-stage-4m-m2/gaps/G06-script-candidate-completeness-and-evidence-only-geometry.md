<!-- GENERATED NAVIGATION METADATA: this entry point is not source design content. -->
# G06 entry point

[Master index](../README.md)

Existing §8.3 design status: **Specified**. The unchanged status-matrix block is linked below.

## Reading manifest (generated navigation metadata)

<!-- GENERATED NAVIGATION METADATA: this manifest is an index, not source design content. -->
## Reading manifest (generated navigation metadata)

- **Gap:** G06; existing §8.3 status: **Specified**.
- **Primary source section:** [§G06 — G06 — Script candidate completeness, evidence-only geometry and deferred M1-B qualification (P0, X/Q)](G06-script-candidate-completeness-and-evidence-only-geometry.md#src-b0013) (source lines 160–171).
- **Required shared reading from the explicit §4 cross-gap contract:**
  - [§4 — 4. Gap register and implementation contracts](../00-shared-context.md#src-b0006)
  - [§5.1 — 5.1 Family policy and adaptive calibration design](../shared/01-family-policy-and-thresholds.md#src-b0026) (the source states §§5.1–5.3 govern empirical decisions).
- **Explicit source mentions (not automatically dependencies):**
- [§3 — 3. Existing architecture and capability mapping](../00-shared-context.md#src-b0005) (source lines 36–64).
- [§4 — 4. Gap register and implementation contracts](../00-shared-context.md#src-b0006) (source lines 65–68).
- [§5 — 5. Numeric threshold adjudication register](../shared/01-family-policy-and-thresholds.md#src-b0025) (source lines 285–313).
- [§6 — 6. Updated architecture — existing components, native PDF only](../shared/06-integration-contracts.md#src-b0070) (source lines 1186–1221).
- [§8.3 — 8.3 Per-gap design completeness matrix](../status/01-implementation-sequence-and-readiness.md#src-b0127) (source lines 3010–3034).
- **Title-based associations (not dependency claims):**
- [§5.6.3 — 5.6.3 Script base enumeration](../shared/03-bounded-candidate-enumeration.md#src-b0047) (source lines 666–683).
- [§6.5.3.4 — 6.5.3.4 Recursive script operands, explicit markers and prescript grammar](G06-part-01-script-grammar-and-geometry.md#src-b0099) (source lines 2202–2312).
- [§6.5.3.7 — 6.5.3.7 Unicode script direction evidence — exact, non-normalizing](G06-part-01-script-grammar-and-geometry.md#src-b0102) (source lines 2395–2413).
- [§6.7.5 — 6.7.5 Script-specific M1-B constraint](G03-part-01-affine-and-native-shape-evidence.md#src-b0118) (source lines 2909–2917).
- **Explicit cross-gap relationships:**
- **non-directional cross-gap contract** with G01, G02, G03, G04, G05, G07, G08, G09, G10, G11, G12, G13, G14, G15, G16 — [§4 — 4. Gap register and implementation contracts](../00-shared-context.md#src-b0006). Source §4 states the shared role allocation; this is not converted into directional edges.
- **uses evidence from** with G03 — [§G06 — G06 — Script candidate completeness, evidence-only geometry and deferred M1-B qualification (P0, X/Q)](G06-script-candidate-completeness-and-evidence-only-geometry.md#src-b0013). G06 explicitly says to use G03-derived quad/local-scale features.
- **roadmap grouping; not a directional dependency** with G16, G01, G02, G03, G04, G05, G07, G11, G08, G09, G10, G12, G15 — [§7.1 — 7.1 Engineering implementation order within Steps 1–4](../status/01-implementation-sequence-and-readiness.md#src-b0122). §7.1 groups work packages by approved step; the source does not define every grouping as a dependency edge.
- **Existing acceptance/test sections:**
- [§G06 — G06 — Script candidate completeness, evidence-only geometry and deferred M1-B qualification (P0, X/Q)](G06-script-candidate-completeness-and-evidence-only-geometry.md#src-b0013) (source lines 160–171).
- [§5 — 5. Numeric threshold adjudication register](../shared/01-family-policy-and-thresholds.md#src-b0025) (source lines 285–313).
- [§5.6.3 — 5.6.3 Script base enumeration](../shared/03-bounded-candidate-enumeration.md#src-b0047) (source lines 666–683).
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

- [gaps/G06-part-01-script-grammar-and-geometry.md](G06-part-01-script-grammar-and-geometry.md)

Shared/status documents referenced by this manifest:

- [00-shared-context.md](../00-shared-context.md)
- [shared/01-family-policy-and-thresholds.md](../shared/01-family-policy-and-thresholds.md)
- [shared/03-bounded-candidate-enumeration.md](../shared/03-bounded-candidate-enumeration.md)
- [shared/06-integration-contracts.md](../shared/06-integration-contracts.md)
- [status/01-implementation-sequence-and-readiness.md](../status/01-implementation-sequence-and-readiness.md)

## Original source blocks

<a id="src-b0013"></a>
<!-- SOURCE_BLOCK_START id="B0013" sha256="068a29f615fea3fa59a15c4e8ffc7af27085e37f2e9e310885c0cbd9b55de88f" -->
### G06 — Script candidate completeness, evidence-only geometry and deferred M1-B qualification (P0, X/Q)

**Cause:** `_neutral_script_attachment_candidates` currently uses `_PROVISIONAL_POSITION_GROUPING_TOLERANCE=0.5` page units for raised/lowered, same-level and nested distinction. The producer is explicitly unqualified; neutral base and attachment alternatives already exist. An absolute grouping gate can suppress true candidates before joint resolution. `_MAX_NEUTRAL_BASE_ALTERNATIVES=256` is a resource cap, not correctness evidence.

**Change:** extend the existing `_neutral_script_attachment_candidates`, `_script_decisions`, `NeutralScriptBaseCandidate`, `NeutralScriptAttachmentCandidate`, `ScriptPositionEvidence`, `MathFamilyPolicy`/the registered script-family policy and `NotationStructureHypothesis`. Do not add a separate `ScriptGroupingPolicy` or `qualify_script_position` subsystem. Remove the absolute .5 gate from candidate inclusion, same-level grouping and nested-base eligibility; retain it only in a frozen baseline comparison fixture. Use the [G03](G03-rotation-aware-pair-geometry-local-scale-and-uncertainty.md#src-b0010) P4-derived quad/local-scale features and their uncertainty to retain all plausible bases and groupings. Enumerate left/right, upper/lower, composite and parent-script bases, same-size scripts, multi-token groups, paired and ordered slots. A smaller script is a feature, not a requirement. Native superscript flags are corroboration only.

**Binding M1-B constraint:** [§6.7.5](G03-part-01-affine-and-native-shape-evidence.md#src-b0118) is authoritative. Script geometry is evidence-only and cannot accept/reject a base attachment until the separate M1-B qualification decision is reopened. The policy records `geometry_attachment_qualification="deferred_m1b"`; it does not train or promote the deferred .5 rule. Exact explicit `^`/`_` marker syntax and exact homogeneous Unicode superscript/subscript lexical roles may establish vertical role, but base attachment is accepted only when source-order grammar and owner-scoped structural prerequisites identify one unambiguous base without relying on M1-B geometry. If geometry is needed to choose between bases, preserve alternatives and return ambiguous/unresolved. Ordinary raised/lowered glyphs without explicit marker or exact Unicode role do not become exponents, subscripts, charges or isotopes from position alone.

Record pruned hypotheses and truncation. A cap hit is incomplete, never unique. Keep the 256 per-script cap but count before allocation and preserve deterministic emitted alternatives/frontier. The 15-profile matrix may be rerun for candidate-recall characterization; it does not qualify M1-B or final semantic precision.

**Acceptance:** x_{i_j}, x^{i_j}, x_i^2, x' versus x^2, isotope prescripts, tensor slots, same-size scripts, citations, degree, composite nucleus, ambiguous competing bases and cap exhaustion. Assert candidate retention and stable IDs; geometry-only base attachment remains unresolved under deferred M1-B.

<!-- SOURCE_BLOCK_END id="B0013" -->

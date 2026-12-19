<!-- GENERATED NAVIGATION METADATA: this entry point is not source design content. -->
# G04 entry point

[Master index](../README.md)

Existing §8.3 design status: **Specified**. The unchanged status-matrix block is linked below.

## Reading manifest (generated navigation metadata)

<!-- GENERATED NAVIGATION METADATA: this manifest is an index, not source design content. -->
## Reading manifest (generated navigation metadata)

- **Gap:** G04; existing §8.3 status: **Specified**.
- **Primary source section:** [§G04 — G04 — Optional font metrics are unavailable evidence, not a new subsystem (P1, N)](G04-optional-font-metrics-are-unavailable-evidence.md#src-b0011) (source lines 140–149).
- **Required shared reading from the explicit §4 cross-gap contract:**
  - [§4 — 4. Gap register and implementation contracts](../00-shared-context.md#src-b0006)
  - [§5.1 — 5.1 Family policy and adaptive calibration design](../shared/01-family-policy-and-thresholds.md#src-b0026) (the source states §§5.1–5.3 govern empirical decisions).
- **Explicit source mentions (not automatically dependencies):**
- [§3 — 3. Existing architecture and capability mapping](../00-shared-context.md#src-b0005) (source lines 36–64).
- [§4 — 4. Gap register and implementation contracts](../00-shared-context.md#src-b0006) (source lines 65–68).
- [§6 — 6. Updated architecture — existing components, native PDF only](../shared/06-integration-contracts.md#src-b0070) (source lines 1186–1221).
- [§8.3 — 8.3 Per-gap design completeness matrix](../status/01-implementation-sequence-and-readiness.md#src-b0127) (source lines 3010–3034).
- **Title-based associations (not dependency claims):**
- None identified in the current source snapshot.
- **Explicit cross-gap relationships:**
- **non-directional cross-gap contract** with G01, G02, G03, G05, G06, G07, G08, G09, G10, G11, G12, G13, G14, G15, G16 — [§4 — 4. Gap register and implementation contracts](../00-shared-context.md#src-b0006). Source §4 states the shared role allocation; this is not converted into directional edges.
- **roadmap grouping; not a directional dependency** with G16, G01, G02, G03, G05, G06, G07, G11, G08, G09, G10, G12, G15 — [§7.1 — 7.1 Engineering implementation order within Steps 1–4](../status/01-implementation-sequence-and-readiness.md#src-b0122). §7.1 groups work packages by approved step; the source does not define every grouping as a dependency edge.
- **Existing acceptance/test sections:**
- [§G04 — G04 — Optional font metrics are unavailable evidence, not a new subsystem (P1, N)](G04-optional-font-metrics-are-unavailable-evidence.md#src-b0011) (source lines 140–149).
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

- No additional gap-specific part file.

Shared/status documents referenced by this manifest:

- [00-shared-context.md](../00-shared-context.md)
- [shared/01-family-policy-and-thresholds.md](../shared/01-family-policy-and-thresholds.md)
- [shared/06-integration-contracts.md](../shared/06-integration-contracts.md)
- [status/01-implementation-sequence-and-readiness.md](../status/01-implementation-sequence-and-readiness.md)

## Original source blocks

<a id="src-b0011"></a>
<!-- SOURCE_BLOCK_START id="B0011" sha256="add5c182626e37e7f2258e74ce29ff3432462b18f2d45ba4fe69112656847608" -->
### G04 — Optional font metrics are unavailable evidence, not a new subsystem (P1, N)

**Verified current evidence:** `text_trace_character` retains provider font name, size, flags and writing mode. The existing capture worker does not capture embedded font-resource identity, a verified typesetting-engine identity, TFM files or OpenType MATH tables. A font name or subset name is not proof of binary identity or metric compatibility.

**Change:** M2 does not add `FontMetricProfile`, `MetricProvenance`, `load_tfm_metrics`, `load_opentype_math_metrics`, font downloads or a font-resource loader. Keep font identity as weak profile evidence in the existing `EffectiveMathPolicy`; unknown/unverified font identity resolves to the mandatory default policy. Record metric evidence as unavailable unless an exact embedded resource and its digest are already available through an existing source contract. The common policy evaluator may consume optional metric intervals if a later, separately qualified source supplies them; it must not infer MATH constants from font names or nominal point size.

Metric absence never blocks a syntax/geometry hypothesis that is otherwise supported, and never supplies fabricated default metrics. Font metrics may constrain feasible layout only; they do not choose mathematical meaning or replace geometry evidence.

**Acceptance:** missing metrics, subset fonts with identical names but different binaries, Type3 fonts and unsupported MATH tables remain explicit unavailable evidence; syntax candidates survive; no external font lookup or new processing stage.

<!-- SOURCE_BLOCK_END id="B0011" -->

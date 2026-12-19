<!-- GENERATED NAVIGATION METADATA: this entry point is not source design content. -->
# G14 entry point

[Master index](../README.md)

Existing §8.3 design status: **Excluded**. The unchanged status-matrix block is linked below.

## Reading manifest (generated navigation metadata)

<!-- GENERATED NAVIGATION METADATA: this manifest is an index, not source design content. -->
## Reading manifest (generated navigation metadata)

- **Gap:** G14; existing §8.3 status: **Excluded**.
- **Primary source section:** [§G14 — G14 — Multimodal fusion (excluded)](G14-multimodal-fusion-excluded.md#src-b0021) (source lines 249–251).
- **Required shared reading from the explicit §4 cross-gap contract:**
  - [§4 — 4. Gap register and implementation contracts](../00-shared-context.md#src-b0006)
  - [§5.1 — 5.1 Family policy and adaptive calibration design](../shared/01-family-policy-and-thresholds.md#src-b0026) (the source states §§5.1–5.3 govern empirical decisions).
- **Explicit source mentions (not automatically dependencies):**
- [SCOPE — Binding scope decision — native PDF only (2026-12-19)](../00-shared-context.md#src-b0002) (source lines 3–8).
- [§3 — 3. Existing architecture and capability mapping](../00-shared-context.md#src-b0005) (source lines 36–64).
- [§4 — 4. Gap register and implementation contracts](../00-shared-context.md#src-b0006) (source lines 65–68).
- [§6 — 6. Updated architecture — existing components, native PDF only](../shared/06-integration-contracts.md#src-b0070) (source lines 1186–1221).
- [§7.2 — 7.2 Binding scope and non-goals](../status/01-implementation-sequence-and-readiness.md#src-b0123) (source lines 2977–2984).
- [§8.3 — 8.3 Per-gap design completeness matrix](../status/01-implementation-sequence-and-readiness.md#src-b0127) (source lines 3010–3034).
- **Title-based associations (not dependency claims):**
- None identified in the current source snapshot.
- **Explicit cross-gap relationships:**
- **non-directional cross-gap contract** with G01, G02, G03, G04, G05, G06, G07, G08, G09, G10, G11, G12, G13, G15, G16 — [§4 — 4. Gap register and implementation contracts](../00-shared-context.md#src-b0006). Source §4 states the shared role allocation; this is not converted into directional edges.
- **Existing acceptance/test sections:**
- [SCOPE — Binding scope decision — native PDF only (2026-12-19)](../00-shared-context.md#src-b0002) (source lines 3–8).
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

<a id="src-b0021"></a>
<!-- SOURCE_BLOCK_START id="B0021" sha256="c575212088627889d60bd7c379fbb265680e32b4340c027a3ea4ba8fa6548a18" -->
### G14 — Multimodal fusion (excluded)
No new OCR/native fusion, recognizer alignment or multimodal confidence calibration in M2. Native RAWDICT/trace/vector correlation remains in [G02](G02-evidence-correlation-and-lexical-fidelity.md#src-b0008)/G07.

<!-- SOURCE_BLOCK_END id="B0021" -->

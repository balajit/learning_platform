<!-- GENERATED NAVIGATION METADATA: this entry point is not source design content. -->
# G01 entry point

[Master index](../README.md)

Existing §8.3 design status: **Specified**. The unchanged status-matrix block is linked below.

## Reading manifest (generated navigation metadata)

<!-- GENERATED NAVIGATION METADATA: this manifest is an index, not source design content. -->
## Reading manifest (generated navigation metadata)

- **Gap:** G01; existing §8.3 status: **Specified**.
- **Primary source section:** [§G01 — G01 — Reuse existing native capture evidence; no new capture flow (P1, X)](G01-reuse-existing-native-capture-evidence.md#src-b0007) (source lines 69–82).
- **Required shared reading from the explicit §4 cross-gap contract:**
  - [§4 — 4. Gap register and implementation contracts](../00-shared-context.md#src-b0006)
  - [§5.1 — 5.1 Family policy and adaptive calibration design](../shared/01-family-policy-and-thresholds.md#src-b0026) (the source states §§5.1–5.3 govern empirical decisions).
- **Explicit source mentions (not automatically dependencies):**
- [§3 — 3. Existing architecture and capability mapping](../00-shared-context.md#src-b0005) (source lines 36–64).
- [§6 — 6. Updated architecture — existing components, native PDF only](../shared/06-integration-contracts.md#src-b0070) (source lines 1186–1221).
- [§6.5.3.6 — 6.5.3.6 Native drawing-marker hypotheses without a shape recognizer](../shared/07-drawing-owner-scope-and-marker-evidence.md#src-b0101) (source lines 2364–2394).
- [§7 — 7. Implementation sequence aligned to the approved five-step roadmap](../status/01-implementation-sequence-and-readiness.md#src-b0121) (source lines 2953–2964).
- [§8.3 — 8.3 Per-gap design completeness matrix](../status/01-implementation-sequence-and-readiness.md#src-b0127) (source lines 3010–3034).
- **Title-based associations (not dependency claims):**
- [§6.7 — 6.7 Affine and native-shape evidence — derive bounded quads from v6 RAWDICT](G03-part-01-affine-and-native-shape-evidence.md#src-b0113) (source lines 2856–2857).
- [§6.7.1 — 6.7.1 Binding M1 decisions and the actual V1 evidence boundary](G03-part-01-affine-and-native-shape-evidence.md#src-b0114) (source lines 2858–2870).
- [§6.7.2 — 6.7.2 Exact derived-quad call and source binding](G03-part-01-affine-and-native-shape-evidence.md#src-b0115) (source lines 2871–2884).
- [§6.7.3 — 6.7.3 Bounded derivation and failure semantics](G03-part-01-affine-and-native-shape-evidence.md#src-b0116) (source lines 2885–2895).
- [§6.7.4 — 6.7.4 Local frame calculation and strict capability claim](G03-part-01-affine-and-native-shape-evidence.md#src-b0117) (source lines 2896–2908).
- [§6.7.6 — 6.7.6 Required tests and non-claims](G03-part-01-affine-and-native-shape-evidence.md#src-b0119) (source lines 2918–2933).
- **Explicit cross-gap relationships:**
- **non-directional cross-gap contract** with G02, G03, G04, G05, G06, G07, G08, G09, G10, G11, G12, G13, G14, G15, G16 — [§4 — 4. Gap register and implementation contracts](../00-shared-context.md#src-b0006). Source §4 states the shared role allocation; this is not converted into directional edges.
- **evidence preservation reference** with G07 — [§G07 — G07 — Reuse drawing observations and neutral geometry candidates for rule evidence (P1, X)](G07-reuse-drawing-observations-and-neutral-geometry-candidates.md#src-b0014). G07 explicitly states that ordered qu points are added under G01.
- **roadmap grouping; not a directional dependency** with G16, G02, G03, G04, G05, G06, G07, G11, G08, G09, G10, G12, G15 — [§7.1 — 7.1 Engineering implementation order within Steps 1–4](../status/01-implementation-sequence-and-readiness.md#src-b0122). §7.1 groups work packages by approved step; the source does not define every grouping as a dependency edge.
- **Existing acceptance/test sections:**
- [§G01 — G01 — Reuse existing native capture evidence; no new capture flow (P1, X)](G01-reuse-existing-native-capture-evidence.md#src-b0007) (source lines 69–82).
- [§6.5.3.6 — 6.5.3.6 Native drawing-marker hypotheses without a shape recognizer](../shared/07-drawing-owner-scope-and-marker-evidence.md#src-b0101) (source lines 2364–2394).
- [§6.7.6 — 6.7.6 Required tests and non-claims](G03-part-01-affine-and-native-shape-evidence.md#src-b0119) (source lines 2918–2933).
- [§8.3 — 8.3 Per-gap design completeness matrix](../status/01-implementation-sequence-and-readiness.md#src-b0127) (source lines 3010–3034).
- **Existing adversarial/review sections:**
- [§5.3 — 5.3 Adversarial code findings and mandatory migration](../shared/01-family-policy-and-thresholds.md#src-b0032) (source lines 446–466).
- [§5.10 — 5.10 External notation artifact boundary — adversarial contract correction](G15-part-01-external-artifact-boundary.md#src-b0064) (source lines 971–1133).
- **Existing status and qualification gates:**
- [§8.3 — 8.3 Per-gap design completeness matrix](../status/01-implementation-sequence-and-readiness.md#src-b0127) (source lines 3010–3034).
- [§8.4 — 8.4 Implementation-readiness decision](../status/01-implementation-sequence-and-readiness.md#src-b0128) (source lines 3035–3038).
- **Source code references extracted from the listed source blocks:**
  - None found.
  - Tests: `tests/qualification`, `tests/unit/pipeline/v1/specialists/test_notation_evidence.py`

## Dedicated parts and shared references

- No additional gap-specific part file.

Shared/status documents referenced by this manifest:

- [00-shared-context.md](../00-shared-context.md)
- [shared/01-family-policy-and-thresholds.md](../shared/01-family-policy-and-thresholds.md)
- [shared/06-integration-contracts.md](../shared/06-integration-contracts.md)
- [shared/07-drawing-owner-scope-and-marker-evidence.md](../shared/07-drawing-owner-scope-and-marker-evidence.md)
- [status/01-implementation-sequence-and-readiness.md](../status/01-implementation-sequence-and-readiness.md)

## Original source blocks

<a id="src-b0007"></a>
<!-- SOURCE_BLOCK_START id="B0007" sha256="76d44a7d9da5202ba49ae7d3789c193100f2085ee06d2605d22b9059065a1301" -->
### G01 — Reuse existing native capture evidence; no new capture flow (P1, X)

**Verified current capture contract:** the existing `PyMuPDFPageCaptureWorker` already captures page geometry (displayed page rectangle, PDF MediaBox/CropBox, rotation and the unrotated MuPDF text coordinate-space label), native `rawdict` text blocks/spans/chars and line direction, `texttrace` characters, `bboxlog`, extended drawings, image resources and image occurrences. Image resources retain xref/resource identity; image occurrences retain block index, transform, dimensions and asset digest. This is not merely a resource listing.

The existing `build_page_spatial_map` projects these records into `PageSpatialMap` and `SpatialObservation`: `text_character` has RAWDICT character text/origin/bbox; `text_trace_character` has codepoint, glyph ID, origin/bbox and trace attributes `font`, `size`, `flags`, `wmode`, `dir`, `bidi_lvl`; `drawing_component` retains provider primitive kind, bounds, line/cubic control points and (after the minimal [G01](G01-reuse-existing-native-capture-evidence.md#src-b0007) correction) ordered quadrilateral vertices; `bboxlog_event` retains event type, paint sequence and bounds; image resource/occurrence observations retain their existing locators. Parent drawing observations already preserve stroke/fill, width, cap/join, dashes, scissor, opacity and sequence metadata.

**Verified limits:** P1 does not capture a per-character text quad or the complete PDF text CTM/transform chain. `PageFrameEvidence.transform_chain_status` is explicitly `"not_captured"`. RAWDICT/texttrace character bboxes are not glyph outlines. Texttrace font names/sizes are not embedded font-resource identity or OpenType MATH metrics. Drawing cubic bounds are control-point envelopes, not tight curve bounds. The current `_drawing_component_points` preserves points for `l` and `c`, but not the actual four points of a `qu` quadrilateral.

**Change:** do not add a second capture worker, P1 facet, font-resource loader, image-occurrence model or capture-quality model. Reuse `PyMuPDFPageCaptureWorker`, `CaptureArchive`, `CapturedFacetOutcome`, `SourceObservationIndex`, `PageFrameEvidence`, `PageSpatialMap` and `SpatialObservation`. Use the bounded P4-derived `GlyphGeometryEvidence` field defined in [§5.9.1/§6.7](../traceability/section-mapping.md#xref-98e16ccfef4be5fa); it does not alter P1 archive bytes, P2 source identity or capture profile v6. Make one minimal evidence-preservation correction in existing `notation_evidence.py`: add a private `_provider_quad_points` normalizer used by both `_drawing_component_points` and `_drawing_component_bounds`. For provider component kind `"qu"`, it must accept either a PyMuPDF Quad object exposing `ul`, `ur`, `ll`, `lr` or a four-point sequence; normalize to the exact ordered tuple `(ul,ur,ll,lr)` of finite `(x,y)` pairs. `_drawing_component_points` stores those four ordered points in `attributes["provider_component_points"]`; `_drawing_component_bounds` derives the same AABB from those exact points so bounds and points cannot disagree. If neither representation is valid, retain the drawing observation with geometry unavailable; never guess corners or infer points for unsupported primitive kinds. Keep `bounds_basis="control_point_envelope"` for cubic curves.

Font resource extraction, text-matrix/CTM recovery and arbitrary-affine capture are not M2 work. If later required, they need a separately versioned extension to the existing `PyMuPDFPageCaptureWorker` and exact source-addressed transform evidence; never reconstruct an unavailable transform from a bbox and claim it is exact. OCR, raster recognition, deskew and multimodal fusion remain excluded.

**Acceptance:** verify all listed existing facets and their `CapturedFacetOutcome` statuses against a captured fixture; image resource and occurrence identities remain distinct; `qu` point order is stable and source-addressable; malformed/unsupported primitives remain present with unavailable geometry; original archive payloads and source identities are unchanged; no new OCR or capture pipeline is introduced.

<!-- SOURCE_BLOCK_END id="B0007" -->

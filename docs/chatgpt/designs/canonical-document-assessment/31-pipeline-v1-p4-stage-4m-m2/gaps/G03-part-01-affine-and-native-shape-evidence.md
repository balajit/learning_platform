<!-- GENERATED NAVIGATION METADATA: original source blocks follow with reversible markers. -->
# G03 continuation — affine and native-shape evidence

[Master index](../README.md)

Source content below is preserved as original blocks. Cross-reference links are mechanical and reversible; see `traceability/decomposition-manifest.json`.

## Included original sections

- §6.7 — 6.7 Affine and native-shape evidence — derive bounded quads from v6 RAWDICT
- §6.7.1 — 6.7.1 Binding M1 decisions and the actual V1 evidence boundary
- §6.7.2 — 6.7.2 Exact derived-quad call and source binding
- §6.7.3 — 6.7.3 Bounded derivation and failure semantics
- §6.7.4 — 6.7.4 Local frame calculation and strict capability claim
- §6.7.5 — 6.7.5 Script-specific M1-B constraint
- §6.7.6 — 6.7.6 Required tests and non-claims

## Original source blocks

<a id="src-b0113"></a>
<!-- SOURCE_BLOCK_START id="B0113" sha256="a5e1abb1178cc88d9f6429f38ec5915052a2186e39284032da462cc0d910f47d" -->
### 6.7 Affine and native-shape evidence — derive bounded quads from v6 RAWDICT

<!-- SOURCE_BLOCK_END id="B0113" -->

<a id="src-b0114"></a>
<!-- SOURCE_BLOCK_START id="B0114" sha256="133bdf22eb9ba882da7f3604d9e47d79b8424356240e7d29c2fec88178db14ab" -->
#### 6.7.1 Binding M1 decisions and the actual V1 evidence boundary

The M1-D no-change decision in Part 27 §39 is binding for this implementation: retain `pymupdf-native` profile v6. Do not add profile v7, a new P1 facet, transform-chain capture, or a new ProcessingLimits field in this increment. Reopen M1-D only if a concrete v6 source fact is missing and the complete §39.3 evidence packet is approved by the owner. Theoretical affine capability is not by itself approval to expand P1.

The existing v6 archive already contains the inputs needed for a bounded P4-derived character quad:
- `capture/pymupdf/page_capture.py::PyMuPDFPageCaptureWorker.capture_page` calls `Page.get_text("rawdict", flags=..., sort=False)`, preserves the original RAWDICT text/character records, and stores `line_geometry` for each text block. Each line record contains `line_index`, `bounds`, `direction` (the RAWDICT line `dir`) and `writing_mode`.
- `SourceAddress.native_position` for a text span is exactly `(block_index, line_index, span_index)`. RAWDICT characters remain nested under that span at `("chars", char_index)`; they are not independent P1 SourceAddresses.
- `inventory/source_observation_index.py` already resolves each text span to its exact RAWDICT span through the `text_rawdict` supporting EvidenceLocation.
- `specialists/notation_evidence.py::build_page_spatial_map` already iterates the resolved RAWDICT `chars` and emits one `text_character` SpatialObservation per character with the existing span SourceAddress and nested path. It also has the parent text-block `line_geometry` needed to recover the line direction.
- The `CaptureArchive` carries the exact `CaptureRuntime` in `archive.runtime` (Python, PyMuPDF binding and MuPDF engine versions). `PageFrameEvidence.transform_chain_status` remains `not_captured`; v6 does not provide the complete PDF/MuPDF/page-rotation/derotation transform chain.

Therefore the required change is a P4 derived-evidence calculation inside the existing page-spatial-map builder. It does not reopen the PDF, rerun `Page.get_text`, modify the archive, add a P1 facet, or mint a source identity.

<!-- SOURCE_BLOCK_END id="B0114" -->

<a id="src-b0115"></a>
<!-- SOURCE_BLOCK_START id="B0115" sha256="00ebcbf843d7aec4c30b3d936472726f55000a7ac210ff685d32daf0c7d0412f" -->
#### 6.7.2 Exact derived-quad call and source binding

PyMuPDF documents `recover_char_quad(line_dir, span, char)` in its [2.0 function reference](https://pymupdf.readthedocs.io/en/2.0/functions.html#recover_char_quad); the repository's `pyproject.toml` constraint is `pymupdf>=2.2,<2.3` and `uv.lock` resolves the package entry as `version = "2.2"`. This is a P4 derivation from the archived RAWDICT dictionaries, not a new call in the P1 capture profile.

Within the existing `build_page_spatial_map` text-span branch:
1. Read `(block_index, line_index, span_index)` from the exact span SourceAddress.native_position.
2. Resolve the parent text-block SpatialObservation's `attributes["line_geometry"]`; select the unique record whose `line_index` equals the span's line_index. Require its `direction` to be a two-number finite nonzero vector. Do not substitute a neighboring line direction or pass `None`.
3. Resolve exactly one RAWDICT span from the existing `text_rawdict` supporting EvidenceLocation, then enumerate its `chars` in source order. The character at index `i` is the exact mapping `raw_span["chars"][i]`.
4. Before calling PyMuPDF, compare the current `pymupdf_runtime()` binding and MuPDF engine versions with `archive.runtime.pymupdf_version` and `archive.runtime.mupdf_version`. If either differs, do not call the function; mark derived quads unavailable with reason `runtime_mismatch`. Never recompute an old archive with a different provider version and claim deterministic equivalence.
5. For each attempted character, call `pymupdf.recover_char_quad(tuple(line_direction), raw_span, raw_char)`. Read the returned Quad's `ul`, `ur`, `ll`, `lr` points and store them as finite `(x,y)` pairs in that order. The quad coordinates must be in the same `mupdf-top-left-y-down-unrotated` coordinate space as the RAWDICT `bbox`/origin and the current PageGeometry.
6. Attach a `GlyphGeometryEvidence` value to the already-created `text_character` SpatialObservation. Its identity remains `(source_address_id=span_address.stable_id, nested_path=("chars", i))`; no additional SourceAddress or EvidenceLocation is created.

Attach the P4-derived `GlyphGeometryEvidence` to the existing `text_character` SpatialObservation using the [§5.9.1](../shared/04-cross-section-and-model-contracts.md#src-b0058) schema. For an attempted valid result set `status="available"`, `evidence_source="pymupdf_recovered_char_quad"`, `basis_kind="provider_quad_basis"`, the four ordered corners, exact coordinate space, source address/nested path and runtime versions. A provider exception/non-finite/degenerate result sets `status="invalid"` or `"unavailable"` with a bounded reason; a budget-skipped character sets `status="not_attempted_budget"`. This is derived geometry, not a P1 source fact. Preserve the original character origin, bounds, style, text and P2 locator unchanged.

<!-- SOURCE_BLOCK_END id="B0115" -->

<a id="src-b0116"></a>
<!-- SOURCE_BLOCK_START id="B0116" sha256="87f29dd2d9f5c8d21bcc70068e3836488dad37c276c17d5427a93f2ebe892477" -->
#### 6.7.3 Bounded derivation and failure semantics

The existing candidate builder is bounded at 50,000 tokens per page. Pass that same value from the vertical-slice adapter as the required keyword-only `max_glyph_quad_derivations` argument to `build_page_spatial_map`; do not introduce a second independently configured limit. The adapter therefore calls both `build_page_spatial_map(..., max_glyph_quad_derivations=max_page_candidate_tokens)` and `build_notation_candidate_set(..., max_tokens=max_page_candidate_tokens, max_candidate_tokens=max_owner_candidate_tokens)`.

- Count one attempt immediately before each provider call, in deterministic P2 source order.
- If the attempt limit is reached, do not call the provider for the next character. Set page-map glyph geometry status to partial and record the exact frontier `(source_address_id, ("chars", char_index))`, attempts, configured limit and frontier digest. All later character observations remain present with status `not_attempted_budget`; do not drop them or mark them checked absent.
- A per-character provider exception, invalid/non-finite corner, zero-area quad or degenerate basis marks only that character unavailable/invalid and continues. The page-map glyph geometry status is partial.
- A runtime mismatch makes the entire derived-quad facet unavailable; ordinary v6 bounds/origins/line directions remain usable as lower-grade evidence.
- No text characters yields checked_absent. All attempted characters with valid quads and no frontier yields observed. Partial/unavailable geometry never makes the underlying P1/P2 page observation incomplete; it makes only this derived geometry view incomplete.
- Include the derivation algorithm version, runtime versions, per-character statuses, quads and frontier in the PageSpatialMap digest. The sealed CaptureArchive, capture identity, CaptureProfile v6 and SourceObservationIndex digest must remain byte-for-byte unchanged.

<!-- SOURCE_BLOCK_END id="B0116" -->

<a id="src-b0117"></a>
<!-- SOURCE_BLOCK_START id="B0117" sha256="e1c8c937243365764f56d57da19069217e40f6dd3251c5df59b7c6827e60cc10" -->
#### 6.7.4 Local frame calculation and strict capability claim

For a valid recovered quad, define the local basis at its upper-left corner:
[
u = ur-ul,qquad v = ll-ul,qquad
A = \begin{bmatrix}u_x & v_x\\u_y & v_y\end{bmatrix}.
]
Transform a page-space point (p) into the glyph-local frame by solving (A z = p-ul), i.e. (z=A^{-1}(p-ul)). Do not use dot products as a substitute for the inverse when (u) and (v) are not orthogonal.

Require finite corners and a nonzero finite determinant. Compute the 2-norm condition number from the singular values of the 2×2 basis. Do not impose a fixed condition-number cutoff such as 10^8: propagate floating-point error using the same `gamma_64 = (64*epsilon)/(1-64*epsilon)` model defined in [§5.5.8](../shared/02-calibration-and-threshold-selection.md#src-b0042). The local-frame relative numeric-error bound is `condition_number * gamma_64`; if it is non-finite or greater than/equal to 1, the inverse has no useful finite error bound and the local-frame feature is unavailable. If it is finite but large, retain the correspondingly wide numeric interval; policy evaluation remains ambiguous unless a qualified interval is wholly inside its accepted region. Verify the fourth corner against `ur + ll - ul` using a residual bound derived from `gamma_64 * max(1, max_abs_corner_coordinate, ||u||, ||v||)`; if it exceeds this floating-point bound, mark the quad invalid for affine-frame use while retaining raw corners. These are numerical error checks, not family thresholds. A composite base must use the exact glyph anchor selected by its grammar/component role; if no unique anchor exists, use the existing page writing frame or mark the local-frame feature unavailable. Never select the nearest glyph as an implicit base.

**Do not claim arbitrary affine invariance.** `recover_char_quad` returns a provider-recovered quad; it does not expose the original PDF text rendering matrix or full CTM. The current v6 capture explicitly records `transform_chain_status="not_captured"`. The quad may support orientation-aware local measurements for cases where the recovered corners preserve the relevant transform, but it does not prove that shear, anisotropic scale, nested Form XObject transforms or page derotation have been recovered exactly. Metamorphic tests must record which transform classes pass. Any class that fails is unsupported and must abstain; do not infer the missing matrix from axis-aligned bounds or font names.

<!-- SOURCE_BLOCK_END id="B0117" -->

<a id="src-b0118"></a>
<!-- SOURCE_BLOCK_START id="B0118" sha256="88ee825a1f478e5038bd7302569d29ea36528fa51a21ffd9c0e885dca73c2833" -->
#### 6.7.5 Script-specific M1-B constraint

Part 27 explicitly defers M1-B's `0.5` measurement/baseline-reference qualification. Part 28 explicitly prohibits M2 from silently calibrating, promoting or depending on it. Therefore:
- Do not train, calibrate, replace or otherwise qualify M1-B's `0.5` measurement/baseline reference in `MathPolicyCalibrator`.
- The default `ScriptMathFamilyPolicy` has `geometry_attachment_qualification="deferred_m1b"`; script-position geometry is evidence-only and cannot accept/reject a script/base attachment.
- Exact explicit `^`/`_` marker syntax and exact homogeneous Unicode superscript/subscript lexical roles may establish vertical role, but base attachment is accepted only when the source-order grammar and owner-scoped structural prerequisites unambiguously identify the base without relying on M1-B geometry. If geometry is needed to choose between bases, preserve alternatives and return ambiguous/unresolved.
- Ordinary raised/lowered glyphs without explicit marker or exact Unicode role do not become exponents, subscripts, charges or isotopes from position alone. Retain neutral measurements and candidate alternatives.
- A future M1-B measurement qualification requires a separate owner-approved scope decision; this M2 design does not reopen it.

<!-- SOURCE_BLOCK_END id="B0118" -->

<a id="src-b0119"></a>
<!-- SOURCE_BLOCK_START id="B0119" sha256="1d419e7c2766cbd22075856877cb6f12a2c4ad096165e0954320cb92d526dc13" -->
#### 6.7.6 Required tests and non-claims

Extend the existing `tests/unit/pipeline/v1/specialists/test_notation_evidence.py` and `test_notation_relationships.py`; do not change P1 capture-profile tests or ProcessingLimits constructors for this P4 derivation.

Required tests:
- Exact RAWDICT span SourceAddress.native_position to parent text-block line_geometry.direction mapping, including multiple lines/spans and rotated English.
- Quad recovery uses only archived RAWDICT span/char plus captured line direction; no PDF reopen, no second Page.get_text call, no new P1 SourceAddress, no archive mutation.
- Runtime binding/engine match yields deterministic quad; either mismatch yields unavailable and does not call recover_char_quad.
- Four-corner ordering, finite values, invalid/degenerate quad, missing line direction and per-character provider exception.
- 50,000-attempt boundary, exact frontier and not_attempted_budget statuses; PageSpatialMap remains explicit partial and source observations remain present.
- Local-frame inverse agrees with known source coordinates for supported fixtures; singular frames or frames whose propagated floating-point error bound is unbounded are unavailable; finite wide intervals are retained rather than rejected by a fixed condition-number cutoff.
- Metamorphic rotation/scale tests and explicit shear/anisotropic tests; record only transform classes that pass. A failing transform class is an abstention test, not a reason to loosen geometry gates.
- Rebuilding the PageSpatialMap from the same archive/runtime produces the same digest; archive, P1 profile v6 and P2 index digests are unchanged.
- Explicit-marker/Unicode script grammar cases do not depend on the deferred M1-B 0.5 measurement; geometry-only raised-glyph cases remain unresolved.

No P1 profile v7, no new capture facet, no OCR, no pixel-level visibility/occlusion, no exact text-matrix/CTM recovery, and no arbitrary-affine completeness claim are part of this implementation.
<!-- SOURCE_BLOCK_END id="B0119" -->

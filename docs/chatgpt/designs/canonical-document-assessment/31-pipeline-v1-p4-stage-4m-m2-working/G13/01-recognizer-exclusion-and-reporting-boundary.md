# G13 — recognizer admission exclusion and unsupported-content boundary

**Disposition: EXCLUDED from M2 implementation, acceptance gates and estimates.** This document completes the exclusion contract; it does not authorize OCR, a recognizer, image-to-math reconstruction, provider integration or multimodal fusion.

**Reviewed repository:** balajit/learning_platform, branch feat/dev_canonical_model_impl_p4, HEAD 1bbb10f13cbdb81fd0977a21b9b205f67f481745.

## 1. Binding decision

The owner decision in the shared scope contract is controlling:

- M2 processes native PDF evidence.
- No new OCR provider, recognizer, crop/render pipeline, image-to-math model, provider integration, OCR/native fusion or provider qualification.
- Existing application behavior is preserved.
- Image-only content is not reconstructed or represented as recognized notation.
- Native source observations and provenance remain available.

G13 is therefore a scope-exclusion decision, not a request to implement a recognizer. G14 multimodal fusion is separately excluded. Historical proposals elsewhere that suggest OCR expansion do not override the 2026-12-19 binding scope.

## 2. Actual implementation inspection

The following facts were verified at the reviewed branch head.

### 2.1 A general document OCR path already exists

- src/learning_platform/pipeline/document/detect.py contains the general extraction OCR stage. It identifies textless/void image regions, applies OCR region/resource admission, renders regions and calls an injected provider. When required and no provider is supplied, it constructs TorchRapidOcrProvider.
- src/learning_platform/pipeline/document/ocr_provider.py implements the existing Torch-backed RapidOCR provider and preserves recognized text and optional confidence.
- tests/unit/test_pipeline_document.py contains existing OCR behavior tests, including admission refusal before provider/render, pixel/decoded-byte limits, low-confidence retention and archive round-trip.

This general document-extraction capability is not a V1 mathematical notation recognizer. G13 does not authorize removing, replacing, broadening or newly integrating it.

### 2.2 V1 notation evidence is native-source-oriented

- notation_evidence.py::SpatialObservationKind includes native text, drawing and image observation kinds (image_occurrence, image_resource); it has no OCR observation kind.
- The spatial-map builder retains image/drawing observations as separate source evidence. It does not turn their pixels or vector paths into text characters.
- notation_candidates.py::build_notation_candidate_set selects observations where kind == text_character and text is present, then requires canonical owner attribution and exact source identity/order.
- Consequently, OCR spans produced by the general document pipeline are not, in the inspected V1 notation path, promoted to notation tokens. Image occurrences and drawings are not notation tokens either.

This separation is correct for the binding native-PDF scope. Do not add an implicit OCR-to-token bridge.

### 2.3 Existing notation outcomes do not prove image-only reporting

NotationArtifactStatus already includes unsupported, unavailable and excluded_by_scope. NotationArtifact also has diagnostics and source references.

However, notation_reconstruction.py currently creates artifacts by iterating candidate_set.candidates; _make_artifact receives a text candidate and its token scope. A page with image occurrences but no native text candidate does not thereby produce a notation artifact. The mere presence of the status enum does not prove that image-only mathematical content is emitted as an explicit unsupported notation artifact.

The current evidence supports these precise statements:
- Image/drawing source observations can be retained in the spatial evidence model.
- Native text candidates can receive notation artifacts and explicit notation outcomes.
- The inspected V1 notation path does not independently classify an arbitrary image occurrence as mathematical.
- No verified path currently guarantees a notation-specific unsupported artifact for every image-only equation.

Do not report the last capability as implemented.

## 3. Correct reporting boundary — do not infer math from an image

An image occurrence is evidence that an image is present, not evidence that it contains an equation. It may be a photograph, chart, diagram, decorative object, scanned page, or mathematical content. With the recognizer excluded, V1 cannot distinguish these by image pixels.

Use the following reporting rules:

1. **Image present, mathematical role unknown:** preserve the image occurrence/resource references and report that image content is not assessed by V1 notation recognition. Do not label it an equation or claim “image-only math detected.”
2. **Mathematical region independently established by existing authoritative context:** if an existing source/owner contract already identifies the region as equation-bearing, report its notation outcome as unsupported/unavailable for this scope, with the exact source references and reason that image recognition is excluded. Do not create tokens, glyph identities, grammar roots, semantic interpretations or a successful projection.
3. **Native text and image coexist:** parse only the eligible native text characters. Keep image observations separate. Do not use the image to fill a missing glyph, infer a marker, complete a token sequence or resolve a grammar alternative.
4. **OCR text exists in the general extraction pipeline:** it remains OCR-origin evidence under that pipeline's existing provenance. It is not silently relabeled native text and is not admitted to V1 notation tokens under this contract.
5. **No evidence of image content:** do not emit an image-only diagnostic merely because notation parsing found no candidate. Absence of a notation candidate is not proof of an image or of mathematical content.

The owner-level phrase “report unsupported image-only content” must be read as a non-success reporting requirement, not as permission to infer that every image contains mathematics. If the existing upstream owner context cannot identify the image as a mathematical region, the honest report is “image content present; mathematical content not assessed,” not “unsupported equation.”

## 4. Explicit exclusions

The following are not M2 work and must not appear as required implementation tasks, acceptance gates, estimates or implied dependencies:

- New OCR provider or recognizer.
- New OCR adapter or V1 notation OCR input type.
- Raster crop, page/region rendering or image preprocessing for notation.
- Vector-to-glyph recognition or custom-font glyph inference beyond the existing native evidence contracts.
- Image-to-LaTeX, image-to-MathML or image-to-expression reconstruction.
- OCR confidence calibration for mathematical symbols.
- OCR/native overlap reconciliation for notation.
- Multimodal model, vision model, provider routing or fusion.
- Training data, recognizer benchmark, model download/weights, provider qualification or new runtime dependency.
- Fallback that fabricates native text tokens from OCR output, nearby captions, expected formula structure or semantic plausibility.

Do not delete or disable the existing general extraction OCR path as a side effect. G13 is an exclusion from V1 notation admission, not a migration of the general document OCR subsystem.

## 5. Allowed behavior within M2

The following remain in scope because they do not recognize image content:

- Preserve native image occurrence/resource and drawing observations with their existing archive identity and geometry.
- Preserve text-layer observations and their exact native provenance independently.
- Keep OCR-origin data distinct from native text wherever the general extraction pipeline already records it.
- Preserve an explicit non-success/unavailable/unsupported status when an independently established mathematical region cannot be reconstructed from admitted native evidence.
- Keep source viewing and source navigation available through the existing capture/archive contracts.
- Continue native-text notation work through G01–G12 and the existing grammar/geometry pipeline.

No new public model or parallel notation pipeline is required by this exclusion contract.

## 6. Worked cases and counterexamples

### Case A — scanned page represented by one image occurrence

Observed evidence: one image occurrence with a source locator and bounds; no native text characters.

Correct result:
- retain the image occurrence in source evidence;
- do not create notation tokens or grammar roots;
- do not create a recognized notation artifact;
- report image content as not assessed by V1 notation if the existing page/owner reporting surface exposes that state.

Incorrect result: classify the image as an equation merely because the page has no text, or claim an unsupported mathematical equation without independent evidence that it is mathematical.

### Case B — equation owner is independently known, but its content is rasterized

Observed evidence: an existing authoritative source context identifies an equation-bearing region; the region's content is available only as an image occurrence.

Correct result: preserve the exact image/source references and return a non-success unsupported/unavailable notation disposition for that already identified region. No OCR, crop or token synthesis occurs.

Incorrect result: infer x² + 1 from a nearby caption, expected lesson topic or visual guess.

### Case C — native expression adjacent to a diagram

Observed evidence: native text tokens F = ma and a nearby image occurrence containing a free-body diagram.

Correct result: parse the native tokens under the existing grammar and preserve the image occurrence independently. Do not merge diagram arrows/labels into the expression without separately admitted native source evidence and approved geometry-role contracts.

Incorrect result: use OCR from the diagram to add a force label to the native equation.

### Case D — generic extraction OCR returns text

Observed evidence: general document extraction emits an OCR-origin span for an image region.

Correct result: preserve its OCR provenance in the general extraction evidence. V1 notation does not consume it as a native text_character token under the current source contract.

Incorrect result: copy the OCR string into the native notation token stream or drop the OCR provenance.

### Case E — native notation candidate absent

Observed evidence: no eligible native text candidate; no independently identified equation region; image presence is unknown or absent.

Correct result: no notation artifact is required solely because candidate discovery returned zero. Do not invent an unsupported equation diagnostic.

Incorrect result: equate “no parse candidate” with “scanned mathematical content.”

## 7. Scope and dependency interpretation

G13 has no implementation dependency edge to G01–G12 or G15–G16. The source's cross-gap list is explicitly non-directional role allocation, not a dependency graph.

G13 does not block native notation implementation. It constrains the allowed inputs and claims:
- G01/G02/G03/G05/G07 preserve native evidence and provenance.
- G06/G08/G09/G10/G11/G12 operate on eligible native evidence and typed hypotheses.
- G15 may expose only supported native notation artifacts and honest non-success states.
- G16 qualifies the in-scope native path; it does not qualify OCR or image recognition.

Do not add a “future OCR milestone” to the M2 plan. Any future change to this exclusion requires a new explicit owner scope decision and a separately scoped design; it is not implied by G13.

## 8. Final disposition

**G13 is complete as an exclusion contract.** No recognizer admission is authorized. Existing general extraction OCR remains unchanged and separate from V1 notation. Native image/drawing observations remain source evidence, never synthesized text. The V1 notation path does not currently prove a notation-specific unsupported artifact for every image-only equation; image presence alone cannot establish mathematical content. Reporting must be honest about that boundary.

This document changes design documentation only. No application source, test or provider files are changed. No tests or OCR/provider qualification are required or run for excluded G13 work.

# G13 — adversarial review and exclusion acceptance

**Review target:** G13 recognizer admission exclusion and unsupported-content boundary.  
**Repository baseline:** feat/dev_canonical_model_impl_p4 at 1bbb10f13cbdb81fd0977a21b9b205f67f481745.  
**Disposition:** excluded from M2 implementation, acceptance gates and estimates. This review validates the exclusion and reporting semantics; it does not define an OCR implementation.

## 1. Adversarial findings

| Attack | Failure mode | Required disposition |
|---|---|---|
| Treat all images as mathematical | Photographs, charts, diagrams and decoration become false unsupported equations | Image occurrence alone is not math evidence |
| Treat no text as proof of a scan | Blank, vector-only, hidden or unsupported content is misclassified | No candidate is not proof of image-only math |
| Feed general OCR into notation tokens | OCR text is relabeled as native source and loses provenance | No OCR-to-native token bridge |
| Delete existing OCR to satisfy G13 | Unrelated general document extraction regresses | Preserve existing OCR subsystem unchanged |
| Add a new OCR adapter under a different name | Scope exclusion is bypassed semantically | No provider, adapter, render/crop or recognizer work |
| Infer formula from caption/context | Source tokens and glyph identities are fabricated | No semantic or contextual reconstruction of image pixels |
| Use image overlap to fill missing token | Geometry is promoted to lexical evidence | Keep image/drawing observations separate |
| Claim unsupported status enum solves reporting | No artifact is created when there is no text candidate | Do not claim current image-only math reporting is implemented |
| Label every image-only region unsupported math | Mathematical role is not established | Use “image content present; mathematical content not assessed” absent authoritative math context |
| Treat OCR confidence as notation confidence | Generic recognizer confidence does not qualify math structure | OCR confidence is outside V1 notation adjudication |
| Make G13 a prerequisite for G12/G15 | Excluded capability blocks native path | No directional dependency; retain native work independently |
| Add OCR tests as M2 exit gates | Reintroduces excluded acceptance work | No G13 implementation/qualification gate |

## 2. Verified source contracts

| Evidence | Verified fact | Consequence |
|---|---|---|
| detect.py | Existing general OCR stage can construct/use a provider for textless image regions | Do not mistake it for V1 notation integration |
| ocr_provider.py | Existing Torch RapidOCR provider remains present | Preserve it; no new provider |
| test_pipeline_document.py | Existing OCR admission, resource and confidence tests exist | No new OCR test suite is part of G13 |
| notation_evidence.py | Spatial observations distinguish native text, drawing and image occurrences/resources; no OCR kind | Keep evidence families distinct |
| notation_candidates.py | Candidate builder admits attributed text_character observations | Native text only |
| notation_reconstruction.py | Artifacts are constructed from candidate_set.candidates | Zero text candidates do not automatically create image-only notation artifacts |
| models/v1/notation.py | Status enum has unsupported/unavailable/excluded_by_scope; artifact diagnostics exist | Reusable statuses exist, but do not prove an image-only path |
| Baseline §8.3 | G13 is excluded and says image-only math is reported unsupported | Wording must not be interpreted as verified current runtime behavior |

## 3. Boundary examples

| Input evidence | Allowed V1 statement | Prohibited statement |
|---|---|---|
| Image only; math role unknown | Image content present; not assessed by notation recognizer | Unsupported equation detected |
| Image only; authoritative equation owner exists | Identified equation region unsupported/unavailable in this scope | Reconstructed expression |
| Native text plus nearby image | Native text parsed; image retained separately | Image supplies missing glyphs |
| OCR-origin text from general extraction | OCR-origin evidence exists outside notation token admission | Native notation token recognized |
| No text candidate and no image evidence | No notation candidate established | Scanned math page |

## 4. Acceptance / scope conformance matrix

These are exclusion-conformance statements, not new implementation acceptance gates.

| ID | Criterion | Evidence | Disposition |
|---|---|---|---|
| G13-S01 | No new OCR provider or recognizer is authorized | Binding scope decision | Satisfied by design |
| G13-S02 | No notation crop/render pipeline is authorized | Binding scope decision | Satisfied by design |
| G13-S03 | No OCR/native fusion is authorized | Binding scope decision; G14 separately excluded | Satisfied by design |
| G13-S04 | Existing general extraction OCR remains unchanged | Existing detect.py, ocr_provider.py | Preservation requirement |
| G13-S05 | V1 notation tokens remain native attributed text characters | Candidate builder implementation | Existing contract |
| G13-S06 | Image/drawing observations remain separate from text tokens | Spatial observation model/builder | Existing contract |
| G13-S07 | Image presence alone never establishes mathematical content | Evidence-role analysis | Binding reporting rule |
| G13-S08 | Independently identified image-only math is never claimed reconstructed | Owner scope and notation outcome vocabulary | Binding reporting rule |
| G13-S09 | No OCR text is silently relabeled native | Separate provenance/input contracts | Binding reporting rule |
| G13-S10 | Current runtime is not claimed to emit a notation artifact for every image-only equation | Candidate-driven artifact construction | Verified limitation |
| G13-S11 | G13 does not become a prerequisite for native G01–G12/G15 work | Non-directional cross-gap contract | Satisfied by design |
| G13-S12 | No OCR/provider qualification is added to M2 | Binding scope decision | Satisfied by design |

## 5. Final adversarial disposition

The exclusion is coherent only if two boundaries remain explicit:

1. Existing general extraction OCR is preserved but is not a V1 notation recognizer or notation-token source.
2. An image occurrence is not proof of mathematical content. Where a mathematical region is independently established, report non-success without reconstruction; otherwise report only that image content was not assessed by notation recognition.

The baseline status-matrix shorthand “image-only math is reported unsupported” is a policy expectation, not a verified guarantee of the current V1 notation runtime. The inspected candidate-driven artifact path does not produce an artifact for a page with zero text candidates. This discrepancy is recorded rather than concealed or “fixed” by authorizing an out-of-scope recognizer.

**Final status: G13 design-complete as an exclusion contract; no implementation or qualification is authorized.** No application source or test files changed; no tests were run.

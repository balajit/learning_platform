# PDF Extraction Foundation

## Scope

The queued v3 document runner is the authoritative PDF path. It captures immutable PyMuPDF evidence, passes cached native inputs through the existing segment/detect/resolve/verify stages, assembles canonical learning content, and retains the extraction archive separately from semantic nodes.

## Evidence Layers

The foundation has five durable boundaries:

1. Native PyMuPDF page/document capture.
2. Immutable extraction archive and manifest.
3. Normalized `PageLayout` with source span references.
4. Canonical `DocumentNode` projection with compact source references.
5. Learning-content projection and downstream persistence.

Raw characters, native blocks, words, images, image occurrences, drawings, tables, links, annotations, widgets, document declarations, geometry, OCR outcomes, and transformation records remain in extraction evidence. Canonical nodes receive references, not a copy of every native object.

## Resilience

Capture records typed `ExtractionFailure` values with stage, code, page, element reference, message, and recoverability. The project pipeline error taxonomy includes `SOURCE_INVALID`, `SOURCE_ENCRYPTED`, `PAGE_READ_FAILED`, `TEXT_EXTRACTION_FAILED`, `IMAGE_EXTRACTION_FAILED`, `DRAWING_EXTRACTION_FAILED`, `TABLE_EXTRACTION_FAILED`, `OCR_FAILED`, `NORMALIZATION_FAILED`, `NODE_VALIDATION_FAILED`, `ASSET_PERSISTENCE_FAILED`, `SERIALIZATION_FAILED`, and `RESOURCE_LIMIT_EXCEEDED`.

Invalid canonical node records are retained in validation-failure evidence with their original emitted record and page before valid nodes continue through assembly. Completeness certification consumes these failures and prevents a fully complete status.

## Qualification Status

Implemented and tested: source fidelity, typed native inventory, geometry, archive/manifest, canonical binding, OCR reconciliation, independent completeness reports, deterministic archive serialization, invalid-node preservation, and existing pipeline compatibility. Performance benchmarks, full real-PDF battery qualification, and exhaustive resource-limit enforcement remain separately tracked evidence items; they are not claimed by unit-test results alone.

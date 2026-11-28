# PDF Extraction Data Contract

## Identity

- Documents use the existing stable document identity.
- Pages use document ID, one-based page number, and deterministic extraction ID.
- Source references use document, page, element type, native position, and extraction ID.
- Transformations use deterministic content-derived IDs.
- Binary assets use `sha256:<digest>` identities and `assets/<sha256>` paths.

## Serialization

The archive contains canonical `manifest.json`, canonical `evidence.json`, and content-addressed binary sidecars. Image payloads are not retained as uncontrolled base64 in the archived evidence. Archive load verifies evidence digest, asset digest, asset size, asset identity, and archive-relative path safety.

## Statuses

Extraction completeness and learning projection completeness are separate. Extraction statuses are `complete`, `complete_with_warnings`, `partial`, and `failed`. Page and facet coverage separately use observed, absent, partial, unsupported, and failed. OCR records provider status and an explicit reconciliation decision.

## Failure Records

`ExtractionFailure` records typed error code, stage, message, page, source element reference, and recoverability. A failure is not represented as a successful empty collection without an accompanying coverage or failure record.

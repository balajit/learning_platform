# PDF Extraction Verification

## Independent Reconciliation

Completeness verification consumes native census observations from `verification.census`, immutable extraction evidence, normalized layouts, canonical nodes, OCR outcomes, and archive assets. It does not call the extractor to recreate missing evidence.

## Invariants

- Every expected page has evidence or a failure/disposition.
- Failed native facets remain typed failures.
- Derived semantic nodes must have source references when source-backed.
- Out-of-range or invalid nodes remain unresolved/failure evidence.
- OCR/native overlap is represented by explicit decisions.
- Every archive asset is digest-verified.
- Transformation records remain part of the serialized evidence digest.
- Missing pages, failed facets, unresolved provenance, invalid nodes, and asset mismatches fail closed to partial or failed status.

## Reports

`CompletenessReport` contains native, archived, normalized, and semantic inventories; page reports; OCR and provenance coverage; asset integrity; failed/unresolved/excluded records; and invariant findings. A stable report ID and compact summary are attached to canonical extraction metadata.

## Limitations

Existing page-level harness checks remain the authoritative layout/reconstruction checks. OCR model availability is environment-dependent. Performance and full corpus qualification require separate benchmark and fixture runs; no completeness report should be interpreted as a performance claim.

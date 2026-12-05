# Gate 2 — Native PDF adapter

Use PyMuPDF only inside `adapters/pdf/`. Preserve immutable native evidence and provider metadata.
The generic core must not know about `fitz`, blocks, spans, bboxes, pixmaps, or PDF object numbers.

Integration boundary to existing implementation:
- Reuse or bridge `DocumentExtraction`, `PageExtraction`, `SourceReference`, `ExtractionCoverage`,
  `ExtractionFailure`, archive, and effective-configuration contracts.
- Do not duplicate native capture or perform a second extraction pass.
- Existing `capture -> segment -> detect -> resolve -> verify -> emit` behavior remains authoritative
  until explicit parity approval.
- Keep PDF geometry coordinate systems and provenance explicit.
- Keep native PDF processing OCR-free. OCR is a separate deferred capability/gate.
- Preserve owner-approved PyMuPDF provider-materialization limitation; application-level partitioning
  must be non-destructive.

Do not claim certification merely because PyMuPDF returned objects or zero findings.

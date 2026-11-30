# PDF Extraction Integrity — Gate F Adversarial Review

**Starting commit:** `d409985e0dcfdfc8ee8ee38d43fc1bd2175d5190`
**Branch:** `feat/pdf-extraction-integrity-post-implementation`
**Review scope:** F1–F7 residual post-Gate-E findings

## Lifecycle disposition

The production native PDF path is:

```text
run_pipeline
  -> _process_unit_pages
     -> capture_page
     -> segment_page
     -> detect_page(ocr=None)
     -> resolve_page
     -> verify_layout
  -> attach_book
     -> archive binding
     -> source flow
     -> completeness/certification
     -> canonical document/book persistence
```

The native runner does not provide an OCR provider to `detect_page`; OCR-capable direct calls remain separate helper/test paths and downstream pagewise enrichment paths. Native PDF processing therefore does not synchronously depend on OCR availability or success. Gate F preserves this boundary and does not integrate OCR into native completion.

## Finding dispositions

| Finding | Disposition | Evidence |
|---|---|---|
| F1 native census empty/incomplete accounting | FIXED | Empty nonzero-page census, missing-page, zero-page, and complete explicit-page tests |
| F2 table failure disguised as geometry inference | FIXED | Provider exception and successful empty/geometry-inferred table tests; completeness distinction |
| F3 heuristic recovery certification semantics | FIXED | Heuristic mapping status now remains unresolved/non-certified through completeness |
| F4 resource admission before expensive materialization | VERIFIED WITH OWNER-APPROVED EXCEPTION | OCR/image/table application boundaries and spatial partitioning are implemented; provider-owned text/drawing/image/table materialization remains an accepted PyMuPDF platform limitation |
| F5 source-flow referential integrity | FIXED | Target existence, assignment-ID uniqueness, scope, duplicate, foreign, and archive-flow tests |
| F6 deferred OCR boundary and identity safety | VERIFIED / NO NATIVE LEAK | Runner OCR absence test; duplicate OCR bbox discriminator test; no OCR integration into native completion |
| F7 effective configuration identity | VERIFIED / BOUNDED | Gate D effective configuration and manifest identity tests; deferred OCR model artifact digest is not required for native completion |

## Owner-approved exception

The owner approved accepting PyMuPDF provider materialization as a platform limitation for F4. The platform must preserve all source evidence, partition downstream drawing work spatially, avoid destructive derived-table content-size refusals, and document that provider-internal allocation cannot be bounded through the installed API.

## Residual risk

F4 is not fully closed because PyMuPDF APIs materialize some text/drawing collections before wrapper-level counts can be enforced. Gate F does not claim control over provider-internal allocation that the API does not expose. The application-controlled boundaries are strengthened where technically enforceable and retained as explicit configuration/evidence limitations.

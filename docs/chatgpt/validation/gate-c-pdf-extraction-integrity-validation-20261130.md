# Gate C — PDF Extraction Integrity Validation

**Date:** 2026-11-30
**Branch:** `feat/pdf-extraction-integrity-post-implementation`
**Gate:** C — resource safety and archive lifecycle
**Authorized findings:** PIR-09 and PIR-10

## 1. Scope and closure decision

Gate C was explicitly authorized after Gate B approval. This gate covered application-controlled resource boundaries, OCR admission before rendering, provider-boundary evidence, and durable archive/completeness persistence when canonical unit assembly produces no nodes. Gates D–E were excluded and were not started.

**Closure decision: VERIFIED and owner-approved for the authorized Gate C exit condition.** Declared limits produce structured non-success refusals at the earliest application-controlled boundary demonstrated here, and zero-node processing persists a durable document/archive/completeness outcome while preserving the existing `attach_book()` return contract.

## 2. Completion inventory

| ID | Requirement | Provenance | Status | Evidence |
|---|---|---|---|---|
| C-01 | Preserve max-pages per-part behavior and structured refusal | ORIGINAL_REQUIREMENT / PIR-09 | VERIFIED | Resource-limit population and existing per-part tests |
| C-02 | Enforce text/image/drawing/table limits with structured evidence | ORIGINAL_REQUIREMENT / PIR-09 | VERIFIED for exercised provider scope | Capture resource-limit tests, including drawing and table-cell limits |
| C-03 | Refuse OCR pixel/decoded-byte overages before rendering/provider invocation | ORIGINAL_REQUIREMENT / PIR-09 | VERIFIED | OCR spy/allocation tests for `max_ocr_pixels` and `max_ocr_bytes` |
| C-04 | Preserve provider-internal materialization boundary honestly | ORIGINAL_REQUIREMENT / PIR-09 | VERIFIED as bounded scope | Table/provider diagnostics retain `provider_internal_materialization`; no unqualified pre-provider claim is made |
| C-05 | Persist durable terminal outcome when all nodes are invalid/absent | ORIGINAL_REQUIREMENT / PIR-10 | VERIFIED | Production `attach_book()` zero-node test, archive binding, completeness report, document persistence |
| C-06 | Preserve caller-visible integer contract for zero-node attach | EXISTING_DECISION / PIR-10 | VERIFIED | Zero-node attach returns `0`; valid document/book attach remains `1` |
| C-07 | Complete Gate C qualification population | DERIVED_REQUIREMENT | VERIFIED | `gate_c_full_current.txt`; 1,813 passed, 9 skipped, 14 warnings, 0 failed |

## 3. Implemented behavior

### PIR-09 — Resource admission

- Added `max_ocr_pixels` and `max_ocr_bytes` limits.
- OCR crop dimensions and estimated decoded bytes are checked before `page.get_pixmap()` and provider invocation.
- Refusals produce unresolved OCR outcomes and structured `RESOURCE_LIMIT_EXCEEDED` failures.
- Existing text, image, drawing, table-cell, table reconstruction, and per-part page limits remain covered.
- Provider-internal PyMuPDF materialization remains explicitly bounded and documented rather than misrepresented as application-controlled pre-admission.

### PIR-10 — Zero-node archive lifecycle

- `attach_book()` no longer returns before archive binding and completeness persistence when canonical node assembly returns no valid nodes.
- Invalid/all-absent projections persist a canonical document with extraction/completeness metadata and commit the durable outcome.
- The existing caller contract is preserved: zero-node attach returns `0`; successful book assembly returns `1`.
- No duplicate PDF capture was introduced.

## 4. Qualification evidence

### Focused Gate C population

```text
pytest -o addopts='' -q tests/unit/test_extraction_resource_limits.py tests/unit/test_pipeline_document.py tests/unit/test_document_extraction.py tests/unit/test_completeness.py tests/unit/test_table_topology.py
```

Result: **253 passed, 1 skipped, 6 warnings**.

### Complete population

```text
DATABASE_URL=postgresql+asyncpg://postgres_user:<local-test-password>@localhost:5433/learning_platform_testing pytest -o addopts='' -q
```

Result: **1,813 passed, 9 skipped, 14 warnings, 0 failed** in **312.30 seconds**.
Summary output: `verification/fixtures/phase4/pir0_20261129/gate_c_full_current.txt`
SHA-256: `08444ed88a8b55a6e2cdc68f1fc31b2340bad254ba407b85e9aec329eb1e67c0`

## 5. Boundaries and next gate

- Provider-internal materialization limits remain explicitly bounded; Gate C does not claim control over PyMuPDF/provider allocation before provider calls.
- Effective configuration/reproducibility and supported-PDF scope remain Gate D responsibilities.
- Final qualification equivalence remains Gate E responsibility.
- Owner approved Gate C and authorized Gate D on 2026-11-30. Gate D work may proceed within its plan; Gate E remains unauthorized.
- No commit or push was performed.

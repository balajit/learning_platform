# B4 Resource Source Integrity — Task 2C Reader Inventory and Reachability

**Status:** Implementation committed; validation pending  
**Branch:** `feat/learning_resource_design`  
**Inspected baseline:** `6f97ca1f0e704e972b1a530230a640d5adc05ba8`  
**Scope:** Resource-owned `run_pipeline()` source readers only. This document does not qualify the full B4 orchestration workstream.

## Objective

For a receipt-backed Resource processing attempt, every downstream reader of the source PDF must consume the exact private execution copy whose bytes were copied and SHA-256 verified against the upload receipt. The logical canonical source path remains the durable document identity and is not a downstream content-read path.

Task 2C replaces a brittle source-text assertion with runtime evidence:
- Observe all named-path `pymupdf.open(...)` calls during the real database-backed Resource integration run.
- Observe Python-level PDF reads, allowing the logical source exactly once for verified-copy creation and requiring any later PDF read to use the private execution copy.
- Install fail-on-call guards for `deep_capture_unit` and the legacy `scan_unit_pages` / `_extract_unit_nodes` readers.
- Assert the guards were not invoked.

## Resource `run_pipeline()` reader inventory

| Reader / operation | Reachability from Resource `run_pipeline()` | Source path contract |
|---|---|---|
| `runner._create_verified_execution_copy` | Direct, before prescan | Reads the logical canonical source once; hashes and writes the same chunks to the private execution copy. This is the only permitted content read from the logical path. |
| `pagewise.worker.prescan_and_plan` → `_to_thread_plan` → `stages.division.plan_from_document` → `prescan` | Direct prescan call and static delegation chain | `prescan` opens its supplied path with PyMuPDF; caller supplies the verified execution copy. |
| `runner._process_unit_pages` document outline | Direct | Opens the supplied path for the PDF TOC; caller supplies the verified execution copy. |
| `runner.measure_document_units` | Direct helper call from `_process_unit_pages` | Opens the supplied path with PyMuPDF; caller supplies the verified execution copy. |
| `runner._process_unit_pages.one` page capture | Direct per-page worker | Opens the supplied path with PyMuPDF and passes the opened page to `capture_page`; caller supplies the verified execution copy. |
| `pipeline.document.extraction.capture_page` | Called with an already-open page | Uses the supplied page object; it does not reopen a source path. |
| `structure._archive_binding` page-count read | Direct from Resource attachment | In strict Resource mode, `read_path` is exactly `source_read_path`; PyMuPDF opens that path. |
| `structure._source_digest` | Direct from `_archive_binding` | Uses `Path.open("rb")` on `read_path`; strict Resource mode sets it to the verified execution copy. |
| `structure._archive_binding` document capture | Direct from Resource attachment | Opens `read_path` with PyMuPDF and passes the opened document to `capture_document`; strict Resource mode uses the verified execution copy. |
| Native census in `structure._attach_pagewise_document` | Direct from Resource attachment | `extraction_path` is `source_read_path` for Resource-owned work; PyMuPDF opens that path. |
| Figure persistence in `structure._stage_pagewise_run` → `images.persist_figure_images` | Direct from Resource attachment | Resource caller passes `image_path=source_read_path`; the figure reader opens that path and renders from its page objects. |
| `images.render_figure_png` | Called with an already-open page | Renders from the supplied page object; it does not reopen a source path. |

### Readers deliberately outside this Resource runner path

| Reader | Why excluded | Evidence installed |
|---|---|---|
| `pagewise.deep_capture.deep_capture_unit` → `_run_batch` | Separate optional/legacy deep-capture workflow; the Resource `_run_pipeline_impl` path does not call it. Its batch helper opens the path it is given and creates a temporary batch PDF, so it must not be accidentally entered with an unverified logical path. | Integration test replaces both `deep_capture_unit` and its `_run_batch` reader with fail-on-call spies and asserts zero calls. |
| `pagewise.worker.scan_unit_pages` → `_extract_unit_nodes` | Legacy lightweight scan path. The Resource runner uses `_process_unit_pages`, not this scan entry point. | Integration test installs fail-on-call guards for both functions and asserts zero calls. |

These exclusions are scoped to the Resource `run_pipeline()` workflow. They do not assert that the functions have no other callers elsewhere in the application.

## Runtime assertions

The database-backed integration test `tests/unit/test_resource_source_integrity_integration.py` exercises real PyMuPDF prescan, page extraction, Resource attachment, archive/snapshot persistence, native/document capture, and figure-image persistence while replacing the logical source after prescan.

The test now asserts:
1. Every PyMuPDF open that names a filesystem path names only the private execution copy.
2. Python-level reads of PDF files read the logical path exactly once (verified-copy creation), and no Python-level PDF reader opens an unexpected path.
3. Neither `deep_capture_unit` nor its `_run_batch` PDF reader is invoked.
4. Neither legacy `scan_unit_pages` nor `_extract_unit_nodes` is invoked.
5. Existing persisted-content, digest, archive, snapshot, revision, canonical identity, and figure-pixel assertions continue to hold.

The runtime path assertions complement the existing unit-level failure-injection tests in `tests/unit/test_resource_source_integrity.py`. They do not replace the need to execute the tests on the exact branch head.

## Out of scope

- No production-code changes are made by Task 2C unless the new evidence exposes a concrete defect.
- No change to Book processing or legacy callers.
- No redesign or removal of `deep_capture` or `scan_unit_pages`.
- No OCR/parser redesign.
- No B4 retry/status/idempotency/publication qualification.
- No merge, deployment, or production migration.

## Validation record

Pending Luna execution against the exact branch head containing this document and the Task 2C test changes:
- Ruff for the changed tests.
- `tests/unit/test_resource_source_integrity.py`.
- `tests/unit/test_resource_source_integrity_integration.py`.
- Combined source-integrity and extraction suite.
- Focused Resource regression suite and Book/document regression suite.

Record exact HEAD, commands, results, warnings, and working-tree state before marking Task 2C validated.

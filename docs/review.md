# Implementation Mandate: Source-Preserving PyMuPDF Extraction Foundation

**Project:** `learning_platform`\
**Repository:** [https://github.com/balajit/learning_platform](https://github.com/balajit/learning_platform)\
**Implementation owner:** Luna\
**Role:** Principal Engineer, PDF Processing, Document Intelligence and Information Extraction\
**Priority:** High\
**Objective:** Implement a source-preserving, auditable, reproducible PyMuPDF extraction foundation that produces a genuinely canonical representation of PDF documents.

---

# 1. Mission

Implement the architectural improvements identified in the adversarial review of:

`src/learning_platform/pipeline/document/`

The current implementation has sophisticated PDF layout reconstruction capabilities, including:

- Span-level text extraction.
- Geometry-aware segmentation.
- Multi-column reading order.
- Mathematical expression reconstruction.
- Table detection and reconstruction.
- Figure detection.
- OCR integration.
- Content verification.
- Semantic document construction.
- Learning-content node generation.

These capabilities are valuable and must be preserved.

However, the extraction architecture needs to evolve from a primarily layout-oriented extraction pipeline into a source-preserving document extraction system.

The system must preserve what the original PDF contains, independently of how the system subsequently interprets, normalizes, classifies or reconstructs that content.

The implementation must establish a clear separation between:

1. Original PDF source.
2. Native PyMuPDF extraction evidence.
3. Normalized extraction content.
4. Reconstructed document layout.
5. Semantic canonical document.
6. Learning-platform content projection.

**The original extraction evidence must never be destroyed by downstream normalization or semantic interpretation.**

---

# 2. Mandatory engineering principles

These principles are non-negotiable.

## 2.1 Preserve existing behavior

Do not rewrite existing algorithms simply because a new architecture is being introduced.

Preserve:

- `segment.py`
- `detect.py`
- `resolve.py`
- `tables.py`
- `math_helper.py`
- Existing mathematical reconstruction logic.
- Existing reading-order algorithms.
- Existing OCR integration.
- Existing image hydration.
- Existing document assembly contracts.

Modify existing modules only when required by the new extraction architecture.

Do not introduce a parallel implementation of existing functionality.

## 2.2 Verify before changing

Before implementing any finding:

1. Inspect the current source code.
2. Identify the actual implementation and call graph.
3. Determine whether the capability already exists elsewhere.
4. Identify its current consumers.
5. Establish the precise gap.
6. Determine the smallest safe architectural change.
7. Add or update tests.

The previous review findings are hypotheses to validate, not permission to introduce duplicate functionality.

In particular, investigate the existing `pipeline3-verify.md` and its independent PyMuPDF native census before designing another extraction inventory or verification mechanism.

Reuse existing infrastructure where appropriate.

## 2.3 No silent content loss

No extraction, normalization, validation or serialization stage may silently discard source content.

Every exclusion, correction, failed extraction and unsupported element must have an auditable outcome.

## 2.4 No speculative abstractions

Do not introduce interfaces, frameworks, providers or package hierarchies without a demonstrated need.

Prefer a small number of cohesive modules with clear responsibilities.

## 2.5 No compatibility clutter

Do not introduce unnecessary legacy compatibility branches, feature flags or environment-variable-controlled implementations.

This project does not require maintaining compatibility with nonexistent external consumers.

Use explicitly versioned persisted contracts when versioning is necessary.

## 2.6 Security

Treat PDF files as untrusted input.

Account for:

- Malformed PDFs.
- Resource exhaustion.
- Decompression bombs.
- Unexpected embedded files.
- Malicious annotations and links.
- External URI schemes.
- Excessively large images.
- Invalid object references.
- Encrypted documents.

Do not automatically follow external links or execute embedded content.

Do not log document contents, credentials or sensitive extracted information unnecessarily.

---

# 3. Phase 0 — Repository discovery and architectural baseline

Before implementation, conduct a complete inspection.

## 3.1 Inspect the repository

Inspect:

- `src/learning_platform/pipeline/document/`
- `src/learning_platform/pipeline/pagewise/`
- `src/learning_platform/models/document.py`
- All extraction-related tests.
- All document serialization and persistence code.
- OCR provider implementations.
- Table extraction implementations.
- Image extraction and hydration.
- Existing document verification.
- Existing extraction analytics.
- `pyproject.toml` and dependency constraints.
- `docs/plans/pipeline3-verify.md`

Identify every code path that extracts PDF text.

Search for:

- `fitz.open`
- `get_text`
- `get_images`
- `get_image_rects`
- `get_drawings`
- `find_tables`
- `get_links`
- `annots`
- `widgets`
- `get_toc`
- `embfile_names`
- Page geometry access.
- PDF metadata access.

Determine whether multiple extraction implementations are active.

## 3.2 Establish the baseline

Run the existing test suite before making changes.

Record:

- Current commit.
- Python version.
- PyMuPDF version.
- MuPDF version, where available.
- Test count.
- Passed tests.
- Failed tests.
- Skipped tests.
- Existing warnings.
- Current extraction performance.

Identify representative PDF fixtures covering:

- Native text.
- Scanned documents.
- Mixed native and scanned pages.
- Mathematical expressions.
- Tables.
- Figures.
- Multiple columns.
- Rotated pages.
- Unusual fonts.
- Complex page layouts.

## 3.3 Deliverable

Create:

`docs/architecture/pdf-extraction-foundation-baseline.md`

Include:

1. Existing extraction architecture.
2. Actual call graph.
3. Existing source models.
4. Current PyMuPDF API usage.
5. Existing extraction verification.
6. Confirmed gaps.
7. Findings that are already addressed.
8. Proposed implementation sequence.
9. Risks and affected consumers.

Do not start invasive implementation until this baseline is complete.

---

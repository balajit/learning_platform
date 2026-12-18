# M2-03 held-out matrix candidate

**Status: provisional partition only; not a qualified held-out evaluation.**

This matrix keeps source documents/suites atomic and records current P1/P2 binding status separately from semantic adjudication. It deliberately leaves notation family, production, owner context and matched-control group unassigned until independent human/domain adjudication. All 44 cases remain `pending_independent_review`; no canonical owner path is qualified.

| Source group | Cases | Candidate partition | Rationale |
|---|---:|---|---|
| `m0-controlled-suite-v1` | 22 | Development candidate | One controlled M0 suite; seven issue findings and 15 owner-reported working cases are carried as owner status, not semantic gold.
| `generated-equation-suite-v1` | 16 | Validation candidate | Separate generated-equation suite; no case-level human/domain adjudication.
| `imported-latex-source-document-v1` | 6 | Held-out candidate | All six pages come from one TeX source/PDF; keep the entire document in one partition to avoid page leakage.

The M0 owner record reports seven issue cases and 15 working cases; neither constitutes case-level semantic gold. The six imported-LaTeX pages are a single source-document holdout group. This is only one independent held-out document, so it is not enough to claim broad generalization. Additional independently sourced documents/templates are required for a robust held-out qualification.

P1/P2 binding status is a provenance/capture measure, not semantic correctness. `supported`, `partial` and `unresolved` do not indicate whether the notation interpretation is right. The imported pages are linked at page scope; source-to-character correspondence is not inferred.

Do not tune recognizer rules against the held-out group. Finalize the partition only after all 44 cases have human adjudication, matched positive/negative/ambiguous/incomplete controls, source correspondence and canonical owner-path evidence.

The CSV keeps provenance hashes distinct: `source_definition_sha256` identifies the per-case source definition (or the imported TeX source document), `source_suite_sha256` identifies the containing generated suite when available, `rendered_pdf_sha256` identifies the generated/captured PDF, and `source_range` records the imported TeX range. This avoids treating a generated PDF hash as though it were the hash of the JSON or TeX source definition.

Current run #1822–1824 source-binding inventory: the 22 M0 cases comprise 15 supported, 6 partial and 1 unresolved; strict expected-source correspondence is exact for the 17 cases not invalidated by the owner. The 22 equation-suite cases comprise 12 supported and 10 partial; the six imported pages are page-scope partial. Across the full 44-case inventory this is 27 supported, 16 partial and 1 unresolved, but these are provenance/capture dispositions, not semantic acceptance.
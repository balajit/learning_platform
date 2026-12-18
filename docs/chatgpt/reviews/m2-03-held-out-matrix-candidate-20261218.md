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
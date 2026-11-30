# Gate F — Post-Gate Adversarial Remediation

## Authorized scope

Gate F begins from commit `d409985e0dcfdfc8ee8ee38d43fc1bd2175d5190` and addresses residual F1–F7 findings without reopening the verified Gate A–E architecture. OCR remains deferred from native PDF processing.

## Implemented changes

- Native census reconciliation now rejects a successful empty census for nonzero-page documents unless every page is explicitly accounted for; zero-page documents remain valid explicit-empty cases.
- Table provider exceptions remain `extraction_failed`; successful empty/no-text and geometry-inferred states remain distinct.
- Heuristic text recovery is treated as non-certified unresolved provenance rather than native success.
- Image resource count and byte limits avoid unnecessary extraction/encoding at enforceable boundaries; table cell dimensions are checked before `table.extract()` where declared dimensions permit it.
- Source-flow validation now checks assignment-ID uniqueness, document scope, and optional target existence.
- OCR region identities include a deterministic region discriminator in addition to bbox identity; the native runner continues to pass `ocr=None`.
- Existing Gate D effective configuration remains the native reproducibility contract; deferred OCR model artifacts are not required for native PDF completion.

## Owner-directed F4 correction

Resource protection must preserve student-usable parsing. A drawing-count overage is not a content-loss refusal: the page is partitioned into deterministic spatial subpages with original page identity and region lineage preserved. Document-level partitioning remains bounded by the existing part/page orchestration contract.

Derived-table content-size limits (`max_table_cells`, `max_table_rows`, and `max_table_columns`) are not refusal limits. Derived tables may be large; algorithmic watchdogs such as reconstruction iterations and pairwise comparisons remain, but their exhaustion must produce explicit degraded/unresolved outcomes rather than silently dropping table content.

Gate F implements the application-level portion of this policy through `PageSpatialPartition` records and removal of derived-table content-size refusal checks. Provider-level drawing enumeration remains an explicit limitation because the installed PyMuPDF API exposes no clipped/budgeted `get_drawings()` call.

Gate F implements the application-level portion of this policy through `PageSpatialPartition` records and removal of derived-table content-size refusal checks. Provider-level drawing enumeration remains an explicit limitation because the installed PyMuPDF API exposes no clipped/budgeted `get_drawings()` call.

## Acceptance criteria

Focused Gate F tests cover census, table, heuristic, resource, source-flow, archive, and OCR-boundary mutations. The full current working-tree population is green, but exact-commit closure remains pending a separately authorized Gate F commit.

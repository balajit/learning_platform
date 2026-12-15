# Controlled notation PDF fixtures

`controlled_suite.json` is the versioned generator input (schema 1.0). It describes PDF construction only: page geometry/rotation, positioned text and glyphs, drawing primitives, image placement, text boxes, table-like linework, overlap, clipping, affine transforms and overflow.

`expected_results.json` is a separately authored notation-outcome oracle. `expected_source_evidence.json.gz` is a separate P1/P2 evidence baseline authored only after actual generated observations were captured and reviewed; the integration test compares exact P2 identities, archive/index digests, evidence locations and nested locators against it. Neither oracle is read by the generator. It records notation family, canonical owner context, expected recognition/abstention outcome, paired-control identity and source-evidence selectors. The generator does not read it, and it is not copied into PDF metadata or the generation manifest. The integration test loads it only after the normal V1 admission, P1 capture, archive reload, P2 indexing and baseline mapper projection have run.

The expected source-evidence selectors intentionally do **not** contain P1/P2 IDs guessed from generator element IDs. The integration test resolves each selector against the actual `PageSpatialMap`, asserts its P2 identity key and exact archived locator exist in the current source index, and writes a `source_evidence_ledger.json` under pytest's temporary directory. That ledger is the artifact Luna should inspect when validating generated observations. If a future golden case needs fixed P2 identities, author them only after inspecting this generated ledger from the actual run.

## Current suite coverage

The suite contains a mixed-layout capture smoke case and paired/differential notation cases for:
- a simple fraction, competing fraction bars and an underline negative control;
- a raised script and a prose footnote-marker ambiguity;
- inline paragraph, worked list-item and table-cell owner contexts;
- arithmetic precedence, radical notation, quantity/unit and chemical-reaction text;
- a bracketed matrix ambiguity;
- centered ordinary prose versus a centered display equation;
- subtraction versus fraction-bar controls and nested delimiters;
- limit notation with a lowered condition;
- vector-arrow versus diagram-arrow ambiguity and a checkmark negative control; and
- chemical charge scripts versus prose footnote markers.

The expected notation outcomes are future Stage 4_M oracles. The current integration test qualifies PDF generation, P1/P2 observation preservation, source locator resolution and baseline mapping only. It does not claim mathematical recognition or owner-composition qualification.

`PdfSuite.model_json_schema()` is the machine-readable generator schema source; use `--schema-output` to emit a JSON Schema file whenever a consumer needs one.

Run from the repository root:

```bash
uv run python scripts/generate_notation_test_pdfs.py \
  --input tests/fixtures/notation_pdf_generator/controlled_suite.json \
  --output-dir /tmp/notation-pdfs \
  --schema-output /tmp/notation-pdf-suite.schema.json
```

The generator uses the already-declared PyMuPDF dependency. It records runtime versions, input digest, font-file digests, generated PDF digests and per-element rendering outcomes in `generation_manifest.json`. It refuses to overwrite outputs unless `--overwrite` is supplied. Byte reproducibility is scoped to identical input and runtime versions.

The slow integration smoke test also sends the committed AP Physics review PDF through V1 admission, capture, indexing and mapper projection. It is a real-source robustness check, not an independently annotated notation-accuracy oracle.


## M1-C canonical projection gate

The integration test `test_m1c_generator_input_is_checked_against_canonical_document_and_projection_gaps`
uses a schema 1.1 generator input containing nested clipping and transparency
scopes, then sends the generated PDF through normal admission, P1 capture,
archive reload, P2 indexing and canonical mapping.

The gate compares input page geometry/rotation and capture provenance with the
resulting `CanonicalDocument`. It also verifies that observed drawing-context
source records receive an explicit `unsupported_by_mapping_contract`
disposition and no canonical target. This is intentional: the current mapper
does not project drawing contexts into canonical nodes. A successful run
therefore qualifies page-level canonical invariants and verifies honest
accounting of the unsupported paint scopes; it does **not** qualify clip,
transparency, or drawing-semantic preservation in the canonical document.

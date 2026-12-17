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


## Incremental canonical specialization fixtures

`m1c_text_flow_suite.json` is the first specialization-specific input suite.
It describes four independent paragraph text boxes arranged in two columns.
`tests/unit/pipeline/v1/specialists/test_text_flow_e2e.py` generates the PDF
from that input, sends it through admission, P1 capture, archive reload, P2
indexing and the text-flow specialist, then compares the intended paragraph
text and column geometry with the resulting `CanonicalDocument`.

This is intentionally limited to paragraph/text-flow behavior that already
exists. It checks paragraph count, source text preservation, source inventory
consumption, and the spatial separation of the two columns. The generated PDF
is created in the test's temporary directory from the committed suite input;
the generator itself does not run inside the quality assertions.

Lists, tables, equations inside table cells, and mixed-content tables are
separate future specialization increments. They should receive controlled
suite cases and canonical assertions when their corresponding composition
paths are ready, rather than being represented now by assertions that merely
expect unsupported output.


## Source-derived recognition-oracle records

`scripts/build_notation_source_oracle.py` transforms the authoritative generation inputs for both controlled PDF corpora into a versioned source oracle:

- all 22 cases in `controlled_suite.json`, retaining each complete source element definition;
- all 22 cases in `generated_equation_suite.json`, retaining the structured source elements and the six exact LaTeX source blocks from `equation_corpus.tex`;
- stable token identities, half-open Unicode-codepoint source ranges, and lossless delimiter/grouping trees;
- the existing independent expected-outcome metadata where available; and
- explicit P1/P2 binding states, populated only from the actual captured archive and source-observation index.

The integration tests export source-addressed artifacts for both corpora. Each P2 reference retains the observation ID, P2 identity key, evidence location and nested locator, together with archive and source-index identity. Binding is conservative: a unique source-span match is recorded as observed; duplicate candidates remain ambiguous; missing text remains absent; imported LaTeX pages are page-scope-only unless a finer correspondence is demonstrated; and drawing components are not assigned to source elements when the current evidence cannot distinguish them.

The source tree is intentionally a lossless lexical/delimiter representation, **not** a semantic grammar parse. This implementation therefore closes the generation-input inventory and deterministic source-to-evidence plumbing, but it does not close M2-03. Semantic productions/alternatives, complete token-to-glyph correspondence, full family-by-owner coverage, held-out evaluation and human review/sign-off remain explicit follow-up gates. No recognizer output is consumed by the oracle exporter.

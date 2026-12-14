# Controlled notation PDF fixtures

\`controlled_suite.json\` is the generator input. It describes PDF construction
only: page geometry/rotation, positioned text and glyphs, drawing primitives,
image placement, tables assembled from text and lines, overlap, clipping at the
page edge, and a deliberately undersized text box.

\`expected_results.json\` is an independent test oracle. The generator does not
read it, and it is not copied into generated PDF metadata or the generation
manifest. The end-to-end test loads it only after the normal V1 source admission,
P1 capture, P2 observation indexing, and baseline mapper projection have run.

\`PdfSuite.model_json_schema()\` is the machine-readable schema source; use
\`--schema-output\` to emit a JSON Schema file whenever a consumer needs one.

Run from the repository root:

\`\`\`bash
python scripts/generate_notation_test_pdfs.py \\
  --input tests/fixtures/notation_pdf_generator/controlled_suite.json \\
  --output-dir /tmp/notation-pdfs \\
  --schema-output tests/fixtures/notation_pdf_generator/schema.json
\`\`\`

These controlled PDFs complement, rather than replace, qualification against real source PDFs.
The slow integration smoke test also sends the committed AP Physics review PDF through V1 admission, capture, indexing, and mapper projection; it is a real-source robustness check, not an independently annotated notation-accuracy oracle.

The generator uses the already-declared PyMuPDF dependency. It records the
runtime versions, input digest, font-file digests, generated PDF digests, and
per-element rendering outcomes in \`generation_manifest.json\`. It refuses to
overwrite outputs unless \`--overwrite\` is supplied. Byte reproducibility is
qualified for identical input and runtime; changing PyMuPDF/MuPDF or fonts is a
new generation environment and is recorded in the manifest.

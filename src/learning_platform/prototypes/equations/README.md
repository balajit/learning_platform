# Equation-processing prototype

This is an isolated research prototype, not a production pipeline stage. It separates a known LaTeX construction source, TeX compilation and rendering, symbolic parsing, and observations recovered from the resulting PDF.

## Components

- The versioned Pydantic corpus and source references.
- SymPy's experimental Lark LaTeX-to-symbolic-expression parser. Ambiguity, unsupported domain markup and failures are separate outcomes.
- A pdfLaTeX builder using amsmath, mathtools, esint, mhchem and siunitx.
- A PyMuPDF reader capturing text blocks, lines, spans, individual characters, geometry, text traces including glyph IDs, paint/bbox log, drawings and image references.
- A source LaTeX syntax-tree parser for a limited expression subset.
- A geometry reconstructor that emits provisional layout relations and glyph memberships.
- A source-to-layout evaluator that validates operand membership, nested containment and expression-level glyph ownership.

The TeX source is a known oracle for this synthetic corpus; it is not evidence that an arbitrary PDF will expose the same source. A successful symbolic parse does not establish that the PDF reader reconstructed the same expression. TeX compilation establishes that the TeX engine accepted and rendered the source, not that the mathematics is correct.

## Run

The Python project needs its normal dependencies plus the development extras sympy and lark. The curated JSON corpus is gzip-compressed in the repository and the loader decompresses it automatically. PDF generation requires a local TeX distribution providing pdflatex and the packages listed above.

From the repository root, run:

    uv run python scripts/run_equation_processing_prototype.py

To read an existing PDF instead of building the curated PDF, run:

    uv run python scripts/run_equation_processing_prototype.py --input-pdf tests/unit/fixtures/pdfs/e_equations.pdf --skip-pdf-build

The default output directory contains equation-corpus.pdf, its generated .tex source, latex_symbolic_results.json, experiment_report.json (typed PDF observations) and reconstruction_report.json (source trees, geometry relations, ownership audits and comparisons).

The default PDF build compiles the checked-in research corpus and uses -no-shell-escape. A custom corpus path is accepted for controlled experiments, but must be trusted input: TeX is not a sandbox and arbitrary uploaded LaTeX must not be compiled. Existing PDFs are only opened as PDFs by PyMuPDF.

## Reconstruction iteration 5: complete expression ownership accounting

The evaluator now treats the source expression and the observed layout as hierarchical ownership graphs rather than comparing only operand strings.

### Source-side expectations

- Each supported fraction, radical and script operand carries an explicit expected visible-character token sequence.
- The expected relationship records its source AST node, nearest structural parent and depth.
- Unsupported or unmapped LaTeX operands remain unscorable; the evaluator does not invent token identities.

### Observed glyph accounting

Every glyph in GeometryReconstruction.glyphs receives exactly one terminal disposition in glyph_ownership:

- assigned: referenced by a supported operand or anchor and not identified as defective.
- unassigned: not referenced by any reconstructed operand or anchor.
- multiply_assigned: consumed by incompatible ownership roles or relationships.
- incorrectly_assigned: its visible character is surplus relative to the expected source operand, or it belongs to an unmatched extra relation.

All character observations emitted by the PDF reader are retained in the geometry model, even when no bounding box is available. GeometryReconstruction records the reader-reported, geometry-input and preserved observation counts and an observation_accounting_complete invariant. Unpositioned observations are excluded from geometric grouping but still receive a terminal ownership disposition. The report also emits independent boolean defect flags and independent index lists for unassigned, multiply assigned and incorrectly assigned glyphs. A glyph can therefore appear in more than one defect list; the terminal disposition is a summary classification, not a substitute for those independent audits.

observation_accounting_complete verifies that no character observation was lost from the PDF-reader-to-geometry handoff. ownership_accounting_complete separately verifies that every preserved observation has exactly one terminal disposition and every referenced glyph index is valid. end_to_end_glyph_accounting_complete is true only when both gates pass. It does not mean every visible mark on the PDF page was recovered: image-only equations, vector-outline text, clipped/unsupported text and other unobserved page content are outside this guarantee.

### Nested relationships

- The source graph records containment from structural AST ancestry.
- The observed graph records a parent-child edge only when the child's glyph membership is a strict subset of the parent's membership.
- The evaluator maps observed relation edges back to matched source relationships and reports matched, missing and extra containment edges. Containment agreement has its own status and is part of the overall reconstruction status.
- Shared glyph membership between an ancestor and descendant is permitted. Overlap between incompatible roles or unrelated relationships is reported as multiply assigned.
- Observed containment is a geometric membership fact, not proof that the PDF layout relation has the correct mathematical meaning.

### Evaluation

For each relationship type (fraction, superscript, subscript and radical), the report includes strict relationship precision/recall (exact relationships divided by scorable observed/expected relationships), total and scorable/unscorable expected counts, observed/exact counts, unmatched observed relationship count, and separate visible-character token precision/recall with expected/observed/matched token counts. Aggregate token metrics remain for continuity with the earlier experiment.

Relationship precision/recall require exact operand ownership for a true positive; partial and mismatched relationships do not count as exact. If any expected relationship of a type is unscorable, that type's strict relationship precision/recall are left undefined rather than treating unsupported notation as a miss. Token precision/recall are character-multiset measures over the limited source projection. Neither establishes semantic equivalence or a complete one-to-one source-character-to-PDF-glyph mapping. Extra observed relationships contribute their glyph characters to the per-type precision denominator. Keep held-out expressions separate from examples used to tune layout rules.

## Current boundaries and next experiments

The corpus contains 68 representative examples across higher mathematics, numerical analysis, physics and chemistry. It is broad coverage, not an exhaustive enumeration of every subdiscipline. Chemistry entries using mhchem are marked syntax_only for the SymPy pass: the TeX compiler can typeset their notation, but a chemistry-aware semantic parser is a separate future experiment.

The geometry pass currently proposes fraction-rule, single-glyph script and visible-radical relations. Multi-character scripts, compound bases, nested fraction extent, radical overbars, delimiters, matrix cells, vector accents, chemical species and reaction states remain incomplete. The source parser's environment bodies are not yet recursively parsed.

The next validation step is to run the complete 68-entry generated corpus, inspect ownership defect counts and per-type metrics, and manually review representative false attachments and misses. Do not tune layout rules on the same examples used to report final accuracy.

No production CanonicalDocument model, P1/P2/P3 capture contract, pipeline registry, persistence, API, migration or legacy parser is changed by this prototype.

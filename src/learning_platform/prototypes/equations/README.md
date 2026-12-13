# Equation-processing prototype

This is an isolated research prototype, not a production pipeline stage. It separates a known LaTeX construction source, TeX compilation and rendering, symbolic parsing, and observations recovered from the resulting PDF.

## Components

- The versioned Pydantic corpus and source references.
- SymPy's experimental Lark LaTeX-to-symbolic-expression parser. Ambiguity, unsupported domain markup and failures are separate outcomes.
- A pdfLaTeX builder using amsmath, mathtools, esint, mhchem and siunitx.
- A PyMuPDF reader capturing text blocks, lines, spans, individual characters, geometry, text traces including glyph IDs, paint/bbox log, drawings and image references.
- A driver that generates the PDF, reads it, and records one source-to-PDF observation case per corpus entry.

The TeX source is a known oracle for this synthetic corpus; it is not evidence that an arbitrary PDF will expose the same source. A successful symbolic parse does not establish that the PDF reader reconstructed the same expression. TeX compilation establishes that the TeX engine accepted and rendered the source, not that the mathematics is correct.

## Run

The Python project needs its normal dependencies plus the development extras sympy and lark. The curated JSON corpus is gzip-compressed in the repository and the loader decompresses it automatically. PDF generation requires a local TeX distribution providing pdflatex and the packages listed above.

From the repository root, run:

    uv run python scripts/run_equation_processing_prototype.py

To read an existing PDF instead of building the curated PDF, run:

    uv run python scripts/run_equation_processing_prototype.py --input-pdf tests/unit/fixtures/pdfs/e_equations.pdf --skip-pdf-build

The default output directory contains equation-corpus.pdf, its generated .tex source, latex_symbolic_results.json, experiment_report.json (typed PDF observations) and reconstruction_report.json (source trees, geometry candidates and comparisons).

The default PDF build compiles the checked-in research corpus and uses -no-shell-escape. A custom corpus path is accepted for controlled experiments, but must be trusted input: TeX is not a sandbox and arbitrary uploaded LaTeX must not be compiled. Existing PDFs are only opened as PDFs by PyMuPDF.

## Current boundaries and next experiments

The corpus contains 68 representative examples across higher mathematics, numerical analysis, physics and chemistry. It is broad coverage, not an exhaustive enumeration of every subdiscipline. Chemistry entries using mhchem are marked syntax_only for the SymPy pass: the TeX compiler can typeset their notation, but a chemistry-aware semantic parser is a separate future experiment.

The PDF reader remains an observation collector. The separate experimental geometry pass now proposes fraction-bar, script and visible-radical candidates; it does not yet infer operand attachment, matrix row/column structure, vector accents, chemical species, reaction states or equation ownership. Those are the next questions to investigate using the known TeX source and rendered PDF as paired evidence.

No production CanonicalDocument model, P1/P2/P3 capture contract, pipeline registry, persistence, API, migration or legacy parser is changed by this prototype.


## Reconstruction iteration

The second iteration adds a source-side LaTeX syntax tree and a PDF-side geometric candidate extractor:

- latex_structure.py builds typed nodes for groups, symbols, numbers, operators, commands, fractions, radicals, scripts and environments. Unknown commands are retained.
- layout_reconstructor.py turns observed glyphs into positioned records and emits candidate fraction bars, scripts and radical signs with their evidence.
- reconstruction_compare.py compares source and observed feature presence, while retaining counts as diagnostics and recording missing/extra features.
- reconstruction_report.json preserves the source tree, PDF glyphs, candidate relations and comparison per page.

The current comparison is a diagnostic baseline: feature presence is not proof that operands were attached correctly. It identifies which visual structures are observable and where a richer layout graph is needed. Matrix cells, radical operands, fraction numerator/denominator ownership and complete chemical structures remain future work.

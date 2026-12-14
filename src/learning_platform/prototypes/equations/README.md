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

The PDF reader remains an observation collector. The experimental geometry pass proposes fraction-bar, script and visible-radical candidates and now emits tentative operand groups for fractions, scripts and visible radicals. Those groups are validated against the paired LaTeX source where the limited source projection supports comparison. Matrix row/column structure, vector accents, chemical species, reaction states and equation ownership remain outside the current prototype scope.

No production CanonicalDocument model, P1/P2/P3 capture contract, pipeline registry, persistence, API, migration or legacy parser is changed by this prototype.


## Reconstruction iteration

The second iteration added a source-side LaTeX syntax tree and a PDF-side geometric candidate extractor. The third iteration now builds operand-ownership hypotheses from two-dimensional visual grouping:

- latex_structure.py builds typed nodes for groups, symbols, numbers, operators, commands, fractions, radicals, scripts and environments. Unknown commands are retained.
- layout_reconstructor.py turns observed glyphs into positioned records and emits candidate fraction bars, scripts and radical signs with their evidence.
- reconstruction_compare.py compares source and observed feature presence, while retaining counts as diagnostics and recording missing/extra features.
- reconstruction_report.json preserves the source tree, PDF glyphs, candidate relations and comparison per page.

The current comparison is a diagnostic baseline: feature presence is not proof that operands were attached correctly. It identifies which visual structures are observable and where a richer layout graph is needed. Matrix cells, radical operands, fraction numerator/denominator ownership and complete chemical structures remain future work.


### Reconstruction iteration 3: visual grouping and operand ownership

The reconstruction pass uses cues that make two-dimensional notation legible to a human reader:

- **Partition and enclosure:** a horizontal fraction rule divides the nearest aligned glyph rows into numerator and denominator groups.
- **Alignment and relative scale:** a smaller glyph displaced vertically from the main baseline is considered a script candidate.
- **Adjacency:** the nearest preceding full-size glyph is proposed as the script's base.
- **Anchoring and region grouping:** a visible radical glyph anchors a right-adjacent radicand region on the same extracted line.
- **Evidence retention:** every relation records glyph indices, named operand groups, geometric evidence and an experimental confidence value.

The report now differentiates a detected visual feature from a relation with non-empty operand groups. A feature-presence match is not treated as a structural match. Even a relationship match is only a scoped experimental result: the current algorithm does not yet guarantee complete multi-glyph base grouping, nested fraction ownership, radical overbar extent, delimiter enclosure, matrix cell ownership, or exact correspondence to source AST nodes. PDF line segmentation and font metrics can still cause incorrect or missing relations.

The next validation step is to evaluate these operand groups against the paired LaTeX source across the full corpus, including false attachments and missed attachments—not merely count successful candidates.


### Reconstruction iteration 4: source-to-layout operand validation

The source AST now supplies expected operand text for supported fraction, radical and script nodes. The PDF layout graph supplies observed glyph membership for the corresponding named operand roles. A maximum-weight one-to-one assignment pairs source relationships with same-kind observed relations using normalized operand overlap, avoiding source-order-dependent greedy pairing.

Each operand validation reports expected text, observed glyph text, matched characters, missing characters, unexpected characters, exactness, precision and recall. Repeated glyph indices assigned to multiple roles within one relation are surfaced as ownership conflicts. Relation-level results distinguish exact, partial, mismatched, unresolved and unscorable cases. The report also includes aggregate character precision/recall and counts of exact, expected and extra observed relationships.

Important scope limits:

- Text comparison is a conservative visible-token projection, not a TeX engine or a semantic parser. A small explicit command-to-Unicode map is supported; unmapped commands and environments remain unscorable.
- Precision/recall are character-multiset measures within supported operand text. They do not establish ordering, mathematical equivalence, complete source-to-glyph alignment, or correctness of the geometric hypothesis.
- Nested structures can legitimately share glyphs across parent and child relations. The current ownership-conflict check is intentionally limited to overlapping roles within an individual relation.
- The current geometry grouping still has known limitations for multi-character scripts, compound bases, nested fractions, radical extent, delimiters and matrix cells.

The next evaluation should run the full 68-entry generated corpus, inspect per-entry false attachments and misses, and report micro and per-relation metrics. Do not tune the layout rules against the same examples used to report final accuracy; reserve held-out expressions for validation.


## Hybrid page-map and symbol-layout graph prototype

The geometry pass now emits a page-wide spatial map alongside the existing relation hypotheses:

- source-addressable RAWDICT glyph, text-trace character, drawing and image observation nodes in one page coordinate system; text-trace nodes retain trace/character identity, glyph ID, font/size, full trace text/count, origin, paint sequence, writing mode, bidi level and direction independently of RAWDICT glyph nodes; bbox-less observations remain in the source inventory;
- page, provider-block, provider-line and connected-component region hypotheses that may overlap;
- LOS edges and blocked/non-LOS horizontal candidates with intervening glyph evidence;
- cross-line above/below candidates and structural edges tied to existing operand hypotheses;
- a deterministic confidence-weighted global resolver that collapses duplicate ownership hypotheses, rejects nesting that crosses parent operand roles, and permits a child only when all its components fit within one parent operand;
- equal-distance detector rows remain competing candidates; alternatives combine independent conflict components into complete page-level parses, while candidate/alternative limits explicitly mark the result incomplete;
- selected relations are projected into an internal Symbol Layout Tree (SLT).

Trace characters are now conservatively associated with RAWDICT glyph observations by decoded-character equality and page geometry. A unique one-to-one correspondence is recorded as matched; competing or many-to-one candidates remain ambiguous; missing candidates remain unmatched. The two channels are never merged, and font-local trace glyph IDs are not treated as RAWDICT identities. This correspondence is an observation-lineage aid, not a semantic math relationship.


The checked-in PDF qualification now runs the complete multi-page fixture, associates source expressions to PDF pages by the printed corpus entry ID, compares only within the associated page, accounts for unscorable parser cases, and requires at least one positive structural match. A separate bounded sidecar-isolation test compares the complete CanonicalDocument serialization from the same PDF path with the reference TeX sidecar present and absent. These tests qualify this fixture and supported syntax subset only; they do not establish general-PDF accuracy or qualify the prototype as a production stage.

The spatial map is an evidence index, not a semantic partition. Relation-tagged structural edges are consumed by the resolver as a connectivity/ownership check; LOS, blocked-LOS and above/below edges remain geometric evidence and are not treated as semantic proof of attachment. The current confidence values are heuristic ranking weights, not calibrated probabilities. Provider block/line groups are hypotheses rather than hard ownership boundaries. Text-trace observations are deliberately retained as a separate channel: they may duplicate or disagree with RAWDICT glyphs and are not merged or allowed to overwrite them. This remains an experimental baseline; it does not replace the production math reconstruction path or implement a learned MathSeer parser.

The generated corpus run includes the spatial map and graph-resolution records in each geometry case in reconstruction_report.json. Run the focused graph tests with:

    uv run pytest tests/unit/test_equation_spatial_graph.py tests/unit/test_equation_prototype.py

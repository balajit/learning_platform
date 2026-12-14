# Stage 4_M M.0_4 — Recognition alternatives evaluation

**Branch:** `feat/dev_canonical_model_impl_p4`  
**Evaluation date:** 2026-12-14  
**Disposition:** alternatives evaluated; no production parser selected

## Scope

This is a source-code and controlled-runtime comparison for M.0_4. It does not claim end-to-end PDF recognition accuracy. The alternatives operate at different layers and must not be treated as interchangeable parser candidates.

## Alternatives

| Alternative | Input authority | Strengths observed in the repository | Limitations / failure modes | M.0 disposition |
|---|---|---|---|---|
| Pipeline V1 deterministic candidate grammar + resolver | P1/P2-backed Unicode/text/drawing observations, owner-scoped graph | Deterministic token IDs; lexical alternatives; grammar production IDs; explicit P2 source references; owner-boundary validation; resolver preserves unsupported/ambiguous outcomes | Current grammar recognizes a narrow subset (equality, additive/multiplicative patterns, script and radical candidates); resolver's structural kinds are only fraction and script attachment; no complete compositional expression tree or owner composition | Keep as production baseline for evidence and bounded decisions; do not call it a complete math parser |
| SymPy Lark LaTeX parser | Author/source LaTeX string | Parses common algebraic expressions, fractions, radicals and scripts; emits a symbolic expression; exposes parse failures | Requires TeX input rather than PDF evidence; no P1/P2 lineage or geometric evidence; chemistry markup and matrix environments fail in the evaluated examples; backend defaults can differ from the agreed convention profile | Use only as a differential reference for supported LaTeX cases, never as the production PDF recognizer or canonical truth |
| Custom recursive LaTeX structure parser | Author/source LaTeX string | Builds typed source syntax nodes and retains unknown commands/diagnostics with source positions | Parses the known TeX oracle, not arbitrary PDF observations; cannot recover PDF glyph identities, geometry, font behavior or source ownership | Keep as a test-oracle/parser research tool |
| Prototype geometric reconstructor and weighted graph resolver | Extracted PDF glyphs, drawing observations and known paired TeX oracle | Explores fraction bars, scripts, radicals, page-wide relationships, operand groups and one-to-one source/layout validation | Uses heuristic alignment/nearest-neighbor/weighted evidence; known limitations include compound bases, nested structures, radicals, matrices and false attachments; its TeX oracle is not available for arbitrary PDFs | Preserve as research evidence; do not transplant its scores or resolver into V1 |
| Learned graph parser (MathSeer/QD-GGA-inspired) | Would require a separately prepared, independently annotated training/evaluation corpus | Potential future way to rank competing page-wide structures | No approved model, training set, calibration, operational bounds or held-out improvement evidence | Deferred; not an M.0 implementation choice |

## Controlled observations

The local reference-parser check used the project's declared development ranges and the available environment versions SymPy 1.14.0 and Lark 1.3.1:

| Input | SymPy Lark result | Interpretation |
|---|---|---|
| `\\frac{x+2}{3}=5` | Parsed as an equality with a rational left-hand side | Supported algebraic subset |
| `\\sqrt{x+1}` | Parsed as `sqrt(x + 1)` | Supported radical syntax |
| `x^2+3x+2=0` | Parsed as an equality with a polynomial left-hand side | Supported scripts/algebra |
| `x/y/z` | `x/(y*z)` | Differs from the project's accepted left-to-right slash-chain convention; backend defaults cannot define product semantics |
| `\\begin{matrix}…` | Parse failure | Matrix environment outside this backend subset |
| `\\ce{H2 + O2 -> H2O}` | Parse failure | Chemistry markup outside this backend subset |

These results were obtained by directly exercising SymPy's Lark backend in the available Python environment. The repository test `tests/unit/test_notation_recognition_alternatives.py` pins the representative behavior for repeatable execution by Luna.

## Decision

1. Keep the V1 deterministic candidate/constraint baseline as the only production direction for Stage 4_M. It already respects the evidence boundary and is inspectable/replayable.
2. Use SymPy Lark only as a differential oracle for the subset it accepts. It cannot decide source geometry, ownership, or provenance.
3. Use the custom LaTeX parser only to expose expected structure from trusted synthetic TeX inputs; it is not a PDF recognizer.
4. Preserve the prototype geometry/graph work as a comparison source. Do not adopt its heuristic confidence weights as claim evidence.
5. Do not select Earley, GLR/GLL, packed forests or a learned graph parser in M.0. A later parser selection must compare ambiguity preservation, source provenance, nested expressions, determinism, worst-case work, explicit limit outcomes and maintenance cost on the same independently authored controlled corpus.

## Qualification boundary

M.0_4 is complete as an alternatives assessment and records a safe baseline/deferred decision. Runtime tests of the repository's full parser/candidate/resolver path remain part of Luna's final verification. No precision/recall or production recognition claim is made by this report.

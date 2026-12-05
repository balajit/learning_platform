# SD-07 — Mathematical Expression Structure

> **Working Solution Design — revised 2026-12-05**
>
> Defines geometric reconstruction methods for mathematical and scientific notation relationships that PyMuPDF does not identify. It is a bounded set of evidence-based structural detectors, not a general symbolic algebra engine.

## Design status

| Field | Value |
|---|---|
| Parent Problem Definition | PD-07 — Mathematical Expression Structure |
| Group | Mathematical and Scientific Notation Reconstruction (PD-05–PD-09) |
| Status | Proposed; algorithms specified, thresholds and corpus validation remain |
| Implementation | No production changes authorized |

## 1. Framework boundary

PyMuPDF provides text characters/spans/lines, geometry, font/style context, text trace, vector drawing paths and image placements. It does not identify numerator/denominator, radical scope, matrix cells, operator binding, delimiter scope or expression trees.

Use framework-provided math structure first. Apply the algorithms below only to relationships missing from that result.

### Inputs

- Mathematical/scientific candidate regions and matched notation-family productions from SD-05.
- Character/run geometry and script relations from SD-06.
- TextPage `dict`/`rawdict` observations.
- `get_drawings()`/`get_cdrawings()` path items and paint properties.
- Optional `get_texttrace()` and bboxlog sequence evidence for selected glyph/visibility ambiguities.
- Page coordinate context from PD-00.

All text and drawing components remain separate source observations. Geometry comparisons use a local writing-direction basis and normalized distances.

## 2. Common structural reconstruction method

### 2.1 Build a local expression graph

Create a temporary evidence graph in two phases:

**Phase 1 — candidate-agnostic geometry evidence:** build local graphs over bounded source regions established by page/line/grouping evidence, without requiring SD-05 classification. Record source nodes and neutral measured relations only. This phase may emit geometry facts such as a horizontal stroke with text clusters above and below, an arrow-like path with nearby text, a paired enclosure, or repeated row/column alignment. It must not label these as fractions, radicals, vectors, matrices or chemical structures. SD-05 may consume these neutral facts when deciding whether a notation region is supported.

**Phase 2 — candidate-bound structure reconstruction:** after SD-05 emits candidate regions, project the neutral graph onto each candidate and apply the structure detectors below. This phase may assign configured mathematical structure labels, but its results are not fed back into the same SD-05 recognition pass. The phases are ordered and acyclic:

- **Nodes:** text atoms/runs, script runs, drawing primitives, image regions, and framework-supplied components.
- **Node attributes:** source reference, type (text/path/image), raw content, bbox, direction, baseline, size, font context, paint sequence and evidence status.
- **Edges:** ordered-before, above/below, overlaps, horizontally/vertically aligned, contains, enclosed-by, adjacent-to, and possible-base-of.
- **Edge attributes:** measured geometry, normalized distance, source sequence evidence, producer and rule-profile version. Do not use an opaque aggregate confidence score.

This graph is an algorithmic working structure, not a new canonical AST. Preserve observations independently of inferred edges.

### 2.2 Detect primitive components

1. Preserve text nodes as source character/token observations with their original geometry; do not label operators, delimiters or mathematical roles in this candidate-agnostic phase.
2. From drawing nodes, classify geometric primitives only: horizontal/vertical strokes, line segments, curves, closed paths, rectangles/quads and arrow-like path shapes.
3. Retain path paint properties and sequence numbers. Exclude or flag paths that are invisible, clipped, covered, or part of page furniture where evidence permits.
4. Normalize primitive dimensions against local character height and local text/graphic cluster scale.
5. Preserve SD-06 positional relations as neutral raised/lowered/base-attachment facts; do not assign exponent, index, fraction, radical, vector or chemical roles in this phase.

### 2.3 Apply structure detectors in dependency order

Run detectors from local/simple to enclosing/compound structures. A detector may consume components only when it records their source references and does not destroy alternative candidate relations.

#### A. Fraction candidate

1. Find a horizontal stroke/path, or a horizontal text glyph known to be a fraction separator, within the candidate-bound graph.
2. Identify text/component clusters above and below the stroke whose horizontal projections overlap the stroke interval.
3. Require at least one plausible numerator component above and one denominator component below; compare their horizontal centers and distances to the stroke.
4. Evaluate alignment, vertical separation, overlap, stroke length relative to cluster width, and delimiter bounds using a versioned deterministic rule profile with calibrated limits; retain each measured value.
5. Reject candidates that violate required structural predicates or match configured negative patterns such as table rules, underlines, paragraph separators, or page decoration (for example, a stroke extends across unrelated text/columns or aligns with repeated table rules).
6. Emit a fraction relation only when exactly one numerator/denominator assignment satisfies the acceptance rules. Otherwise retain a `possible_fraction_bar` and all competing components.

Nested fractions are resolved bottom-up: establish the most local fraction candidates first, then allow their resulting groups to participate as numerator/denominator components of larger candidates.

#### B. Radical candidate

1. Identify a radical glyph in extracted text, or a drawing path with a hook/check-like left segment and an overbar extending right.
2. Search for a radicand cluster below/within the overbar's horizontal extent.
3. Determine the candidate scope from the overbar endpoint and enclosing delimiters; include only components geometrically inside the supported region.
4. Distinguish a radical sign from unrelated check marks, braces, curves or decorative strokes using shape, orientation, local text alignment and math-region context.
5. Emit `radical(radicand)` only when the sign and radicand region are supported. If the overbar is absent, clipped, or shared with another construct, preserve unresolved scope.

#### C. Delimiter and grouping candidate

1. Detect extracted delimiter glyphs and path-based bracket/brace shapes.
2. Pair opening/closing candidates by orientation, vertical extent, horizontal ordering and compatible height.
3. Associate intervening components with the pair only when their geometry lies within the delimiter interval and the pair is not more plausibly part of a larger neighboring expression.
4. Prefer nested pairing where extents support containment; preserve alternatives for crossed or unmatched delimiters.
5. Do not infer semantic grouping merely from nearby parentheses in prose.

#### D. Matrix / aligned array candidate

1. Start with a paired delimiter or a framework-provided matrix region; absent delimiters, require stronger repeated row/column evidence.
2. Cluster text atoms into row bands using baseline proximity normalized by local line height.
3. Within each row, cluster atoms into columns using recurring x intervals, consistent gaps, or explicit separators.
4. Compare row counts, column counts, alignment consistency and internal whitespace. Empty positions may be recorded only when a stable grid is supported by surrounding rows/columns.
5. Distinguish a matrix from prose columns or a list by requiring math context plus repeated row/column regularity or enclosing delimiters.
6. Emit cell-to-row/column relations only for supported cells. Do not manufacture empty cells from whitespace alone.

#### E. Large operator and limits candidate

1. Identify a large operator glyph/path in the math region.
2. Find compact text clusters above/below the operator's central/anchor region.
3. Use geometry and SD-06 script relations to classify candidate upper/lower limit placement.
4. Associate limits only when their alignment and relative size/position are consistent and alternatives are weak.
5. Keep operator identity, limit placement and semantic summation/integration role distinct. A large glyph is not enough to assert operator meaning.

#### F. Vector arrow / accent candidate

1. Identify an arrow glyph or a path with a shaft and arrowhead geometry.
2. Find a text atom/group whose horizontal projection overlaps the arrow and whose vertical distance is consistent with an accent/over-arrow relation.
3. Distinguish an accent from a directional arrow between objects by shaft placement, arrowhead orientation, length and surrounding layout.
4. Emit an accent/arrow relation only when the geometry and math context support it; otherwise retain the path as an independent graphic.

#### G. Operator and relation sequencing

Use extracted text order and geometry to retain left-to-right (or writing-direction) sequence. Associate operators with adjacent operand candidates only when the expression sequence and spatial adjacency support it. Do not attempt algebraic precedence or symbolic evaluation in this stage. Parentheses/delimiters and framework-provided structure may constrain grouping; unresolved precedence remains a flat ordered sequence.

### 2.4 Candidate conflict resolution

1. Run local detectors and retain all candidates with evidence.
2. Prefer a candidate that uses fewer conflicting components and has stronger normalized geometric support.
3. Do not allow one drawing path to become two incompatible structural marks unless the source geometry demonstrably contains distinct segments.
4. Permit nested structures only when bounding/containment relationships are consistent.
5. If multiple candidate relations satisfy the configured rules and cannot be distinguished by explicit precedence rules, emit an unresolved relation set rather than choosing one.
6. Preserve the original ordered component list alongside all accepted derived relations.

No universal thresholds are specified. Calibrate ratios, tolerances and score margins on labelled examples across font sizes, rotations and document styles.

## 3. Output contract

**Phase 1 — candidate-agnostic evidence output:** record source primitive references, primitive classifications (stroke, curve, enclosure, arrow-like path, text/image component), measured geometry, coordinate frame, paint/sequence evidence, local cluster membership, and detector/version. Relations must remain neutral (for example, above/below, overlaps, aligned, enclosed-by); do not emit fraction/radical/vector/matrix/chemical-role labels in this phase. This is the only SD-07 output SD-05 may consume.

**Phase 2 — candidate-bound structure output:** for every accepted structure, record:

- structure kind and component references (e.g. numerator/denominator, radical/radicand, delimiter pair/contents, matrix row/column/cell, operator/limits);
- source observations and page coordinates;
- detector name/version, rule-profile version and measured features;
- accepted and rejected alternatives with the predicates that decided them;
- unresolved status/reason where applicable.

This is a derived relation graph over source elements. It must not replace raw text, glyph or path evidence. A full MathML/LaTeX serializer is outside this SD unless separately required and designed.

## 4. Explicit limits

- Image-only mathematics cannot be structurally recovered from image placement metadata. Preserve the image and mark the content unavailable to this algorithm.
- Type 3 glyphs and font-encoded symbols may require PD-23/PD-01 investigation before identity is known.
- Complex piecewise notation, tensor layouts, chemical structural diagrams (bond-line/skeletal structures), reaction mechanisms and arbitrary nested constructs are not automatically solved by the detectors above. Simple chemical formula and reaction notation is in scope when SD-05 has identified the notation family and required text/geometry evidence is available.
- A visual path is not a semantic symbol merely because it is near an equation.
- No symbolic simplification, algebraic equivalence, or mathematical correctness checking is performed.

## 5. Validation

For each detector, include positive, negative and ambiguous examples. Tests must assert component membership and rejected alternatives, not only rendered appearance.

| Detector | Positive cases | Negative / ambiguity cases |
|---|---|---|
| Fraction | simple and nested fractions; text and drawn bars | table rule, underline, missing numerator/denominator |
| Radical | text glyph and path-based radical; scoped radicand | check mark, clipped bar, ambiguous scope |
| Delimiters | nested parentheses/brackets/braces | unmatched delimiter, prose punctuation |
| Matrix | regular and irregular arrays | prose columns, aligned lists, missing cells |
| Large operator | sum/integral with upper/lower limits | ordinary large glyph, unrelated raised text |
| Arrow/accent | vector arrow above symbol | implication arrow between terms, decorative arrow |
| Operator sequence | simple expressions and relation signs | prose punctuation and ambiguous adjacency |
| Chemical formula components | element symbols with subscripts, charges and isotope positions | ordinary words matching element-symbol spellings; ambiguous capitalization or tokenization |
| Chemical reaction layout | coefficients, species separators, reaction arrow, phase markers and arrow-attached conditions | arrows in prose/diagrams, nearby unrelated labels, ambiguous condition attachment |

Measure precision/recall per structure and component attachment error. Validate rotated text, mixed fonts, different scales, path/text combinations and chemical notation. Do not report a structure as supported solely because a canonical renderer can display it.

## 6. Dependencies and ownership

PD-00 coordinate context; PD-01 character identity; PD-04 geometry; PD-05 candidate regions; PD-06 script relationships; PD-13/14 image evidence; PD-17 drawing primitives; PD-20 ambiguity; PD-21 provenance; PD-22 completeness.

SD-07 Phase 1 owns candidate-agnostic geometric evidence; SD-05 owns mathematical/scientific region and notation-family recognition; SD-07 Phase 2 owns candidate-bound structure reconstruction; SD-08/09 own expression placement in prose/display layout. Only Phase 1 evidence may be consumed by SD-05. Phase 2 output is downstream and is not fed back into the same recognition pass. SD-07 does not identify chemical elements or infer chemical meaning.

## 7. PyMuPDF references

- [TextPage and RAWDICT](https://pymupdf.readthedocs.io/en/latest/textpage.html)
- [Text extraction details](https://pymupdf.readthedocs.io/en/latest/app1.html)
- [Text trace and sequence numbers](https://pymupdf.readthedocs.io/en/latest/functions.html)
- [Drawing path extraction and path items](https://pymupdf.readthedocs.io/en/latest/recipes-drawing-and-graphics.html)
- [Page drawing and image APIs](https://pymupdf.readthedocs.io/en/latest/page.html)

Repository dependency is `pymupdf>=1.28.0`; confirm the resolved version before implementation.

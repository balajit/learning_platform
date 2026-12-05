# SD-09 — Display Mathematics and Equation Layout

> **Working Solution Design — revised 2026-12-05**
>
> Defines how the reader identifies display mathematical/scientific equation regions and reconstructs their line grouping, alignment, numbering and continuation from PyMuPDF layout observations.

## Design status

| Field | Value |
|---|---|
| Parent Problem Definition | PD-09 — Display Mathematics and Equation Layout |
| Group | Mathematical and Scientific Notation Reconstruction (PD-05–PD-09) |
| Status | Proposed; algorithms specified, thresholds and corpus validation remain |
| Implementation | No production changes authorized |

## 1. Framework boundary and inputs

PyMuPDF exposes text blocks/lines/spans, character geometry, direction, text trace sequence numbers, drawings and image placements. It does not label display equations, equation numbers, alignment anchors, derivation groups or continuation relationships.

Use framework-provided display-equation regions and layout first. Apply this algorithm only to missing relationships.

Inputs:
- page/column/region boundaries from the framework and PD-18 (do not rediscover page layout here);
- mathematical/scientific candidates from SD-05, including their evidence outcome and notation-family labels;
- expression structure from SD-07;
- text lines/characters and geometry from dict/rawdict;
- drawing/image evidence and optional text trace sequence;
- coordinate context from PD-00.

## 2. Display-equation region detection

### 2.1 Build line records

For each text line, retain source refs, text, bbox, direction, baseline estimate, font-size statistics, math-candidate coverage, and page-region/column membership. Add nearby drawing/image observations as separate records.

Normalize vertical gaps and horizontal offsets by local line height and text-column width. Use each line's writing direction for projected coordinates.

### 2.2 Seed display candidates

A line or compact group becomes a display candidate when multiple independent signals support display placement:

- SD-05 reports a candidate with outcome `EXPLICITLY_IDENTIFIED` or `STRUCTURALLY_RECOGNIZED`;
- line is spatially separated from surrounding prose beyond normal paragraph line spacing;
- line occupies a distinct paragraph/region or is centered/aligned within its column;
- expression spans a substantial portion of the local line or contains vertically arranged structures from SD-07;
- a likely equation label/number is positioned in the same vertical band;
- an explicit framework display-equation marker with traceable provenance.

No one signal is sufficient. Centering, whitespace, or a relation operator alone does not prove a display equation.

### 2.3 Classify inline vs display

Compare the candidate with its enclosing paragraph:

1. If it occupies the normal text baseline and participates in a sentence sequence, classify as inline (SD-08).
2. If it occupies a separate line/region with paragraph-level vertical separation and independent equation layout, classify as display candidate.
3. If evidence conflicts (e.g. a short centered variable in a heading), preserve `equation_placement=uncertain`.
4. Keep display placement separate from mathematical structure: an expression can be structurally complex while inline.

## 3. Group display lines into equations

For each display candidate region:

1. Start with individual line records; do not merge at detection time.
2. Compare adjacent candidate lines using normalized vertical gap, column membership, horizontal overlap/indentation, alignment anchors, operator-at-line-start/end evidence, and SD-07 structural continuity.
3. Candidate alignment anchors include relation operators (=, <, >, ≤, ≥), major operators, delimiter edges and stable expression starts. Do not assume the left edge is the alignment point.
4. Join lines when several signals support one equation/derivation: compatible vertical spacing, repeated alignment anchor, syntactic continuation at a line boundary, and no intervening paragraph/heading boundary.
5. Keep lines separate when they are independently numbered, have distinct paragraph separation, or lack continuity evidence.
6. If two groupings remain plausible, preserve separate line records and emit an unresolved possible-group relation.

A line break after an operator, before a continuation operand, or at a consistent alignment anchor supports continuation but does not prove it alone.

## 4. Alignment reconstruction

For each accepted multi-line equation group:

1. Identify candidate anchors on each line from extracted relation/operator glyphs and SD-07 component roles.
2. Project anchor positions onto the common writing direction.
3. Cluster anchors whose normalized positions fall within calibrated tolerance.
4. Record alignment type and the source anchor refs (e.g. relation-operator alignment, expression-start alignment, delimiter alignment).
5. Retain each line's original bbox and order. Do not shift or normalize the source layout.
6. If different anchor clusters are plausible, record multiple alignment groups or unresolved alignment rather than forcing one.

Alignment is a derived relation from coordinates; it is not an original PDF semantic label.

## 5. Equation number / label association

1. Detect number-like text runs near the right edge of the same page region and vertical band as a display candidate.
2. Check punctuation/parentheses pattern, numbering sequence context where available, and horizontal separation from expression content.
3. Associate the label only when same-band geometry and document context support it.
4. Keep the label as a separate source text element linked to the equation region; do not absorb it into expression content.
5. Distinguish equation labels from numeric operands, right-hand constants, citations and prose references. If uncertain, leave unassociated.

Do not require equation numbers: unnumbered equations remain valid display candidates.

## 6. Continuation and derivation relationships

Within one page/region, identify a possible continuation when:
- consecutive lines have compatible equation geometry;
- alignment anchors repeat or continuation indentation is consistent;
- an operator/delimiter or expression component is visibly continued;
- no new equation label, heading or paragraph boundary indicates a new equation.

Distinguish:
- **line continuation:** one expression spans multiple lines;
- **derivation sequence:** multiple equations are related steps but remain separate expressions;
- **independent equations:** separate display regions with no established relationship.

Do not merge a derivation sequence into one expression. Cross-page continuation belongs to PD-19, not this SD.

## 7. Output and invariants

Preserve equation region, ordered line refs, component refs, original geometry, alignment anchors, equation label refs, continuation/derivation relation, SD-05 evidence outcome and the geometric predicates supporting each layout relation. Do not emit an opaque aggregate confidence score. Keep each line's original source identity. Derived groupings never replace the underlying lines.

The result must distinguish equation detection, line grouping, alignment, numbering and continuation; evidence supporting one does not automatically establish the others.

## 8. Validation

| Scenario | Required result |
|---|---|
| Single centered equation | Display candidate with source line and region |
| Displayed chemical reaction | Coefficients, formulae, separators, reaction arrow and supported phase/condition annotations remain one equation region |
| Left-aligned display equation | Detected without requiring centering |
| Multi-line equation aligned at relation operator | Correct line grouping and explicit operator anchors |
| Multi-line continuation with indentation | Joined only with corroborating continuity evidence |
| Separate equations close vertically | Remain separate absent continuity evidence |
| Derivation steps | Separate equation nodes linked as a sequence, not one expression |
| Equation number at right margin | Separate label associated only when evidence supports it |
| Right-side numeric operand | Not misclassified as equation number |
| Inline expression on long sentence line | Remains inline |
| Heading or caption containing formula-like text | Not automatically a display equation |

Measure region precision/recall, line-grouping accuracy, alignment-anchor accuracy, and equation-label association precision. Include false-merge and false-split rates. Calibrate geometric tolerances on training examples and evaluate on held-out pages.

## 9. Dependencies and ownership

PD-00 owns coordinate context; PD-02/03 own reading order and line grouping; PD-04 owns text geometry; PD-05 identifies mathematical/scientific candidates; PD-07 reconstructs expression components; PD-08 owns inline interleaving; PD-18 owns page/column layout; PD-19 owns cross-page continuity; PD-20/21/22 own ambiguity, provenance and completeness.

SD-09 owns display equation region/layout relationships only.

## 10. PyMuPDF references

- [TextPage line/span geometry and direction](https://pymupdf.readthedocs.io/en/latest/textpage.html)
- [RAWDICT character geometry](https://pymupdf.readthedocs.io/en/latest/app1.html)
- [Text trace sequence and visibility](https://pymupdf.readthedocs.io/en/latest/functions.html)
- [Drawing extraction](https://pymupdf.readthedocs.io/en/latest/recipes-drawing-and-graphics.html)
- [Rotated text geometry](https://pymupdf.readthedocs.io/en/latest/recipes-text.html)

Repository dependency is `pymupdf>=1.28.0`; confirm the resolved version before implementation.

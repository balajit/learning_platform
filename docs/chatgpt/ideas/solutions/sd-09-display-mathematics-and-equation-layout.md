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


## 11. Adversarial review — display placement, line grouping and learning context

### 11.1 Separate display placement from recognition outcome

Display placement and mathematical recognition are independent claims. A source region can be visibly laid out as display notation while its symbols or structure remain ambiguous, unsupported or image-backed. Conversely, a structurally recognized expression may be inline.

Retain the current high-evidence rules for promoting a region to a recognized display equation, but also permit an unresolved display-layout candidate when geometry/source layout supports separate presentation and SD-05 reports PATTERN_ONLY, AMBIGUOUS, PARTIALLY_RECOGNIZED, UNSUPPORTED or INSUFFICIENT_EVIDENCE. This candidate records placement only; it must not upgrade the notation-recognition outcome or assert that the content is a valid equation.

Do not require every display region to contain an equals sign. Displayed scientific notation may be a chemical reaction, formula, inequality, matrix, symbolic definition, aligned derivation or other configured notation. Use “display notation region” for the layout concept and retain “equation” only when the source content supports that label.

### 11.2 Direction-aware grouping and hard ownership boundaries

All line and anchor comparisons must use the local writing-direction basis and the owning page region/column. Do not assume that reading order is top-to-bottom then left-to-right, or that increasing x identifies the right-hand equation label. Preserve page rotation, line dir/wmode, source reading order and original bboxes.

A display region may be embedded within a larger bounded owner, such as a worked-problem step or table cell. Keep the equation/notation within that owner. Never group across columns, separate table cells, unrelated paragraphs, headings or captions merely because the vertical gap is small. A visual line boundary is not itself proof of a new equation; a paragraph/owner boundary is stronger evidence.

Use the established PD-02/03 reading sequence as the order authority. PyMuPDF sort=True is only coordinate-based sorting; it is not a substitute for reading-order reconstruction.

### 11.3 Distinguish continuation, derivation and neighboring content

The grouping decision must preserve these different teaching structures:

- **One multi-line expression:** one expression continues across lines, with its component sequence and line membership retained.
- **Aligned derivation:** multiple complete equations are distinct steps linked in source order; alignment does not merge them into one expression.
- **Equation system:** multiple related expressions are grouped only when delimiters, braces, explicit source structure or strong layout evidence establish system membership.
- **Independent display expressions:** remain separate when no relationship is established.
- **Explanatory annotations:** prose, labels, units, conditions or diagram callouts remain separate source elements linked only when the source establishes their relationship.

A line ending with an operator or beginning with an operand is supporting evidence, not proof by itself. Preserve both grouping alternatives when the source cannot decide.

### 11.4 Equation numbers and cross-page relationships

An equation label/number is a separate source element. Same-band alignment, parentheses and sequence context may support association, but do not absorb it into the expression or confuse it with a numeric operand, footnote, citation, section number or prose reference. Do not require sequential numbering; source numbering may be sparse, restarted or absent.

A textual reference such as “see Equation (4)” remains text unless the PDF supplies an actual link/annotation target. Do not create a hyperlink or reference target from matching number text.

Cross-page continuation and references are owned by PD-19. SD-09 may emit a page-local candidate endpoint with exact source/region references and unresolved continuation status; it must not join pages or infer a continuation without the PD-19 relationship evidence.

### 11.5 PyMuPDF evidence and capture limitations

- Use dict/rawdict line/span/character geometry, direction and writing mode as source observations. Retain the extraction options and do not treat sort=True as the canonical reading sequence.
- Text trace and drawing records may expose seqno; Page.get_bboxlog() supplies the page paint sequence whose item index corresponds to those seqno values. Use this to investigate overpainting/visibility, not to infer equation grouping.
- Page.get_drawings(extended=True) / get_cdrawings(extended=True) may expose clip/group hierarchy. Preserve clipping and grouping context for rules, arrows and graphical equation components.
- A displayed formula embedded as an image, unknown glyph or unsupported vector construction remains an image/graphic-backed display candidate. Do not claim its mathematical content has been reconstructed from its bbox.
- Do not assume all visible text is represented by RAWDICT or that a missing extracted token is absent from the source. Preserve the source rendering/evidence gap for qualification.

### 11.6 Learning-material scope and validation fixtures

The layout must preserve how the material teaches, not merely detect centered text. In worked examples, keep the question, diagram, sign convention, calculation, units and answer together. In derivations, preserve step order and the distinction between special cases and general equations. In reference tables, retain the cell/row owner rather than reclassifying a cell formula as a page-level display equation.

Use the selected repository PDFs as adversarial source examples, including e_equations.pdf, bigler_p314.pdf, a2_p09.pdf, chem_p12.pdf, a2_p19.pdf and t_quantities.pdf. Their independent English descriptions are useful references but are not fully adjudicated golden oracles; visual review against the original PDFs is required before strict expected-result assertions are claimed.

### 11.7 Required/deferred boundary

**Required now:** detect and preserve display placement separately from notation recognition; retain ordered lines, alignment anchors, labels, continuation/derivation alternatives and owner boundaries; preserve source geometry and exact source references; keep unresolved/unsupported visual content visible.

**Deferred:** automatic semantic interpretation of derivations, equation solving, proof validation, scientific correctness checking, OCR/vision reconstruction of image-only equations, and cross-page joining (owned by PD-19). Reconsider only against a concrete learning workflow and independently established source expectations.

### 11.8 Additional adversarial acceptance cases

- A centered heading, short variable or caption that is not a display equation.
- A display formula/reaction/inequality without an equals sign.
- A display candidate whose notation recognition is ambiguous or unsupported: placement is retained without upgrading recognition.
- A left-aligned equation, rotated display, vertical writing or right-to-left layout.
- Two unrelated equations close vertically versus a multi-line equation with a large line gap.
- A multi-step aligned derivation versus a single expression continued across lines.
- An equation system with a brace/delimiter and independently numbered neighboring equations.
- Equation number, footnote, citation, section number and right-side numeric operand in the same vertical band.
- A display equation inside a table cell or worked-problem step: no grouping across its owner.
- A display region ending at the page boundary: emit a PD-19 handoff candidate, not an invented cross-page continuation.
- A path/image/glyph partially clipped or covered by later paint: preserve the evidence and unresolved state.

### 11.9 PyMuPDF API references

- [Page.get_text and extraction options](https://pymupdf.readthedocs.io/en/latest/page.html)
- [TextPage / RAWDICT line, span and character fields](https://pymupdf.readthedocs.io/en/latest/textpage.html)
- [Text trace and bboxlog sequence behavior](https://pymupdf.readthedocs.io/en/latest/functions.html)
- [Extended drawing extraction and clipping/group records](https://pymupdf.readthedocs.io/en/latest/recipes-drawing-and-graphics.html)

These APIs expose source observations and paint/layout evidence; equation grouping and teaching relationships remain derived claims that require explicit source support.
## Evidence-role clarification — display-region and line-layout inputs

SD-09 consumes SD-05 notation candidates and established page/column context to determine display placement, line grouping, alignment, labels and continuation. It does not identify mathematical notation or reconstruct the internal membership of fractions, radicals, matrices or other expressions; those responsibilities remain with SD-05 and SD-07.

| Evidence | SD-09 role |
|---|---|
| Page transformation and rotation | Consume PD-00's common coordinate frame so page, column, line and drawing positions are comparable. |
| Character bbox and origin | Derive line extent, baseline/placement and candidate coverage; preserve character-level references when a line contains mixed prose and notation. |
| Character sequence and text order | Preserve source line/component order and use the established reading sequence when ordering display lines. Text trace paint sequence is not reading order. |
| Span bbox | Supply run-level extent and typography grouping for line records and alignment-anchor localization. |
| Font, size, flags, color, ascender and descender | Supply line-scale and typography context (especially local line height and baseline estimates). These properties are supporting layout evidence, not proof of display placement. |
| Line direction and writing mode | Establish direction-aware line progression, alignment axes and anchor comparisons for horizontal, vertical, rotated and bidirectional content. |
| Word and block coordinates | Supply paragraph, column and owner boundaries and the surrounding prose separation used to distinguish inline from display placement. |
| Drawing bounds and paths | Supply separate positioned components that may affect the visible extent or continuity of a display region. Internal mathematical role/membership must come from SD-07, not SD-09 proximity. |
| Image bounding boxes | Preserve image-backed display candidates and their page extent. A bbox can support display placement but cannot establish the image's equation content. |
| Text trace and sequence numbers | Diagnose paint order, overprinting, visibility and glyph discrepancies where needed. Do not use sequence numbers as equation line order or as a display-equation detector by themselves. |

The layout dependency is page frame and owner/column boundaries → direction-aware line records → SD-05 candidate coverage and SD-07 component/continuity references → display-placement, line-grouping, alignment and label decisions. The six-stage equation-membership flow belongs to SD-07; SD-09 consumes its result rather than repeating it. Preserve unresolved display placement/grouping when geometry and source structure do not distinguish inline content, one multi-line expression, a derivation sequence or separate neighboring equations.

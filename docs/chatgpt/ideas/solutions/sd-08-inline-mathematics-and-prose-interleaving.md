# SD-08 — Inline Mathematics and Prose Interleaving

> **Working Solution Design — revised 2026-12-05**
>
> Defines how reconstructed mathematical/scientific notation regions are inserted into their original prose sequence without flattening, detaching, or reordering either content type.

## Design status

| Field | Value |
|---|---|
| Parent Problem Definition | PD-08 — Inline Mathematics and Prose Interleaving |
| Group | Mathematical and Scientific Notation Reconstruction (PD-05–PD-09) |
| Status | Proposed; algorithm specified, framework contract and validation remain |
| Implementation | No production changes authorized |

## 1. Framework boundary

PyMuPDF supplies text blocks/lines/spans/characters, extraction order, geometry and drawing/image placements. It does not identify inline math boundaries or emit a mixed prose/expression sequence.

Use the selected framework's mixed-content sequence if it already preserves the required boundaries and source references. The algorithm below applies only when the framework has flattened or separated content and the missing inline relationship is required.

Inputs:
- sentence/paragraph sequence from the framework or PD-02/03;
- mathematical/scientific candidate regions and notation-family labels from SD-05;
- expression component relations from SD-07;
- character/source mapping from PD-01;
- text and graphic geometry from PyMuPDF.

## 2. Inline reconstruction algorithm

### 2.1 Establish a stable source sequence

1. Select the smallest enclosing framework paragraph/sentence or text line that contains the candidate.
2. Build an ordered stream of source text atoms using original TextPage line/span/character hierarchy and the established reading order. Preserve extraction order separately from any reconstructed order.
3. Map each atom to its page bbox, writing direction and source reference.
4. Map SD-05 notation candidate intervals to the exact source atoms they consume. A candidate with no reliable source mapping cannot be inserted into the prose sequence.
5. Keep drawings/images as separate positioned atoms; never silently convert them to text.

### 2.2 Establish candidate boundaries

For each mathematical/scientific candidate:

1. Identify the first and last source atoms belonging to the candidate using SD-05 evidence and SD-07 component membership.
2. Check for prose tokens inside the interval. If the candidate crosses ordinary words or punctuation without a structural explanation, split or mark unresolved rather than swallowing the intervening prose.
3. Treat adjacent punctuation as a separate atom initially. Attach it to the expression only when source order and syntax/geometry support that ownership; sentence-final punctuation normally remains prose punctuation.
4. Keep units and quantity notation in their original sequence. Do not detach a unit from a quantity merely because the unit is alphabetic.
5. Preserve whitespace/gaps as source observations where they affect ordering or boundary decisions.

### 2.3 Insert expression into the mixed sequence

Walk the enclosing source sequence once, in order:

- Emit ordinary prose atoms unchanged until the first atom owned by a notation candidate.
- Emit one notation-region reference/node for that candidate, containing its SD-07 structure and exact source references.
- Skip only the source atoms consumed by that expression node; do not discard them from provenance.
- Resume prose emission at the next unconsumed atom.
- Emit separate adjacent notation candidates separately unless SD-07 or source structure establishes one expression.
- Retain unresolved candidate intervals as unresolved mixed-content segments rather than forcing them into prose or math.

The result is an ordered sequence such as:

`Text("The value is ") → Math(expression-ref) → Text(" for all ") → Math(variable-ref) → Text(".")`

This is an illustrative sequence contract, not a mandate to introduce a new sentence model. Reuse the canonical mixed-content representation if one exists.

### 2.4 Verify geometric consistency

For each candidate, compare its source geometry with the enclosing sentence/line:

- project onto the local writing direction;
- verify that its horizontal/along-line interval falls between the expected prose neighbors;
- identify graphical components whose bboxes lie within the expression interval;
- flag overlaps, out-of-line placements, rotated components, or source-order conflicts.

Geometry corroborates sequence placement; it must not override an established logical reading order without explicit conflict evidence.

### 2.5 Preserve expression-internal structure

Do not flatten a fraction, radical, script relation or matrix into a plain string when SD-07 has established structure. The inline segment references that structure while retaining the original text and graphic observations. If no structure is established, it may reference an ordered raw component sequence with an unresolved structure status.

## 3. Boundary decision rules

- **Math surrounded by prose:** use SD-05 candidate interval and sentence sequence; retain both neighboring prose segments.
- **Variable in prose:** a single letter is not enough to create a math node. Require the candidate evidence threshold from SD-05.
- **Quantity and unit:** preserve as one source-contiguous phrase unless a stronger framework boundary exists.
- **Chemical formula/species:** preserve element symbols, script relations, charges and phase markers as one formula/species unit when the SD-05 grammar and source evidence bind them.
- **Chemical reaction:** preserve coefficients, species, separators and reaction relation as one region; keep non-contiguous arrow conditions as linked components rather than absorbing intervening prose.
- **Punctuation:** keep punctuation separate until attachment is supported; do not absorb commas/periods into expression content by default.
- **Font/style change:** never use italic, bold, font change or size change alone as an inline boundary.
- **Graphic expression mark:** insert a graphic component reference at its geometrically supported position; do not invent a Unicode substitute.
- **Multiple candidates:** preserve their original order and any prose between them.
- **Uncertain interval:** emit unresolved segment with candidate alternatives; do not lose the sentence.

## 4. Output and invariants

The mixed sequence must preserve:

- exact source order and original text;
- sentence/paragraph ownership;
- expression reference and structure status;
- source atom membership and page geometry;
- graphic component references;
- punctuation/whitespace ownership where established;
- uncertainty and rejected boundary alternatives.

No parallel sentence segmentation or expression parser is introduced by SD-08.

## 5. Validation

| Scenario | Required result |
|---|---|
| Prose + one inline variable | Variable remains at exact sentence position |
| Prose + fraction/radical + prose | Expression remains one positioned segment with internal structure references |
| Multiple expressions in one sentence | Ordered separate math segments with intervening prose intact |
| Quantity with unit | Quantity/unit relationship is not broken by alphabetic token detection |
| Inline chemical formula/reaction | Formula subscripts, charges, species separators and reaction relation remain inside the correct notation region |
| Capitalized element-symbol word in prose | Remains ambiguous/pattern-only unless source structure establishes chemical notation |
| Punctuation adjacent to math | Punctuation retained and ownership justified |
| Italic letter in prose | Not automatically extracted as math |
| Drawn symbol between words | Graphic reference remains at supported sequence position |
| Candidate overlaps ordinary word | Boundary remains unresolved or is narrowed; no word is silently consumed |
| Framework already supplies mixed content | Exact framework representation passes through without reconstruction |

Validate sequence equality and source-atom coverage: every source atom must be represented exactly once in the mixed sequence or explicitly accounted for as a non-text/ignored source observation. No atom may be duplicated or silently dropped.

## 6. Dependencies and ownership

PD-02/03 own reading sequence and text grouping; PD-01 owns character identity; PD-04 owns geometry; SD-05 owns mathematical/scientific candidate boundaries; SD-07 owns expression structure; SD-09 owns display-vs-inline classification; PD-20/21/22 own ambiguity, provenance and completeness.

SD-08 owns insertion of mathematical/scientific notation segments into prose sequence. It does not decide the full expression semantics or page reading order.

## 7. PyMuPDF references

- [TextPage hierarchy](https://pymupdf.readthedocs.io/en/latest/textpage.html)
- [RAWDICT character observations](https://pymupdf.readthedocs.io/en/latest/app1.html)
- [Text trace sequence and character evidence](https://pymupdf.readthedocs.io/en/latest/functions.html)
- [Text geometry and rotated text](https://pymupdf.readthedocs.io/en/latest/recipes-text.html)

Repository dependency is `pymupdf>=1.28.0`; confirm the resolved version before implementation.

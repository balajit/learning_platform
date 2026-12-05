# SD-05 — Mathematical Content Recognition

> **Working Solution Design — revised 2026-12-05**
>
> Defines how the reader identifies candidate mathematical content from PyMuPDF observations. PyMuPDF supplies extraction and geometry; it does not supply a mathematical-region classifier.

## Design status

| Field | Value |
|---|---|
| Parent Problem Definition | PD-05 — Mathematical Content Recognition |
| Group | Mathematical Reconstruction (PD-05–PD-09) |
| Status | Proposed; algorithm specified, thresholds and corpus validation remain |
| Implementation | No production changes authorized |

## 1. Problem and framework boundary

PyMuPDF extracts text at block/line/span/character levels and exposes drawings and image placements. It does not classify a text run as mathematics, distinguish prose from notation, or emit a mathematical expression model.

Relevant native observations:

- `Page.get_text("dict")`: blocks, lines, spans, text, font, size, flags, origin, bbox, direction.
- `Page.get_text("rawdict")`: the same hierarchy with per-character text, origin and bbox.
- `Page.get_texttrace()`: low-level character Unicode/glyph ID, origin, bbox, font/size, direction, sequence number, opacity/type and optional-content layer. It is not organized into TextPage lines or spans; correlate it to structured extraction only when needed.
- `Page.get_drawings()` / `get_cdrawings()`: vector path commands and paint properties.
- `Page.get_image_info()` and image extraction APIs: image placement/metadata and optional payload access.
- TextPage span flags include MuPDF's superscript indication. It is a typographic signal, not math classification.

These are source observations. No single field proves mathematical meaning. In particular, italic font, Greek characters, digits, operators, small type, or an isolated line are not sufficient individually.

## 2. Proposed solution

Implement a **candidate-region detector**, not a symbolic math recognizer. Its output is a set of ordered text/graphic regions classified as `math_candidate`, `prose_candidate`, `mixed_candidate`, or `unresolved`, with evidence and confidence. PD-07 interprets expression structure; PD-08/09 determine inline/display placement.

### 2.1 Input normalization

1. Obtain the framework's extracted regions first. Preserve any math classification it already supplies; do not redetect those regions.
2. For regions without math classification, obtain PyMuPDF dict/rawdict observations. Use rawdict only where character-level segmentation or geometry is needed.
3. Represent each text character/span with source reference, text, bbox, origin, font, size, flags, direction and extraction order.
4. Represent drawing paths and image placements as separate graphical observations. Do not convert them to characters.
5. Express positions in the page coordinate system established by PD-00. For rotated text, project coordinates onto the line's direction vector and its perpendicular; do not compare page x/y as though every line were horizontal.
6. Retain extraction order and geometric order separately.

### 2.2 Candidate feature extraction

For each text line and each contiguous run within it, calculate:

- **Notation features:** count and proportion of mathematical operators, relation signs, brackets, Greek/special mathematical characters, digit-letter adjacency, repeated variable-like tokens, and balanced delimiter candidates.
- **Syntax features:** operator between operand-like runs; relation operator with content on both sides; superscript/subscript candidates; repeated expression patterns; fraction/radical evidence from PD-07's graphical observations when available.
- **Typography features:** font/size/style changes, italic spans, native superscript flag, symbol-font or unusual glyph evidence. These are supporting features only.
- **Geometry features:** normalized gaps between adjacent characters/runs, baseline displacement, overlap, vertical clustering, and whether the run is isolated from surrounding prose.
- **Context features:** surrounding prose words, punctuation, introductory phrases, sentence position, and whether a line is already classified as a heading, caption, table cell or other region by an upstream framework.
- **Graphic adjacency:** nearby paths/images that overlap or align with the candidate run. Proximity alone is not a semantic relationship.

Normalize distances by local median character height and/or advance width. Do not use fixed page-point thresholds across fonts, resolutions, or document scales.

### 2.3 Region candidate algorithm

Process each framework text line in source order:

1. Seed high-specificity candidates where a sequence contains a relation operator with operand-like content on both sides, a recognizable multi-token operator pattern, or a framework-supplied math marker.
2. Add lower-specificity seeds for isolated symbol-heavy runs, Greek/variable-like sequences, native superscript spans, or text adjacent to candidate mathematical graphics.
3. Expand a seed left/right across adjacent characters or spans while the normalized gap remains within a locally calibrated continuation range and no strong prose boundary intervenes.
4. Evaluate the expanded run using all feature families above. A single weak feature cannot promote a run to math.
5. Merge adjacent candidate runs only when their geometric continuity and token sequence support one expression. Preserve a gap or intervening prose token as a boundary.
6. Compare candidate runs with surrounding sentence context. Units, quantities, dates, chemical names, abbreviations and ordinary punctuation may contain mathematical-looking characters; context can lower confidence but must not erase source observations.
7. Emit one of four classifications:
   - `math_candidate`: multiple independent evidence families support mathematical use.
   - `prose_candidate`: contextual/syntactic evidence supports ordinary prose.
   - `mixed_candidate`: a sentence/region contains both prose and a bounded candidate expression.
   - `unresolved`: evidence conflicts or is insufficient.
8. Record feature evidence, source references, detector version and reasons for the classification.

The first implementation should use deterministic rules and calibrated scoring, not an opaque classifier. Weights and thresholds must be selected from labelled examples and measured false-positive/false-negative behavior; do not invent universal numeric thresholds in this design.

### 2.4 Graphic-assisted candidate detection

1. Consider a drawing/image only if its bbox intersects or geometrically aligns with a text candidate or lies within a candidate equation region.
2. Extract path-level geometry and paint properties. Preserve individual path items and sequence numbers.
3. Identify only primitive shapes (horizontal stroke, curve, bracket-like path, arrow-like path) at this stage. Do not assign numerator, radical, vector or operator roles here.
4. Pass candidate graphic observations to SD-07 for structural interpretation.
5. If the content is image-only, mark it as graphical math candidate only when independent context supports that interpretation; PyMuPDF image metadata alone cannot establish mathematical content.

### 2.5 Correlation and visibility

Use `get_texttrace()` selectively when rawdict identity, glyph mapping, paint order or visibility is material. Correlate trace characters to rawdict observations using page, Unicode, origin/bbox and font context; do not assume a one-to-one cardinality. Use trace `seqno`, `opacity`, `type`, and bboxlog/drawing sequence evidence to flag invisible, stroked or potentially covered text. Preserve mismatches as unresolved evidence.

## 3. Outputs and invariants

Each candidate region must retain:

- original text and ordered source character/span references;
- source page and bbox/coordinate frame;
- associated graphic/image references, kept as non-text;
- classification and confidence/evidence record;
- surrounding framework region/sentence reference where available;
- unresolved reasons and alternative classifications.

Do not create a semantic expression tree in SD-05. Do not normalize or rewrite source text. A candidate classification is not proof that all its contents are mathematical.

## 4. Failure and ambiguity rules

- A lone italic letter in prose remains unresolved unless context supplies more evidence.
- A number with a unit is not automatically an equation.
- A horizontal line near text is not automatically a fraction bar.
- A glyph missing from text extraction is not fabricated from a nearby drawing.
- Conflicting framework and PyMuPDF evidence is retained and surfaced; do not silently override framework output.
- If source evidence is image-only or unreadable, record the limitation; generic OCR is not equivalent to mathematical OCR.

## 5. Validation

Build labelled page-region examples independently from parser output. Measure precision and recall separately for math/prose/mixed classes; report confusion cases, not just aggregate accuracy.

| Case | Expected result |
|---|---|
| Ordinary prose containing italic variables/Greek letters | No automatic math classification from typography alone |
| Equation-like sequence with operands and relation operator | Math candidate with contributing evidence |
| Quantity plus unit in prose | Preserve prose context; do not split indiscriminately |
| Inline expression between prose runs | Mixed candidate with ordered boundaries |
| Displayed expression on isolated line | Candidate math region; display decision belongs to SD-09 |
| Fraction/radical represented partly by paths | Preserve text and path evidence; SD-07 evaluates structure |
| Symbol-looking image without contextual evidence | Unresolved graphic region |
| Invisible/overpainted text | Preserve visibility warning and source trace |

Threshold calibration must use a held-out set. Include negative examples deliberately; a test set consisting only of equations cannot establish detector quality.

## 6. Dependencies and ownership

- PD-00 supplies coordinate-frame correctness.
- PD-01 supplies immutable character identity and sequence.
- PD-02/03/04 supply reading order, grouping and text geometry.
- PD-06 supplies script-position evidence.
- PD-07 interprets expression components.
- PD-08/09 determine inline/display context.
- PD-13/14/17 supply image and drawing evidence.
- PD-20/21/22 govern ambiguity, provenance and completeness.

SD-05 owns candidate math-region detection only. It does not own sentence segmentation, expression parsing, page layout, or image semantic recognition.

## 7. PyMuPDF references

- [TextPage hierarchy and span fields](https://pymupdf.readthedocs.io/en/latest/textpage.html)
- [RAWDICT character extraction](https://pymupdf.readthedocs.io/en/latest/app1.html)
- [Text trace, sequence and visibility evidence](https://pymupdf.readthedocs.io/en/latest/functions.html)
- [Drawing extraction](https://pymupdf.readthedocs.io/en/latest/recipes-drawing-and-graphics.html)
- [Page and image APIs](https://pymupdf.readthedocs.io/en/latest/page.html)

Repository dependency is `pymupdf>=1.28.0`; confirm the resolved version and behavior before implementation.

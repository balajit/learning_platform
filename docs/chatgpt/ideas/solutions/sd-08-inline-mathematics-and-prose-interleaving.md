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

1. Select the smallest established logical content owner (paragraph, list item, table cell, caption or standalone notation owner), not the smallest visual line.
2. Build the ordered text-atom stream from original TextPage hierarchy and established reading order. Preserve native extraction order separately.
3. Map each text atom and each drawing/image component to its exact source reference, geometry, coordinate frame and local writing direction.
4. Consume the joint notation candidate graph, whose membership may be non-contiguous in text order. A geometry-linked component remains a separate source atom and must never be fabricated into text.
5. Insert a notation reference only when the joint candidate has exact source mapping and owner-compatible membership; otherwise preserve the unresolved candidate and its competing boundaries.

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

Logical reading order controls the order of text atoms in the mixed-content sequence; geometry controls spatial membership and can establish links to non-contiguous components. Neither substitutes for the other. When source order and geometric grouping conflict, preserve competing boundary/ownership hypotheses and do not silently reorder or consume prose.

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


## 8. Adversarial review — paragraph continuity, ownership and exact interleaving

### 8.1 The interleaving unit is a logical content owner, not one visual line

Inline mathematics may begin on one line and continue on the next because of ordinary line wrapping. Therefore, the “smallest enclosing ... text line” in Section 2.1 is a geometric observation, not a required reconstruction boundary. The processing unit is the smallest established logical owner that contains the candidate—normally a paragraph or sentence sequence, and in other contexts a table cell, list item, caption or other bounded content unit.

Keep the original line/span/character hierarchy and line-break observations. Use PD-02/03's established reading sequence to create the logical stream; do not join lines solely because their bboxes are close, and do not split a paragraph solely because a line ends. A line break can be a layout wrap, an intentional equation break or a real content boundary; the owning context and source evidence decide.

### 8.2 Preserve source order separately from presentation order

Retain the native extraction sequence and the reconstructed reading sequence as distinct evidence. PyMuPDF sort=True is a coordinate-based convenience, not an authoritative human reading order; for dict/rawdict it sorts blocks by coordinates and cannot resolve all columns, sidebars, rotated content or mixed layouts.

Use the established logical order from PD-02/03. For rotated, vertical, right-to-left or bidirectional text, use the owning sequence and local writing direction rather than assuming increasing x means next. If the order is unresolved, keep alternative sequence relationships and do not create a single definitive mixed-content stream.

### 8.3 Exact source ownership and non-contiguous components

An inline notation region can contain components that are not contiguous in the raw text stream: a drawn fraction bar, vector accent, image-backed symbol, script, or condition attached to a reaction arrow. The notation node must retain references to all supported components and their physical positions without pretending they were contiguous text characters.

Apply the following ownership rules:

- Every source text atom is emitted once in the enclosing mixed sequence or explicitly accounted for as unresolved/unassigned. Nested expression nodes may reference those atoms but do not acquire duplicate sequence ownership.
- A non-text graphic is emitted/retained as its own positioned source atom and may be linked into the notation node through an explicit component relationship.
- If two candidate notation regions claim the same source atom, preserve the conflict and alternatives; do not let traversal order choose an owner.
- If a candidate has no exact source mapping, it cannot consume prose. Retain it as unresolved with its candidate source references.
- Keep whitespace and punctuation evidence distinct from notation tokens until ownership is established. Do not create or delete spaces to make the expression render plausibly.

### 8.4 Preserve context in all bounded learning-material owners

The mixed-content behavior is not limited to body paragraphs. Reuse the same bounded interleaving rules where applicable inside:

- a table cell, without crossing cell ownership or flattening its internal rich content;
- a list item or worked-problem step, keeping the prompt, explanatory prose and equation in their original order;
- a figure caption or nearby explanatory paragraph, without absorbing the figure's labels into prose;
- a multi-line paragraph, preserving the logical sentence sequence across visual line wraps.

This is context-aware use of one interleaving capability, not a mandate for a universal recursive content engine. The enclosing owner and allowed child relationships must already be established by the relevant source structure.

### 8.5 Required/deferred boundary

**Required now:** preserve exact prose and notation source atoms; preserve order and ownership; link non-contiguous graphic/script components; keep uncertainty visible; maintain paragraph/cell/caption/problem context; pass through a verified native mixed-content representation without needless reconstruction.

**Deferred:** sentence-level semantic rewriting, paraphrasing, grammar correction, LaTeX generation as a substitute for source evidence, automatic OCR/vision interpretation and semantic explanation of equations. These are not required to faithfully interleave the material.

### 8.6 Additional adversarial acceptance cases

- One inline expression wraps across two or more text lines inside a paragraph.
- Two equations occur on separate lines in the same paragraph with explanatory prose between them.
- A script, vector accent or fraction bar is represented by a separate span/path and is non-contiguous in extracted text.
- Two overlapping math candidates compete for one token or punctuation atom.
- Right-to-left, bidirectional, vertical and rotated text with logical order differing from simple x/y sorting.
- Inline math in a table cell, list item, caption or worked-problem explanation; no content crosses its owner boundary.
- Framework-provided mixed content already preserves source references and ordering: pass it through unchanged rather than reconstructing or duplicating it.
- Candidate boundary includes a word or sentence punctuation but evidence is insufficient: preserve both alternatives and do not silently consume the prose.

### 8.7 PyMuPDF API references

- [Page.get_text sorting, clipping and extraction options](https://pymupdf.readthedocs.io/en/latest/page.html)
- [TextPage hierarchy, line direction/wmode and RAWDICT](https://pymupdf.readthedocs.io/en/latest/textpage.html)
- [Text trace ordering and character-stream limitations](https://pymupdf.readthedocs.io/en/latest/functions.html)

The interleaving algorithm consumes the established source sequence; PyMuPDF's extraction order alone is not the final reading-order decision.

## Evidence-role clarification — inline source sequence and geometry

SD-08 consumes established notation candidates and source geometry to place notation within its logical prose owner. It does **not** reconstruct equation membership or replace SD-07's geometry relations.

| Evidence | SD-08 role |
|---|---|
| Page transformation and rotation | Consume the PD-00 coordinate-frame reference when comparing source positions across rotated or transformed page content. |
| Character bbox and origin | Preserve exact character placement and map candidate atoms to their positions between neighboring prose atoms. |
| Character sequence and text order | Use the established logical reading sequence to interleave prose and notation. Preserve native extraction order separately; neither coordinate sorting nor text-trace paint order is the sequence authority. |
| Span bbox and word/block coordinates | Preserve run and owner extents for locating candidates within paragraphs, cells, list items and captions. Do not use these extents to redefine SD-05 candidate membership. |
| Font, size, flags, color, ascender and descender | Retain as source typography context where useful for mapping or diagnosing extraction boundaries. No style or metric value alone creates an inline math boundary. |
| Line direction and writing mode | Interpret along-line placement and wrapped content in the correct local writing frame, including vertical, rotated and bidirectional text. |
| Drawing bounds and paths | Retain graphic components as separate source atoms at their supported positions and link them to a notation node only through established SD-07 component relations. |
| Image bounding boxes | Retain image-backed content as a separate positioned atom; do not convert the image extent into text or reconstructed notation. |
| Text trace and sequence numbers | Diagnose glyph/paint/visibility discrepancies only. They do not determine logical prose order or punctuation ownership. |

The dependency is: established logical owner and reading sequence → SD-05 candidate/source-atom mapping → SD-07 component references for non-contiguous geometry → SD-08 mixed-content insertion. SD-08 must not consume intervening prose or punctuation merely because it lies inside a geometric envelope. Every text atom remains represented once in the sequence or explicitly unresolved/unassigned; non-text components remain separate source observations linked by reference.

# Identifying an Equation's Geography

**Status:** Design proposal  
**Scope:** Determine which source observations contribute to an equation and establish its spatial extent on a PDF page.  
**Repository baseline inspected:** `feat/sd05-text-equation-grammar`  
**Design constraint:** Preserve the twelve evidence sources and their stated priority. They are evidence sources, not twelve mandatory sequential stages.

## 1. Problem and output

The task is not merely to draw a rectangle around text that looks mathematical. It is to answer two related questions:

1. **Membership:** Which observed characters, text fragments, and graphical components belong to this equation?
2. **Extent:** Given those accepted members, what page region do they occupy?

These answers must remain distinct. The enclosing rectangle can include nearby prose or unrelated marks; therefore, a rectangle alone is not proof of membership.

For each equation candidate, the analysis should produce:

- the source-backed notation candidate (when one exists);
- the accepted member observation and token identities;
- supporting and contradicting spatial/typographic evidence;
- linked graphical components, when justified;
- the member-set bounds and the enclosing equation bounds;
- unresolved or excluded observations, with reasons;
- the coordinate frame in which the bounds are expressed.

A geometry-only region is not sufficient to assert that an equation exists. SD-05 source text and grammar remain the source of mathematical recognition. Geometry helps establish which source observations belong together and how they are arranged.

## 2. The twelve evidence sources

The inventory below is intentionally preserved in its established priority order. Priority is not execution order: item 12 is a prerequisite for reliable spatial comparisons even though it remains priority 12 in the inventory.

| Priority | PyMuPDF evidence | What it helps establish |
|---:|---|---|
| 1 | Character `bbox` | Whether a character belongs to the equation's spatial extent |
| 2 | Character `origin` | Baseline and vertical positioning |
| 3 | Character sequence and text order | Whether characters continue the expression |
| 4 | Span `bbox` | Whether text and symbols occupy the same region |
| 5 | Font name and size | Whether symbols have different typographic roles |
| 6 | Ascender / descender | Vertical extent of text and mathematical notation |
| 7 | Line direction and writing mode | Text orientation and alignment |
| 8 | Word and block coordinates | Relationship with surrounding prose |
| 9 | Drawing bounding boxes and paths | Fraction bars, radical strokes, brackets and other graphical components |
| 10 | Image bounding boxes | Whether graphical content intersects or relates spatially to the equation |
| 11 | Text trace and sequence numbers | Original text emission and paint sequence |
| 12 | Page transformation and rotation | Correct interpretation of coordinates |

### How each source contributes

1. **Character `bbox` — local membership evidence.** The character rectangle is the most granular direct spatial observation for text. It lets the analysis compare a candidate character with other candidate members, a line or symbol, and nearby non-member text. A character is not included solely because its rectangle is close to the equation.

2. **Character `origin` — baseline evidence.** The origin helps distinguish characters sharing a baseline from raised or lowered characters and helps explain vertical placement when glyph rectangles differ in height. It is a point observation, not a replacement for the character bounds.

3. **Character sequence and text order — expression continuity.** Source sequence helps preserve the expression's character/token progression and identify fragments that continue it. Provider order is evidence about emission/order, not automatically the page's human reading order. It must be interpreted with geometry and writing direction.

4. **Span `bbox` — grouped text extent.** A span groups characters sharing provider text/style properties. Its bounds provide a useful cross-check for character-level membership and help detect when a candidate has been split across spans. A span boundary is not necessarily an equation boundary.

5. **Font name and size — typographic context.** Font changes and size differences can help explain mathematical roles or distinguish notation from surrounding prose. They are supporting clues only: a font change does not itself create a new mathematical component, and matching fonts do not prove common membership.

6. **Ascender / descender — glyph vertical envelope.** These metrics help interpret why glyphs with a shared baseline have different vertical extents and help compare raised/lowered notation. They contextualize bounds; they should not be used as standalone membership rules.

7. **Line direction and writing mode — local orientation.** These establish the direction in which positions and adjacency should be interpreted. Horizontal assumptions must not be silently applied to rotated or vertical text. Direction is also needed to interpret origins and line continuity consistently.

8. **Word and block coordinates — surrounding layout.** Words and blocks show how the candidate relates to explanatory prose, labels, neighbouring lines, columns, and other page regions. They help distinguish an equation from a nearby sentence or identify an expression broken across provider blocks. Block boundaries are not semantic boundaries.

9. **Drawing bounding boxes and paths — non-text components.** Vector paths can provide evidence for a fraction bar, radical stroke, bracket, delimiter, or other graphic component. The captured path is initially neutral geometry: its mathematical role is assigned only when it is connected to a source-backed notation candidate and the required structural evidence. A drawing record may contain several low-level operations and must not automatically be treated as one meaningful symbol.

10. **Image bounding boxes — image-region relationship.** Image bounds establish where raster content occurs relative to candidate text and other page elements. They can show that an equation-like region is contained in, adjacent to, or referenced by an image. A bounding box cannot reveal the image's mathematical contents. Without an independently supported image interpretation/OCR capability, an image intersection is contextual evidence, not proof that the image contains an equation.

11. **Text trace and sequence numbers — provenance and paint evidence.** Trace records can corroborate character/glyph observations and show original text emission and paint sequence. They are useful for explaining discrepancies between text extraction views. Paint order must not be mistaken for reading order or equation membership.

12. **Page transformation and rotation — coordinate interpretation.** This establishes how the page and its observations are positioned and transformed. All bounds being compared must be known to use a compatible coordinate space. Preserve native coordinates and transform metadata; normalize only through a known, captured transform chain. If the transform chain is incomplete or incompatible, do not compare the affected bounds as though they shared a frame.

## 3. Evidence is connected through several paths

There should not be one universal twelve-step sequence. The code should first establish which evidence is available, then follow the paths relevant to the candidate's observed layout. The paths converge on one membership decision and one extent calculation.

### Shared foundation

Before comparing any geometry:

- bind observations to their page and immutable source/archive locations;
- establish the coordinate-space labels and page-frame facts;
- apply only known page transforms;
- retain unavailable or incomplete evidence explicitly.

This makes item 12 a dependency of spatial comparison, not a reason to reorder the evidence inventory. An observation whose coordinate space cannot be reconciled remains available as source evidence but cannot support a geometric comparison in another frame.

### Path A — inline or predominantly linear equation

For an expression that follows a text line:

1. Use the SD-05 candidate and its source tokens to identify the expression's textual extent.
2. Use character bounds, origins, and sequence (1–3) to test continuity and local placement.
3. Use span bounds and typography (4–6) to cross-check grouping and vertical extent.
4. Interpret alignment and adjacency using line direction/writing mode (7).
5. Compare word/block coordinates (8) to separate the expression from surrounding prose.
6. Use trace evidence (11) to corroborate source emission where extraction views disagree.

This path may need no drawing or image evidence. Their absence is not a failure when the equation is fully represented by text.

### Path B — display equation or expression split across lines/blocks

For a display expression, stacked notation, or text emitted in separate blocks:

1. Start from the source-backed SD-05 candidate(s); do not create a mathematical candidate from page geometry alone.
2. Establish page frame (12), then use word/block coordinates (8) to understand the local page region and surrounding prose.
3. Use character bounds/origins and sequence (1–3), interpreted through line direction (7), to connect fragments across lines or blocks.
4. Use span bounds and font metrics (4–6) to explain differences in glyph height and typographic grouping.
5. Check text trace (11) as corroborating provenance, not as the reading-order authority.
6. If a visible vector component participates in the expression, follow Path C for that component.

This path allows spatial evidence to connect fragments without assuming that one PyMuPDF block, span, or line equals one equation.

### Path C — equation with a graphical component

For a fraction bar, radical stroke, bracket, or similar component:

1. Establish a source-backed notation candidate and its owner scope.
2. Use character/token evidence (1–8) to establish the textual operands and their positions.
3. Inspect drawing bounds and paths (9) as neutral observations.
4. Relate the drawing to candidate text using compatible coordinate frames and explicit spatial relationships.
5. Accept the drawing as part of the equation only when the candidate and structural evidence support that relationship. Otherwise retain it as an unassigned drawing observation.
6. Include the accepted drawing bounds when calculating the equation's enclosing extent.

A horizontal line near two text fragments is not automatically a fraction bar. The notation candidate, operand membership, owner scope, and the relevant geometric relationship must agree. If more than one assignment remains plausible, preserve ambiguity.

### Path D — equation associated with an image

Use image bounds (10), page layout, and nearby text to establish spatial association. This can support statements such as “this image region is referenced by the equation” or “the candidate overlaps this image occurrence.” It cannot establish the mathematical contents of the image. Reading equation content inside raster images requires a separately approved and qualified capability; it is not inferred from image geometry.

### Path E — extraction disagreement or unusual paint sequence

When raw text, spans, characters, and trace views disagree, compare their source identities and exact locations. Use trace/sequence evidence (11) to explain emission differences, and use geometry (1, 2, 4, 8, 12) to test whether the observations nevertheless occupy the same visual region. Do not silently choose one view or convert paint order into reading order. Preserve the conflicting observations and record the unresolved decision.

## 4. How the code should connect the evidence

The implementation should build on the current V1 notation evidence contracts rather than introduce a second evidence model:

- `PageSpatialMap` in `notation_evidence.py` is the page-scoped, neutral view over existing P1/P2 observations. Its `SpatialObservation` records retain source locators, source order, text, origin, bounds, coordinate space, and attributes. The current observation kinds include text blocks, spans, characters, trace characters, drawings/components, image occurrences/resources, and bbox-log events.
- `NotationRelationshipGraph` in `notation_relationships.py` records owner attribution and neutral, owner-bounded relationship candidates. A relationship candidate is not an accepted mathematical relationship.
- `NotationCandidateSet` in `notation_candidates.py` contains source-addressed tokens and SD-05 grammar-backed notation candidates. The grammar path is text/token based; it does not use page geometry to invent an equation.
- `NotationResolutionResult` in `notation_resolver.py` records accepted structures and rejected, ambiguous, unresolved, or unsupported decisions. Accepted structural decisions already require SD-05 candidate and grammar evidence.

The equation-geography work should connect these artifacts, not replace them:

```text
immutable P1/P2 observations
          |
          v
PageSpatialMap + page-frame/coordinate qualification
          |
          +-------------------------------+
          |                               |
          v                               v
SD-05 tokens and grammar candidates   neutral spatial relationships
          |                               |
          +---------------+---------------+
                          |
                          v
          candidate-scoped evidence evaluation
                          |
             +------------+------------+
             |            |            |
             v            v            v
          accepted     rejected     unresolved /
          members      evidence     ambiguous links
             |            |            |
             +------------+------------+
                          |
                          v
          member set + linked graphical members
                          |
                          v
          member bounds and enclosing equation bounds
                          |
                          v
          source-addressed geography result
```

The two branches need not execute in a single rigid order. Page-frame qualification and observation indexing are shared prerequisites. SD-05 candidate production and neutral relationship measurement can be performed independently once their inputs exist; candidate-scoped evaluation joins them. A candidate may use only the evidence paths relevant to its observed structure.

### Membership evaluation

For each candidate, the evaluator should:

1. Resolve every token to its exact source observations and source addresses.
2. Keep the candidate's existing canonical owner path and page scope. Do not expand the owner boundary to make nearby observations fit.
3. Gather relevant spatial relationships and the applicable typography, layout, drawing, image, and trace evidence.
4. Record which evidence supports, contradicts, or is unavailable for each proposed member/link.
5. Accept only members supported by the applicable source and structural requirements. Keep unassigned observations unassigned.
6. Preserve competing assignments as ambiguous rather than choosing by an arbitrary score or nearest-neighbour rule.

The evidence ledger should distinguish **member source observations** from **supporting evidence observations**. For example, a fraction bar may be a member of the equation, while nearby block coordinates or trace events may support the decision without themselves being equation content.

### Extent calculation

After membership is decided:

- Compute the **member bounds** from accepted text-character and accepted drawing-component bounds in one compatible coordinate space.
- Compute the **equation envelope** as the enclosing rectangle of those accepted member bounds.
- Keep image bounds and contextual prose bounds separate unless a separately supported interpretation makes them equation members.
- Preserve each member's original bounds and source locator. The aggregate rectangle is derived evidence; it must not overwrite source geometry.
- If accepted members have incompatible or unknown coordinate spaces, do not emit a falsely precise aggregate rectangle. Return an unresolved extent with the reason.

The envelope is a useful spatial summary, not a semantic boundary oracle. Its rectangle may contain whitespace or nearby unrelated content; the member list remains authoritative.

## 5. Multiple valid sequences, not one universal order

The implementation should select an evidence path based on the candidate's observed form and available evidence, not force every item through the same stages.

| Observed form | Main evidence path | Optional/corroborating path |
|---|---|---|
| Inline text equation | 1–8 | 11 |
| Multi-line or fragmented display equation | 1–8, with 12 as spatial prerequisite | 11; 9 when graphical notation is present |
| Fraction/radical/bracketed notation | SD-05 candidate + 1–8 + 9 | 11 |
| Equation near or inside an image region | Candidate + 1–8 + 10 | 9 or 11 when available |
| Conflicting extraction/paint views | 1, 2, 4, 8, 11, 12 | 3, 5–7, 9–10 as relevant |

These are evidence routes, not hard-coded equation classes. The actual candidate and source observations determine which route is appropriate. The implementation must also tolerate partial evidence: missing drawing data should not invalidate a text-only equation; missing trace data should not invalidate otherwise sufficient evidence; missing coordinate qualification must block geometric conclusions that depend on it.

## 6. Result contract and auditability

The result should be deterministic and source-addressed. At minimum it needs:

- page, archive, source-index, candidate, and owner identities;
- coordinate-space identity and transform qualification;
- accepted member observation IDs and token IDs;
- linked drawing-component IDs, if any;
- supporting evidence IDs, kept separate from members;
- excluded/unassigned observations and reasons;
- accepted/rejected/ambiguous/unresolved dispositions for proposed relationships;
- per-member original bounds and the derived enclosing equation bounds;
- producer/rule version and diagnostics.

Do not add a second CanonicalDocument or mutate the immutable source observations. This is a specialist result over the existing evidence and candidate artifacts. Any later canonical projection must use the existing V1 construction and lineage rules.

## 7. Guardrails

- **Text/grammar leads; geometry supports.** Geometry must not seed mathematical recognition or invent missing operands.
- **Owner and page scope remain bounded.** Spatial proximity does not authorize crossing canonical ownership boundaries.
- **No universal proximity score.** Do not introduce unvalidated weights, distance bands, or nearest-neighbour acceptance. Any numeric geometric rule must be tied to a specific structural requirement and qualified against representative fixtures.
- **No conflation of order.** Provider sequence, trace/paint sequence, geometric adjacency, and human reading order are distinct evidence dimensions.
- **No semantic inference from a rectangle.** Drawing/image bounds establish location, not mathematical meaning.
- **Preserve ambiguity and source evidence.** Failed or incomplete interpretation must not erase observations or produce a fabricated equation extent.
- **Do not over-require all twelve.** They are available evidence sources with different applicability; a valid text-only case need not have drawing or image evidence.

## 8. Current implementation gaps to verify before coding

The current contracts provide a useful foundation, but this design does not assume that every detail in the twelve-item inventory is already represented and consumed end to end.

In particular, verify the capture-to-`PageSpatialMap` mapping for:

- character origins and bounds, span bounds, font name/size, ascender/descender, line direction, and writing mode;
- the exact relationship between raw text order, text trace characters, and bbox-log sequence;
- drawing component bounds and the source paths from which they were derived;
- image occurrence bounds and their exact source locators;
- page transform matrices, coordinate-space labels, and whether a complete transform chain is available to the notation stage.

The exploration script captures a broad set of PyMuPDF observations, but it is an exploration/archive tool and does not itself reconcile these observations into equation membership. The current `PageFrameEvidence` model also records a transform-chain status of `not_captured`; this must not be described as a fully qualified transform chain. These gaps should be established from the actual capture/archive fixtures before implementation scope is chosen.

## 9. Minimal implementation direction

Do not begin by writing a new all-purpose equation detector. Start with one representative, source-backed equation candidate and trace the existing artifacts end to end:

1. Inspect its archived P1/P2 observations and confirm which of the twelve evidence sources are actually present.
2. Build a field-coverage map from those observations to `PageSpatialMap` and identify missing mappings without changing the source archive.
3. Trace its SD-05 candidate, token source addresses, owner path, and current relationship graph.
4. Manually adjudicate the equation's member set and extent from the rendered source page.
5. Express only the missing candidate-scoped evidence connection needed to reproduce that adjudication.
6. Add a test that asserts members, non-members, linked graphical components (if present), bounds, and unresolved evidence—not merely the final rectangle.

Then repeat with a materially different layout, such as a fragmented display equation or a fraction. This will show which sequencing variation is real before introducing a generalized routing mechanism.

**Design decision:** Treat equation geography as a candidate-scoped synthesis of independently captured evidence paths. Preserve the twelve-source inventory; qualify coordinate interpretation; let SD-05 establish mathematical candidates; use neutral spatial evidence to connect and test candidate members; and derive the equation envelope only after membership is resolved.

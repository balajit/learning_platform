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

- Source-addressed lexical/grammar hypotheses from SD-05, which may be absent or incomplete.
- Neutral position and script/base attachment candidates from SD-06.
- Page-wide neutral geometry and structural candidate relations, which may seed notation regions before SD-05 has a complete parse.
- TextPage `dict`/`rawdict` observations.
- `get_drawings()`/`get_cdrawings()` path items and paint properties.
- Optional `get_texttrace()` and bboxlog sequence evidence for selected glyph/visibility ambiguities.
- Page coordinate context from PD-00.

All text and drawing components remain separate source observations. Geometry comparisons use a local writing-direction basis and preserve raw measurements and declared frame/precision. Normalized distances are diagnostic features only; they are not acceptance thresholds, candidate rankings or proof of structural membership.

## 2. Common structural reconstruction method

### 2.1 Build a local expression graph

Create a page-wide neutral evidence graph and a joint syntax–geometry interpretation graph.

**Neutral evidence production:** build source-addressed nodes and measured spatial relations independently of SD-05. This can propose a horizontal stroke with clusters above/below, an arrow-like path, paired enclosure, raised/lowered run or row/column arrangement before a parse exists. It does not assign fraction/radical/vector/matrix/chemical roles.

**Joint interpretation:** SD-05 grammar hypotheses and SD-07 structural hypotheses are peers in one bounded solver. Geometry may seed a notation candidate; grammar may request or constrain a geometric component; candidate edges may satisfy grammar role slots; a parse may be rejected or retained as partial when required geometry is absent. The solver iterates over an append-only candidate graph and packed alternatives until stable or bounded. This is not an invocation cycle between specialists: evidence producers remain independent, and only the joint solver exchanges hypotheses. The prior strictly sequential Phase 1 → SD-05 → Phase 2 dependency is superseded.

- **Nodes:** text atoms/runs, script runs, drawing primitives, image regions, and framework-supplied components.
- **Node attributes:** source reference, type (text/path/image), raw content, bbox, direction, baseline, size, font context, paint sequence and evidence status.
- **Edges:** ordered-before, above/below, overlaps, horizontally/vertically aligned, contains, enclosed-by, adjacent-to, and possible-base-of.
- **Edge attributes:** exact source-node references, raw measured geometry, declared coordinate frame/transform, source-sequence evidence, provider precision where known, derivation method, producer/version and rule-profile version. A normalized distance may be retained as a derived diagnostic but is not a semantic score or acceptance predicate by itself. Do not use an opaque aggregate confidence score.

This graph is an algorithmic working structure, not a new canonical AST. Preserve observations independently of inferred edges.

### 2.2 Detect primitive components

1. Preserve text nodes as source character/token observations with their original geometry; do not label operators, delimiters or mathematical roles in this candidate-agnostic phase.
2. From drawing nodes, classify geometric primitives only: horizontal/vertical strokes, line segments, curves, closed paths, rectangles/quads and arrow-like path shapes.
3. Retain path paint properties and sequence numbers. Exclude or flag paths that are invisible, clipped, covered, or part of page furniture where evidence permits.
4. Record primitive dimensions and local-scale ratios as measured/derived features. They may contribute to a versioned structural predicate or a calibrated candidate objective when validated on independent evidence; they are never sufficient by themselves to establish mathematical membership.
5. Preserve SD-06 positional relations as neutral raised/lowered/base-attachment facts; do not assign exponent, index, fraction, radical, vector or chemical roles in this phase.

### 2.3 Apply structure detectors in dependency order

Run detectors from local/simple to enclosing/compound structures. A detector may consume components only when it records their source references and does not destroy alternative candidate relations.

#### A. Fraction candidate

1. Generate a possible separator candidate from a horizontal stroke/path or a source glyph that may act as a fraction separator. This candidate may exist before any grammar parse.
2. Generate operand-group hypotheses above and below the separator from source-addressed text/graphic components and their spatial relations. Do not require a pre-existing complete SD-05 candidate.
3. Ask the bounded text parser for numerator/denominator parses over the geometry-proposed ordered operand groups. The parser consumes text-token sequences only; the joint solver binds parse roots to the non-contiguous geometric separator/operand relation. Conversely, parse-root boundaries constrain the component groups and separator scope.
4. Evaluate declared structural predicates using local writing direction, alignment/overlap, operand extent, vertical ordering, source/owner scope, delimiter constraints, path visibility and available measurement precision. Preserve raw measurements and every alternative. Use local normalized geometry and versioned tolerances where they improve discrimination, but qualify them against independent positive/negative/ambiguous cases; do not invent universal coordinate constants or tune a cutoff on the same fixtures used for acceptance. No single ratio, proximity or score may establish membership. If the result is sensitive to unavailable precision or competing predicates remain valid, preserve the ambiguity.
5. Reject only candidates that violate a declared hard prerequisite or a source-backed negative constraint, such as a stroke proven to be a repeated table rule or an underline owned by unrelated prose. A long stroke or proximity observation alone is not a rejection/acceptance oracle.
6. Emit an accepted fraction relation only when exactly one numerator/denominator assignment satisfies all declared prerequisites. Otherwise retain the possible separator, every supported operand assignment and the unresolved reason.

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

1. Run local detectors and retain all candidates with their exact source references, predicates, measurements and unresolved states.
2. Resolve with hard invariants (page/owner scope, source identity, compatible coordinate frames, grammar well-formedness, component ownership and supported nesting) plus versioned geometric/syntactic predicates. Where multiple globally consistent assignments remain, preserve the packed alternatives. A deterministic objective or calibrated evidence model may order candidate exploration, but it must not silently convert a close/unsupported choice into accepted structure; acceptance requires the declared structural predicates and a unique supported interpretation, or an explicitly approved ambiguity policy.
3. Do not allow one undifferentiated drawing path to become two incompatible structural marks. A path may contribute to separate structures only when distinct path items/subsegments are individually source-addressed and the ownership rule permits it.
4. Permit nested structures only when source-backed containment and component membership are consistent; a derived enclosing bbox is a result, not proof.
5. If multiple candidate relations satisfy all declared constraints, preserve the competing relation set and emit unresolved/ambiguous status rather than choosing one.
6. Preserve the original ordered component inventory, accepted relations, rejected candidates with reasons, unresolved alternatives and unconsumed source references.

No universal thresholds, corpus-fitted tolerances or score margins are authorized. Labelled examples may expose counterexamples and qualify explicitly declared detector mechanics; they must not be used to tune a general-purpose geometric cutoff. Use exact source-supported predicates and measurement precision. A numeric tolerance is permitted only when its applicable provider/measurement uncertainty contract is independently documented; otherwise preserve the relation as unresolved. Normalized ratios remain diagnostic and are not a ranking score.

## 3. Output contract

Every Phase 1 node and edge must resolve to the sealed P1 archive/P2 index through an exact source locator (including nested path where applicable). Preserve original observation identity and modality; do not synthesize a character, path segment or image component. Every derived relation records its endpoints, raw measurements, coordinate frame/transform, method/producer version, applicable uncertainty/precision, rule predicate and evidence status. If coordinate frames are incompatible or a required transform is absent, emit no accepted relation for that comparison and retain an explicit unresolved/unavailable record.

Phase 1 output must also reconcile its declared in-scope source inventory: each source observation is represented as a graph node, explicitly excluded with a reason, or recorded unavailable/failed under the capture contract. Candidate edges do not consume or reassign source observations. Joint structure relations retain the relevant grammar-root references, exact component references, accepted/rejected/unresolved alternatives and decision predicates; they do not replace the Phase 1 graph or source inventory.

**Phase 1 — candidate-agnostic evidence output:** record source primitive references, primitive classifications (stroke, curve, enclosure, arrow-like path, text/image component), measured geometry, coordinate frame, paint/sequence evidence, local cluster membership, and detector/version. Relations must remain neutral (for example, above/below, overlaps, aligned, enclosed-by); do not emit fraction/radical/vector/matrix/chemical-role labels in this phase. This is the only SD-07 output SD-05 may consume.

**Phase 2 — candidate-bound structure output:** for every accepted structure, record:

- structure kind and component references (e.g. numerator/denominator, radical/radicand, delimiter pair/contents, matrix row/column/cell, operator/limits);
- source observations and page coordinates;
- detector name/version, rule-profile version and measured features;
- accepted and rejected alternatives with the predicates that decided them;
- unresolved status/reason where applicable.

This is a derived joint relation/parse graph over source elements. It must not replace raw text, glyph or path evidence. The Earley/SPPF remains the ordered-text parser; the joint graph solver composes its roots with geometry-backed non-contiguous structures. A full MathML/LaTeX serializer is outside this SD unless separately required and designed.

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

SD-07 Phase 1 owns candidate-agnostic geometric evidence. SD-05 owns lexical/grammar hypotheses. SD-07 structural hypotheses and SD-05 grammar hypotheses are peers in the joint syntax–geometry solver; neither is a one-way consumer of the other's finalized output. The solver may use geometry to seed candidate regions and structures, and grammar to constrain component membership and notation roles. SD-08/09 consume the resulting joint notation artifact for owner interleaving and display layout. SD-07 does not identify chemical elements or infer chemical meaning.

## 7. PyMuPDF references

- [TextPage and RAWDICT](https://pymupdf.readthedocs.io/en/latest/textpage.html)
- [Text extraction details](https://pymupdf.readthedocs.io/en/latest/app1.html)
- [Text trace and sequence numbers](https://pymupdf.readthedocs.io/en/latest/functions.html)
- [Drawing path extraction and path items](https://pymupdf.readthedocs.io/en/latest/recipes-drawing-and-graphics.html)
- [Page drawing and image APIs](https://pymupdf.readthedocs.io/en/latest/page.html)

Repository dependency is `pymupdf>=1.28.0`; confirm the resolved version before implementation.


## 8. Adversarial review — drawing fidelity, detector limits and source context

### 8.1 PyMuPDF drawing observations and paint order

The drawing input contract must retain the actual API and options used:

- Page.get_drawings() returns path dictionaries that may group multiple drawing commands sharing paint properties. A path is not necessarily one visible symbol or one semantic object.
- Page.get_drawings(extended=True), or Page.get_cdrawings(extended=True) where the optimized tuple representation is selected, can expose clip and group records and their hierarchy level. Preserve those records and their scope; do not treat a clipped path as an ordinary fully visible mark.
- Drawing records expose seqno and may expose layer, stroke/fill properties, opacity, width, items and bounds. Preserve the properties that affect whether a mark is visible and how it is composed.
- Page.get_bboxlog() provides the page appearance command sequence. Its item index corresponds to seqno values in get_drawings() and get_texttrace(). Use this only for the documented paint-order/overlap relationship. It does not supply semantic ownership or guarantee that every geometric overlap means occlusion.
- Text trace and RAWDICT are different extraction streams. Do not align them or drawing records by list index. Correlate through documented seqno where applicable, source geometry and explicit capture provenance.

The default drawing output does not provide a complete semantic picture of every painted object. A missing path, clipped path, optional-content layer, shading or image must not be converted into a confident negative structural result. Preserve unavailable or uncertain evidence.

### 8.2 Detector order is dependency-driven, not a destructive pipeline

The detector letters in Section 2.3 describe a useful inventory, not a mandatory irreversible order. Pairing delimiters and establishing local containment may be needed before determining fraction/radical scope; nested structures may require bottom-up candidate evaluation. The processing rules are:

1. Preserve the complete primitive inventory before structural classification.
2. Establish neutral geometry and containment alternatives.
3. Generate local structure candidates without consuming or deleting source components.
4. Resolve nested candidates only when containment and component ownership are supported.
5. Retain incompatible candidates and their evidence when no explicit rule resolves them.

A path may contribute distinct subsegments to multiple structures only when the extracted path items demonstrate those separate segments. One undifferentiated path must not be duplicated into incompatible roles.

### 8.3 Multi-line and bounded-context structures

A mathematical structure can span multiple text lines, contain components above/below a baseline, or be embedded inside a paragraph, table cell, caption or figure. A line boundary is not automatically a hard structure boundary. Conversely, page, column, cell and owner boundaries must not be crossed merely because two components are close.

Use the owning source region and its established boundaries. Cross-line composition is allowed only when local geometry and structural continuity support it. Cross-column or cross-page composition requires explicit upstream relationship evidence and must not be inferred from proximity. In a table cell, expression components remain owned by that cell; do not absorb neighboring cells or table rules into the expression.

### 8.4 Detector-specific false-positive controls

- **Fractions:** distinguish a bar from table rules, underlines, minus signs, fraction glyphs, borders and page furniture. A text glyph representing a slash may be a linear division operator rather than a stacked fraction.
- **Radicals:** require evidence for the radical sign and radicand scope; a check mark or overline is not enough.
- **Delimiters:** preserve unmatched and crossed delimiters; do not force a balanced parse to repair source notation.
- **Matrices/arrays:** repeated alignment can be a table, tabular prose, list or equation system. Require the appropriate owner/context and preserve irregular/empty positions only when visually established.
- **Large operators:** distinguish a limit from an adjacent footnote, annotation, exponent or unrelated text.
- **Vector accents/arrows:** distinguish accents from implication/reaction arrows, leaders, diagram arrows and decorative marks. A chemical reaction arrow belongs to the reaction sequence, not to a nearby species as a vector accent.
- **Operator sequencing:** preserve the source sequence and unresolved precedence; do not let geometric proximity invent multiplication, grouping or operand binding.

No detector may use a successful render or a plausible mathematical result as evidence that its source component assignment is correct.

### 8.5 Required/deferred boundary

**Required now:** preserve all source text/path/image observations; use drawing paint and clipping evidence where available; keep candidate-agnostic and candidate-bound phases acyclic; record every component assignment, rejected alternative and unresolved scope; preserve owner boundaries and resource limits.

**Deferred:** full reconstruction of arbitrary image-only formulae, OCR/vision, chemical bond-line structures, general piecewise/tensor notation, symbolic algebra and mathematical validation. Add only when a concrete learning-material fixture and expected behavior justify the capability.

### 8.6 Additional adversarial acceptance cases

- A fraction-like bar that is a table rule, underline, minus sign or clipped drawing.
- A path composed of multiple commands where only one subsegment participates in a symbol.
- Nested clips/groups, optional-content layers, transparent/covered paths and text covered by later paint operations.
- RAWDICT, text-trace, drawing and bboxlog streams with different grouping/cardinality; only documented sequence relationships may be used.
- Multi-line numerator/denominator, radical scope crossing a baseline, and a matrix embedded within prose or a table cell.
- A chemical reaction arrow with conditions above/below it versus an ordinary vector/implication arrow.
- A matrix-like alignment that is actually a table or prose columns.
- Missing image payload, shading or unknown glyph identity: retain the source reference and report structural reconstruction as unavailable/partial.

### 8.7 PyMuPDF API references

- [Page.get_drawings / get_cdrawings, extended clipping and groups](https://pymupdf.readthedocs.io/en/latest/page.html)
- [Page.get_bboxlog and sequence-number correspondence](https://pymupdf.readthedocs.io/en/latest/functions.html)
- [TextPage / RAWDICT and text trace distinctions](https://pymupdf.readthedocs.io/en/latest/textpage.html)
- [Drawing and graphics extraction](https://pymupdf.readthedocs.io/en/latest/recipes-drawing-and-graphics.html)

The API supplies geometry and paint instructions, not mathematical object labels.

## Evidence-role clarification — geometry reconstruction and equation membership

SD-07 is the **geometry-relation and candidate-bound expression-structure owner**. The six-stage flow below describes its evidence dependencies. It is not a 12-signal scoring model, and it does not make every observation equally authoritative.

### 1. Geometry processing flow

1. **Normalize coordinates.** Consume PD-00's page transformation and rotation context to express text and drawing positions in a comparable page frame. Retain original coordinates and the transform used; do not apply the transform twice.
2. **Establish text geometry.** Build from character bboxes and origins to span, line and block context. Preserve character-level detail; higher-level boxes are grouping/context, not substitutes for character membership.
3. **Establish non-text geometry.** Capture relevant drawing paths, bounds and paint properties as separate source observations. Retain image bounds as separate image observations; do not infer image content from its rectangle.
4. **Relate the geometry.** Derive measured alignment, overlap, relative position, containment, continuity, adjacency and separation in the local writing-direction frame. Keep each relation tied to its source nodes, measurements, coordinate frame and detector version.
5. **Co-analyze syntax and geometry.** Join geometric component/group hypotheses with grammar role slots; allow either side to seed candidates and constrain the other. Require both geometry-specific and grammar-specific preconditions for a fully recognized structure.
6. **Conclude with evidence.** Record accepted/rejected/unresolved component membership, packed grammar/structure alternatives, constraint provenance, excluded/unconsumed observations and the accepted-member envelope. If evidence is inconclusive, retain a possible relation or unresolved membership; do not force a boundary.

### 2. Roles of the 12 coordinate and typography items

| Item | Role in SD-07 |
|---|---|
| Page transformation | Establishes the mapping into the common page coordinate frame. |
| Page rotation | Establishes page orientation so text and drawing positions are compared in the same frame. |
| Character bbox | Supplies the occupied area for each text character; primary evidence for overlap, extent and component membership. |
| Character origin | Supplies text placement/baseline evidence; helps interpret vertical placement and alignment. |
| Font | Supplies the font-metrics context for interpreting text geometry; not a mathematical-role label. |
| Font size | Supplies local scale for normalized geometric comparisons. |
| Font flags | Preserves typographic flags as source context; flags do not identify mathematical structure. |
| Font color | Preserves visual-style context that may help explain or qualify an observation; color alone cannot establish membership. |
| Ascender | Describes font extent above the baseline and supports vertical-extent interpretation. |
| Descender | Describes font extent below the baseline and supports vertical-extent interpretation. |
| Line direction | Establishes the local text progression axis and its normal for direction-aware spatial relations. |
| Writing mode | Distinguishes horizontal and vertical writing so axes and alignment are interpreted correctly. |

These values are not all character-level fields in PyMuPDF: font, size, flags, color, ascender and descender are obtained from their source span context and must retain that span reference. Character bbox and origin remain character observations. Line direction and writing mode remain line observations.

### 3. Additional evidence inventory and its specific use

The following observations supplement the 12 coordinate/typography items. Their roles are distinct:

| PyMuPDF evidence | SD-07 role |
|---|---|
| Character sequence and text order | Constrains component order and continuity. Use the established logical reading sequence; extraction order is retained as evidence, not assumed to be final reading order. |
| Span bbox | Supplies run-level extent and grouping context; compare it with constituent character geometry rather than replacing it. |
| Word and block coordinates | Establish neighboring prose, owner and larger-region context; help identify separation and hard boundaries, but do not alone decide equation membership. |
| Drawing bounding boxes and paths | Supply non-text geometric primitives such as strokes, curves, enclosures and arrow-like paths. Retain path items, clipping/group context and paint properties where available. A path is not necessarily one semantic mark. |
| Image bounding boxes | Identify the spatial extent of separate image-backed content. They may support an unresolved graphic association, but cannot reveal formula characters or internal structure. |
| Text trace and sequence numbers | Diagnose glyph identity, paint order, visibility and overlap. Use documented seqno/bboxlog relationships only for paint-sequence questions; never treat them as reading order or align streams by array index. |
| Span font name and size; ascender/descender | Provide local typographic scale and vertical-extent context for geometric normalization and interpretation. |
| Line direction and writing mode | Define the local basis for all along-line/across-line comparisons, including rotated and vertical content. |

### 4. Evidence and joint-resolution ordering

The flow has two architectural layers, not a sequential parser-then-geometry pipeline:

- **Independent evidence layer:** source normalization, text geometry, drawing/image primitives, baseline/position measurements, candidate spatial relations and source-order facts are produced without mathematical-role labels. Geometry may generate candidate expression regions and structural groupings even when text parsing is incomplete.
- **Joint notation layer:** SD-05 lexical/grammar hypotheses and SD-07 structural hypotheses are solved together. A grammar production can demand a fraction bar, script attachment, radical scope, delimiter pair or matrix membership; geometry can provide candidate components and constrain their extent. A geometric arrangement can seed a candidate parse before a text-only parse is complete. The solver propagates constraints in both directions, preserves alternatives, and applies global consistency over the complete owner-scoped graph.

The solver is bounded and deterministic for fixed source/profile/rule inputs. It does not call SD-05 recursively or feed a finalized structure back into a separate parser pass. It owns a shared candidate/constraint agenda and records each propagation/rejection. On resource exhaustion it returns the current packed alternatives with an incomplete-resolution status.

A fraction requires a supported separator candidate plus compatible numerator and denominator structures; a matrix requires supported row/column/cell membership; a script requires compatible base/role evidence. A drawing, image, font flag, proximity relation or line-of-sight edge alone cannot establish mathematical membership. Conversely, a missing text parse does not erase a geometrically supported but lexically unresolved structure candidate.

### 5. Output boundary

The enclosing area is calculated from the accepted member geometries only (the union/enclosing bounds in the established coordinate frame). It is a result of membership adjudication, not evidence that validates membership. Record the accepted source references, geometric relations and measurements, excluded nearby observations, unresolved candidates, and the transform/frame used. Never use the envelope itself as proof that every item inside it belongs to the equation.

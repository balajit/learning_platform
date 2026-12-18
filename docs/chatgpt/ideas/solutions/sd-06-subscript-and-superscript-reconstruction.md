# SD-06 — Subscript and Superscript Reconstruction

> **Working Solution Design — revised 2026-12-05**
>
> Defines how the reader reconstructs script-position relationships from PyMuPDF's typographic and geometric observations. Position is evidence of placement; it does not by itself establish mathematical meaning.

## Design status

| Field | Value |
|---|---|
| Parent Problem Definition | PD-06 — Subscript and Superscript Reconstruction |
| Group | Mathematical and Scientific Notation Reconstruction (PD-05–PD-09) |
| Status | Proposed; algorithm specified; source-supported baseline reference and measurement-uncertainty contract remain open |
| Implementation | Partial M1-B implementation exists in Pipeline V1; full SD-06 measurement and qualification closure remains open |
| Language scope for M1-B | English only; general bidirectional/multilingual text handling is out of scope |

## 1. PyMuPDF evidence and limits

Use the framework's existing script relationships first. Where they are absent:

- `get_text("dict")` exposes line direction and span font, size, flags, ascender/descender, origin and bbox.
- `get_text("rawdict")` exposes each character's text, origin and bbox within its original span/line.
- TextPage span flags include MuPDF's superscript indication. Preserve it as a native typographic signal.
- `get_texttrace()` exposes per-character Unicode, glyph ID, origin/bbox, font/size/direction and sequence. Its font `flags` do **not** contain the TextPage superscript bit.
- PyMuPDF does not expose an equivalent general native subscript classification.

A native superscript flag is not an exponent label. Footnote markers, ordinal suffixes and raised annotations can be typographically superscript without being mathematical exponents.

## 2. Reconstruction algorithm

### 2.1 Establish local text geometry

For each candidate line:

1. Read its `dir` unit vector. Define baseline axis (u) along the writing direction and normal axis (v) perpendicular to it.
2. Project each character origin and bbox onto (u) and (v). This makes the algorithm independent of horizontal/rotated text.
3. Partition characters by original line/span context, then identify candidate local baseline groups from source-backed span origins, span typography/metrics and neighboring character geometry. A largest-font or dominant-origin group is a hypothesis, not a source-declared baseline. Do not use bbox bottoms as a universal baseline proxy.
4. Preserve raw local normal displacement, character height and any normalized ratios as separate derived measurements. Record the exact source observations and method used for each baseline-reference hypothesis; do not collapse a hypothesis into a proven baseline.
5. Keep original coordinates unchanged; projected values are derived features only.

For mixed baselines within one TextPage line, split into local baseline clusters before classifying scripts. Text trace may help where TextPage grouping is inconsistent, but it must be correlated to rawdict and not assumed to share its order/cardinality.

### 2.2 Identify script-position candidates

For each character/run, collect:

- native TextPage superscript flag for its source span;
- signed displacement from the local baseline;
- character/span height and font-size ratio to neighboring baseline text;
- horizontal adjacency/gap to candidate base text;
- overlap and alignment relative to the base's advance interval;
- source order and span boundaries;
- established source boundaries and framework grouping evidence; SD-06 must not depend on SD-05 candidate-region classification.

Classify a run only when the source-supported reference and its uncertainty make the distinction defensible:

- `native_superscript_typography` when the TextPage span flag is set; preserve the exact span-level provenance and do not infer a semantic role;
- `raised_candidate` or `lowered_candidate` only when the measured displacement is outside a defensible, source-supported uncertainty bound for the applicable local baseline reference;
- `baseline` only when the measured position is within that same defensible bound;
- `unresolved_position` when the baseline reference, coordinate compatibility, progression or uncertainty is unavailable, ambiguous or contradictory.

Do not introduce a universal point/percentage threshold or tune one against a finite PDF corpus. A finite set of real, generated or held-out documents can expose counterexamples and qualify specific mechanics; it cannot establish a threshold for arbitrary documents. If the capture/provider contract supplies no defensible measurement-error bound, preserve the raw displacement and abstain from baseline/raised/lowered classification.

### 2.3 Attach candidate script to a base

For each raised/lowered run:

1. Search within the same logical text line/local baseline cluster and established source boundaries for plausible base atoms immediately preceding the run in writing order. This pass is candidate-agnostic and must not depend on SD-05 mathematical/scientific classification.
2. Evaluate candidates using source order, same-line/local-baseline membership, explicit grouping, along-line adjacency, projected overlap/attachment geometry and hard source boundaries. Gap and distance are recorded measurements, not ranking scores. This pass is candidate-agnostic: it must not require SD-05 region/structure references or any mathematical/scientific classification.
3. Attach only when an explicit, versioned structural predicate leaves exactly one supported base candidate. Do not rank candidates by nearest distance, font-size similarity or an aggregate score. If multiple candidates satisfy the predicates, retain all candidates and leave the attachment unresolved.
4. Permit attachment to a multi-character base group when the run is positioned relative to the group rather than one character.
5. Do not attach across intervening prose, a strong token boundary, or a different unrelated region.
6. If two bases are comparably plausible, retain an unattached script candidate with alternatives.

The output is a source-addressed evidence record, not a semantic script node. It records: (a) exact P2-resolvable script reference; (b) exact base reference or the complete ordered member references for each candidate base group; (c) native TextPage superscript flag and its span reference as a separate optional observation; (d) geometric position state (raised_candidate, lowered_candidate, baseline or unresolved_position) separately from the native flag; (e) original origins/bboxes and derived local-axis measurements; (f) page/coordinate-frame and transform references; (g) baseline-reference hypothesis, method/version and its source-supported measurement-uncertainty bound/provenance, or an explicit unavailable reason; (h) all supported attachment alternatives and the predicate that accepted or rejected each; and (i) rule-profile version and abstention reason. Do not overload a single position field to mean both native typography and measured geometry, and do not emit an opaque aggregate confidence score.

### 2.4 Distinguish position from role

SD-06 does not assign semantic or notation-family roles. It emits only native typographic flags, measured raised/lowered position, and supported base-attachment relations. SD-05 may bind those neutral relations to configured productions:

- A raised attachment may participate in an exponent production.
- A lowered attachment may participate in an index or chemical atom-count production.
- A raised attachment may participate in a configured ionic-charge or isotope production.
- Footnote markers, ordinal suffixes and tensor indices remain distinct alternatives unless a configured production and source evidence establish the role.

A native superscript flag or raised geometry alone never establishes exponent, charge or isotope semantics.

SD-05 consumes the neutral position/attachment evidence when parsing configured notation families; SD-07 consumes it when constructing expression structure. SD-06 does not decide whether the enclosing region is mathematical, physical or chemical.

## 3. Difficult cases

- **Span split:** compare adjacent spans only after confirming common line direction and compatible geometry; style changes do not imply a new expression.
- **Multi-character script:** group adjacent characters with compatible baseline displacement and compact spacing before base attachment.
- **Nested scripts:** allow a script candidate to become a base for another script only when geometry supports nesting; otherwise preserve a flat set of unresolved relations.
- **Footnote and citation markers:** use framework annotation/reference context where available; never turn every raised marker into an exponent.
- **Rotated/vertical writing:** use local direction basis; if direction cannot be trusted, abstain.
- **Image/vector script:** no character relation can be asserted from geometry alone; retain graphical evidence and route to PD-07.
- **No reliable baseline:** emit measured geometry and unresolved position, not a guessed script.

## 4. Output and invariants

Preserve source text, character/span references, original geometry and native flags. Add derived position and attachment relations separately. Never reorder or rewrite the raw sequence. The output must distinguish:

1. observed native superscript flag;
2. measured raised/lowered displacement;
3. inferred attachment to a base;
4. semantic or notation-family role assigned by a supported SD-05 production.

These are four different claims and may have different evidence states. A native superscript flag may be present while geometric position is unresolved; geometric position may be known while base attachment is unresolved; attachment may be known while notation role remains ambiguous. SD-06 emits the first three claims only, with independent provenance. SD-05 assigns a notation-family role only when a configured production's complete prerequisites are met.

## 5. Validation

The position classifier must not use a universal point, percentage, font-size-ratio or corpus-fitted cutoff. A geometric raised/lowered/baseline result is permitted only when the applicable baseline reference and measurement-error bound are justified by the capture/provider contract or another independently documented measurement contract. If that uncertainty is unavailable, preserve raw displacement and return unresolved_position. A finite fixture corpus is for finding counterexamples and qualifying declared mechanics, not for inventing a threshold claimed to generalize.

| Test | Required result |
|---|---|
| Native superscript span | Native flag preserved; no automatic exponent claim |
| Geometric subscript with no native flag | Lowered candidate detected when calibrated evidence supports it |
| Raised exponent | Position and base attachment established; exponent role only in math context |
| Footnote marker | Raised typography retained without exponent conversion |
| Ordinal suffix | Not automatically treated as exponent |
| Chemical formula | Element-symbol token plus lowered atom-count subscript is attached as positional evidence; SD-05 assigns the atom-count role only when the chemical formula production matches |
| Ionic/isotopic notation | Raised charge or isotope-position candidates retained with alternatives; SD-05 assigns a configured charge/isotope role only when the corresponding production matches |
| Mixed fonts/sizes | Local baseline method remains stable or abstains |
| Rotated text | Direction-normalized geometry gives equivalent result |
| Ambiguous base | No forced attachment |

Use controlled positive, negative, ambiguous and incomplete cases to falsify assumptions and verify provenance, coordinate projection, abstention and deterministic replay. Report exactly which source conditions were exercised. Do not present corpus precision/recall or held-out performance as proof of a universal threshold; any finite corpus is bounded evidence, not an arbitrary-document measurement guarantee.

## 6. Dependencies and ownership

PD-00 owns coordinate transformations; PD-01 owns character identity; PD-03/04 own grouping and geometry; SD-06 detects neutral script-position and base-attachment evidence without requiring SD-05 classification; SD-05 consumes those neutral relations when recognizing notation productions; SD-07 consumes them when reconstructing expression structure; PD-20/21 own ambiguity and provenance.

SD-06 owns typographic script-position detection and base attachment. It does not infer the full expression tree.

## 7. PyMuPDF references

- [TextPage span and line fields](https://pymupdf.readthedocs.io/en/latest/textpage.html)
- [RAWDICT character geometry](https://pymupdf.readthedocs.io/en/latest/app1.html)
- [Text trace fields and explicit absence of superscript flag](https://pymupdf.readthedocs.io/en/latest/functions.html)

Repository dependency is `pymupdf>=1.28.0`; confirm the resolved version and behavior before implementation.


## 8. Adversarial review — native flags, writing direction and attachment safety

### 8.1 Exact PyMuPDF source of the superscript flag

The native superscript indication is the TextPage span flag bit, exposed as PyMuPDF's TEXT_FONT_SUPERSCRIPT constant in the span flags field. It is available from dict/rawdict span records; it is not a per-character RAWDICT flag and must not be copied onto each character as though independently observed. Preserve the exact span reference and the original integer flags value.

The get_texttrace() span flags are a different low-level set and do not carry the TextPage superscript bit. Do not read TEXT_FONT_SUPERSCRIPT from text-trace flags. Text trace remains useful for glyph identity, paint sequence, visibility and direction diagnostics, with its own source identity.

### 8.2 Writing direction and M1-B language scope

M1-B supports English-language textbook material only. General multilingual processing and bidirectional-text handling are out of scope; they are not implementation requirements or acceptance criteria for this milestone.

For supported English text:

- Retain each TextPage line's `dir` and `wmode` as source observations.
- Use the established reading-order owner's source sequence. Do not infer or rewrite logical token order from geometric left/right proximity.
- Use a reliable local direction vector for supported horizontal or rotated text. If direction or progression cannot be established, preserve measured placement and return unresolved attachment rather than guessing.
- Native vertical-writing reconstruction remains deferred; do not treat synthetic axis-projection tests as qualification of native vertical PDFs.

### 8.3 Attachment is a source relation, not a mathematical interpretation

The base search must remain independent of SD-05 recognition. It may use line grouping, local baseline clusters, writing direction, source order, script geometry and hard source boundaries. A later SD-05 production can interpret an established neutral attachment as an exponent, index, chemical atom count, charge, isotope or another configured role.

Do not use “mathematical region” as a prerequisite for detecting the position relation: that would create a dependency cycle and would miss scripts in scientific notation before region recognition. Conversely, do not let a positional relation alone classify the containing text as mathematics.

When a script is attached to a multi-character base, preserve the exact base-group membership and alternatives. When a subscript/superscript is positioned relative to an entire formula, identifier or grouped expression, do not silently attach it to the nearest single glyph. A source-supported multi-character base is a first-class attachment candidate.

### 8.4 Negative cases and limits

Add explicit validation for:

- A source-supported baseline reference with an explicit measurement-uncertainty bound; verify that classification follows that bound without a universal fixed tolerance.
- Missing or unquantified measurement uncertainty: preserve raw geometry and abstain from baseline/raised/lowered classification.
- Native superscript flag present on a span containing a footnote/reference marker: preserve the native span flag, but do not label it an exponent.
- Superscript-looking text in a heading, ordinal, citation, table header or ordinary prose.
- Vertical writing and rotated writing with non-horizontal progression.
- Adjacent multi-character bases with competing attachment candidates.
- A script attached to a grouped base, formula or multi-character identifier.
- RAWDICT and text-trace observations with different grouping, spaces and cardinality: no positional join by array index.
- Missing or contradictory direction/baseline evidence: emit unresolved position/attachment with measured source geometry.

### 8.5 PyMuPDF API references

- [TextPage span flags, line direction/wmode and RAWDICT character fields](https://pymupdf.readthedocs.io/en/latest/textpage.html)
- [Text trace fields and differences from TextPage extraction](https://pymupdf.readthedocs.io/en/latest/functions.html)

These are observation APIs. They do not expose a general native subscript classifier or decide the semantic role of a raised/lowered character.

## Evidence-role clarification — script-position inputs

SD-06 owns the **neutral typographic position and base-attachment observations** used to reconstruct raised/lowered text. It does not own page coordinate normalization, mathematical recognition or full expression geometry.

| Evidence | SD-06 role |
|---|---|
| Page transformation and page rotation | Consume PD-00's normalized coordinate-frame context before comparing positions. Preserve the original coordinates and transformation reference; do not normalize a second time. |
| Character bbox | Measure each character's occupied extent, height, overlap and position relative to its local baseline and candidate base. This is a primary geometric input. |
| Character origin | Measure character placement/baseline position in the local writing-direction frame. Do not use bbox bottoms as a universal baseline. |
| Character sequence and text order | Constrain which characters/runs can precede a base in logical writing order. Preserve extraction order separately and use the established reading sequence rather than paint order. |
| Span bbox | Supply the original typographic grouping and a run-level extent for comparison with character-level measurements. A span boundary or style change is not automatically a script boundary. |
| Font name and size | Provide font context and relative scale for baseline/script comparisons; retain the source span association. |
| Font flags | Preserve the TextPage span flags, including the native superscript indication where present. The flag is span-level evidence, not a per-character semantic label; text-trace flags are a different field. |
| Font color | Preserve as optional visual-style context for distinguishing runs or annotations. Color alone must not classify a script or establish attachment. |
| Ascender and descender | Provide font-specific vertical extent context for baseline and displacement estimates. They supplement character geometry; they do not replace measured origins/bboxes. |
| Line direction | Define the local progression axis and its normal so raised/lowered displacement and adjacency work for rotated text. |
| Writing mode | Distinguish horizontal and vertical writing progression. Do not assume x is always the baseline axis or that visual left/right determines logical attachment. |
| Word and block coordinates | Supply enclosing boundaries and neighboring-content context. They must not override character/span evidence or authorize attachment across unrelated owners. |
| Drawing bounds and paths | Retain separately when a script/accent is graphic-backed; SD-06 cannot infer character identity or a script relation from a path bbox alone. Hand off relevant graphic structure to SD-07. |
| Image bounding boxes | Retain as separate image evidence only. An image's extent does not establish script identity or attachment. |
| Text trace and sequence numbers | Use as targeted diagnostics for glyph identity, visibility and paint sequence. Correlate by documented source/sequence evidence, never by array index; seqno is not logical text order. |

The processing dependency is page frame → character bbox/origin → span typography/metrics → line direction and writing mode → local baseline and script-position candidates → uniquely supported base attachment. The resulting relation remains neutral (raised/lowered and attached-to); SD-05 alone assigns exponent, index, atom-count, charge, isotope or other notation roles through a matching configured production. When the local frame, baseline, progression or base is not established, preserve the measured observation and leave the position/attachment unresolved.


## 9. Measurement validity and arbitrary-document boundary

The baseline reference is itself an inference unless the source/provider explicitly supplies a baseline fact. Span size, span origin, native superscript flags, neighboring glyph geometry and local writing direction are evidence inputs; none alone is a universal baseline oracle. Preserve the reference hypothesis, its source members, method, coordinate frame and observed spread separately from character offsets.

The current P1/P2 capture contract records floating-point geometry but does not declare a coordinate measurement-error bound or precision guarantee. Do not reinterpret the number of decimal places in a captured float as a physical error bound. Do not treat the spread of a selected reference population as measurement uncertainty; it is observed population variation, not instrument error.

Before a geometric position classification is emitted, the implementation must either:
1. consume an explicit, source-supported uncertainty/precision contract and show that the candidate displacement is distinguishable under that contract; or
2. abstain from baseline/raised/lowered classification while retaining the raw coordinates, projections, reference hypotheses and neutral alternatives.

A fixed `0.5` coordinate-unit band is not a valid substitute for this contract. Nor can adding real-PDF fixtures or holding out part of a finite corpus make that value universal. Controlled documents remain valuable for counterexamples, regression coverage and verifying specific transform/writing-mode behaviors, not for proving a threshold over arbitrary documents.

This constraint is not permission to silently discard useful geometry. Position measurement, positional classification, base attachment and semantic interpretation remain separate outputs with separate evidence states. An unresolved classification can still retain measured geometry and source-backed attachment alternatives, provided those alternatives are not represented as accepted semantic structure.

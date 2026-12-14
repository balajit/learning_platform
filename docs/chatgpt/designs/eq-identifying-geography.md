# Identifying an Equation from Page Geography

## Purpose

Describe how to combine PyMuPDF observations to identify the page content that contributes to one equation, including equations whose text and mathematical strokes are split across extraction objects.

This is a design for evidence collection and reconciliation, not a claim that PyMuPDF provides an equation-region API. The result must explain *why* each source object was included, excluded, or left unresolved.

## Guiding principles

1. **The equation candidate constrains the search.** Geometry can connect and support candidate material; it must not invent mathematical notation or turn arbitrary nearby content into an equation.
2. **No single PyMuPDF ordering is reading order.** Extraction order, sorted order, text trace, and paint order are separate observations.
3. **Grouping and sequencing are different questions.** We may know that two objects belong to one equation before we know their exact internal reading sequence.
4. **The 12 evidence sources are complementary, not 12 mandatory sequential stages.** Different equation layouts require different paths through the evidence.
5. **Keep observations and conclusions separate.** Never overwrite raw provider evidence with inferred membership or reconstructed structure.
6. **Preserve uncertainty.** If two plausible assignments remain, record ambiguity rather than choosing by an unvalidated proximity threshold.

## The 12 evidence sources

The priority numbers below preserve the agreed evidence inventory. They express investigative importance, not execution order.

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

1. **Character `bbox`.** This is the most granular direct spatial evidence for extracted text. It lets us test overlap, containment, alignment, and relative placement for individual characters. A character is not included merely because it lies inside a large enclosing rectangle; its relationship to the candidate's local structure must also make sense.

2. **Character `origin`.** Character origins help compare baselines and vertical placement. They can distinguish a normal continuation from a raised or lowered symbol, and help interpret scripts, limits, and symbols around fraction structures. Origins complement, rather than replace, character bounding boxes.

3. **Character sequence and text order.** Character values and their source sequence help establish whether a run forms a coherent textual expression. Preserve the original sequence as observed. Do not assume it is the final visual reading order, especially when a fraction or other two-dimensional construct is involved.

4. **Span `bbox`.** A span groups characters emitted with shared text properties. Its box provides a useful intermediate spatial envelope and can reveal when one expression is split across spans or when unrelated text shares a line. A span is an extraction grouping, not automatically an equation boundary.

5. **Font name and size.** Typographic changes can explain why a symbol's size or appearance differs from nearby text. They may support interpretation of subscripts, superscripts, operators, or display notation. Font differences alone do not prove mathematical membership; PDFs may use multiple fonts for ordinary prose or encode symbols unusually.

6. **Ascender / descender.** These metrics help interpret vertical extents relative to baselines and can explain why glyph boxes extend above or below a nominal line. They are supporting font metrics, not precise per-glyph ink boundaries.

7. **Line direction and writing mode.** These values establish orientation and writing behavior. They are necessary when comparing baselines and alignment, and prevent horizontal-layout assumptions from being applied blindly to rotated or vertical text.

8. **Word and block coordinates.** These provide larger context: nearby explanatory prose, labels, equation introductions, and neighboring blocks. They help identify likely boundaries and distinguish a display equation from surrounding paragraphs. They are context, not authority: a mathematical expression may cross block boundaries.

9. **Drawing bounding boxes and paths.** Vector paths may supply the visual operators that extracted text alone cannot explain: fraction bars, radical strokes, brackets, overlines, arrows, or other mathematical marks. Path geometry must be inspected in context. A drawing record may be a low-level piece of a larger visual object, and not every nearby line is part of the equation.

10. **Image bounding boxes.** An image occurrence may contain a rasterized equation or mathematical diagram, or may simply be an illustration near the expression. Its box establishes spatial relation only. Without recognized content or other source evidence, an image's overlap with the candidate does not prove that its contents belong to the equation. This design does not assume OCR is available.

11. **Text trace and sequence numbers.** Trace data can corroborate source character properties and emission/paint sequence. It can help relate characters to the underlying page content and explain extraction discrepancies. Paint sequence is provenance evidence, not reading order and not semantic membership.

12. **Page transformation and rotation.** These establish how page coordinates should be interpreted. Before comparing geometry from different PyMuPDF views, the implementation must know their coordinate frame and account for page rotation/transformation consistently. This is a computational prerequisite for spatial comparisons, even though it remains item 12 in the agreed inventory.

## The result we are trying to compute

Do not begin by taking the union of every object near the equation. First determine a set of **accepted members** and retain unresolved candidates separately.

A useful conceptual result is:

- **Equation candidate:** the source-supported notation candidate being investigated.
- **Accepted members:** character, span, drawing, and (where justified) image observations that contribute to the candidate.
- **Relationships:** for example, character-run continuation, numerator/denominator membership, bar association, radical association, or containment within a nested fraction.
- **Excluded observations:** nearby material that was considered but does not satisfy the candidate's structural and spatial evidence.
- **Unresolved observations:** material for which more than one interpretation remains possible.
- **Candidate envelope:** the enclosing rectangle of accepted members, in a declared coordinate frame.
- **Evidence ledger:** source IDs, evidence used, relationship decisions, and reasons for each inclusion, exclusion, or unresolved status.

The candidate envelope is a useful spatial extent, but it is not proof of membership: an enclosing rectangle can contain unrelated whitespace or nearby material. Keep the member set and its envelope as distinct outputs.

## Why there is not one fixed sequence

The evidence sources are not independent stages in a universal pipeline. The starting point depends on what is already known about the candidate and how the PDF represents it. All routes must converge on the same evidence ledger and preserve the same constraints.

### Route A — Text-led candidate

Use when source text or an SD-05 notation candidate already identifies an expression.

1. Start with candidate characters and their original text sequence (1 and 3).
2. Use character origins and spans (2 and 4) to understand baselines and extraction grouping.
3. Consult font metrics and writing orientation (5–7) when glyph placement or role is unclear.
4. Use word/block geometry (8) to examine surrounding prose and possible boundaries.
5. Search the candidate's spatial neighborhood for relevant drawing paths (9), and image occurrences (10) only where the page representation gives a reason to consider them.
6. Use trace/sequence information (11) to corroborate source provenance and explain disagreements.
7. Interpret all geometry in the normalized page frame (12).

This route is appropriate when text already supplies a reliable notation candidate, but the equation's visual extent is fragmented across spans or blocks.

### Route B — Geometry-led investigation around a known candidate

Use when the candidate is known but its visual construction is incomplete in extracted text—for example, a fraction bar is a vector path.

1. Establish the candidate's character anchors and initial envelope (1–4).
2. Inspect drawing paths and boxes (9) in relation to the anchors.
3. Test whether candidate text lies on the expected sides of a proposed bar or around a proposed radical/bracket. These are candidate-bound relationships, not free-standing geometry classifications.
4. Use font metrics, origins, and orientation (2, 5–7) to explain vertical placement and alignment.
5. Consult words/blocks (8), image occurrences (10), and trace data (11) as contextual or corroborating evidence.
6. Normalize coordinate interpretation using page geometry (12).

This route must not let a horizontal line independently create a fraction candidate. The notation candidate and its structural preconditions remain the gate.

### Route C — Mixed or image-dominant equation

Use when part or all of the equation may be represented as an image, or when text and image content are interleaved.

1. Start from the known candidate's text anchors, if any (1–4), and locate relevant image occurrences (10).
2. Compare image bounds with the candidate and surrounding page context (8).
3. Inspect vector paths (9) and trace information (11) where they can explain visible components.
4. Use typography and orientation (5–7) for any extracted text fragments.
5. Establish the common page frame (12).

An image box can establish that an image occupies a region, but cannot establish its internal mathematical content. If the equation exists only as pixels and no text/recognition evidence is available, the implementation must report that limitation rather than fabricate character-level membership.

### Shared reconciliation

Each route feeds a common reconciliation process:

1. Keep each PyMuPDF observation with its original identity and raw data.
2. Transform or interpret coordinates in one declared page coordinate frame.
3. Associate observations with a specific existing notation candidate and owner scope.
4. Evaluate candidate-bound spatial and textual relationships.
5. Record accepted, excluded, and unresolved members with their evidence.
6. Derive the candidate envelope from accepted members only.
7. Retain alternative assignments where evidence does not uniquely determine membership.

The process may revisit evidence when a new relationship changes the candidate envelope. That is an evidence-driven iteration, not permission to keep expanding the equation to every nearby object.

## Worked structural example

Consider:

```latex
\Phi(x, y) =
\frac{
  \displaystyle
  \frac{\partial u}{\partial x}
  + \frac{\alpha}{\beta + \gamma \sin(kx)}
}{
  \displaystyle
  1 - \frac{1}{\displaystyle 2 - \frac{y^2}{1 + r^2}}
}
```

This expression illustrates why a single rectangle or a single text-order pass is insufficient.

At a high level, the candidate contains:

- The left-hand side `\Phi(x,y)`.
- An equality operator.
- One outer fraction, with a numerator and denominator.
- In the outer numerator: a partial derivative plus a nested fraction.
- In the outer denominator: a subtraction from 1, with a nested fraction whose denominator contains another fraction.

A rendered PDF may represent the visible horizontal fraction bars as vector paths, while the symbols are text spans and characters. It may also split numerator and denominator text into different blocks. Therefore:

- Character boxes and origins anchor the symbols and their placement.
- Character sequence supports the textual runs, but does not by itself express the two-dimensional fraction hierarchy.
- Span boxes and font metrics help interpret grouped runs and vertically displaced notation.
- Drawing paths can provide the bars that distinguish the nested numerator/denominator scopes.
- Word/block boxes provide surrounding context and help avoid absorbing explanatory prose.
- Trace information can corroborate the extracted source and paint sequence, but cannot determine the visual reading sequence.
- Page transforms ensure all these spatial comparisons refer to the same coordinate frame.

The structural relationships should be resolved from the candidate's notation grammar together with the observed geometry. For example, a proposed fraction bar is useful only if the candidate also supports a fraction relationship and the numerator/denominator members can be independently supported. Geometry should not infer a fraction merely because a line happens to sit between two groups of text.

This is a conceptual walkthrough. It does not claim that the supplied expression has already been extracted from a PDF or that its actual PyMuPDF boxes, origins, fonts, paths, or trace records are known.

## Evidence ledger shape

The first implementation should emit an inspectable record, not just a final rectangle. A conceptual shape is:

```python
EquationGeographyResult(
    candidate_id=...,
    coordinate_frame=...,
    accepted_members=[...],
    excluded_observations=[...],
    unresolved_observations=[...],
    relationships=[...],
    candidate_envelope=...,
    evidence=[...],
)
```

Each member/relationship evidence entry should preserve:

- source observation identity and primitive type;
- original coordinates and the coordinate frame;
- normalized geometry used for comparison;
- evidence sources consulted (from the 12-item inventory);
- candidate relationship being tested;
- decision: accepted, excluded, or unresolved;
- concise rationale and any competing interpretation.

This is a design sketch, not an assertion that these Python types already exist in the repository.

## Boundaries with the existing pipeline

The existing `scripts/explore_pymupdf_document.py` describes itself as an investigation tool. It captures provider observations—including `dict`/`rawdict`, page geometry and transforms, drawings, image occurrences, text trace, bbox logs, and sorted/unsorted text views—without constructing canonical elements, inferring semantic roles, or reconstructing reading order.

Keep that separation. The exploration output is evidence input; it is not itself a geography resolver.

The notation candidate remains the semantic constraint. Geometry can support relationships for an existing candidate, but must not initiate notation recognition or feed a geometry-derived guess back into the same candidate-generation pass. The specialized result should reference original observations rather than replace them or create a competing canonical document.

## Minimal implementation progression

1. **Confirm the candidate contract.** Inspect the current SD-05 candidate and resolver types before defining any new interfaces. The candidate ID, production, owner scope, and source addresses must be reused where available.
2. **Build an evidence adapter.** Read the existing PyMuPDF exploration structures and expose the 12 sources without discarding raw values or provider identity.
3. **Normalize geometry.** Make the coordinate frame explicit and test page rotation/transformation handling.
4. **Implement one candidate-bound evidence ledger.** Begin with character and span evidence, then add drawing evidence for fraction bars. Do not implement universal grouping heuristics yet.
5. **Exercise multiple layouts.** Use the supplied nested expression as a structural test case, and use real rendered pages plus their raw extraction evidence for empirical validation.
6. **Add remaining evidence selectively.** Add font metrics, block context, images, and trace correlations where test cases show they resolve a concrete ambiguity.
7. **Measure ambiguity and false inclusion.** Verify that nearby prose and unrelated drawings are not absorbed into the equation. Do not add arbitrary distance thresholds or weights without a corpus-backed experiment.

## Validation requirements

- Every accepted member has a candidate-bound reason and a source reference.
- Every proposed fraction has independently supported numerator, denominator, and separator evidence.
- Nested fractions retain their nested scope; an outer envelope must not flatten their relationships.
- Nearby prose, labels, and unrelated drawing paths are not included just because they are close or inside the envelope.
- Rotated pages and non-default coordinate transforms are tested.
- Unsorted/sorted text, trace order, and paint order remain distinct observations.
- Unresolved cases remain unresolved; no arbitrary tie-breaker silently chooses a reading.
- Raw observations remain unchanged and traceable from the result.
- Tests use actual rendered pages alongside the captured geometry; illustrative thumbnails are not validation evidence.

## Open questions before implementation

- What exact SD-05 candidate representation and source-address contract should the geography result consume?
- Which coordinate convention will the resolver expose: native PyMuPDF page coordinates or a normalized canonical page frame?
- How should drawing paths be grouped when several low-level records jointly form one visible bar or radical?
- Which real PDF fixtures provide known ground truth for nested fractions and mixed text/drawing equations?
- What representation should be used when an equation is entirely rasterized and text-level evidence is unavailable?

## Recommended next step

Inspect the current SD-05 candidate/resolver contract and select one real PDF equation whose rendered page and PyMuPDF evidence are both available. Then implement only the evidence adapter and ledger for that case. Do not start with a general-purpose equation-region algorithm.


## Extended equation geography test corpus

The following LaTeX examples extend the nested-fraction walkthrough into a small structural test corpus. They are supplied as source expressions so the exact notation is preserved. Each example exercises different ways that mathematical membership and spatial extent can be distributed across text, glyph placement, drawing paths, and layout regions.

These are **test inputs**, not claims about how a particular PDF renderer or PyMuPDF will encode them. To validate geography, render each expression to a PDF, capture its PyMuPDF evidence, and compare the observed member relationships with the known LaTeX structure.

### 1. Nested fractions and continued fractions

Tests nested `\\frac`/`\\cfrac` structures, repeated fraction bars, and the continuation symbol `\\ddots`.

Source:

```latex
\\cfrac{1}{1 + \\cfrac{z^2}{2 + \\cfrac{z^2}{3 + \\ddots}}}
```

Geography questions:
- Can the resolver distinguish each nested numerator and denominator scope?
- Can it associate each visible fraction bar with the correct candidate fraction?
- Does it retain the vertical continuation of the continued fraction without flattening the nesting?
- Can it exclude nearby or intersecting marks that are not part of the fraction structure?

Also retain the previously supplied `\\Phi(x,y)` expression as the deeper mixed additive/nested-fraction case in the worked structural example above.

### 2. Heavy subscripts, superscripts, and indices

Tests multi-level scripts, Greek symbols, accents, bold vector notation, and tensor-style indices.

Source:

```latex
T^{\\mu\\nu}_{\\ \\ \\rho\\sigma}(\\mathbf{k}_i, \\omega_{n_m}) = \\sum_{a,b=1}^{N} \\tilde{g}_{ab}^{(2)} \\left( \\frac{\\hat{\\psi}_{i,j}^{k_\\ell}}{\\bar{\\xi}_{m_n}} \\right)^{p+q}
```

Geography questions:
- Do raised and lowered glyphs remain attached to the correct base symbols?
- Can origins, character boxes, font size, and ascender/descender evidence distinguish scripts from ordinary inline continuation?
- Can the resolver keep multi-level indices grouped without treating their spatially displaced glyphs as separate equation regions?
- Can it associate the parenthesized fraction and its outer exponent with the right expression scope?

### 3. Integrals, sums, and products with large limits

Tests large operators with upper/lower limits, nested expressions, scalable delimiters, and an exponential containing an integral.

Source:

```latex
\\mathcal{Z} = \\int_{-\\infty}^{\\infty} \\mathcal{D}\\phi \\prod_{x} \\left[ \\sum_{n=0}^{\\infty} \\frac{(-1)^n}{n!} \\left( \\frac{\\lambda}{4!} \\phi_x^4 \\right)^n \\right] \\exp\\!\\left( -\\frac{1}{2} \\int d^4x \\, \\partial_\\mu \\phi \\, \\partial^\\mu \\phi \\right)
```

Geography questions:
- Can the resolver associate upper and lower limits with the correct integral or summation operator?
- Can it distinguish operator limits from adjacent scripts and ordinary expression content?
- Can it preserve the containment of the fraction inside the sum, the power on the parenthesized term, and the integral inside the exponential?
- Can scalable brackets and parentheses be associated with the content they enclose?
- Can it avoid assuming that visual height alone determines semantic scope?

### 4. Block matrices and piecewise functions

Tests matrix row/column geography, alignment by columns, ellipses, nested fractions in cells, and the two-branch layout of a cases expression.

Source:

```latex
\\mathbf{M}_{ij} = \\begin{pmatrix}
\\frac{a_{11}}{b_{11} + c_{11}} & \\frac{a_{12}}{b_{12} + c_{12}} & \\cdots & \\frac{a_{1n}}{b_{1n} + c_{1n}} \\
\\frac{a_{21}}{b_{21} + c_{21}} & \\ddots & & \\vdots \\
\\vdots & & \\frac{a_{k,k}}{b_{k,k}} & \\frac{a_{k,n}}{b_{k,n}}
\\end{pmatrix}, \\qquad
f(x) = \\begin{cases}
\\dfrac{e^{-x^2/2}}{\\sqrt{2\\pi\\sigma^2}}, & x \\ge 0 \\[10pt]
\\displaystyle \\sum_{m=1}^{\\infty} \\frac{\\sin(mx)}{m^2 + 1}, & x < 0
\\end{cases}
```

Geography questions:
- Can the resolver identify the matrix as one enclosing structure while retaining individual cell scopes?
- Can it infer row and column relationships from alignment and spatial organization without relying on text extraction order alone?
- Can it preserve empty cells and alignment positions rather than collapsing the matrix into a text run?
- Can it associate each cases expression with its corresponding condition on the same row?
- Can it distinguish the large left brace from unrelated drawing paths and retain the two branches as children of one piecewise construct?

### 5. Multi-line aligned derivation

Tests multi-line equation grouping, alignment markers, explicit line breaks, indentation, operators, and text-style commands.

Source:

```latex
\\begin{aligned}
\\mathcal{L}_{\\mathrm{eff}} &= \\frac{1}{2} g^{\\mu\\nu} \\partial_\\mu \\varphi \\, \\partial_\\nu \\varphi - V(\\varphi) + \\sum_{k=1}^{3} \\bar{\\psi}_k \\left( i\\gamma^\\rho D_\\rho - m_k \\right) \\psi_k \\
&\\quad - \\frac{1}{4} F_{\\alpha\\beta} F^{\\alpha\\beta} + \\frac{\\theta g^2}{32\\pi^2} F_{\\alpha\\beta} \\tilde{F}^{\\alpha\\beta}
\\end{aligned}
```

Geography questions:
- Can the resolver treat both visual lines as one aligned derivation while preserving their separate line membership?
- Can it identify the alignment column around the equality marker?
- Can indentation on the continuation line be interpreted as layout evidence rather than as a new independent equation?
- Can it retain the sum, fraction terms, and parenthesized operator expression as nested structures within the correct line?
- Can line direction, origins, span boxes, and block coordinates work together when line breaks and alignment are explicit?

## How to use this corpus

The corpus should validate the evidence strategy in layers, not be used to tune one universal spatial heuristic.

For each rendered fixture, retain:
- the exact LaTeX source above;
- the generated PDF and page render;
- the raw PyMuPDF extraction and geometry observations;
- a human-checked structural annotation identifying equation members and relationships;
- the resolver's accepted, excluded, and unresolved observations;
- the candidate envelope and its coordinate frame.

Evaluate at least these separate outcomes:

1. **Membership:** did the resolver include the symbols and drawing objects that contribute to the equation, without absorbing neighboring material?
2. **Structural scope:** did it preserve nested fractions, scripts, limits, matrix cells, cases branches, and aligned lines?
3. **Spatial grouping:** did it associate objects according to the rendered layout rather than extraction or paint order alone?
4. **Uncertainty:** did it leave genuinely ambiguous assignments unresolved?
5. **Traceability:** can every conclusion be traced back to its PyMuPDF observation and the evidence sources used?

The examples exercise different structural families. They should not all be forced through the same sequence: for example, matrix and aligned layouts need strong block/line/column evidence, while nested fractions need candidate-bound bar and numerator/denominator evidence. The shared output remains the same evidence ledger, with route-specific evidence collection and reconciliation.

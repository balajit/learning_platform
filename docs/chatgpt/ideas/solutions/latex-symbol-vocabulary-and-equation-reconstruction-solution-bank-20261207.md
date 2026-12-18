# LaTeX Symbol Vocabulary and Equation Reconstruction
## Research paper and solution bank for mathematical and scientific content reconstruction

**Status:** Research reference for canonical-document solution design  
**Date:** 2026-12-07  
**Audience:** Product owner, document-reconstruction architects, domain specialists, and future implementation agents  
**Primary concern:** Faithful reconstruction of mathematical and scientific content from student-provided textbooks, notes, worksheets, and research material when the source PDF contains positioned glyphs rather than recoverable authoring markup.

---

## 1. Executive summary

Mathematical and scientific content is one of the most demanding reconstruction areas in a learning platform. A PDF is a presentation artifact. It normally does not preserve the original LaTeX source, semantic equation tree, macro definitions, or the author's intended mathematical roles. A PDF extractor may expose characters, glyph identifiers, font information, bounding boxes, baselines, spans, vector paths, and images. These are observations of a rendered page—not an equation model.

LaTeX is valuable to this problem in two distinct ways:

1. **A vocabulary of notation.** LaTeX commands and packages provide a broad, organized inventory of mathematical, physical, chemical, and engineering notation. The vocabulary is a source of candidate symbols, structural roles, and domain-specific patterns.
2. **A compositional grammar.** LaTeX syntax demonstrates how mathematical expressions are assembled: scripts, fractions, roots, delimiters, accents, operators, matrices, aligned equations, chemical reactions, units, and so on. This grammar can inform reconstruction hypotheses and a normalized expression representation.

LaTeX must not be mistaken for a universal semantic ontology or a guaranteed list of glyphs in a PDF. Different engines and packages support different commands; authors define macros; fonts substitute glyphs; Unicode math input is possible; and the same visible glyph may represent different concepts. Conversely, one concept can be rendered by several different glyphs or command sequences.

**Central design principle:** use LaTeX knowledge as a structured hypothesis vocabulary and grammar, while grounding every reconstructed expression in observed source evidence, spatial relationships, domain context, and explicit uncertainty. Never infer that a command was present in the original document merely because a matching glyph was extracted.

For this platform, the success criterion is not merely producing compilable LaTeX. It is preserving the student's source material—including notation, grouping, alignment, labels, surrounding prose, and unresolved ambiguity—so that the learning experience represents what the author actually presented.

---

## 2. Problem framing and boundaries

### 2.1 What is being reconstructed

The target is the visible mathematical/scientific content and its relationships in the source document. This includes:

- Inline expressions embedded in prose.
- Display equations and numbered equations.
- Multi-line derivations and aligned systems.
- Fractions, roots, scripts, accents, limits, matrices, determinants, and cases.
- Physics notation, vectors, tensors, operators, units, and dimensional expressions.
- Chemical formulae, ionic charges, reaction arrows, states, conditions, and stoichiometric coefficients.
- Engineering notation, transforms, signals, control notation, and specialized symbols.
- Equation references, tags, explanatory prose, and links between equations and surrounding material.
- Mathematical content embedded in tables, figures, scans, or raster images.

### 2.2 What PDF extraction does not guarantee

A PDF may not contain original TeX source or macro names; word-level or expression-level semantic grouping; explicit numerator/denominator or base/script relationships; a reliable Unicode mapping for every glyph; a unique distinction between visually similar symbols; logical reading order for multi-column or aligned content; a clean distinction between text glyphs and vector-drawn notation; or extractable text for scanned/rasterized equations.

A text extraction result that appears as x followed by 2 does not by itself establish whether the source was x squared, x subscript 2, baseline x 2, or two unrelated items. A glyph decoded as a hyphen-like mark does not establish whether it is a minus sign, hyphen, dash, reaction bond, or part of a composite symbol.

### 2.3 Command, glyph, and meaning are different layers

| Layer | Example | What it tells us |
|---|---|---|
| Authoring command | LaTeX alpha, fraction, or chemistry command | A possible source-level instruction in a TeX authoring system |
| Rendered glyph/layout | α, a horizontal fraction bar, H₂O | Visible appearance and spatial composition |
| Mathematical/scientific role | angle, coefficient, ratio, chemical formula | Interpretation in context |

A PDF reconstruction system directly observes the rendered layer and surrounding document evidence. It may infer a role. It generally cannot recover the original command uniquely.

### 2.4 Relationship to the existing solution set

This paper is a cross-cutting research and solution bank, not a replacement for focused solution documents:

- **SD-05 — Mathematical content recognition:** candidate equation-region detection and recognition triggers.
- **SD-06 — Subscript and superscript reconstruction:** script attachment, placement, and ambiguity.
- **SD-07 — Mathematical expression structure:** composition and parent/child expression structure.
- **SD-08 — Inline mathematics and prose interleaving:** text/math boundary and mixed reading sequence.
- **SD-09 — Display mathematics and equation layout:** display regions, alignment, numbering, and spatial layout.
- **SD-20 — Structural ambiguity and confidence:** competing hypotheses, uncertainty, and abstention.
- **SD-21 — Source fidelity and provenance:** evidence retention and derivation traceability.
- **SD-23 — Font resource and glyph characterization:** font/glyph evidence that can help interpret extracted characters.

Use this vocabulary as shared reference material. Do not copy the same catalogue into every focused SD.

---

## 3. LaTeX support is an ecosystem, not a single fixed character set

### 3.1 Support layers

Relevant support layers include:

1. Core LaTeX math mode and standard symbols.
2. AMS packages and environments: amsmath, amssymb, amsfonts.
3. Physics-oriented extensions such as physics.
4. Chemistry notation such as mhchem.
5. Units and quantities such as siunitx.
6. Font packages and specialized symbol fonts.
7. Domain-specific packages and author-defined macros.
8. Unicode math input and Unicode math fonts.
9. Renderer-specific extensions and compatibility subsets, including KaTeX and MathJax configurations.

A renderer may support only a subset. A document may use package-specific commands or private macros. Some PDF producers may not use LaTeX at all. Any support statement must name the ecosystem and version/configuration. “LaTeX supports symbol X” is often too imprecise to be useful.

### 3.2 Why renderer support matters

Supported-command lists are useful as a reference vocabulary, not as proof that a PDF used a particular command. KaTeX, MathJax, a TeX engine, and a browser math renderer can differ in supported functions, package extensions, macro configuration, and rendering behavior.

The platform should maintain conceptual categories and notation patterns independently of a specific renderer. If a future presentation component uses a renderer, its supported subset is a separate compatibility concern.

### 3.3 Author macros and non-standard notation

Authors can define commands that render bold vectors, custom operators, or course-specific shorthand. The rendered output may be indistinguishable from output produced by another command.

Consequences:

- Do not require a known command name to recognize a visible symbol.
- Do not treat an unknown command as an unknown mathematical concept.
- Do not assume a glyph maps one-to-one to a command.
- Preserve unfamiliar notation as source evidence and a neutral symbol/token hypothesis.
- Permit domain-specific notation profiles to extend the general vocabulary without changing the foundational model.

---

## 4. Symbol and construct vocabulary

The catalogue is organized by mathematical role and structural use rather than as a flat list of character codes. Each family can supply recognition triggers, candidate classifications, and grammar productions. Visible examples are illustrative; font, size, style, and exact glyph shape vary.

### 4.1 Latin letters and letter styles

| Family | Examples | Common uses and cautions |
|---|---|---|
| Lowercase Latin | a–z | Variables, coefficients, functions, indices; role is context-dependent |
| Uppercase Latin | A–Z | Matrices, sets, constants, points, events, operators |
| Bold Latin | bold x, bold A | Vectors, matrices, emphasis, tensor components; bold alone does not prove vector semantics |
| Italic Latin | italic x, italic A | Conventional mathematical variables |
| Upright/roman | upright d, upright e | Differential, units, named operators, constants; conventions vary |
| Blackboard bold | ℝ, ℂ, ℤ, ℚ, ℕ | Number systems and abstract sets |
| Calligraphic/script | 𝒜, 𝓕 | Spaces, families, transforms, collections |
| Fraktur | 𝔤, 𝔄 | Algebraic structures and specialized notation |
| Sans serif/typewriter | sans-serif A, typewriter x | Specialized labels and code-like symbols |

**Guidance:** letter identity is only one part of interpretation. Preserve font/style evidence separately from inferred role. Do not normalize bold, italic, blackboard-bold, calligraphic, or upright forms into ordinary Latin characters without retaining the style distinction.

### 4.2 Greek alphabet

Common lowercase symbols:

α β γ δ ε ϵ ζ η θ ϑ ι κ λ μ ν ξ ο π ϖ ρ ϱ σ ς τ υ φ ϕ χ ψ ω

Common uppercase symbols:

Γ Δ Θ Λ Ξ Π Σ Υ Φ Ψ Ω

Common roles include angles, coefficients, eigenvalues, density, wavelength, phase, angular frequency, probability, and domain-specific parameters. Variant forms such as epsilon/varepsilon, phi/varphi, theta/vartheta, and rho/varrho are visually distinct in some fonts and must not be collapsed when the source distinguishes them.

### 4.3 Constants, named values, and named functions

Examples include π, e, i, j, d, infinity, partial, nabla, ell, real-part and imaginary-part operators; sin, cos, tan, log, ln, exp, det, dim, ker, lim, max, min, sup, inf, Pr, arg; and domain-specific operators such as rank or trace.

Do not decide whether e is Euler's number, an elementary charge, an error term, or a variable from glyph identity alone. Upright styling, surrounding expression, subject domain, and repeated usage may provide evidence, but ambiguity can remain.

### 4.4 Arithmetic and binary operators

| Category | Examples | Notes |
|---|---|---|
| Basic arithmetic | + − × ÷ · / | Distinguish minus from hyphen/dash and multiplication from punctuation |
| Explicit products | dot, times, asterisk, star | May encode different operations |
| Powers and roots | superscript, radical, indexed radical | Script and radical scope matter |
| Factorial/combination | !, stacked binomial form | Structural forms, not isolated glyphs |
| Circled operators | ⊕, ⊗, ⊙ | Algebra, logic, direct sums/products, signal processing |
| Set operations | ∪, ∩, set difference | Preserve operator family |
| Specialized operators | ∧, ∨, ⋄ | Context-sensitive |

### 4.5 Relations, comparisons, and equivalence

Examples:

= ≠ < > ≤ ≥ ≈ ≃ ≅ ≡ ∼ ∝ ∥ ⟂ :=

Also include implication/equivalence forms such as ⇒ and ⇔, and relation families such as congruence, similarity, approximation, proportionality, parallelism, and perpendicularity.

Visually similar relations are not interchangeable. Preserve the observed glyph and exact relation candidate. Do not replace an author's approximate equality with equality because a later calculation appears to imply equality.

### 4.6 Logic, quantifiers, and set membership

Examples:

∀ ∃ ∄ ¬ ∧ ∨ ⇒ ⇔ ∈ ∉ ∋ ⊂ ⊆ ⊃ ⊇ ∅

Also include set-builder delimiters, complement, subset variants, and logical operators. A vertical bar may mean “such that,” absolute value, determinant boundary, conditional probability, or a delimiter. Its role is established compositionally and spatially, not by glyph alone.

### 4.7 Arrows and mappings

Examples:

→ ← ↔ ⇒ ⇐ ⇔ ↦ ↗ ↘ ↑ ↓ ↕

Common constructs include function mappings, convergence, implication, reaction arrows, equilibrium arrows, vector direction, and transformations. An arrow's head, shaft, length, annotation, and position relative to adjacent expressions matter. A chemical reaction arrow and a mathematical mapping arrow may use the same observed glyph but have different grammatical composition and evidence requirements. Preserve the exact observed glyph and candidate roles separately. A reaction role requires source-supported chemical species on both sides; a mapping/relation role remains available where licensed. A vector accent/direction role requires positional or geometry evidence and must not be inferred from the arrow glyph alone.

### 4.8 Delimiters and scalable fences

Examples:

( ) [ ] { } ⟨ ⟩ | ‖ ⌊ ⌋ ⌈ ⌉

Common roles include grouping and precedence, intervals and tuples, sets and piecewise cases, absolute value and norms, inner products and bra-ket notation, floor and ceiling functions, and matrix/determinant boundaries.

Delimiters may scale with enclosed content and span multiple baselines. A tall parenthesis or brace is evidence of a grouped region, not an isolated oversized character.

### 4.9 Fractions, roots, and over/under constructions

Construct families include ordinary/display/text fractions, binomial coefficients, indexed roots, overline, underline, overbrace, underbrace, overset/underset annotations, and cancellation marks.

These are primarily layout structures. A fraction bar, numerator, and denominator must be related spatially. A horizontal line may instead be a minus sign, vinculum, bar accent, table rule, or vector drawing. The line's length, alignment, vertical position, and relation to nearby text are key evidence.

### 4.10 Scripts and accents

Scripts include subscripts, superscripts, prescripts, multi-character scripts, and nested scripts. Examples include x with subscript i, x squared, x with both scripts, and symbols with scripts on both sides.

Accents include dot, double dot, hat, bar, vector arrow, overrightarrow, overline, underline, tilde, widehat, and primes.

The accent glyph is a modifier structurally attached to a base or range. Multiple dots may mean time derivatives; a hat may indicate an estimator, unit vector, transformed variable, or Fourier-domain quantity. Preserve the visual modifier and avoid assigning semantics beyond evidence.

### 4.11 Large operators, calculus, and analysis

Examples include summation, product, coproduct, integral, double/triple/contour integrals, limits, limit superior/inferior, ordinary and partial derivatives, nabla, and delta operators.

Large operators often have limits above/below in display style and to the side in inline style. The same expression may render differently in inline and display contexts. Reconstruction must preserve both the operator and its limit attachment.

### 4.12 Matrices, vectors, tensors, and linear algebra

Examples include matrix, parenthesized matrix, bracketed matrix, determinant, augmented matrix, aligned arrays, vectors represented by arrows/bold/component columns/tuples, dot and cross products, norms, eigenvalue/eigenvector notation, transpose, inverse, conjugate transpose, determinant, trace, rank, tensor indices, and Einstein summation.

A matrix is not merely a rectangular collection of text. Row and column membership, separators, delimiters, alignment, and augmented partitions carry meaning. Preserve matrix topology independently of its rendered string.

### 4.13 Multi-line and equation environments

Important environment families include equation/equation-star, align/aligned, gather/gathered, multline, split, cases, matrix variants, array, and subequations.

These environments illustrate layout semantics: alignment points, line breaks, equation numbers, and grouping. The PDF may not preserve the environment name, but the spatial pattern can reveal the structure.

### 4.14 Physics notation

Physics-oriented collections often include vectors and tensors, derivatives and differentials, partial derivatives, bra-ket notation, commutators and anti-commutators, expectation values, norms, differential operators, vector calculus, quantity/unit relations and measurement uncertainty. The recognizer emits syntax-pattern alternatives only; it does not identify physical laws or assign physical meaning to variables.

Visible examples include ⟨ψ|, |ψ⟩, ⟨A⟩, [A,B], ∇·E, ∇×B, d/dt, and second partial derivatives.

Do not rely on one package's macro naming. The same visible notation may be composed using core commands, package commands, or custom macros.

### 4.15 Chemistry notation

The mhchem ecosystem illustrates notation patterns that a general math-only grammar can miss:

- Chemical formulae: H₂O, CO₂, NH₄⁺, SO₄²⁻.
- Isotopes and nuclides: superscript/subscript mass and atomic numbers.
- Charges and oxidation states.
- Reaction arrows and equilibrium arrows.
- Coefficients and stoichiometry.
- States: solid, liquid, gas, aqueous.
- Conditions above/below arrows: heat, catalysts, pressure, light.
- Precipitates, gas evolution, and reaction annotations.
- Ionic and half-reactions.

A chemical formula is an ordered composition tree, not just a word with subscripts or a flat element-count map. The tree preserves element units, nested parenthesis/bracket groups, group multipliers, isotope/charge attachment scope, phase and source intervals. For example, Ca(OH)₂ differs structurally from CaOH₂, and a charge on a whole complex ion differs from a charge on an individual atom. A leading stoichiometric coefficient, element atom count and group multiplier are separate roles. Hydrate-component multipliers are a legacy-supported extension and remain deferred from the current V1 M2 scope.

### 4.16 Units, quantities, and measurement notation

The siunitx family provides useful patterns for number plus unit, SI base/derived units, prefixes, compound units and exponents, products and quotients, ranges and uncertainties, scientific notation, angles, and temperatures.

Examples include 9.81 m s⁻², 3.0 × 10⁸ m/s, 25 °C, and 12.4 ± 0.2 V.

Preserve the distinction between a variable and a unit, and between a unit symbol and an ordinary word. The space between value and unit, upright unit typography, exponent attachment, prefix, and uncertainty are meaningful. Compound symbols such as °C must be admitted as exact unit candidates even when tokenized as a degree-sign token followed by C; retain the separate symbol/identifier alternatives. The finite V1 unit vocabulary is versioned and is not a complete SI registry.

### 4.17 Engineering and applied mathematics

Useful families include Laplace and Fourier transforms, convolution and correlation, complex impedance and phasors, signals and systems, control theory, electrical engineering, fluid mechanics, thermodynamics, statistics/probability, and numerical methods.

Examples include x(t), X(s), H(jω), state-space matrices, complex impedance, stress tensors, thermodynamic state variables, expectation, variance, likelihood, residuals, and iteration indices.

The vocabulary should be extensible by subject profile. It should not hard-code a single interpretation for common letters or Greek symbols.

---

## 5. Recognition triggers: when a region is likely mathematical or scientific

No single trigger is sufficiently reliable across textbook PDFs. Recognition should combine independent evidence families and distinguish strong triggers from weak contextual hints.

### 5.1 Strong structural triggers

1. **Script geometry:** smaller glyphs consistently positioned above or below a base character.
2. **Fraction geometry:** a horizontal bar with plausible numerator and denominator regions.
3. **Radical geometry:** radical hook/check shape plus an overbar spanning content.
4. **Large-operator composition:** large integral/summation/product glyph with attached limits.
5. **Delimiter enclosure:** paired scalable delimiters enclosing a compact region.
6. **Matrix topology:** repeated row/column alignment, separators, and enclosing fences.
7. **Equation alignment:** multiple lines with consistent relation/operator alignment.
8. **Equation label pattern:** parenthesized or otherwise formatted number aligned near a display region.
9. **Symbol density and spacing:** compact token sequence with mathematical operators and reduced word-like spacing.
10. **Baseline/size variation:** mathematical scripts, accents, and operators forming a coherent expression.
11. **Chemical topology:** element-like symbols with attached numeric scripts and charge markers, especially near reaction arrows.
12. **Unit topology:** number-plus-unit sequence with dimensional exponents and compound separators.

### 5.2 Strong lexical triggers

Greek letters in variable-like positions; mathematical relations and operators; integral, sum, product, partial, nabla, infinity, membership, quantifier, and set symbols; known function names when compositionally used; chemical element symbols and reaction arrows; SI unit symbols and prefixes; and domain-specific tokens such as d/dx, ∂, ∇, bra-ket delimiters, Ω, μ, and σ.

A lexical hit alone can be a false positive. The word “sum” in prose is not a summation operator, and μ may occur in ordinary text.

### 5.3 Contextual triggers

Nearby phrases such as “where,” “therefore,” “substitute,” “let,” “for all,” “the solution is,” “reaction,” “moles,” “force,” and “integrate”; a paragraph ending in a colon followed by a centered expression; repeated variable definitions; cross-reference phrases such as “from equation (3.2)”; chapter/section subject context; and captions/prose identifying a formula or reaction.

Context should adjust confidence, not override contradictory geometric evidence.

### 5.4 Trigger combinations

| Combination | Candidate interpretation |
|---|---|
| Greek/Latin variable + relation + compact operator sequence | Mathematical expression |
| Base glyph + small raised/lowered glyph + close horizontal alignment | Scripted token |
| Bar + content above and below | Fraction candidate |
| Integral/sum glyph + upper/lower attachment | Calculus expression |
| Paired tall delimiters + aligned rows/columns | Matrix, set, or grouped expression |
| Element-symbol sequence + numeric scripts + charge | Chemical formula |
| Formula-like region + reaction arrow + conditions | Chemical reaction |
| Numeric value + unit-like token + dimensional exponent | Physical quantity |
| Multiple baselines + repeated equality alignment | Multi-line derivation |
| Prose baseline with compact mathematical islands | Inline math/prose interleaving |

### 5.5 Negative evidence and false-positive controls

Do not classify as mathematics solely because a region contains digits, punctuation, parentheses, hyphens, uppercase letters, a Greek character, a short token such as x/y/A/B/R/C, a horizontal line, slash/vertical bar, a numbered list, or equation-like text in a code example.

Likely non-mathematical counterexamples include page numbers, section numbering, reference citations, footnote markers, dates, table values, variable names in programming prose, and ordinary hyphenated text.

### 5.6 Trigger outcome is a hypothesis, not a binary fact

The recognition result should be able to express candidate mathematical region, candidate scientific notation region, candidate inline expression, candidate display expression, candidate table/figure-contained expression, candidate equation-like prose/code, or unresolved region requiring further evidence.

A low-confidence candidate should remain available for later structural analysis rather than being discarded or forcibly converted.

---

## 6. A compositional reconstruction model

### 6.1 Why a flat string is insufficient

Flattening an expression into a text string destroys or obscures numerator/denominator boundaries, script attachment and nesting, radical scope, delimiter scope, matrix row/column membership, operator limits, accent attachment, multi-line alignment, equation numbering/tags, chemical group and charge scope, and unit exponents/compound unit structure.

A reconstructed LaTeX string can be a useful serialization or presentation form, but it must not be the only retained representation.

### 6.2 Suggested conceptual layers

1. **Source observations:** immutable extracted characters, glyphs, spans, images, drawings, bounding boxes, baselines, font references, and page context.
2. **Candidate tokens:** normalized candidate symbols and text runs, each linked to one or more observations.
3. **Spatial relations:** above/below, superscript/subscript candidate, aligned, enclosed, overlaps, adjacent, spans, shares baseline, and so on.
4. **Structural hypotheses:** fraction, root, script, matrix, operator-with-limits, equation line, chemical group, unit expression.
5. **Expression structure:** parent/child composition, ordered children, relation operators, rows, columns, and annotations.
6. **Document relationships:** equation labels, references, definitions, continuation across lines/pages, and prose links.
7. **Presentation/serialization:** faithful visual reconstruction, MathML/LaTeX serialization where appropriate, and accessible text alternatives.

This is a conceptual decomposition, not a mandate to add speculative fields or implement a generalized symbolic algebra system. Each layer should be justified by a demonstrated reconstruction need and aligned with the CanonicalDocument contract.

### 6.3 Evidence-first composition

A candidate structural node should be supported by source observation identifiers, bounding boxes and baseline relationships, relative font size/style, alignment and spacing, relevant line/region membership, supporting and contradicting triggers, alternative structural hypotheses, and confidence/ambiguity state.

The structure should be derived from evidence; the evidence should not be rewritten to fit the chosen structure.

### 6.4 Preserve alternatives

Examples include x squared versus baseline x2; Latin v versus a nu-like glyph; minus versus dash; absolute-value versus conditional delimiter; chemical formula versus literal identifier; d as variable versus differential symbol; asterisk as multiplication/convolution/footnote/wildcard; and horizontal stroke as fraction bar/minus/vinculum/underline/table rule.

Keep observed content and viable alternatives until evidence resolves them. Abstain from semantic commitment when the source evidence cannot resolve the distinction. A student-facing view can still show the original region faithfully.

---

## 7. PyMuPDF evidence and its limits

PyMuPDF is a source-observation provider. Its extraction APIs can expose useful evidence, but they do not automatically solve mathematical interpretation.

### 7.1 Text extraction modes

- Page.get_text("rawdict") exposes a lower-level text structure with character-level information and geometry.
- Page.get_text("dict") provides block/line/span organization and text spans.
- Page.get_text("words") provides word-oriented geometry useful for coarse region grouping.
- TextPage extraction flags affect what information is retained and how extraction is performed.

Character-level evidence is especially valuable because scripts, accents, operators, and symbols may not form ordinary words.

### 7.2 Text trace and glyph-level evidence

Page.get_texttrace() can expose lower-level text rendering information such as character codes, glyph identifiers, origins, bounding boxes, font properties, and paint-order-related information. It can complement RAWDICT when a character mapping or span-level view is insufficient.

Cautions:

- A glyph identifier is not automatically a Unicode character or semantic symbol.
- Font encodings and ToUnicode maps can be incomplete or unusual.
- Character order in extraction may not match visual or logical reading order.
- Paint order is evidence, not reading order.
- Text trace and RAWDICT may have different grouping and coordinate semantics; do not merge them as if they were identical records without explicit reconciliation.

### 7.3 Drawings and images

Useful APIs include Page.get_drawings()/get_cdrawings() for vector paths and drawing operations; Page.get_bboxlog() for a page-content bounding-box log; Page.get_image_info() and image extraction APIs for image regions; and font/resource inspection APIs such as Page.get_fonts().

These matter because equation bars, radical strokes, arrows, delimiters, braces, and complete equations may be vector drawings or raster images rather than text glyphs.

### 7.4 Coordinate and transform discipline

Page rotation, crop boxes, coordinate transformations, writing direction, and rotated text can affect spatial interpretation. Any geometric comparison must use a consistent coordinate space. Baseline, origin, bbox, and transformed geometry must not be conflated.

For script and operator detection, relative geometry is often more informative than absolute page coordinates. A superscript candidate should be evaluated relative to its likely base and local line, not against a fixed page-wide y threshold.

### 7.5 Do not overstate extractor capability

PyMuPDF does not provide a complete TeX parser, mathematical expression tree, chemical parser, or semantic equation recognizer. It supplies observations from which a reconstruction system may derive hypotheses. The architecture must keep that boundary explicit.

---

## 8. Solution bank

The following entries are reusable design patterns, not implementation prescriptions. Each describes a problem, evidence, a solution direction, failure cases, and required preservation behavior.

### SB-01 — Detect mathematical/scientific regions

**Problem:** Determine which page regions contain mathematical or scientific notation without classifying every digit-heavy or symbol-heavy passage as an equation.

**Evidence:** symbol vocabulary hits, glyph size variation, script geometry, compact spacing, operators/relations, alignment, surrounding prose, subject context, and region boundaries.

**Solution direction:** combine structural, lexical, and contextual triggers. Maintain separate candidate scores/evidence by family. Require compositionally coherent evidence for high-confidence classification. Preserve uncertain regions as candidates.

**Failure cases:** equation-like code, numbered prose, table values, isolated Greek letters, page headers, and OCR noise.

**Preservation:** retain source region and competing interpretations; do not silently drop low-confidence candidates.

### SB-02 — Reconstruct fractions

**Problem:** A fraction may be encoded as text plus a drawn bar, a glyph, or a combination of vector and text objects.

**Evidence:** horizontal stroke geometry, numerator/denominator candidate regions, centering, vertical separation, stroke length, and neighboring expression structure.

**Solution direction:** identify bar candidates, then test whether plausible content exists above and below with shared horizontal extent. Evaluate nested fractions recursively. Distinguish a fraction bar from minus, dash, underline, vinculum, or table rule using length, vertical placement, alignment, and context.

**Failure cases:** slanted fractions, continued fractions, fraction bars spanning complex expressions, missing vector paths, and a minus sign between vertically offset terms.

**Preservation:** retain the actual bar observation and exact numerator/denominator region membership.

### SB-03 — Reconstruct roots and radicals

**Problem:** Radical signs may be glyphs, vector paths, or image content; the vinculum may span multiple tokens.

**Evidence:** radical hook shape, overbar, content alignment, optional root index, and relative geometry.

**Solution direction:** detect a radical candidate and determine the scope of its overbar. Associate a possible root index with the radical, not the radicand. Support nested roots and radicals embedded in fractions.

**Failure cases:** check marks, decorative strokes, overlines, and cropped radicals.

**Preservation:** retain hook, bar, index, and radicand as linked source evidence.

### SB-04 — Attach subscripts and superscripts

**Problem:** Small adjacent glyphs may be scripts, baseline text, primes, footnote markers, or independent annotations.

**Evidence:** relative size, baseline offset, horizontal proximity, attachment side, font/style, and repeated patterns.

**Solution direction:** generate script-attachment hypotheses using local geometry and token context. Allow multi-character and nested scripts, both-side scripts, and script groups. Keep script role independent from semantic meaning (index, exponent, charge, isotope).

**Failure cases:** footnotes, equation labels, chemical charge, prime marks, and text with mixed font sizes.

**Preservation:** preserve exact attachment geometry and alternatives when base association is uncertain.

### SB-05 — Recognize integrals, sums, and products with limits

**Problem:** Large operators and their limits can be separated by extraction order or appear on different baselines.

**Evidence:** operator glyph family, upper/lower attachments, nearby differential, integrand, and spatial alignment.

**Solution direction:** identify the operator first, then compose explicit components: IntegralOperator, optional IntegralBounds, IntegralBody and DifferentialAttachment. For definite integrals, lower/upper bounds attach to the operator; for indefinite integrals, bounds are absent. The body and differential remain separate even when adjacent. A suffix differential term may be a valid standalone candidate for its own source region, but inside a full integral it is a partial substructure, not a competing complete Content root. For sums/products, preserve the lower condition, upper bound and operand as separate attachments.

**Failure cases:** inline versus display style, multiple integrals, contour integrals, limits placed beside operators, and limits that are explanatory annotations.

**Preservation:** retain operator, optional bounds, integrand/operand, differential attachment, exact source intervals and partial/complete root status as distinct linked components.

### SB-06 — Distinguish derivative forms

**Problem:** Derivatives appear in multiple notations: Leibniz, prime, dot, partial, directional, and operator forms.

**Evidence:** fraction composition, d/partial/nabla glyphs, scripts, dot accents, variable tokens, and surrounding domain context.

**Solution direction:** recognize notation shape before inferring derivative order or variable. Keep numerator and denominator structure; preserve whether the source uses d, partial, a prime, dot, or nabla. Treat derivative order as an explicit structural property only when supported by the source. Consolidate exact duplicate grammar productions only when left/right sides, node kind, family, profile, attributes and prerequisites are identical; retain production IDs as provenance.

**Failure cases:** ordinary fractions containing d, the letter d as a variable, dot accents used for other meanings, and prime notation for labels.

**Preservation:** do not normalize all derivative forms into one notation.

### SB-07 — Reconstruct matrices, determinants, and arrays

**Problem:** A rectangular expression needs row/column topology, alignment, delimiters, and possibly augmented partitions.

**Evidence:** repeated baselines, x-position clusters, vertical separators, enclosing fences, spacing, and alignment patterns.

**Solution direction:** infer rows and columns from geometric alignment, then attach delimiters and separators. Preserve empty cells, row breaks, column alignment, and augmented bars. Distinguish a determinant fence from absolute-value bars and a matrix from a table.

**Failure cases:** ragged arrays, sparse matrices, nested matrices, tables embedded in equations, and missing delimiters.

**Preservation:** retain cell-level source evidence and matrix topology, not only a flattened string.

### SB-08 — Detect piecewise and cases expressions

**Problem:** A brace and aligned rows can represent a piecewise function, system, or explanatory grouping.

**Evidence:** tall left brace, repeated rows, condition-like right-hand text, alignment, and nearby function definition.

**Solution direction:** detect the brace and row groups; classify each row's value and condition only when geometry supports the split. Preserve row ordering and alignment.

**Failure cases:** explanatory brace annotations, systems of equations, set-builder expressions, and braces spanning prose.

**Preservation:** keep row/value/condition associations and the brace's extent.

### SB-09 — Reconstruct multi-line derivations and aligned equations

**Problem:** A derivation is a sequence of related lines, not a single text block.

**Evidence:** line baselines, equality/implication alignment, continuation indentation, equation labels, spacing, and prose transitions.

**Solution direction:** group lines into a display region; identify alignment columns and line-to-line relation. Preserve line breaks and alignment anchors. Distinguish aligned equations from independent equations and multi-column text.

**Failure cases:** page breaks, wrapped long equations, annotations, and parallel derivations.

**Preservation:** retain line sequence, alignment, tags, and grouping; do not collapse into one line.

### SB-10 — Separate inline mathematics from prose

**Problem:** Inline expressions are interleaved with ordinary text and can be damaged by token grouping.

**Evidence:** compact local spacing, symbol families, font changes, baseline offsets, punctuation, and grammatical context.

**Solution direction:** preserve a mixed sequence of prose and expression segments. Detect expression boundaries conservatively; allow adjacent text to remain prose even when it contains digits or variables. Keep punctuation association and reading order.

**Failure cases:** italic emphasis, variable names in prose, code fragments, and short formulas that resemble words.

**Preservation:** do not extract all mathematical-looking tokens into a detached equation list.

### SB-11 — Recognize chemical formulae and reaction structures

**Problem:** Chemical notation uses scripts, grouping, charges, arrows, conditions, state labels, and domain-specific conventions.

**Evidence:** periodic-table element symbol patterns, digit scripts, parentheses/brackets, superscript charges, reaction arrows, state abbreviations, and nearby chemistry vocabulary.

**Solution direction:** compose a source-addressed formula tree from exact case-sensitive element-symbol subspans. Use nested group frames for parentheses/brackets; attach group multipliers to the closing group, atom counts to their element base, isotope/charge to the evidenced base scope,  Keep the leading stoichiometric coefficient at the species boundary. Compose ordered reaction sides from complete species and explicit participant separators; do not require whitespace around plus. Use one neutral periodic-table/reaction-arrow data registry shared by V1 and any retained legacy consumer. The existing chemistry_profile.py remains a legacy consumer, not a V1 parser; do not create chemistry_helper.py or import the legacy parser into V1. Attach conditions/catalysts only when source geometry/ownership supports the arrow relationship.

**Failure cases:** chemical-looking identifiers, ambiguous element-like letter sequences, malformed OCR, and formulae in tables.

**Preservation:** preserve exact source notation; do not balance reactions, correct formulae, or infer omitted coefficients during reconstruction.

### SB-12 — Recognize physical quantities and units

**Problem:** Numbers, variables, unit symbols, prefixes, exponents, and uncertainties are often tightly composed.

**Evidence:** number/unit adjacency, upright unit typography, recognized unit vocabulary, exponent attachment, multiplication/division separators, and measurement context.

**Solution direction:** identify the quantity sequence and retain its components: value, uncertainty/range, unit atoms, prefixes, exponents, and compound-unit relationships. Use unit vocabularies as candidate evidence, not forced normalization.

**Failure cases:** units sharing symbols with variables, ambiguous m, s, A, T, and units rendered in unusual fonts.

**Preservation:** preserve original spacing, notation, significant digits, and uncertainty formatting.

### SB-13 — Preserve vectors, tensors, and specialized modifiers

**Problem:** Bold, arrows, hats, tildes, bars, primes, and index positions can distinguish mathematical objects.

**Evidence:** font weight/style, accents, script positions, repeated use, and domain context.

**Solution direction:** preserve the visible modifier as a structural feature attached to its base. Use subject profiles to propose likely roles (vector, estimate, transform, tensor component) but do not infer semantics from style alone.

**Failure cases:** bold emphasis, accents used for unrelated conventions, and font substitution that erases style differences.

**Preservation:** do not strip modifiers during Unicode normalization or text cleanup.

### SB-14 — Reconstruct equation labels and cross-references

**Problem:** Equation numbers and references are often visually adjacent but structurally separate from the expression.

**Evidence:** right-aligned parenthesized numbers, tags, repeated numbering pattern, prose references, and page/section context.

**Solution direction:** identify labels as metadata linked to the equation region, not as expression operands. Link “equation (4)” references to candidate equation labels while preserving unresolved or duplicate references.

**Failure cases:** parenthesized constants, list numbers, multiple sub-equations, and equation numbers on a separate line.

**Preservation:** retain source position, label text, and relationship evidence.

### SB-15 — Handle equations rendered as images or vector artwork

**Problem:** Some equations are not extractable as text because they are raster images, outlined glyphs, or vector paths.

**Evidence:** image regions, drawing clusters, equation-like geometry, captions, surrounding prose, and known textbook layout patterns.

**Solution direction:** identify the region as equation-bearing without pretending that the text is known. Preserve the image/vector evidence and its region. If a later OCR/vision process supplies candidates, link them as derived observations with confidence and source references.

**Failure cases:** diagrams containing labels, decorative artwork, and mixed figure/equation regions.

**Preservation:** never replace the source image with an unverified OCR transcript.

### SB-16 — Handle ambiguous symbols and notation variants

**Problem:** A glyph can be visually or semantically ambiguous, especially across fonts and subject domains.

**Evidence:** glyph id, font resource, character mapping, shape, neighboring tokens, repeated occurrences, and domain context.

**Solution direction:** retain glyph identity and Unicode candidate separately; maintain alternatives; use repeated occurrences and font characterization to resolve only when supported. Preserve unknown symbols as unknown rather than coercing to a familiar one.

**Failure cases:** Greek/Latin lookalikes, 1/l/I, 0/O, nu/v, rho/p, minus/en-dash, and font-specific symbol encodings.

**Preservation:** source glyph evidence remains authoritative over a guessed normalized character.

### SB-17 — Reconstruct equations spanning pages or regions

**Problem:** Long derivations, continued equations, and explanations can cross columns, pages, or figures.

**Evidence:** continuation punctuation, repeated alignment, matching notation, “continued” cues, equation labels, reading order, and cross-page geometry.

**Solution direction:** use document-level relationships to propose continuity; preserve per-page source regions and link them through a continuation hypothesis. Do not concatenate across a page boundary without evidence.

**Failure cases:** independent equations with similar forms, repeated labels, and page-break layout artifacts.

**Preservation:** retain both source locations and the confidence/evidence for the relationship.

---

## 9. Domain profiles: shared grammar, specialized cues

A single general grammar should handle common composition patterns. Domain profiles can contribute vocabulary, context, and specialized productions without fragmenting the core model.

### 9.1 Mathematics profile

Emphasize operators, relations, sets, functions, scripts, fractions, roots, matrices, calculus, proof symbols, and multi-line derivations.

### 9.2 Physics profile

Add source-supported quantity/unit syntax, vectors/tensors, differential operators, bra-ket notation, state variables, subscripts for components, uncertainty notation and configured physics-style patterns. The profile contributes syntax candidates, not a physical semantic model. Do not assume every bold variable is a vector or every Greek symbol has a universal physics meaning; do not infer physical laws, variable roles, dimensional validity or scientific correctness.

### 9.3 Chemistry profile

Add case-sensitive element-symbol candidates from one authoritative periodic-table registry; ordered formula sequences; nested groups and group multipliers; atom counts; isotope/charge attachment scope; stoichiometric coefficients; phases; participant separators; reaction/equilibrium arrows from one shared candidate registry; and geometry-attached reaction conditions. The profile contributes productions to the shared grammar; it does not create a separate parser. Formula composition preserves a source-addressed tree and does not infer bonds, valence, molecular identity or reaction correctness.

### 9.4 Engineering profile

Add transforms, signals, phasors, impedance, transfer functions, state-space notation, control variables, and domain-specific indices. The profile should support candidate recognition and terminology, not hard-code a universal interpretation.

### 9.5 Statistics and probability profile

Add random variables, distributions, expectation, variance, conditional probability, estimators, likelihoods, summation/product patterns, and interval notation. Distinguish a conditional bar from absolute-value or set-builder delimiters through composition and context.

### 9.6 Profile governance

Profiles should be additive and evidence-driven. A profile may add vocabulary entries and aliases, define likely domain-specific roles, add candidate grammar patterns, supply contextual phrases and negative examples, and add validation fixtures. Physics-style labels must be explicit syntax-pattern alternatives that coexist with generic algebra; a broad relation/family match is not sufficient to infer physical meaning.

A profile must not silently override observed source glyphs, change the core source-evidence model, or force a semantic interpretation when evidence is ambiguous. Domain profiles contribute lexical-role candidates and productions to the shared grammar; they do not create parallel top-level parsers or duplicate a terminal merely to obtain another production ID.


### 9.7 Arrow-role and production governance

An arrow glyph is an observed source symbol, not a complete semantic classification. A token may expose relation/mapping and reaction-arrow candidate roles where the configured vocabulary permits them. The grammar must compose those roles with surrounding structure:

- A reaction production requires complete chemical-species candidates on both sides and a configured reaction-arrow role.
- A mapping/relation production remains available when its own syntax and surrounding structure independently license that interpretation.
- A vector direction or accent requires positional/geometry evidence from its owning structural stage.
- If more than one complete interpretation remains supported, preserve the alternatives. Do not select a winner from subject plausibility or symbol identity alone.

Do not generate every possible role indiscriminately. Candidate roles must be constrained by the exact glyph, source tokenization, local sequence and applicable evidence. Equivalent grammar productions must be reconciled by their actual accepted syntax, evidence prerequisites and structural output—not treated as distinct merely because their production IDs differ.

---

## 10. Confidence, ambiguity, and abstention

Mathematical reconstruction should not produce false certainty. Confidence should be based on independent evidence families rather than counting correlated clues multiple times.

### 10.1 Evidence dimensions

Potential dimensions include character/glyph identity confidence, font and encoding confidence, spatial relation confidence, structural composition confidence, region classification confidence, reading-order confidence, domain-role confidence, and cross-reference/continuity confidence.

These are not necessarily one scalar. A system may be highly confident that a region is an equation while uncertain whether a glyph is nu or Latin v.

### 10.2 Competing hypotheses

Examples include x squared versus baseline x2; fraction versus minus with unusual vertical placement; matrix versus aligned list; absolute value versus conditional notation; chemical charge versus superscript exponent; and displayed formula versus figure label.

Keep alternatives until evidence resolves them. A downstream renderer must not erase uncertainty by selecting the first available serialization.

### 10.3 Abstention policy

Abstain from semantic interpretation when required source glyphs are missing/unreadable; spatial attachment is unreliable; two interpretations remain materially plausible; a symbol's domain meaning depends on unavailable context; OCR/font mapping is inconsistent; or an inferred correction would change the author's notation.

Abstention does not mean dropping the content. Preserve the source region and its uncertainty so the student can still access the original material.

---

## 11. Fidelity and provenance rules

These rules are essential for a learning platform.

1. **Source observations are immutable.** Never rewrite extracted source characters to make an equation look correct.
2. **Derived tokens point back to observations.** Every reconstructed symbol or text segment should be traceable to its source evidence.
3. **Structures point back to tokens and geometry.** Fractions, scripts, matrices, and equation groups must retain the evidence that justifies their construction.
4. **Preserve original ordering and layout evidence.** Do not discard line breaks, alignment, tags, delimiters, or grouping because a normalized string is easier to store.
5. **Keep alternatives and unresolved states.** Do not silently select a plausible interpretation.
6. **Do not auto-correct mathematics or chemistry.** A textbook may contain a typo; reconstruction must preserve what was printed.
7. **Do not solve or simplify expressions during reconstruction.** Algebraic equivalence is not source fidelity.
8. **Do not balance chemical equations or normalize units unless a separate, explicitly authorized learning transformation requests it.**
9. **Keep source and presentation distinct.** A student-facing renderer may offer a clean view while the original source evidence remains accessible.
10. **Treat LaTeX as one serialization.** A valid TeX string is not proof of fidelity or correctness.
11. **Retain image/vector source when text is unavailable.** OCR is derived evidence, not a replacement for the original.
12. **Preserve pedagogical context.** Equation references, definitions, explanatory prose, examples, and captions can be necessary to understand the expression.

The platform's objective is to make the student's supplied material learnable, not to silently substitute a mathematically “better” document for the author's document.

---

## 12. Adversarial validation bank

The following examples should inform future test design. They are not implementation test cases by themselves; each requires representative source PDFs or faithful fixtures and independently established expected structure.

| Case | Source pattern | What must be distinguished |
|---|---|---|
| A01 | x2 on one baseline | Baseline digits versus superscript |
| A02 | x with raised 2 | Superscript attachment |
| A03 | x with subscript i and superscript 2 | Two scripts attached to the same base |
| A04 | x with subscript i+1 | Multi-character subscript scope |
| A05 | a/b | Inline slash fraction versus ordinary slash |
| A06 | Stacked a, bar, b | Fraction versus minus/vinculum |
| A07 | Integral from a to b of f(x) dx | Operator, limits, integrand, differential |
| A08 | Sum from i=1 to n of x_i | Sum limits and operand |
| A09 | Second partial derivative of u with respect to x | Partial derivative order and variable |
| A10 | x-dot and x-prime | Accent/prime notation preserved |
| A11 | |x| | Absolute value versus delimiter semantics |
| A12 | Norm bars around v | Norm versus paired vertical bars |
| A13 | A arrow B | Mapping arrow versus reaction arrow |
| A14 | H₂O | Chemical formula versus generic subscript |
| A15 | Ca(OH)₂ | Nested chemical group scope |
| A16 | SO₄²⁻ | Charge attachment versus exponent |
| A17 | 2H₂ + O₂ → 2H₂O | Coefficients, formulae, reaction structure |
| A18 | 25 °C | Unit/temperature versus degree annotation |
| A19 | 9.81 m s⁻² | Compound units and exponent |
| A20 | Matrix with vertical bar | Matrix versus determinant/augmented matrix |
| A21 | Cases brace with two rows | Piecewise function versus system |
| A22 | Aligned equalities | Derivation sequence versus separate equations |
| A23 | Equation number at right margin | Label versus operand or prose |
| A24 | Formula inside a table cell | Equation recognition within table structure |
| A25 | Equation as raster image | Preserve image and avoid fabricated transcript |
| A26 | Greek/Latin lookalike in custom font | Glyph identity versus Unicode guess |
| A27 | Superscript footnote after a word | Footnote versus mathematical script |
| A28 | Horizontal line under a word | Underline versus fraction bar |
| A29 | Minus sign in prose | Operator versus dash/hyphen |
| A30 | Formula continues after page break | Continuation hypothesis versus unrelated equation |

### 12.1 Required outcome assertions

A future qualification suite should assert more than “an equation node exists.” It should verify exact visible token identity where determinable; source-region and character/glyph provenance; parent/child expression relationships; script and modifier attachment; fraction/root/operator scope; matrix row/column membership; line order and alignment; equation label separation; inline prose/math ordering; chemistry charge/group/coefficient scope; unit and exponent grouping; preservation of unresolved alternatives; no unrequested correction, simplification, or semantic substitution; and fidelity of the final student-facing representation to the source.

Use real representative PDFs where possible. Unit tests of isolated heuristics are useful but do not establish that the end-to-end PDF-to-CanonicalDocument workflow preserves the material.

---

## 13. Prioritization and scope discipline

The vocabulary is broad; implementation should be staged by demonstrated need and the platform's actual source corpus.

### 13.1 Required foundational capability

- Preserve character/glyph and geometric evidence.
- Detect candidate math/science regions using combined triggers.
- Preserve prose/math interleaving.
- Reconstruct common scripts, fractions, roots, relations, and display grouping where evidence is strong.
- Preserve multi-line layout, equation labels, and source relationships.
- Represent uncertainty and alternatives.
- Preserve image/vector-backed equations when text reconstruction is unavailable.
- Keep derived structures traceable to source evidence.

### 13.2 High-value domain coverage

Prioritize patterns that commonly occur in student textbooks: algebraic expressions, fractions, powers, roots, equations; calculus operators, derivatives, integrals, summations; matrices, vectors, systems; physics quantities and units; chemical formulae and reaction notation; inline equations and multi-line derivations.

Actual prioritization should be informed by the repository's sample PDFs and observed failure modes.

### 13.3 Extensibility seams

Appropriate seams include additive symbol vocabularies, domain profiles, renderer/serialization adapters, optional OCR/vision-derived observations, specialized chemical/unit notation grammars, and additional notation-font characterization.

These seams should remain small and concrete. They are not permission to create a speculative universal math engine.

### 13.4 Deferred unless evidence requires them

- Full symbolic algebra or theorem proving.
- Solving equations or validating mathematical correctness.
- Automatic typo correction.
- Chemical equation balancing.
- Unit conversion or dimensional simplification.
- Inferring author intent beyond visible evidence.
- Exhaustive support for every TeX package.
- Reconstructing original author macros or exact source TeX.
- Replacing image-backed equations with generated equations without verified recognition.

---

## 14. Practical design heuristics

1. **Geometry before semantics:** establish what is above, below, aligned, enclosed, or attached before assigning a mathematical role.
2. **Composition before classification:** a glyph's neighbors and structural relations often reveal more than its isolated identity.
3. **Style is evidence, not proof:** bold, italic, upright, and blackboard styles inform interpretation but do not uniquely determine meaning.
4. **Domain context is a prior, not an override:** chemistry context increases the plausibility of formula grammar but does not justify changing the source.
5. **Use local baselines:** script detection must be relative to a candidate base and local line.
6. **Treat drawing primitives as first-class evidence:** bars, braces, arrows, and radicals may not be text.
7. **Do not equate extraction order with reading order:** PDF content order can differ from visual layout.
8. **Keep notation variants distinct:** epsilon/variant epsilon, phi/variant phi, prime/dot/hat, and similar forms can matter.
9. **Never normalize away meaningful typography:** upright units, bold vectors, blackboard sets, and accents may carry meaning.
10. **Preserve source first, improve presentation second:** any student-facing enhancement must be reversible or traceable to the original evidence.

---

## 15. Reference sources

The following sources inform the vocabulary and API boundaries. Their support is version- and configuration-dependent; consult current documentation when designing renderer-specific compatibility.

### LaTeX and math rendering

- KaTeX, Supported Functions: https://katex.org/docs/supported
- MathJax, TeX Input — AMS extensions: https://docs.mathjax.org/en/latest/input/tex/extensions/ams.html
- MathJax, TeX Input — physics extension: https://docs.mathjax.org/en/latest/input/tex/extensions/physics.html
- MathJax, TeX Input — mhchem extension: https://docs.mathjax.org/en/latest/input/tex/extensions/mhchem.html
- LaTeX2e unofficial reference manual: https://latex.org.uk/info/latex2e-help-texinfo/latex2e.html
- Overleaf, Mathematical expressions: https://www.overleaf.com/learn/latex/Mathematical_expressions

### Chemistry and units

- CTAN, mhchem: https://ctan.org/pkg/mhchem
- CTAN, siunitx: https://ctan.org/pkg/siunitx
- Microsoft, mhchem support: https://learn.microsoft.com/en-us/typography/math-fonts/mhchem

### PDF extraction and PyMuPDF

- PyMuPDF documentation, TextPage: https://pymupdf.readthedocs.io/en/latest/textpage.html
- PyMuPDF documentation, Functions: https://pymupdf.readthedocs.io/en/latest/functions.html
- PyMuPDF repository documentation, TextPage / RAWDICT: https://github.com/pymupdf/PyMuPDF/blob/main/docs/textpage.rst

---

## 16. Projection, renderer compatibility and source fidelity — EQB-08

The repository's current legacy reconstruction path does not invoke KaTeX, MathJax or a TeX engine. It serializes a parsed MathNode to LaTeX, validates the generated command/environment syntax against a bounded allowlist, and optionally projects a supported AST subset to MathML. The MathML projector fails closed when a subtree is unsupported. These are projection/validation capabilities, not actual mathematical rendering.

The ReviewerRenderService creates reviewer PDF/PNG artifacts from a text summary; equation LaTeX is inserted as text. It must not be cited as proof that a math renderer supports or faithfully typesets the notation. Render-pin fixtures compare expected LaTeX strings and node counts; they are regression behavior locks, not independent visual ground truth.

For any future actual renderer:
- name the renderer and exact version/configuration, package/extensions and macro policy;
- keep the conceptual symbol/grammar vocabulary independent of renderer support;
- validate commands/environments before rendering and reject arbitrary author macros or shell execution;
- bound input size, nesting, node count, render time and memory;
- retain the original source and structured notation when projection/rendering is unavailable;
- keep recognition, structure, projection, renderer and source-fallback outcomes separate;
- compare rendered output with independently adjudicated source crops where an approved archive profile supplies them.

A renderer-specific unsupported command is a projection/renderer limitation, not proof that the source notation is unknown. Conversely, successful rendering is not proof that source recognition, component membership or mathematical correctness is right. Do not add renderer scope to Stage 4_M unless a concrete presentation requirement and visual oracle are approved.

## 17. Conclusion

Mathematical and scientific reconstruction is not a character-recognition problem with a few extra symbols. It is a layered interpretation problem involving glyph identity, typography, geometry, composition, domain notation, reading order, and document relationships.

LaTeX offers a rich and practical vocabulary of symbols and compositional patterns. Its greatest value is not that it can be reverse-engineered from a PDF, but that it provides a disciplined way to enumerate notation families and express candidate structures. PyMuPDF supplies valuable observations, but it does not supply the missing mathematical semantics. The reconstruction system must bridge that gap through evidence-backed hypotheses, domain-aware triggers, compositional structure, and explicit uncertainty.

For the learning platform, source fidelity is the governing constraint: preserve what the student was given, preserve the evidence from which the reconstruction was derived, and never silently replace uncertain notation with a plausible but unsupported equation. A faithful, traceable expression that retains ambiguity is more valuable than a polished but invented formula.


### 9.8 Chemistry vocabulary and composition governance

The periodic table and reaction-arrow glyphs are shared data, not parser implementations. Keep one versioned registry of the 118 exact element symbols and the configured reaction-arrow candidate glyphs. A data-only registry may be consumed by the V1 grammar and any retained legacy consumer; V1 must not import the legacy chemistry or math parser merely to reuse a constant.

Build formulae from source-addressed element subspans and a nested composition tree. Do not reduce the primary representation to aggregate element counts. Formula groups, atom counts, group multipliers, isotope/charge scope, species coefficients and phases are distinct structural roles. Reaction sides are ordered species sequences separated by a configured separator; whitespace is not the semantic separator. A plus glyph remains ambiguous between participant separation, addition and charge until surrounding structure and attachment evidence resolve it.

The existing chemistry_profile.py is a legacy consumer. Its formula/count and reaction validation behavior is not proof that V1 supports nested formula groups or source-addressed composition. Hydrate components and baseline ASCII charge forms remain deferred from the current V1 M2 scope until an adjudicated source example or approved parity requirement justifies them. No new chemistry helper class/module is required.


### 9.9 Quantity and physics-pattern governance

Use one versioned data-only unit vocabulary with explicit legacy and V1 projections. Preserve the current legacy unit set while V1 admits its larger finite set. Do not add dimensional metadata, conversion logic or an unbounded SI-prefix generator. Include compound symbols such as °C only when the approved notation matrix or an adjudicated source requires them; preserve token alternatives and source intervals.

Represent a quantity as a measured value plus a configured unit expression. A tolerance/uncertainty marker must attach to the measured value; a free-standing plus-minus glyph is not measurement semantics. Products, quotients and powers describe unit syntax only.

Physics-style pattern labels coexist with ordinary algebra. Define explicit syntax patterns and negative controls; do not classify every relation containing calculus as physics. If the same source expression can be generic algebra and a physics-style pattern, preserve both candidates. No physical meaning, dimensional validity, law matching or correctness is inferred.

The normative quantity grammar, physics-pattern matching algorithm, current implementation gaps and F=ma/v² acceptance status are maintained in SD-05 §18 and Part 24 §28. This solution bank supplies notation vocabulary and design guidance; its examples are not evidence that the corresponding V1 behavior is implemented or qualified.

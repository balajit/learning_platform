# SD-05 — Mathematical Content Recognition

> **Working Solution Design — independent design revision 2026-12-05**
>
> Defines a bounded, evidence-driven recognizer for mathematical and scientific notation in extracted document content, including mathematical, physics and chemical equations. The design uses one compositional grammar whose productions can combine notation from multiple mathematical domains. Recognition reconstructs supported notation structure; it does not infer mathematical meaning or correctness.

## Design status

| Field | Value |
|---|---|
| Parent Problem Definition | PD-05 — Mathematical and Scientific Content Recognition |
| Group | Mathematical and Scientific Notation Reconstruction (PD-05–PD-09) |
| Status | Proposed; bounded Earley/SPPF is the selected parser architecture; grammar-role correction, implementation qualification and corpus validation remain open |
| Implementation | V1 public recognition path is migrated to the bounded Earley/SPPF prototype; current focused CI has three failures; grammar correctness and corpus qualification remain open |

## 1. Problem and design objective

PyMuPDF provides text, character, geometry, drawing and image observations. Those observations do not, by themselves, identify mathematical content or establish the structure of an expression.

The reader must identify mathematical/scientific notation regions—including expressions, quantities, physics equations, chemical formulae and chemical reactions—and reconstruct only the notation relationships supported by source evidence. It must not turn visual resemblance, proximity, natural-language context or a plausible mathematical interpretation into an asserted structure.

The proposed solution is a **bounded compositional notation recognizer**:

- One shared expression grammar represents the common structure of mathematical notation.
- Notation families contribute productions to that grammar; they are not independent recognizers or sequential processing tiers.
- Productions from different families may compose recursively in the same expression.
- Lexical identity, syntactic structure and mathematical interpretation remain separate.
- Competing parses and unresolved observations are preserved when the available evidence does not establish one structure.

Recognition means that an observed sequence is compatible with supported notation productions and source structure. It does not mean that the expression is mathematically valid, meaningful, dimensionally consistent or correct.

## 2. Evidence boundary and ownership

### 2.1 Inputs

The recognizer consumes source-preserving observations, not flattened page text:

- Character and span observations, including original Unicode, source references, extraction order, font context and coordinate frame.
- Text grouping, direction and reading-sequence observations.
- Explicit operator and delimiter tokens, retaining lexical alternatives where identity is uncertain.
- Neutral positional-attachment observations from SD-06, when available.
- Neutral geometry observations from SD-07 Phase 1 (measured primitives and spatial relations only; no mathematical-role labels).
- Geometry-seeded structural candidate hypotheses and their source-addressed component relations; these are candidates, not accepted notation roles.
- Framework-supplied structural markers, with their provenance and limitations retained.

Rawdict is the primary source for extracted character sequences. Dict/span observations provide grouping and typography context. Text trace is a targeted diagnostic source for character/glyph discrepancies, paint order and visibility; it is not assumed to correspond one-to-one with rawdict characters. Drawings and images remain separate graphical observations and are never fabricated into text characters.

### 2.2 Evidence production and joint interpretation

The dependency graph is acyclic at the level of evidence ownership, but notation interpretation is a joint syntax–geometry analysis, not a one-way sequence in which a completed text parse is later decorated with geometry.

Independent evidence producers:
- SD-06 preserves native typography flags, local writing-direction measurements, baseline hypotheses and neutral script/base-attachment candidates. It does not assign exponent, index, charge, isotope or atom-count meaning.
- SD-07 Phase 1 builds the page-wide source-observation map, neutral geometric primitives and candidate spatial relations. It may propose a horizontal separator, enclosure, arrow-like path, above/below relation or aligned group before any mathematical parse exists; it does not label these with mathematical roles.
- SD-05 supplies lexical alternatives, text-sequence grammar productions and provisional parse roots/role slots. It does not assume every expression component is a text token or that a complete linear parse is sufficient for a two-dimensional expression.

A bounded joint notation co-analysis consumes all three evidence sets. Keep the selected Earley/SPPF parser responsible for parsing ordered text-token streams and candidate text intervals; do not pretend a linear Earley chart is itself a two-dimensional graph parser. Geometry may seed candidate regions and operand-group intervals before a complete text parse exists. The joint solver requests bounded Earley parses for those geometry-proposed text groups, then binds the resulting parse roots to geometric separator/script/radical/matrix candidates through explicit grammar role slots and source-addressed component relations. Conversely, parse-root boundaries and grammar roles constrain which geometric candidates may claim those operands. The solver retains one shared source-addressed candidate graph and packed parse/structure alternatives, iterating deterministic constraint propagation and bounded global resolution until stable or explicitly bounded.

This is not a cyclic call chain between specialists. Evidence producers remain independent and immutable; the joint solver owns the exchange of hypotheses. Every candidate, constraint, rejection and iteration is versioned and traceable. A result from a later owner/layout stage is not fed back into this solver. If the solver reaches a limit, it preserves the current forest/graph and reports incomplete resolution rather than presenting a complete-looking expression.

SD-08 consumes the jointly resolved notation artifact and inserts it into the established owner sequence. SD-09 evaluates display placement and line relationships against that artifact plus page-layout evidence. Neither creates a second parser or changes notation source membership.

## 3. Recognition model

Recognition has three distinct layers.

### 3.1 Lexical identity

Convert source observations into token candidates while retaining the source atoms and alternatives. A token candidate contains:

- Token class and candidate spelling/identity.
- One or more source character/graphic references.
- Original source order and text.
- Explicit versus inferred boundary status.
- Relevant geometry and typography references.
- Lexical alternatives and the evidence supporting each.

Do not split arbitrary alphabetic strings into single-letter variables. For example, xy may be one identifier or a product of x and y; retain both only when the configured identifier rules and source evidence permit both. Do not treat Greek letters, italic text, digits or operator-like glyphs as conclusive mathematical evidence.

Lexical vocabulary and identifier conventions are explicit, versioned inputs. A vocabulary match is evidence of a possible token identity, not proof that the token is being used mathematically.

### 3.2 Syntactic structure

Parse token candidates using the shared recursive grammar, while exposing provisional role slots and operand boundaries to the joint syntax–geometry solver. Spatial productions may consume source-addressed geometric candidate components in addition to text-token edges. A text-only parse is not a completed two-dimensional expression when the production requires a bar, radical, script, delimiter, matrix boundary or other spatial component. Geometry may seed a candidate parse before a complete text parse exists. The grammar describes notation relationships, not domain-specific mathematical meaning.

A compact grammar outline is:

\`\`\`text
MathematicalContent
    := Expression
     | Relation
     | RelationChain
     | Quantity
     | Definition
     | Constraint
     | System
     | StructuredNotation

Expression
    := Primary
     | UnaryExpression
     | BinaryExpression
     | NaryExpression
     | FunctionApplication
     | OperatorApplication
     | GroupedExpression
     | IndexedExpression
     | DecoratedExpression

Primary
    := Identifier
     | Number
     | Symbol
     | GroupedExpression
     | ArrayExpression
     | BoundedOperator
\`\`\`

The grammar is extended through productions for notation families in Section 4. Every production identifies its required token/structure pattern, operand positions, delimiters, permitted omissions, and evidence requirements. Productions must not rely on prose meaning or inferred physical concepts.

### 3.3 Mathematical interpretation

Semantic interpretation is not an SD-05 responsibility. The recognizer does not decide that an identifier represents mass, a vector is a velocity, a derivative is physically meaningful, a matrix is invertible, or an equation is true. It does not evaluate expressions or validate mathematical laws.

A syntactically recognized ∇·F is a gradient/divergence-family notation pattern according to the configured grammar. It is not a conclusion about what F represents or whether the operation is valid in context.

## 4. Compositional notation families

The following are grammar extensions within one parser. They are not separate recognizers. Each family must define its productions and lexical requirements; expressions may nest and combine productions from any supported family.

| Family | Representative productions and structural requirements |
|---|---|
| Arithmetic and algebra | Unary/binary/n-ary operations, explicit and constrained implicit multiplication, division, powers, relations, grouped expressions |
| Physics-style notation patterns | Explicitly configured syntax-pattern alternatives over quantities/units, vector/tensor notation, derivatives/operators, relations and uncertainty; retain generic algebra alongside any physics-style pattern and never assign physical meaning |
| Trigonometric and functions | Function application, named function operators, function composition, function powers and argument grouping; preserve distinctions such as sin² x, sin(x²) and (sin x)² |
| Calculus | Derivative operators and applications, partial derivatives, derivative ratios, integrals, bounded operators, integrands and differential terms |
| Limits, sums, products and sequences | Operator identity, lower/upper bounds, index, body, separators and ellipsis; do not infer a sequence from an arbitrary list of values |
| Vector and vector calculus | Vector decoration, gradient, divergence, curl, Laplacian, dot/cross products and nested operator applications |
| Matrices, arrays and systems | Rows, columns, entries, delimiters, separators and system membership; each entry is recursively parsed by the shared grammar |
| Quantities and units | Numeric/measured value plus a configured unit expression; unit products, quotients and powers; uncertainty/tolerance attachment; recognition does not establish dimensional validity |
| Chemical formulae and reactions | Case-sensitive element-symbol candidates from one authoritative periodic-table registry; ordered formula sequences, nested formula groups and multipliers, atom-count scripts, isotope/charge attachment, species coefficients, separators, reaction/equilibrium arrows, phase markers and geometry-attached reaction conditions; recognition does not establish chemical validity |
| Sets, logic and geometry notation | Membership, set construction, quantifiers, logical operators, implication, angle/segment/parallel/perpendicular and related explicitly configured notation |

The list is extensible. Adding a family adds productions and tests; it must not introduce a parallel top-level classifier or prevent that family's notation from composing with existing productions.

Chemical symbol tokenization uses one versioned, case-sensitive periodic-table registry. Do not normalize case, split arbitrary strings to force element matches, or treat a vocabulary match as proof of a chemical formula. A whole source token may produce element-symbol subspan candidates only when its complete text has a valid case-sensitive segmentation; retain the whole-token identifier/prose alternatives. Every element subspan must preserve its half-open character interval and lineage to the original source token. Where ordinary text and element-symbol tokenization are both supported by the source (for example, a capitalized word that is also an element symbol), retain the lexical alternatives; without discriminating structural evidence, the result remains `AMBIGUOUS` or `PATTERN_ONLY`. Physics-style notation is likewise a configured notation-family pattern, not a conclusion about physical meaning. An expression such as `F=ma` may be recognized as a mathematical relation, but its physical interpretation cannot be established from those symbols alone.

### 4.1 Adjacency and implicit operations

Adjacency is first recorded as an observation. It is not automatically multiplication or function application.

For adjacent token candidates, retain:

- Left and right token references.
- Source order and intervening source atoms.
- Explicit whitespace and delimiter boundaries.
- Gap measured in the local writing-direction frame.
- Baseline and vertical-displacement observations.
- Any SD-06 positional attachment or SD-07 structural relationship.
- Whether the adjacency is explicit in source notation or inferred by a grammar production.

The grammar may propose constrained alternatives, for example:

- Number followed by an identifier: implicit multiplication candidate.
- Number followed by a recognized function application: multiplication candidate.
- Function name followed by an argument: function-application candidate.
- Identifier followed by a parenthesized expression: function application or multiplication by a grouped expression, where both are licensed.
- Closing group followed by an identifier or group: implicit multiplication candidate.
- Number followed by a recognized unit: quantity candidate.
- Configured element-symbol sequences with supported subscript/charge/isotope structure: chemical-formula candidate.
- Formula/species candidates separated by configured separators and joined by a recognized reaction/equilibrium arrow: chemical-reaction candidate.
- Conditions or catalysts positioned above/below a reaction arrow: candidate reaction annotations, only when geometry establishes the attachment.
- Base with an established raised/lowered attachment: decorated or indexed expression candidate.

These are grammar alternatives, not unconditional rules. In particular:

- 3 sin x may parse as multiplication of 3 by sin(x).
- sin x may parse as function application under the configured function notation.
- f(x) may be function application; a(x+1) may have more than one licensed parse.
- xy must not be split merely because multiplication is mathematically plausible.
- A number and unit may form a quantity, but the recognizer must retain the surrounding source structure rather than declaring every such occurrence mathematical.

### 4.2 Precedence and convention profiles

Precedence and associativity are explicit, versioned notation-convention inputs. They must not be hidden in implementation order.

The profile must define the treatment of relations, addition/subtraction, explicit and implicit multiplication/division, unary operators, powers, function application and grouping. It must include documented convention cases such as:

- -x²
- sin² x
- a/b/c
- a/bc
- a=b=c

Where a convention profile does not settle a case, preserve alternative parses. Do not select a parse because it appears more mathematically plausible.

## 5. Parsing algorithm

Use the selected bounded Earley parser over the lexical-token lattice with an SPPF, as specified in Part 30. The SPPF preserves competing lexical and syntactic derivations; fully expanded AST trees are bounded derived projections. GLR may be reconsidered only if measured production evidence justifies an optimization. A Pratt helper may be used inside a production whose lexical identity and precedence are already settled, but it is not the grammar engine.

### 5.1 Input record

Each parser input atom/token candidate must retain:

- Stable source reference(s) and original content.
- Candidate lexical identities.
- Source order and structural boundaries.
- Geometry/typography evidence references.
- Explicit or inferred status.
- Upstream observation producer and version.
- Any unresolved or conflicting evidence.

### 5.2 Processing

1. **Establish bounded input regions.** Use existing source grouping and hard structural boundaries. Do not merge across page, column, block or other established boundaries merely to complete a parse.
2. **Tokenize with alternatives.** Generate configured token candidates while retaining original atoms. Do not arbitrarily segment identifiers.
3. **Seed grammar recognition.** Start from configured mathematical token/production patterns and explicit framework markers. A seed opens a parse attempt; it does not establish that the region is mathematical.
4. **Expand productions.** Match productions over compatible token intervals. Check required operands, delimiters, attachment evidence and structural constraints.
5. **Compose recursively.** Permit a production's operands to contain any other supported expression production, including productions from different notation families.
6. **Retain competing parses.** The SPPF is the authoritative representation of grammar alternatives. Emit root references (root node, exact source boundaries, token coverage and complete/partial disposition) directly from the forest without expanding every child-derivation Cartesian product. Keep common substructures packed. A fully expanded AST is a bounded derived projection, not the source of truth for which roots the grammar recognized.
7. **Apply source constraints.** Reject only parses that contradict hard source boundaries or required structural evidence. Soft geometric or typographic observations may support or weaken a candidate but must not silently override source content.
8. **Adjudicate recognition status.** Classify the candidate according to the evidence states in Section 6. Do not collapse ambiguity to a single tree.
9. **Map to source intervals.** Map each parse node and candidate region back to original source atoms, characters, spans and graphic references.
10. **Emit complete accounting.** Emit recognized candidates, alternatives, unsupported portions and unassigned source atoms with reasons.

### 5.3 Resource bounds

The parser must have explicit and separately reported limits for input atoms/tokens per region, lexical edges, nesting depth, chart states/steps, packed alternatives per node, forest size, root candidates, AST projection work and projected alternatives. Do not reuse one limit for different units of work.

Root discovery and preservation must not require AST Cartesian-product expansion. The root-reference/forest result and the optional AST projection have separate completion outcomes. A projection limit must not erase a root already present in the forest or make it appear that the grammar did not recognize that root. If a bound is reached, include the exact limit name/value, affected source interval, completed work and unprocessed references. Never silently truncate alternatives and report a complete projection.

## 6. Evidence adjudication and outcomes

Do not use an opaque confidence score or an arbitrary weighted sum to decide mathematical content. Preserve typed evidence facts, each with its producer, source references and version.

Evidence categories include:

- Explicit source/framework structure.
- Lexical identity match.
- Supported grammar production match.
- Positional attachment evidence.
- Geometry-derived structural evidence.
- Source continuity and boundary evidence.
- Contradictory evidence.
- Missing, unsupported or unavailable evidence.

Keep three questions separate:

1. Does the token sequence match one or more supported grammar productions?
2. Is each proposed relationship supported by the source observations and required structural evidence?
3. Does the resulting evidence justify classifying this interval as a mathematical/scientific-notation candidate, and which configured notation family or families are evidenced?

Use explicit outcomes:

- EXPLICITLY_IDENTIFIED — source/framework explicitly identifies mathematical content and the marker's provenance is retained.
- STRUCTURALLY_RECOGNIZED — one or more supported grammar parses are established by the required source evidence.
- PATTERN_ONLY — a configured lexical/grammar pattern exists, but required structural evidence is insufficient.
- PARTIALLY_RECOGNIZED — only part of the interval can be parsed or a resource bound prevented completion.
- AMBIGUOUS — multiple supported parses or region boundaries remain.
- UNSUPPORTED — the observed notation is outside the configured grammar.
- INSUFFICIENT_EVIDENCE — observations do not justify a classification.

A recognized family label (for example, algebraic expression, physics-style notation pattern, chemical formula or chemical reaction) reports which configured productions matched; it does not assert real-world meaning or validity. Failure to match the configured grammar is not evidence that content is prose. Do not emit a definitive non-mathematical classification solely because no production matched. Preserve unresolved content for downstream handling.

## 7. Candidate-region boundaries and source preservation

A notation region is a revisable hypothesis over source observations, not necessarily one contiguous text interval or one visual line. It may be seeded by a grammar parse, a geometric primitive/relationship pattern, an explicit framework marker, or a combination. The joint solver expands, narrows, splits or merges candidate regions only when source-backed lexical, grammatical and geometric constraints support the change.

A region contains the complete source-supported notation unit. Membership may include text characters, glyph observations, numbers, operators, delimiters, script runs, paths, image-backed components, fraction separators, radical signs, matrix boundaries, vector accents, differential terms, units, phases, charges, isotope markers and spatially displaced conditions. Non-contiguous components remain linked by explicit source-addressed relationships; do not widen a text interval across unrelated prose to make them appear contiguous.

For each joint parse/structure alternative:
1. retain exact text-token and non-text observation references;
2. preserve original source order and geometry independently;
3. record candidate component/role assignments and the grammar production or geometric predicate that supports each;
4. compute the smallest text interval plus explicit non-contiguous component set that contains the alternative;
5. preserve punctuation, whitespace and intervening source observations unless a separate ownership rule assigns them;
6. retain competing alternatives when their boundaries or component membership differ.

A parse interval is not the complete notation boundary when geometry contributes a bar, accent, enclosure, image or displaced script. Conversely, a geometric envelope is not proof that everything inside it belongs to the expression.

**Accounting invariant:** every source observation remains in the immutable source inventory and receives its independent terminal disposition. A source atom may be referenced by nested parse/structure nodes without becoming multiply owned in the enclosing mixed-content sequence. Every candidate graph edge and parse/structure alternative also receives an explicit accepted, rejected, unresolved or unprocessed-at-limit disposition; candidate-edge counts are not substituted for source-atom accounting.

## 8. Linear, multi-line and two-dimensional notation

The recognizer handles a source-addressed observation graph with an ordered text-token lattice, not a flattened string alone.

- Linear notation uses source order, lexical alternatives and grammar productions.
- Multi-line and two-dimensional notation uses page-wide geometry candidates and explicit cross-line/component relationships. Line boundaries are evidence, not automatic parse boundaries.
- A fraction hypothesis may be seeded by a horizontal stroke with plausible content above and below before either operand is fully parsed. The grammar then determines whether those components can fill numerator and denominator roles; syntax can also constrain which geometric candidates are relevant.
- A radical, delimiter, matrix, large-operator limit, vector accent or chemical condition may be a non-text component. The joint solver links it to text operands only when both structural geometry and grammar role requirements are satisfied.
- Script attachment candidates are informed by source geometry and logical order; the grammar distinguishes exponent, index, charge, isotope and atom-count alternatives. Neither a native superscript flag nor a raised/lowered observation alone chooses the role.
- Competing structures remain in the packed joint forest. A complete linear parse may coexist with unresolved geometric structure; do not promote it to a complete two-dimensional expression when required components remain unresolved.
- If geometry is unavailable, preserve the best justified linear parse and mark the missing structural capability. If lexical identity is unavailable but geometric organization is visible, preserve the geometry-backed candidate and its unresolved symbol identity rather than discarding it.

The neutral SD-07 Phase 1 graph remains candidate-agnostic. Mathematical roles are assigned only in the joint syntax–geometry solver, never by the neutral geometry producer alone.

## 9. Mixed-domain composition example

## 9. Mixed-domain composition example

The grammar must support one expression containing notation from several families. For example:

\[
\vec F=-m\nabla U+q(\vec E+\vec v\times\vec B)
\]

A supported parse composes relation, vector-decorated identifiers, unary negation, implicit multiplication, gradient application, addition, grouping and cross product. SD-05 need not know what the symbols represent or whether the expression is physically valid.

A chemical reaction such as \(2H_2(g)+O_2(g)\rightarrow 2H_2O(l)\) composes formula tokens, atom-count subscripts, stoichiometric coefficients, species separators, phase markers and a reaction relation. The configured chemical grammar establishes these notation roles; it does not infer reaction mechanisms, balance correctness or chemical meaning beyond the recognized symbols.

Likewise:

\[
\vec r(t)=\begin{pmatrix}x(t)\\y(t)\\z(t)\end{pmatrix},
\qquad
\vec v(t)=\frac{d\vec r}{dt}
\]

composes function application, vector notation, relation, array structure and derivative notation. Matrix/array structure and vector decoration require their corresponding source evidence; the parser does not infer them from a flattened character sequence.

## 10. Required invariants

1. **Source preservation:** retain original text, character sequence and graphical observations; never rewrite source evidence.
2. **Provenance:** every token, production, parse and outcome traces to source observations and producer/version.
3. **Compositionality:** notation families compose recursively within one grammar, including mixed mathematical, physics and chemical notation.
4. **Region completeness:** every recognized region includes all source-supported components required by its matched productions, while excluding unsupported neighboring content.
5. **No semantic interpretation:** notation-family labels identify configured syntax patterns only; they do not establish physical meaning, chemical identity, reaction mechanism or scientific validity.
6. **No semantic guessing:** do not use natural-language understanding or mathematical plausibility to establish syntax.
7. **No forced ambiguity resolution:** retain all supported alternatives within configured bounds.
8. **Boundary integrity:** do not parse across established hard source boundaries.
9. **Evidence ownership:** consume upstream positional/geometry facts; do not recreate their responsibilities or create cyclic dependencies.
10. **No implicit geometry inference:** proximity alone never establishes a fraction, radical, vector or other graphical relationship.
11. **Bounded execution:** every configured resource limit has an explicit, observable outcome.
12. **Determinism:** identical source observations, grammar/profile versions and configuration produce identical outputs.
13. **Completeness accounting:** every source atom is represented as assigned, unresolved or unassigned with a reason.
14. **Recognition is not validation:** syntactic recognition does not establish mathematical correctness, meaning or dimensional consistency.

## 11. Validation

Validation must test grammar behavior, evidence requirements, ambiguity retention, source accounting and bounded execution—not merely whether familiar equations are recognized. Include chemical formula/reaction positives, ordinary-word and capitalization negatives, and physics-style patterns that are indistinguishable from generic algebra.

### 11.1 Compositional coverage

The suite must include expressions that combine multiple families, including:

- \(v^2=u^2+2as\)
- \(F=mg\sin\theta\)
- \(s=ut+\frac12at^2\)
- \(\int_0^t a(\tau)\,d\tau\)
- \(\vec F=q(\vec E+\vec v\times\vec B)\)
- \(\nabla\times(\nabla\times\vec A)\)
- Chemical formula and reaction cases: `H2O`, `NaCl`, `NH4+`, isotope notation, `2H2 + O2 -> 2H2O`, phase markers and reaction-arrow conditions.
- Ambiguity cases: capitalized ordinary words that match element symbols (for example `In` or `As`), malformed formula tokenization, and `F=ma` where physics meaning is not explicit in source evidence.
- \(\frac{d}{dt}(m\vec v)\)
- \(A\vec x=\vec b\)
- \(\det(A-\lambda I)=0\)
- \(\int_0^1\sin(x^2)\,dx\)
- \(\sum_{i=1}^{n}i^2\)
- \(\vec r(t)=\begin{pmatrix}x(t)\\y(t)\\z(t)\end{pmatrix}\)
- \(\nabla\cdot(\rho\vec v)=0\)

### 11.2 Adversarial and negative cases

Include:

- Ordinary prose containing italic letters, Greek characters, digits and operator-like punctuation.
- Identifiers that could be split into products, such as xy, without sufficient evidence to choose.
- Function application versus multiplication ambiguity, including f(x) and a(x+1).
- Precedence/associativity convention cases from Section 4.2.
- Quantities and units embedded in prose.
- Missing operands, unmatched delimiters, unknown operators and unsupported notation.
- Superscript/subscript candidates with unresolved base or role.
- Graphical marks with absent, conflicting or ambiguous structural evidence.
- Inline expressions with punctuation/whitespace boundary alternatives.
- Multi-line expressions whose relationship is not established.
- Resource-limit exhaustion at each configured bound.
- Identical input under repeated execution to verify deterministic output.

### 11.3 Assertions and measures

- Expected parse alternatives and required unresolved states are asserted, not just rendered strings.
- Every parse node and candidate interval has source provenance.
- Source-atom accounting has no loss or duplicate segment ownership.
- No parse crosses a hard structural boundary.
- No graphical relationship is asserted without the required upstream evidence.
- Unsupported grammar input is not silently classified as prose.
- Report recognition coverage, ambiguity rate, unsupported rate, partial rate and false-positive/false-negative examples separately. Aggregate accuracy alone is insufficient.
- Grammar, vocabulary, convention profile, parser implementation and source-observation versions are recorded with each result.

## 12. Output contract

Each emitted candidate includes:

- Ordered source interval and original source atom references.
- Candidate lexical identities and alternatives.
- Source-addressed parse-root references, including exact start/end boundaries, token coverage, complete/partial status and references to packed alternatives.
- The packed parse forest as the authoritative ambiguity representation.
- Zero or more bounded AST/LaTeX/MathML projections, with projection completion/limit status distinct from recognition and structural status.
- Actual renderer status/output reference only when an approved renderer is invoked; a non-empty LaTeX string is not a rendered artifact.
- Recognition outcome and typed supporting/contradicting/missing evidence.
- References to neutral positional observations, geometric primitives/relations, grammar-to-geometry constraints and global resolution decisions.
- Explicit unresolved/unassigned atoms and reasons.
- Grammar, vocabulary, convention-profile, parser and observation versions.
- Resource-limit state, if applicable.

The output is a source-addressed joint recognition/structure evidence artifact, not a normalized mathematical expression string and not a semantic physics/chemistry model. It preserves the packed grammar forest and geometric candidate graph together; AST/SLT projections are bounded derived views.

## 13. Remaining design decisions

1. **Parser implementation:** bounded Earley over the lexical-token lattice with an SPPF is selected by Part 30. Do not reopen parser selection without new measured evidence; GLR remains a measured optimization alternative, not an undecided architecture.
2. **Identifier conventions:** define configurable lexical rules without arbitrary alphabetic splitting.
3. **Precedence profiles:** define and version explicit precedence/associativity conventions, including the adversarial cases listed above.
4. **Grammar coverage:** establish an initial supported production set and add notation families incrementally without changing the compositional architecture.
5. **Alternative limits:** determine practical bounds through prototype measurements; reaching a bound must remain explicit.
6. **Joint co-analysis contract:** define the shared source-addressed candidate graph, grammar role slots, geometric candidate relations, constraint propagation, packed alternatives, deterministic solver bounds and explicit incomplete outcomes. SD-06/SD-07 remain independent evidence producers; neither is required to finalize mathematical structure before the joint solver runs.

The parser architecture is selected, but that decision does not establish that the current grammar or SPPF-to-public-result projection is correct. Grammar productions, resource limits and supported behavior require explicit evidence and implementation qualification.


## 14. Adversarial review — source fidelity, PyMuPDF behavior and learning use

This section closes the review findings for the current learning-material scope. The objective is to preserve what the source teaches, including notation and its relationship to explanatory prose. The recognizer is not a document-understanding or mathematical-reasoning engine.

### 14.1 Capture facts are not interchangeable

The input contract must retain the exact PyMuPDF capture mode and options that produced each observation. In particular:

- Capture Page.get_text("rawdict", sort=False) as the character-level TextPage hierarchy. Retain the accompanying dict span/line context from the same capture configuration. Do not treat a later sorted extraction as the original sequence.
- PyMuPDF's sort=True is a coordinate-based reordering option, not a guarantee of human reading order. For dict/rawdict, sorting is at block level; it must not replace the established reading-order evidence from PD-02/03.
- Record extraction flags, clipping/clip rectangle, page boxes, rotation and coordinate frame. Extraction flags affect whitespace and ligature handling. The default clip is the page's visible region; content outside that region is not evidence of absence. Do not silently compare captures made with different options.
- Preserve raw Unicode, glyph-related evidence and the original source atoms. PyMuPDF RAWDICT character records include c, origin, bbox and, in supported versions, synthetic; do not normalize, expand, case-fold or otherwise rewrite those observations in this recognizer.
- Treat get_texttrace() as a separate low-level diagnostic stream. Its span/character grouping and sequence are not one-to-one with RAWDICT; its character tuples do not provide ordinary generated spaces. Correlate it only through explicit source/geometry evidence, never by assuming equal indices or cardinality.

The selected repository fixtures include equations, physics notation, chemistry, quantities/units and reference tables. The English source descriptions are independent reading references, but the repository README explicitly identifies transcription gaps and says they are not yet fully adjudicated golden oracles. They are useful review examples, not strict expected output until checked against the PDFs.

### 14.2 Do not assume a native mathematical parser

PyMuPDF exposes text, geometry, drawing, image and diagnostic observations; it does not provide a general mathematical/scientific AST or a semantic equation recognizer. “Framework-supplied structure” in this design means only a separately verified upstream source/contract marker whose producer and evidence are named. It must not imply a PyMuPDF math-structure API. In the absence of such a verified marker, recognition starts from source observations and configured grammar productions.

A formula rendered as an image, vector glyphs with unknown identity, or a Type 3/custom glyph whose Unicode identity is unresolved must remain a source-backed unresolved/unsupported candidate. Do not invent tokens from a nearby caption or a plausible mathematical reading. Image interpretation/OCR and glyph identity belong to their separately scoped capabilities.

### 14.3 Preserve the teaching unit, not just a parse interval

A recognized notation region must retain its surrounding learning context. Examples include:

- The distinction between average and final velocity in a derivation, and the transition from a special case (starting from rest) to the general equation.
- Signs, vector decorations, units and direction in a worked force problem.
- Chemical formula subscripts, reaction arrows, phase markers and any attached conditions.
- Quantity/unit pairs and the relationship between an equation and the sentence that introduces or explains it.

The parse interval is not permission to detach an expression from its paragraph, question, worked example, table cell, caption or figure. SD-08/09 and the owning structural context preserve those relationships. Do not infer that a symbol's mathematical meaning is taught by its notation alone.

### 14.4 Minimal required/deferred boundary

**Required now:** preserve capture configuration and original atoms; retain lexical and parse alternatives; distinguish recognized, pattern-only, ambiguous, partial and unsupported notation; retain exact source mapping and surrounding-context references; make limit exhaustion explicit.

**Deferred:** mathematical evaluation, dimensional validation, chemical balancing, scientific fact checking, semantic variable resolution, image OCR/vision-based formula reconstruction, and broad automatic interpretation of arbitrary notation. Reconsider only when a concrete learning workflow requires one of these capabilities and its source evidence and expected behavior are defined.

### 14.5 Additional adversarial acceptance cases

Add these to the existing validation inventory:

- Same PDF captured with different ligature/whitespace flags or clip rectangles: capture configurations are distinguishable and source atoms are not silently merged.
- sort=False versus sort=True on multi-column or mixed-layout pages: neither is mislabeled as authoritative reading order.
- RAWDICT versus text-trace character cardinality, spaces and order differ: no index-based source mapping is fabricated.
- Superscript-flagged span used as a footnote, and raised text in prose: no mathematical role is asserted without a grammar production and source context.
- Image-only or custom-glyph equation: source image/glyph evidence is retained and recognition remains explicitly unresolved.
- Same notation inside a paragraph, worked example, table cell, caption and figure: the owning learning context is retained.
- A recognized equation whose source is visibly inconsistent or malformed: transcribe/recognize what is present; do not silently repair it.

### 14.6 PyMuPDF API references

- [Page.get_text and extraction options](https://pymupdf.readthedocs.io/en/latest/page.html)
- [TextPage / RAWDICT hierarchy and character fields](https://pymupdf.readthedocs.io/en/latest/textpage.html)
- [Text trace behavior and limitations](https://pymupdf.readthedocs.io/en/latest/functions.html)

These API references describe observation capabilities, not a guarantee that every PDF encodes its content in extractable text.

## Evidence-role clarification — coordinate and geometry inputs

SD-05 is the **mathematical-candidate and notation-grammar owner**, not the page-geometry reconstruction owner. It consumes source-preserving character/token observations and, where available, the neutral geometry output from SD-07 Phase 1. It must not run a second coordinate-normalization or spatial-grouping algorithm.

The evidence items have these roles at this boundary:

| Evidence | SD-05 role |
|---|---|
| Page transformation and page rotation | Consume the established coordinate-frame reference so source positions attached to tokens are comparable. PD-00 owns applying the transformation; SD-05 does not recalculate it. |
| Character bbox and origin | Retain as source-linked placement/baseline evidence for token mapping and later structural adjudication. Neither property identifies a mathematical token by itself. |
| Character sequence and text order | Primary source order for lexical tokenization, subject to the established reading-order owner. Preserve extraction order separately; do not treat paint order or coordinate sorting as reading order. |
| Span bbox | Retain the span's grouping/extent as typography and source-context evidence; do not substitute it for character-level membership. |
| Font name, size, flags, color, ascender and descender | Retain as typography context and diagnostic evidence. These properties may help explain glyph identity or distinguish observations, but none independently establishes mathematical notation or a token's role. |
| Line direction and writing mode | Interpret token progression and positional observations in the correct local writing frame. Use the established line metadata; do not assume horizontal left-to-right text. |
| Word and block coordinates | Use only as enclosing context and boundary evidence supplied by upstream grouping. They are not equation membership decisions. |
| Drawing bounds and paths | Consume only neutral SD-07 Phase 1 primitive/relationship facts as possible structural evidence. SD-05 must not label a path as a fraction bar, radical or other mathematical component. |
| Image bounding boxes | Retain as separate graphic-source references and evidence that content may be image-backed. A bbox does not reveal the image's mathematical content. |
| Text trace and sequence numbers | Use selectively to investigate glyph identity, paint order, visibility or extraction discrepancies. Do not align trace characters to RAWDICT by array index or use seqno as reading order. |

### Data dependency and decision boundary

The coordinate/evidence flow is:

1. PD-00 establishes the page coordinate frame from transformation and rotation.
2. Upstream text extraction supplies character identity, sequence and geometry with original source references.
3. SD-06 supplies neutral raised/lowered and base-attachment facts; SD-07 Phase 1 supplies neutral geometry facts.
4. SD-05 applies configured lexical and grammar productions to source tokens and retains candidate regions and parse alternatives.
5. SD-07 Phase 2 evaluates geometric membership and expression structure against those already-emitted SD-05 candidates.

This preserves the acyclic boundary: SD-05 may consume SD-07 Phase 1 facts, but it must not consume SD-07 Phase 2 conclusions from the same recognition pass. Geometry can support or qualify a grammar candidate; it cannot create a mathematical candidate from proximity, font styling, a drawing or an image bbox alone. If the evidence does not settle token identity, candidate extent or notation role, retain the applicable ambiguity or insufficient-evidence outcome.


## 14.7 Projection and rendering are separate outcomes — EQB-08

A LaTeX string is a serialization/projection, not proof that a renderer ran. A MathML string is a bounded projection, not proof of full MathML coverage. Keep these claims separate:

- recognition status: what source notation/grammar was established;
- structural status: what grammar/geometry relationships were accepted, partial, ambiguous or unresolved;
- LaTeX projection status and syntax-validation result;
- MathML projection status and XML/supported-subset validation result;
- actual renderer status, renderer/configuration version and output artifact reference;
- source-render fallback availability and source-crop reference.

The current legacy math-reconstruction code generates LaTeX with MathNode.to_latex, runs validate_latex_projection (a non-executing command/environment/braces allowlist), and emits a limited MathML subset. It does not invoke a math typesetting renderer in that path. Nevertheless, MathReconstructionResult currently sets rendering_status to rendered when a node and non-empty LaTeX string exist, and tests assert that value. This is a status-contract defect: projection availability is being reported as rendering success. The V1 EquationPayload is also only a string carrier (latex, mathml, plain_text, display and label); it is not a renderer result or the EQB-07 joint notation artifact.

Correct the contract before relying on the field:
- Treat validate_latex_projection as syntax/allowlist validation, not renderer validation.
- Treat validate_mathml_projection as XML well-formedness validation, not full MathML semantic or renderer validation.
- Rename or add explicit projection fields; retain legacy aliases only as deprecated compatibility fields. Do not break existing serialized consumers without a versioned transition.
- rendering_status may be rendered only after an actual renderer produces a non-empty output artifact with an artifact reference/digest and recorded renderer/configuration. Otherwise it is not_requested, unavailable or failed as applicable.
- renderer_version must identify an actual renderer. math-helper-v1 is a parser/projection implementation version; rename it to projection_generator_version and retain the old field only as a deprecated alias during a versioned transition.
- max_render_input currently limits serialized LaTeX string length; rename it to max_projection_input (or retain a deprecated alias) unless a real renderer consumes it.
- The existing renderer_validation field is LaTeX syntax/allowlist validation, and mathml_validation is XML well-formedness validation. Rename/add explicit latex_syntax_validation and mathml_xml_validation fields; do not call either renderer validation.
- Keep projection failure independent from recognition: a valid source-backed structure can remain recognized when LaTeX/MathML projection is unsupported. Keep renderer failure independent from source reconstruction.
- Unsupported AST subtrees must fail closed. The existing MathML projector returns None when a child is unsupported; preserve that behavior and test nested unsupported children. Never insert placeholders or silently omit children.
- The reviewer PDF/PNG service renders a text summary with a standard font; it is not a mathematical typesetting renderer. Render-pin tests compare LaTeX strings and are behavior locks, not visual ground truth.

No renderer is required merely to complete notation recognition or canonical structure. Add one only if an approved Stage 4_M presentation requirement names the renderer, output formats, version/configuration, security model and source-comparison oracle.

## 14.8 Independent semantic oracle and fixture authority — EQB-09

Expected notation truth must be authored independently of recognizer output. The source-oracle generator may produce source inventories, token/source ranges, construct candidates and P1/P2 correspondence; it must not invent semantic parses. A case with parse_status=not_produced and adjudication=pending_independent_review remains unqualified, not a negative recognition result.

Keep these records separate: source-generation specification and fixture/PDF hashes; P1/P2 capture and exact source-observation bindings; AI recommendations/self-adjudication, explicitly non-authoritative; project-owner findings, authoritative for the stated cases but not a substitute for case-level semantic adjudication; and independent qualified human semantic adjudication/final approval.

Every approved oracle case records fixture revision and source hashes, page/region, exact P2 locators, canonical owner path/type, ordered source atoms/tokens, lexical alternatives, production/rule versions, expected parse/structure alternatives, accepted/rejected/ambiguous/incomplete disposition, unresolved atoms, rationale/evidence references, reviewer qualification/identity/date and train/validation/held-out partition. Ambiguous or disputed cases require a second independent review; unresolved disagreement remains disputed.

The 44-case suite currently has 22 M0 controls, 16 additional generated equations and 6 imported-LaTeX cases. The 22 expected_results entries are draft proposals, not approved semantic truth. The 44-row F-01 CSV has blank adjudication fields. The AI self-adjudication packet covers 44 cases but does not grant production acceptance or human/domain approval. Do not populate human reviewer fields with AI output.

Preserve original fixture PDFs and expected_results v1.2. Apply any owner-requested visual correction in a new versioned fixture set with new PDF/source hashes and a reviewed expected-results revision. A fixture defect must not be counted as a recognizer defect until the corrected fixture still reproduces it.

## 15. Grammar terminal roles and production identity — 2026-12-17 (EQB-01)

### 15.1 Observed glyphs and grammatical roles are separate

A source token records the exact observed glyph/text, source interval, token identity and provenance. Its lexical analysis may expose more than one candidate role. A candidate role is not an assertion that the token has that role in the expression.

Arrow glyphs require particular care. Depending on the surrounding structure, an observed arrow may be a mathematical relation, function/mapping arrow, implication-like relation, chemical reaction/equilibrium arrow, or a vector/graphic direction mark. These roles must not be collapsed into one generic arrow category, nor should the same token be unconditionally expanded into every possible role.

The lexical layer may retain the roles that are genuinely licensed by the glyph and source evidence. The grammar then composes those candidates with their surrounding structures:

- A chemical reaction production requires a reaction-arrow candidate and a complete, source-supported chemical-species composition on both sides.
- A generic relation or mapping production remains available for mathematical relations and mappings.
- A vector direction/accent candidate requires its own positional/geometry evidence; a reaction or relation terminal is not a substitute.
- If both a chemical reaction and a mathematical mapping remain supported over the same source interval, retain both alternatives. Do not choose by plausibility or suppress one merely because the other is chemically or mathematically familiar.
- If the chemical interpretation lacks its required evidence, retain that chemistry candidate as pattern-only/partial/ambiguous/insufficient-evidence. A generic relation may still be emitted as an independently licensed mathematical interpretation, but it must not be used to promote the chemistry candidate.

In particular, a reaction arrow must not create a large family of generic binary-relation derivations when both sides already compose as supported chemical species. This is a grammar-role and composition constraint, not a reason to delete valid mathematical arrow interpretations.

### 15.2 Production inventory and identity

Before adding or changing productions, maintain an auditable inventory with these fields:

| Field | Required meaning |
|---|---|
| Left-hand side and right-hand side | Exact nonterminal/terminal sequence recognized |
| Family and profile | The notation family and convention profile contributed |
| Lexical roles | Candidate terminal roles accepted at each position |
| Evidence prerequisites | Required SD-06/SD-07 facts and their producer/version |
| Source/owner scope | Permitted source interval and content-owner boundaries |
| Completeness behavior | Complete, explicitly open/incomplete, malformed or unsupported behavior |
| Structural effect | The observable parent/child or relation structure created |
| Output disposition | Recognized, pattern-only, ambiguous, partial, unsupported or insufficient evidence |

A production ID is an identifier for a grammar rule, not semantic evidence and not a reason to retain a duplicate parse. Two productions with the same effective left/right structure, lexical roles, prerequisites and observable structural effect must be reconciled. Keep separate productions only when they represent a real difference in accepted syntax, evidence requirement, profile or output structure. Do not merge productions that encode genuinely distinct interpretations.

### 15.3 Required grammar tests

The grammar-role correction must be tested at the lexical lattice, packed forest and public-result boundaries.

| Case | Required result |
|---|---|
| `2H2 + O2 -> 2H2O` | Chemical species and reaction-arrow composition remain available; source spacing is preserved, not used as the sole participant rule. |
| `H2+O2→H2O` | Compact source separators are not silently absorbed into a single generic expression; chemistry composition is tested against explicit lexical boundaries. |
| `C → O` | Preserve chemical-reaction and mathematical-mapping alternatives if both are licensed by the configured source/evidence contract. |
| `x → y` or a configured function mapping | Generic mapping/relation interpretation remains available without requiring chemistry. |
| Reversible/equilibrium arrows | The observed glyph is preserved and only configured reaction/mapping roles are admitted. |
| Arrow-like drawing above a symbol | Remains a geometry candidate until SD-07 evidence establishes accent/direction membership. |
| Ordinary word or identifier resembling an element symbol | Do not force a chemical interpretation from the vocabulary hit alone. |
| Missing/invalid reaction side | Do not produce a complete chemical-reaction result. |
| Duplicate-equivalent productions | A regression inventory detects/reconciles equivalent rules without deleting distinct profiles or evidence-gated alternatives. |

For each case, assert the exact source token IDs and intervals, the expected lexical-role candidates, the raw SPPF production/child relationships, the public alternatives and any omitted/partial outcome. A test that only checks that a production ID appears in the raw forest is insufficient.

### 15.4 Current implementation disposition

The source currently admits supported reaction arrows as both generic relation and reaction-arrow terminals, and the grammar contains both generic relation and dedicated chemical-reaction productions. The latest focused CI run on the reviewed branch fails three tests, including two chemistry materialization failures. The per-production counts show substantial generic relation expansion during those chemistry parses, but they do not yet identify every point at which a required chemistry derivation is lost.

The next implementation must first isolate the earliest missing boundary—lexical role generation, Earley forest construction, root selection, materialization, structural filtering, deduplication or public-cap enforcement. Do not claim that terminal-role competition is the sole root cause until this trace is complete.


## 16. SPPF-first root preservation and bounded AST projection — 2026-12-17 (EQB-02)

### 16.1 Verified current defect

The current materializer recursively expands each packed child node to a tuple of AST options and enumerates the Cartesian product of those options. It stores the expanded combinations at intermediate nodes, then builds full trees. This work is performed before root-level filtering and public deduplication. The implementation therefore pays for combinations that may later be discarded. It does not deduplicate intermediate ParseNode options before taking the Cartesian product.

The current tree signature includes production ID and excludes node attributes, so structurally equivalent trees produced by different rule IDs can remain distinct while meaning-bearing attribute differences may be ignored. The public alternative cap is checked before the final strict-subset/maximal-span filter. The cap is counted per token-ID span, but any span reaching it sets the global public_alternative_limit flag. A partial root can therefore trigger limit_exceeded even though the final strict-subset filter later removes that partial alternative. That filter compares token-ID sets and can discard a smaller root without proving that it is merely a duplicate representation of the same expression. The materializer also converts the SPPF into PackedParseNode records without preserving the forest node's explicit start/end boundaries.

The Earley result already contains a complete root reference in root_node_id and a set of root-node IDs in root_node_ids. The latter includes partial Content spans and is ordered by the forest-node ordering (start, then end), so shorter roots precede the complete root. The current GrammarResult does not preserve those root IDs independently; it exposes root IDs only through successfully materialized ParseAlternative objects. The public materializer iterates root_node_ids rather than using root_node_id as the primary complete root. The candidate builder derives grammar production IDs and grammar-evidence token IDs from those materialized alternatives, while its candidate validation requires every serialized forest node to be covered by those evidence token IDs. A projection limit can therefore make the persisted forest/root evidence contract incomplete or internally inconsistent. This must be tested and corrected.

### 16.2 Target representation

Keep the existing SPPF as the authoritative grammar result. The minimum result contract must preserve:

- All packed forest nodes and their exact source start/end boundaries.
- The complete start-symbol root reference, when present.
- All other root-symbol references with their exact intervals and complete/partial disposition.
- Token IDs covered by each root reference, in source order.
- Packed production alternatives and their child-node references, family/profile metadata and evidence prerequisites.
- Earley/chart limit outcome independently from AST-projection limit outcome.
- Any unconsumed/unresolved source tokens and their reason.

The V1 candidate artifact must persist root references independently of the optional AST projection. Its grammar evidence and source-token accounting must be derived from the retained root references/forest, not solely from materialized ParseAlternative trees. Preserve ParseAlternative as a bounded compatibility/inspection projection only where a consumer needs a fully expanded tree. It must not be the only evidence that a parse root exists.

This is an in-development V1 contract correction. Part 30 records that no production V1 parser artifacts are persisted; update the in-development schema and its dependents together. Do not add legacy fallbacks or silently reinterpret previously serialized data.

### 16.3 Required algorithm

1. **Parse into the forest.** Run bounded Earley and retain the full SPPF, root IDs, chart diagnostics and exact limit state. The parser currently passes stop_after_full_span=True; this stops later start positions after a full-span root is found but does not remove shorter Content roots already present in the forest.
2. **Index roots without expansion.** Preserve result.root_node_id as the complete-root anchor when it covers the exact requested input interval. Partition every ID in result.root_node_ids by exact source interval: process all full-span Content roots first, not only the single root_node_id anchor, then process partial roots separately. The current implementation sorts these by start/end ascending and materializes them in that order; do not use this order for public selection. Within full-span roots, preserve domain-specific calculus/reaction roots alongside generic alternatives and record which root/production consumes the cap. Process partial roots only as separately marked partial evidence or as fallback when no complete root exists.
3. **Classify root alternatives from packed metadata.** Read root production, family, profile and evidence metadata from packed alternatives and their reachable forest nodes. Do not enumerate the Cartesian product of child alternatives to discover root existence.
4. **Deduplicate at the packed/structural level.** Use a canonical structural signature containing node kind, exact source interval, ordered source token IDs, child structure/references, family, profile and meaning-bearing attributes/evidence. Production IDs remain derivation provenance, not semantic identity. If two production IDs encode the same structural interpretation and prerequisites, retain one structural alternative with both derivation IDs as provenance. Keep alternatives separate when family, profile, evidence prerequisite, source coverage or structure differs.
5. **Select root spans explicitly.** A complete root is complete only when it covers the exact requested input interval. The public complete-parse result is projected from all root_node_ids whose intervals equal the requested input interval; result.root_node_id is the anchor, not a replacement for the other complete roots. Partial roots remain separately marked partial candidates and have separate projection accounting. A partial-span cap must not set the complete parse's limit_exceeded flag. Within complete roots, a generic wrapper must not starve a later domain-specific calculus/reaction structure. If no complete root exists, process partial roots in descending source coverage and report partial status. Do not globally delete every root whose token-ID set is a strict subset of another root; nested expressions belong in their parent tree, while independently useful partial candidates remain available with explicit status.
6. **Expose packed root references first.** Return root references and the forest before requesting AST materialization. Root discovery must not consume the AST-combination budget.
7. **Project ASTs on demand.** When a consumer needs a fully expanded tree, materialize only the selected root/structural alternative under a separate projection budget. Use deterministic fair scheduling across genuinely distinct root families/profiles, and stop as soon as the requested projection contract is met. Do not pre-expand every child option for every forest node.
8. **Apply public projection limits last.** First select complete versus partial roots, then structurally deduplicate and classify alternatives for each selected root, then apply the per-root public AST projection cap. A partial root's cap is reported separately and cannot set the complete root's limit status. A public cap is not an intermediate-node cap. A projection limit must report the omitted projection scope and preserve packed root references.
9. **Account independently.** Report chart work, forest nodes/packed alternatives, root candidates, structural deduplication, AST combinations, ASTs emitted, and projection omissions as separate measures. Keep parser-limit and projection-limit fields distinct.

No heuristic priority may silently choose one family/profile over another. If the budget cannot produce the requested AST projection, return the packed root and an explicit projection-limit outcome rather than a complete-looking partial tree.

### 16.4 Required regression and adversarial tests

- More than 64 child derivation combinations but one structurally distinct complete root: root preservation succeeds without a public-alternative limit.
- More than 64 genuinely distinct root interpretations over one span: packed roots remain complete; the AST projection reports its public cap explicitly.
- Equivalent structures under different production IDs: one structural alternative is emitted with all derivation provenance retained.
- Same tree shape with different family, convention profile or evidence prerequisite: alternatives remain distinct.
- Full-span integral with bounds, body and differential: all Content roots covering the complete requested interval are projected before partial roots; partial-root limits do not set the complete parse's limit flag.
- More than 64 alternatives on a partial root do not cause limit_exceeded for the complete root.
- More than 64 generic full-span alternatives do not silently starve a later domain-specific calculus root; the cap diagnostic identifies the exact root and production.
- Reordering root_node_ids does not change complete-root selection or public alternatives.
- Full-span chemical reaction with coefficients, atom-count attachments and phase marker: reaction root reference and packed component derivations survive independently of AST projection.
- A required chemistry/calculus alternative placed late in deterministic packed order: it is not starved merely because unrelated alternatives were eagerly expanded first.
- Full and partial roots with overlapping or nested token coverage: no valid partial root is dropped by set-subset filtering.
- Forest nodes containing tokens not represented in any AST projection: candidate serialization/validation still preserves those nodes and accounts for the source tokens.
- Chart limit, forest-size limit, nesting limit, materialization-work limit and public-projection limit each produce distinct diagnostics and deterministic replay.
- Repeated runs with identical source, grammar, profile and bounds produce byte-equivalent root references, packed forest and projected AST ordering.

### 16.5 Acceptance and current status

The integral failure and the two chemistry failures in CI run [50166184548](https://github.com/balajit/learning_platform/actions/runs/50166184548) remain open. The integral reaches the 64 public-alternative cap after 3,053 derivation combinations and records 588 truncation witnesses; the Earley chart limit is not reached. The first public candidate in the failure output is a differential_term_candidate; the current assertion output does not include its exact root interval, so the specific span/production that triggered the cap still needs instrumentation. The verified path is: result.root_node_id identifies one full-span root; result.root_node_ids contains all complete and partial Content roots sorted by start/end; the materializer iterates all root_node_ids; the cap is per token-ID span but the limit flag is global; a partial span can set that flag, and generic full-span alternatives can consume the shared full-span cap before a later calculus-specific root. The final subset filter runs afterward and does not clear the limit flag. The two chemistry cases separately reach the 20,000 intermediate-combination budget, with substantial generic relation production work; their missing phase/reaction structures still require a raw-forest-to-public trace. The current round-robin Cartesian-product implementation is not accepted as the final algorithm. No code correction or qualification is claimed by this design amendment.


## 17. Chemistry formula and reaction composition — 2026-12-17 (EQB-03)

### 17.1 Scope and module boundary

Do not create chemistry_helper.py or another chemistry parser. Pipeline V1 uses the shared SD-05 lexical-token lattice and compositional grammar. Chemistry contributes a versioned vocabulary and formula/reaction productions to that grammar; it does not run as a separate sequential parser.

The existing document/pipeline chemistry_profile.py is used by the legacy emitter after generic equation reconstruction. It is not the V1 chemistry recognizer and must not be imported into V1 as a shortcut. It may remain as a legacy consumer while its consumers and migration requirements are reviewed. If it remains in scope, it should consume the same neutral vocabulary data; it must not own a second element list or reaction-arrow list. Do not delete it in this design-only change.

### 17.2 Authoritative domain vocabulary

Use one immutable, versioned, data-only periodic-table registry for the 118 elements. The minimum record is atomic number and exact case-sensitive symbol; a canonical element name may be retained as display metadata. Do not add valence, oxidation-state, bonding or molecular-property data without a separately justified requirement. The registry is data, not a helper class or parser.

The same neutral vocabulary layer owns the configured reaction-arrow glyph set and candidate-role metadata. The legacy math symbol registry currently marks reaction-arrow candidates including →, ⇌, ⇄, ⇋, ↔, ⟷, ⟶ and ->; V1 currently hardcodes a smaller reaction-arrow set. Reconcile this mismatch through shared data, without making V1 depend on the legacy math parser. A glyph in the registry is only a candidate reaction-arrow role; the surrounding grammar still decides whether a reaction interpretation is licensed.

Every registry update is versioned and tested for:
- exactly one entry for each atomic number 1–118;
- unique, case-sensitive element symbols;
- no missing/duplicate symbols between consumers;
- exact reaction-arrow candidate set and explicit aliases;
- unchanged behavior for ordinary identifiers, relation arrows and vector/graphic arrows.

### 17.3 Source-addressed element candidates

An element-symbol candidate records:
- exact observed text and case;
- element registry identity;
- original source token ID;
- half-open character subspan within that token;
- source-order tuple and token-boundary interval;
- lexical role and evidence/version provenance.

For a token such as NaCl, the lexical lattice may expose Na and Cl as adjacent element-symbol subspans while retaining the complete NaCl identifier alternative. Both subspans retain the same original token lineage but distinct character intervals. Do not flatten them into one token ID and then lose the boundaries. The packed forest/candidate representation must preserve terminal-edge attributes, including lexical_subspan and source text, even when no AST projection is materialized.

Element vocabulary matching is necessary but not sufficient. A single element symbol or a sequence may also be an identifier, prose word or label. The chemistry formula production is accepted only when the complete source sequence and surrounding evidence satisfy the configured chemistry grammar. Never case-fold or repair a symbol.

### 17.4 Formula composition tree

A recognized formula is an ordered source-backed composition tree, not only a flat element-count dictionary.

The minimum structural model is:

- **FormulaSequence:** ordered formula units with exact source intervals.
- **ElementUnit:** one registry element symbol, optional atom-count attachment and source subspan.
- **FormulaGroup:** matched parentheses or brackets containing a nested FormulaSequence, with an optional group multiplier attached to the closing delimiter.
- **IsotopeAttachment:** mass/atomic-number notation attached to the correct element/group scope.
- **ChargeAttachment:** charge magnitude/sign attached to its evidenced element, group or complete species scope.
- **ChemicalFormula:** the sequence plus source-backed isotope/charge annotations.
- **ChemicalSpecies:** a formula plus an optional leading stoichiometric coefficient and phase marker.

Atom counts aggregated by element are a derived view for optional balance validation; they do not replace the ordered formula tree. A chemical formula tree does not establish molecular bonds, connectivity, valence or chemical identity.

Keep these numeric roles distinct:
- element atom count after an element;
- group multiplier after a closing group;
- leading stoichiometric coefficient before a complete species.

A number may not be assigned to one of these roles merely because it is adjacent. Script/base attachment and source position must support the role. A leading coefficient belongs to a complete species.

### 17.5 Deterministic composition algorithm

1. **Create lexical candidates.** Preserve the whole source token and create exact element-symbol subspan edges only for a complete case-sensitive segmentation in the registry. Retain identifier/prose alternatives.
2. **Parse formula units.** Consume adjacent element-symbol candidates and explicit formula delimiters in source order only when source intervals are contiguous or an explicitly qualified chemistry-formatting rule supports the adjacency. Never bridge ordinary prose whitespace. A formula unit is an element or a nested group.
3. **Build groups with a stack.** On an opening parenthesis/bracket, push a group frame. On its matching close, require a non-empty child sequence, close the frame, and attach any supported group multiplier to that group. Reject empty, mismatched or unclosed groups; do not silently repair them.
4. **Attach atom counts.** Attach a subscript count to its exact element base only when SD-06 establishes the script/base relationship or a separately qualified explicit textual convention applies. Keep unpositioned digits as unresolved/ambiguous candidates.
5. **Attach isotope and charge.** Preserve the exact superscript/subscript/charge token and its base scope. Do not infer isotope mass, atomic number or charge from a nearby number/sign without the required attachment evidence. Baseline ASCII charge forms and superscript Unicode forms are distinct lexical patterns; a plus sign between species is not a charge.
6. **Compose the species.** A leading stoichiometric coefficient attaches to the complete formula sequence. A phase marker attaches to the complete species only when the configured phase syntax is complete.
7. **Compose reaction sides.** A reaction side is an ordered sequence of complete chemical species separated by a configured participant-separator role. The plus glyph may also be mathematical addition or an ionic charge; classify it from the complete neighboring species and attachment evidence, not whitespace.
8. **Compose the reaction.** A reaction requires a configured reaction-arrow candidate and supported reaction-side compositions on both sides. Preserve arrow identity, participants, coefficients, phases and source order. Conditions/catalysts attach to the arrow only when SD-07 geometry/ownership evidence establishes that relationship.
9. **Validate separately.** Optional atom/charge balance is a separate validation result. Never balance, correct or rewrite the source reaction.

### 17.6 Legacy implementation boundary and verified gaps

The existing chemistry_profile.py is useful legacy code: its formula parser handles case-sensitive elements, nested parentheses/brackets, multipliers, isotopes, charges, hydrates and phases; its reaction parser recognizes coefficients, reaction arrows, conditions/catalysts and separate balance reporting. It returns aggregated element counts and hydrate source strings rather than a source-addressed formula tree. Its participant splitter uses whitespace around plus signs, and it passes the same reaction-level source-reference tuple to each participant. Those are legacy limitations, not a V1 implementation contract.

The current V1 Earley grammar recognizes element symbols/sequences, atom-count/script-charge/isotope/phase/coefficient candidates, reaction sides and reaction arrows. It does not yet contain ChemicalFormula productions for nested formula groups. The Earley terminal projection and private precedence-parser branch in notation_grammar.py hardcode different reaction-arrow sets, both differing from the legacy shared registry. V1 has no production for geometry-attached reaction conditions/catalysts. Its reaction-side separator currently reuses the generic additive terminal. Hydrate components and baseline ASCII charge forms are supported by the legacy parser but are not in the approved M2-02 CHEM-01 oracle matrix; defer them until a V1 source corpus or owner-approved parity requirement demonstrates the need.

### 17.7 Required tests and acceptance

Positive cases:
- Co versus CO, NaCl segmentation, H₂O and single-element formula candidates.
- Ca(OH)₂ and nested groups with group multipliers.
- NH₄⁺, SO₄²⁻ and isotope forms with exact attachment scope.
- 2H₂ + O₂ → 2H₂O with coefficients, participant separators and phases.
- Compact H2+O2→H2O with the same reaction-side composition as the spaced form.
- Every configured reaction-arrow candidate glyph, with mapping/relation alternatives preserved where independently licensed.
- Geometry-supported arrow conditions/catalysts.

Negative and ambiguous controls:
- In/As/He and other element-like prose/identifiers.
- Co/CO capitalization differences.
- Empty/unclosed/mismatched formula groups and zero/out-of-range multipliers.
- Unpositioned digits, ambiguous plus signs, standalone dot/period punctuation and dot-product notation.
- Missing/extra reaction participants, missing arrows and arrows with non-chemical sides.
- Diagram arrows or nearby annotations without an established reaction attachment.
- Source tokens split into element subspans but not fully covered by an accepted formula.

Every assertion checks exact source token IDs, half-open character subspans, formula-tree hierarchy, group/count/charge/isotope/phase attachment, reaction-side membership, arrow identity and unresolved/partial dispositions. Add independently adjudicated source-PDF examples; synthetic token tests alone do not qualify chemistry recognition.

**Acceptance:** one authoritative periodic-table and reaction-arrow vocabulary; source-addressed formula trees with nested groups; explicit distinction between atom counts, group multipliers and species coefficients; reaction composition independent of whitespace; no chemistry_helper or parallel parser; no chemical semantic inference; and exact preservation of ambiguity and source evidence.

**Deferred:** hydrate-component grammar and baseline ASCII charge forms. The legacy parser supports them, but the current M2-02 family matrix does not require them. Reconsider only when an independently adjudicated V1 source example or an owner-approved legacy-parity requirement demonstrates the need; until then preserve such source as unsupported/ambiguous rather than inventing a V1 interpretation.


## 18. Physics-style patterns and quantity/unit composition — 2026-12-17 (EQB-04)

### 18.1 Scope boundary

Physics-style recognition is a syntax-pattern label in the existing notation candidate model. It is not a physics semantic model and does not establish that an equation describes a physical law, that a variable has a physical meaning, or that the equation is scientifically correct.

Do not create PhysicsEquation, PhysicsHelper or a separate physics parser. Keep generic mathematical alternatives. A physics-style pattern is an additional candidate only when an explicit configured syntax pattern matches and its evidence prerequisites are met. It must never replace or suppress the generic algebra interpretation.

The legacy MathReconstructionResult.physics_profile is descriptive metadata only. Its domain_classification remains unknown_scientific_expression. Preserve its existing serialized contract until a separately approved compatibility change; do not use the profile flags as a physical-domain classifier.

### 18.2 Verified current implementation and gaps

- The legacy MathSymbolSpec registry has 21 unit symbols. math_reconstruction.py separately hardcodes the same 21 symbols in _PHYSICS_UNITS.
- V1 notation_candidates.py has a separate finite 44-symbol _V1_UNIT_SYMBOLS set and UNIT_VOCABULARY_VERSION = 1.2. The version is embedded in lexical rule IDs, but the vocabulary data itself is not shared with the legacy registry.
- The V1 set does not include °C, although the approved QTY-01 oracle example includes 20 °C. The lexicalizer emits unit_candidate only in its all-letter token branch; a token containing the degree sign is not admitted as a unit candidate, and split degree/C tokens are not composed into one unit symbol.
- V1 has Quantity := number UnitExpression and UnitExpression productions for unit atoms, products, quotients, powers and juxtaposition. It has no measured-value/uncertainty production for forms such as 1.2 ± 0.1 m. The legacy physics profile's uncertainty flag merely detects any plus-minus token; it does not establish attachment to a measured value.
- V1 unit-power syntax currently uses an explicit power operator and number. Superscript powers require the applicable SD-06/M3 attachment evidence; do not infer them from vertical proximity.
- The V1 physics_style.composition production wraps Relation. The candidate builder retains it when any descendant family is quantities_units, vector_calculus or calculus. This is a coarse family gate, not an explicit catalog of physics-style syntax patterns; a calculus relation alone may be promoted.
- The M2-02 PHY-01 matrix lists F=ma as potentially both generic algebra and a physics-style pattern. The current test test_physics_style_pattern_is_only_a_configured_syntax_alternative explicitly expects F=ma to remain generic-only. This is an unresolved matrix/test acceptance ambiguity, not permission to change either side.
- Legacy PhysicsExpressionProfile sets unit_bearing when a token from its 21-symbol set follows a token containing a digit; uncertainty when any plus-minus token is present; and equation_group to "relation" whenever any relation node exists. Vector/tensor flags are syntactic hints. These fields are not semantic physics findings.
- At source-identical code revision `64132a969cd2ae0c885cd4cd23f672409c7ba2fc` (the eight later commits through `55e65447` changed documentation only), the latest completed focused M2 workflow [50195847000](https://github.com/balajit/learning_platform/actions/runs/50195847000) completed with 3 failed, 86 passed and 1 warning. The failures are the integral public-alternative cap and two chemistry materialization/reaction cases; no physics/quantity test failed in that run. This is not physics/quantity qualification.
- `test_physics_style_pattern_is_only_a_configured_syntax_alternative` verifies a quantity-bearing relation (`v = 12 m/s`) retains both a physics-pattern candidate and generic relation, and that `F=ma` remains generic-only. It does not test `°C`, measured-value uncertainty attachment, a calculus-only negative control, or the `v²=u²+2as` pattern. The legacy `test_math_contracts` uncertainty assertion checks the glyph-presence hint only, not measured-value attachment.

### 18.3 Authoritative unit vocabulary

Use one neutral, versioned, data-only unit-symbol registry. It must support explicit consumer profiles so the existing legacy 21-symbol behavior can be preserved while V1 uses its larger finite 44-symbol vocabulary. Do not broaden legacy recognition accidentally by making every V1 entry active in the legacy parser.

The registry contains exact unit symbols and configured aliases only. It does not contain dimensions, conversion factors, physical laws or a complete SI promise. Prefix forms are explicit registered symbols; do not generate arbitrary prefix combinations. Keep this registry data-only and independent of the legacy `math_helper.py` parser module: V1 must not import the legacy parser merely to obtain unit data. Consumer profiles preserve the current 21-symbol legacy vocabulary and the finite 44-symbol V1 vocabulary without silently widening either consumer.

The V1 unit vocabulary version remains part of lexical alternative rule identity (currently v1-unit-vocabulary-1.2). When the admitted symbol set changes, increment that version and retain the version in emitted lexical evidence.

Add °C as a configured V1 compound unit symbol because it is an explicit QTY-01 example. Lexicalization must recognize it whether it arrives as one source token or as contiguous degree-sign and C observations. In the split case, create a source-addressed multi-token candidate only across contiguous source intervals and preserve the separate degree-symbol, C-unit and identifier alternatives. Do not add °F or other temperature symbols without an admitted source example.

Unit symbols remain lexical candidates, not forced identities. Preserve variable/unit alternatives for symbols such as m, s, A and C. Unit expression composition supports configured products, quotients and powers; no dimensional analysis, unit conversion or physical validity checking is performed.

### 18.4 Quantity and uncertainty composition

The target quantity structure is:

- MeasuredValue: a number, or a supported number-plus/minus-tolerance form.
- UnitExpression: one configured unit symbol or a supported product, quotient, juxtaposition or power of unit symbols.
- Quantity: a MeasuredValue followed by a UnitExpression, with exact source intervals and attachment evidence.

For 1.2 ± 0.1 m, the unit applies to the measured value and its tolerance as one quantity candidate. Preserve the generic arithmetic interpretation of plus-minus as a competing alternative. Do not treat any plus-minus glyph anywhere in an expression as proof of measurement uncertainty.

The current Quantity := number UnitExpression production remains useful for simple values. Add a measured-value/uncertainty production without weakening the generic expression grammar. Scripted unit powers require SD-06/M3 attachment; explicit caret powers can be handled by the linear grammar.

### 18.5 Physics-style pattern catalog

Replace the broad "relation plus any one family" gate with explicit configured pattern rules. The initial catalog should cover only admitted M2-02 shapes:

1. Quantity relation: a relation containing a complete Quantity candidate with configured unit expression.
2. Vector/tensor relation: a relation containing explicit vector/tensor notation; decoration/base attachment remains subject to SD-06/M3.
3. Differential/operator relation: a configured derivative/operator composition with the relation and required quantity/vector context. A calculus family label alone is not sufficient.
4. Uncertainty relation: a relation containing a MeasuredValue with a supported tolerance attached to its unit-bearing quantity.
5. Algebraic physics-style templates such as F=ma or v²=u²+2as only after the PHY-01 matrix/test acceptance ambiguity is adjudicated and exact syntactic templates plus negative controls are approved.

Pattern evaluation is a structural match, not a descendant-family heuristic:

1. Start from a complete source-covered `Relation` candidate.
2. Match the relation's operand structure against a configured pattern's required child roles. A unit, calculus or vector family anywhere below the relation is not sufficient by itself.
3. Check every declared lexical and SD-06/SD-07 prerequisite. A missing prerequisite prevents that pattern from being emitted; it does not invalidate the generic relation.
4. Emit a separate `physics_style_pattern` candidate with the matched pattern ID, exact source interval/token references and prerequisite evidence. Never rewrite, replace or suppress the generic relation/algebra candidate.
5. If no configured pattern matches, retain the generic relation and do not label it physics-style. In particular, a calculus-only relation is a negative control.

Every pattern emits a physics_style_pattern candidate alongside the ordinary relation/algebra candidate. It records the matched pattern ID and source evidence. It does not infer variable roles, physical dimensions, laws, forces, motion, fields or correctness.

### 18.6 Legacy profile interpretation

Keep PhysicsExpressionProfile as legacy descriptive evidence. Interpret:
- unit_bearing as an observed unit-token-near-number hint, not a parsed Quantity;
- uncertainty as an observed uncertainty glyph, not an attached measurement tolerance;
- equation_group as an observed relation node, not a physics-specific group;
- vector_hint/tensor_hint as notation hints, not physical vector/tensor semantics.

The legacy profile should consume the shared unit vocabulary's legacy projection instead of a duplicate _PHYSICS_UNITS set. Its flags must not set domain_classification or be used to select a physics-style candidate.

### 18.7 Required tests and acceptance

- All 21 legacy unit symbols and the 44 current V1 unit symbols reconcile to one registry with explicit legacy/V1 availability; tests prove the exact sets and prevent profile leakage.
- °C is recognized as a unit candidate from both one-token and contiguous split-token source observations; identifier and degree-symbol alternatives remain. A split candidate is allowed only across contiguous source intervals and preserves both original token identities.
- 12 m/s, 5 kg·m/s, 9.8 m/s², 20 °C and 1.2 ± 0.1 m retain the expected quantity/unit structure and exact source intervals.
- Explicit caret powers parse linearly; superscript powers remain gated by SD-06/M3.
- m/s/A/C as identifiers versus units preserve alternatives.
- Unit products, quotients and powers do not trigger dimensional analysis or conversion.
- Physics-style patterns coexist with generic algebra; the generic relation is always retained even when a pattern matches.
- A calculus-only relation does not become physics-style merely because it has the calculus family label; include explicit calculus-only, unrelated-plus-minus and prose negative controls.
- Pattern matching requires complete source coverage and the exact operand roles/prerequisites declared by the pattern; a family label anywhere in the parse tree is insufficient.
- F=ma and v²=u²+2as remain open until the PHY-01 matrix/test acceptance is adjudicated. Until then, generic algebra is required and no physics-pattern acceptance is claimed for either template.
- Legacy PhysicsExpressionProfile tests cover false-positive controls for a variable named m after a number, unrelated plus-minus notation, and ordinary relations. Its flags never change domain_classification.

**Acceptance:** one versioned unit vocabulary with explicit legacy/V1 projections; correct source-addressed Quantity and uncertainty composition; exact °C support; explicit physics-style syntax patterns; generic algebra retained; and no physical semantic model or dimensional inference.


## 19. Calculus composition and complete-root projection — 2026-12-17 (EQB-05)

### 19.1 Verified calculus grammar

The current Earley grammar includes:
- Content -> CalculusExpression for a calculus expression;
- Content -> DifferentialTerm for a standalone differential term;
- Content -> LargeOperatorApplication and Expression -> LargeOperatorApplication for generic large-operator interpretations;
- CalculusExpression -> integral + lower marker + Expression + upper marker + Expression + DifferentialTerm for a bounded integral;
- CalculusExpression -> integral + Expression + differential for an unbounded form;
- DifferentialTerm -> Expression + DifferentialAtom.

The bounded-integral production is flat: lower and upper bounds are Expression children, while the integrand and differential are combined inside a DifferentialTerm child. There are no explicit IntegralBounds, IntegralBody or DifferentialAttachment nodes. A standalone DifferentialTerm is valid for a source region that consists only of a differential term, but inside a full integral it is a partial Content root, not the complete equation.

The grammar also contains exact duplicate derivative productions:
- sd05.calculus.derivative_ratio.identifier.v1 and sd05.calculus.derivative_ratio.identifier.v2;
- sd05.calculus.derivative_ratio.expanded.v1 and sd05.calculus.derivative_ratio.expanded.v3.

Each pair has the same left/right sides, node kind, family, profile and attributes. These are confirmed duplicate definitions. Consolidate only after preserving any required historical production-ID provenance. Do not remove other overlapping productions merely because their surface strings look similar.

### 19.2 Verified full-span root-selection defect

The parser is called with stop_after_full_span=True. EarleyParseResult exposes root_node_id for the complete start-symbol root and root_node_ids for all start-symbol roots, including shorter Content spans. Forest nodes are ordered by start/end, so shorter roots precede the full-span root.

materialize_sd05_earley_result() ignores root_node_id and loops over root_node_ids. It applies max_alternatives per token-ID span and sets one global public_alternative_limit flag when any span reaches the cap. It then removes strict-subset token-ID alternatives only after the cap has been applied.

The latest integral failure confirms a root/projection accounting defect: the first reported alternative is a differential_term_candidate, but the assertion output does not print its exact root interval. The materializer combines complete and partial Content roots; any span can set the global 64-alternative limit flag, and generic full-span alternatives can consume the shared full-span cap before a later calculus-specific root. The complete-span root set must be selected and projected first, with partial roots having separate status and limit accounting.

### 19.3 Target calculus structure

Represent an integral as explicit linked components:

- IntegralOperator: exact source operator token and identity.
- IntegralBounds: optional lower and upper bound components, each with exact attachment evidence and source interval.
- IntegralBody: the integrand expression, separate from the differential.
- DifferentialAttachment: differential symbol and variable/variable expression, with exact source interval and lexical alternatives.
- IntegralApplication: parent structure linking operator, bounds, body and differential attachment.

For an indefinite integral, bounds are absent; for a definite integral, both bounds are required unless the source explicitly supports an incomplete/partial state. The differential must attach to the integral application, not be inferred from nearby text. The body and differential remain separate components even when their source tokens are adjacent.

Keep standalone DifferentialTerm recognition for source regions that genuinely consist of a differential term. When a full-span integral root exists, the suffix DifferentialTerm is not a competing complete Content result; retain it only as a partial root/substructure with explicit coverage.

Do not evaluate or simplify integrals. Preserve function-name versus identifier ambiguity, exponent/precedence alternatives and source-backed bound attachment. Higher-order/mixed derivatives retain d/partial identity and order; do not normalize distinct derivative forms into one.

### 19.4 Materialization and convention-profile correction

The materializer currently:
- expands child options with product(*child_options) and does not deduplicate intermediate ParseNode options before the product;
- uses a tree signature containing production_id, kind, token_ids and child signatures, but not attributes;
- chooses one ParseAlternative.profile_id as the first non-standard profile found in the tree;
- caps alternatives per token span before final strict-subset filtering;
- iterates partial root references before the full-span root.

The target identity includes node kind, exact source interval, ordered token IDs, normalized meaning-bearing attributes, family, profile assignment at the node, evidence prerequisites and child structure. Production IDs are provenance. Equivalent productions can merge into one structural alternative with all production IDs retained. Different profiles, families, prerequisites or structures remain separate.

Preserve convention profiles at the node where they apply. Do not summarize a tree containing multiple scoped profiles by only the first non-standard profile. Do not enumerate a Cartesian product of unrelated convention profiles across every expression node. Retain a competing profile only for a construct whose grammar convention actually changes the interpretation; when the source does not resolve the convention, keep an explicit unresolved alternative rather than silently choosing.

### 19.5 Required tests and acceptance

- The complete integral root is projected before partial Content roots.
- Partial differential-term roots do not set the complete parse's max_parse_alternatives/limit_exceeded status.
- The 64-alternative cap is applied after complete-root selection and structural deduplication; partial-root accounting is separate.
- The complete definite-integral structure contains operator, lower bound, upper bound, body and differential attachment as separate source-addressed components.
- The indefinite-integral form preserves body and differential without inventing bounds.
- Standalone differential terms remain recognized when they cover the requested source interval.
- Exact duplicate derivative productions are consolidated without losing production provenance.
- Function-name/identifier ambiguity and genuinely distinct precedence/convention alternatives remain.
- No intermediate Cartesian expansion or public cap increase is used to manufacture a passing result.
- The existing 20,000 materialization-combination bound and 64 public projection bound remain unchanged until measured evidence supports a separate decision.

**Acceptance:** the full-span integral survives the public Content projection with correct component roles; partial roots cannot create a false complete-result limit; duplicate derivations are structurally deduplicated without collapsing real convention alternatives; and the selected Earley/SPPF architecture remains bounded.

## 20. Script-position and geometry evidence prerequisites — 2026-12-18 (EQB-06)

SD-05 consumes neutral evidence; it does not reconstruct that evidence and does not infer a role from a typographic or geometric cue alone.

### 20.1 Script evidence consumed by grammar

A script-bearing production may consume an SD-06 attachment only when the attachment resolves to exact source-backed script and base identities (including every member of a multi-character base group), has declared coordinate-frame/baseline provenance, and is not marked unresolved or contradictory. The production retains the attachment evidence reference and its own production/profile identity.

Keep these claims independent:

1. the native TextPage superscript flag, with its original span-level scope;
2. measured geometric position (raised, lowered, baseline or unresolved);
3. neutral attachment to a base atom/group (one or more candidates, or unresolved);
4. the notation role assigned by this specific SD-05 production.

A native flag may coexist with unresolved geometry or attachment. A raised/lowered candidate may exist without a unique base. Neither condition licenses exponent, index, atom-count, charge or isotope interpretation. The production's syntax and its other required evidence determine whether a role candidate is available; retain competing roles where the source does not decide.

### 20.2 Geometry evidence and joint grammar resolution

SD-05 contributes lexical/grammar hypotheses and role slots to the joint syntax–geometry solver. The solver consumes SD-07 Phase 1 neutral primitives/relations and SD-07 structural candidates with source references, compatible coordinate frames, raw measurements, derivation method/version and explicit evidence status. Geometry may seed a notation region and ordered operand-group parse requests before a complete text parse exists; the bounded Earley parser returns SPPF roots for those text intervals, and the solver binds those roots to geometric components. Conversely, grammar role slots and parse-root boundaries constrain component membership and scope.

Neutral geometry must not contain fraction, radical, vector, matrix, chemical-bond or other accepted notation-role labels. The joint solver may interpret neutral candidates only when the production's grammar and geometric prerequisites are jointly satisfied. Proximity, line-of-sight, font/style, a bounding envelope or one geometric measurement is never proof of notation membership by itself.

The former SD-07 Phase 2 downstream stage is superseded. There is one bounded joint solver over immutable evidence and an append-only candidate/constraint graph; this is not a recursive specialist call chain. SD-08/SD-09 owner/layout outputs do not feed back into the same recognition pass. If a downstream stage exposes a missing source boundary, request a separately versioned recognition run; do not mutate the prior artifact.

### 20.3 Failure and accounting behavior

If a source facet, coordinate transform, baseline/reference hypothesis, attachment, primitive or relation is absent, incompatible, ambiguous or outside the configured capability, preserve original source atoms and evidence references and emit the narrowest justified pattern-only, partial, ambiguous, insufficient-evidence or unavailable outcome. Do not substitute a horizontal coordinate assumption, infer a missing transform, rank by nearest distance, or silently drop an unconsumed component. A missing statistical uncertainty bound does not suppress direct geometric relations; only comparisons that depend on unqualified precision/tolerance remain unresolved.

Every grammar production that participates in joint SD-06/SD-07 analysis declares the role slots and evidence states it requires. Tests include positive, negative, ambiguous, missing-evidence and two-way geometry/grammar cases, and assert the emitted alternative, source membership and abstention reason. No production may promote the unqualified M1-B 0.5 heuristic to an acceptance threshold.
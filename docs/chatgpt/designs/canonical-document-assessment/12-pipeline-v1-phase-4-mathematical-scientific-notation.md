# 12 — Pipeline V1 Phase 4: Mathematical and Scientific Notation Reconstruction

**Status:** Phase-level architecture reference; P4 execution is now scheduled as Stage 4_M by the 2026-12-13 sequencing decision. This document remains the detailed phase architecture, while Part 24 is the operational Stage 4_M design.  
**Branch:** `feat/dev_canonical_model_impl`  
**Inputs:** SD-05 through SD-09; Pipeline V1 architecture (Part 09); Phase 2 table design (Part 10); Phase 3 figure/graphic design (Part 11)  
**Scope:** Mathematical and scientific notation recognition, script positioning, expression geometry, inline prose interleaving, and display equation layout, including supported physics and chemistry notation.


> **Cross-cutting identity rule:** Every canonical element entering baseline A receives an origin ID. Any meaningful family-specific transformation creates a new Base64URL composite ID carrying the complete lineage through all prior splits, joins, merges and other transformations. Split outputs require distinct stable child discriminators; merge outputs retain every parent lineage. Preserve the typed transformation records and source accounting rules. See Canonical Document Contract v1 §4.2.1 and Part 14 §6.5; family-specific designs must not define competing identity schemes.

---

## 1. Executive decision

**Execution-order clarification (2026-12-13):** "Phase 4" in this document is the mathematical/scientific capability phase in the broader pipeline architecture. It is not the old P4 table-first implementation slot. Within P4 specialist delivery, mathematical/scientific notation is now **Stage 4_M**, placed after TextFlow, lists and footnotes and before **Stage 4_T** textbook table certification. The stage ordering and table dependency are authoritative in Part 20a and Part 24.

Phase 4 adds an evidence-first mathematical and scientific notation capability to the independent PDF Pipeline V1. It must preserve and reconstruct source-backed notation in mathematics, physics and chemistry while keeping source identity, syntactic structure, layout and scientific interpretation separate.

**Decision:** implement independent source-evidence producers and one bounded joint syntax–geometry notation reconstruction engine over the Phase 1 source mould and observation index. SD-05 supplies lexical/grammar hypotheses; SD-06 supplies neutral script measurements and attachment candidates; SD-07 supplies neutral page geometry and structural candidates. Grammar and geometry constrain one another inside a shared source-addressed solver. SD-08 interleaves the resulting notation artifact into the original mixed-content owner; SD-09 reconstructs display placement, line grouping, alignment and labels.

The five designs have deliberately different responsibilities:

| Design | Phase 4 responsibility | Does not own |
|---|---|---|
| SD-05 | Lexical alternatives, bounded compositional grammar and provisional notation/role hypotheses | Scientific meaning, equation correctness, dimensional validation or a text-only final structure |
| SD-06 | Neutral raised/lowered measurements, baseline hypotheses and candidate base attachments | Final script attachment or exponent/index/charge/isotope/atom-count semantics |
| SD-07 | Page-wide neutral geometry plus structural component/group hypotheses that participate in joint notation resolution | General symbolic algebra, image OCR, chemical structural diagrams or scientific interpretation |
| SD-08 | Exact inline notation/prose interleaving within the existing logical content owner | New sentence segmentation, expression parsing or display grouping |
| SD-09 | Display placement, multi-line grouping, alignment, equation labels and local continuation/derivation relationships | Notation recognition, equation solving or cross-page joining |

The core rule is **recognition is not interpretation**. A syntactically recognized pattern does not establish that an equation is true, a physical quantity has a particular meaning, a chemical reaction is balanced, or a derivation is valid.

Mathematics, physics and chemistry use one compositional notation architecture with configurable/versioned notation-family productions. They are not three sequential extraction pipelines. A single expression may combine algebra, calculus, vectors, quantities/units, chemical species, reaction notation and other configured families.

---

## 2. Scope and non-goals

### In scope

- Recognition of source-backed mathematical and scientific notation regions.
- Lexical token candidates that preserve original characters and competing identities.
- Bounded compositional parsing with explicit grammar, vocabulary, convention and resource-limit versions.
- Neutral subscript/superscript position and base-attachment observations.
- Geometry-backed structures: fractions, radicals, delimiters, matrices/arrays, large-operator limits, vector accents and supported related constructs.
- Supported notation families for arithmetic/algebra, functions, calculus, vectors/vector calculus, matrices/systems, quantities/units, physics-style patterns, chemical formulae and simple chemical reaction notation.
- Exact inline expression placement within paragraphs/sentences and other bounded logical owners.
- Display notation placement, line grouping, alignment anchors, equation number/label relationships and within-page derivation/continuation relationships.
- Evidence provenance, ambiguity alternatives, source-atom accounting, completeness and certification.
- Source-faithful canonical content and student-facing rendering/fallback behavior.

### Explicitly out of scope

- Equation solving, symbolic simplification, proof checking, algebraic equivalence or mathematical correctness.
- Dimensional analysis, unit conversion, physical law validation or assignment of physical meaning to symbols.
- Chemical reaction balancing, reaction mechanism inference, chemical identity validation, molecular property inference or chemistry correctness checking.
- Chemical bond-line/skeletal structure interpretation, reaction mechanism diagrams and arbitrary chemistry illustrations; these remain graphical content under Phase 3 and require a separately designed chemistry-structure capability if later needed.
- OCR or vision-based reconstruction of image-only equations, formulae or unknown glyphs.
- General-purpose font/glyph engine implementation; unknown glyph identity is handed to PD-23/PD-01 and remains unresolved until evidence supports it.
- Cross-page equation continuation or reference joining; PD-19 owns cross-page relationships.
- General page/column layout reconstruction; consume PD-18 boundaries and reading-order evidence.
- Replacing Phase 2 table topology/cell ownership or Phase 3 image/vector capture.
- Learning-domain interpretation, concept extraction, student knowledge graphs or instructional correctness.
- Production implementation, schema migrations, persistence/API changes or runtime rollout as part of this design deliverable.

### Domain boundary: what "physics and chemistry" mean here

**Physics:** recognize notation patterns such as quantities, units, vectors, derivatives, integrals, vector calculus operators, relations and common configured physical-notation productions. The parser may identify a configured syntax family, but it must not decide that a symbol denotes mass, force, velocity or energy unless a separate, evidence-backed semantic layer is later designed.

**Chemistry:** recognize text-backed element-symbol candidates, formula composition, atom-count subscripts, ionic charge/isotope position, stoichiometric coefficients, species separators, reaction arrows, phase markers and supported reaction conditions. Ambiguous ordinary words that resemble element symbols remain ambiguous. Recognition does not establish element identity in context, molecular structure, reaction mechanism or balance correctness.

**Graphical scientific content:** a vector arrow, plotted curve, molecular drawing or reaction scheme remains source graphic evidence from Phase 3. Phase 4 may reference it when a supported notation relationship exists, but must not invent text characters or chemical structures from visual proximity.

---

## 3. Governing evidence and ownership model

### 3.1 One source mould, separate interpretation layers

Phase 1 owns the single PyMuPDF source session, capture profile, mapper and immutable source mould. Phase 4 consumes source-addressed observations; it does not independently reopen the PDF, re-extract text, or create competing character/glyph identities.

Inputs include:
- exact rawdict character observations and source addresses;
- dict/span/line hierarchy, font context, direction and writing mode;
- provider extraction order and established reading-order sequences as distinct facts;
- character origins, bboxes, quads where qualified, baselines and geometry;
- TextPage span flags and their exact provenance;
- text-trace/glyph/paint-order evidence, without assuming one-to-one correspondence with rawdict;
- neutral positional attachments from SD-06;
- neutral measured geometric primitives/relations from SD-07 Phase 1;
- drawing/image observations from Phase 3;
- paragraph, sentence, table-cell, exercise-step and other established content-owner boundaries;
- page/column/region boundaries and coordinate context from PD-00/PD-18.

Raw text, text trace, vector drawings and images are separate source modalities. A visual stroke is not a character. A raised glyph is not automatically an exponent. A nearby bar is not automatically a fraction bar. A formula-looking word is not automatically a chemical formula.

### 3.2 Evidence ownership and joint notation inference

Evidence production is acyclic; notation interpretation is jointly constrained. The earlier diagram that placed SD-05 recognition before SD-07 Phase 2 is superseded because it made geometry a downstream check instead of a co-equal source of expression structure.

P1/P2 immutable source observations and established owner/layout context feed two independent evidence producers: SD-06 neutral script measurements/candidates and SD-07 Phase 1 neutral geometry map/primitives/relations. Their outputs join lexical/grammar hypotheses from SD-05 and structural hypotheses from geometry in one joint syntax–geometry solver. Grammar proposes roles and operand spans; geometry proposes component/group relationships; each constrains the other's alternatives; global owner-scoped consistency resolution retains packed parse/structure alternatives. SD-08 consumes the joint artifact for mixed-content interleaving; SD-09 consumes it for display placement and line/layout relations. One canonical notation artifact is referenced by the existing owner and then reconciled/certified.

- SD-06 and SD-07 Phase 1 remain candidate-agnostic evidence producers; they do not require a mathematical region to preserve measurements or generate neutral candidates.
- SD-05 grammar and SD-07 structural hypotheses are peers in the joint solver. Neither must complete before the other can contribute.
- Geometry may seed a fraction/radical/matrix/script candidate even when text recognition is incomplete; grammar may constrain which geometric operands/components can fill the structural roles.
- The joint solver is one bounded, deterministic constraint process over immutable source observations and an append-only candidate graph. This is not a cyclic specialist invocation or a feedback path from SD-08/SD-09.
- SD-08/SD-09 consume the resolved joint artifact; they do not reconstruct internal expression structure independently.
- Missing evidence or resource limits preserve current alternatives and produce explicit partial/unresolved outcomes; they never erase source atoms.

### 3.3 Four different claims for scripts

Preserve four independent states:
1. native superscript typography flag;
2. measured raised/lowered geometric position;
3. inferred attachment to a base atom/group;
4. notation-family role assigned by a supported SD-05 production.

A native superscript flag is not an exponent. A lowered character is not automatically a chemical atom count. Raised notation may be a footnote, ordinal, ionic charge, isotope position or exponent. These claims can have different evidence states.

### 3.4 Source, syntax, layout and semantics

Keep separate:
- **Source fact:** character/glyph, geometry, path, sequence and framework marker.
- **Lexical hypothesis:** candidate token identity and alternatives.
- **Syntactic hypothesis:** grammar production and parse structure.
- **Geometric structure:** fraction/radical/matrix/attachment relations.
- **Layout relation:** inline/display, line grouping, alignment, label association.
- **Semantic interpretation:** physical/chemical meaning, validity or correctness; not owned by Phase 4.

The canonical representation must not collapse these into one confidence score or one normalized LaTeX string.

---

## 4. Phase 4 pipeline and processing order

1. **Source qualification:** verify the Phase 1 capture profile includes the exact character, span, direction, font, drawing, trace and coordinate evidence required by the selected capabilities.
2. **Independent neutral evidence:** build SD-06 position/baseline observations and the SD-07 page-wide spatial map/primitive/relationship candidates from the same immutable P1/P2 inventory. These producers may run in parallel.
3. **Joint lexical/grammar and geometry hypothesis generation:** build the text-token lattice and Earley/SPPF roots while geometric candidates independently propose component groups and structural relationships. Neither candidate set is gated on a completed result from the other.
4. **Joint constraint propagation and global resolution:** grammar role slots and parse boundaries constrain geometric membership; geometry candidates constrain lexical/grammar alternatives and source boundaries. Resolve the shared candidate graph under owner/source, grammar, geometry, nesting and component-consistency constraints. Preserve competing packed alternatives and report bounded incomplete resolution explicitly.
5. **Inline interleaving (SD-08):** insert the joint notation artifact into the exact enclosing mixed prose sequence without dropping or duplicating source atoms.
6. **Display layout (SD-09):** classify display placement separately from notation recognition; group lines, recover alignment, associate labels and record local continuation/derivation relationships using joint expression evidence and page layout.
7. **Canonical projection:** emit the typed V1 notation artifact and one owner-facing notation element, preserving source identity, structural alternatives, mixed-content order and display layout.
8. **Reconciliation:** account for every source character/graphic atom and separately disposition every lexical, geometric, parse and structure candidate.
9. **Certification and presentation:** qualify only tested joint grammar/geometry capabilities; render the structured result where faithful and preserve source-render fallback otherwise.

A geometry hypothesis may exist before a text parse; it remains a candidate until syntax and source evidence support a notation interpretation. A text parse may exist before a geometric structure is resolved; it remains partial when the expression requires missing two-dimensional components. Neither evidence class is a mere annotation on the other. Image-only math remains a visible image/graphic with an explicit unavailable-to-this-algorithm status.

## 5. SD-05 — Mathematical and scientific content recognition

### 5.1 Shared compositional grammar

Use one bounded recursive grammar with versioned productions for notation families. A family contributes grammar productions; it is not an independent recognizer or a processing tier. Productions may compose recursively within one expression.

Supported initial families should include:
- arithmetic and algebra: unary/binary/n-ary operations, relations, grouping, constrained implicit multiplication;
- functions and trigonometry: function application, composition and function powers;
- calculus: derivatives, partial derivatives, integrals, differential terms and bounded operators;
- limits, sums, products, sequences and indexed operators;
- vectors and vector calculus: vector decoration, dot/cross products, gradient, divergence, curl and Laplacian patterns;
- matrices, arrays and systems: explicit delimiters/separators and recursively parsed entries;
- quantities and units: source-backed quantity/unit adjacency and configured unit token rules;
- physics-style notation: configured compositions of quantities, units, vector operators, derivatives and relations;
- chemical notation: element-symbol token candidates, formula composition, atom-count subscripts, charges, isotope positions, stoichiometric coefficients, species separators, phase markers and reaction relations.

These are configurable syntax families. A pattern match does not assign real-world meaning or validate the expression.

### 5.2 Lexical identity and ambiguity

Each token candidate records:
- token class and candidate spelling/identity;
- exact source character/glyph references;
- original sequence and text;
- explicit versus inferred boundary;
- geometry/typography references;
- lexical alternatives and supporting/contradicting evidence;
- vocabulary/profile version.

Do not arbitrarily split alphabetic strings into single-letter variables. Do not treat italic letters, Greek symbols, digits or operator-like glyphs as conclusive evidence of mathematical content.

Chemical tokenization requires special caution: capitalized ordinary words such as "In" or "As" can resemble element symbols. A vocabulary hit is only a lexical candidate. Formula context, script attachment, separators and source structure may support a chemical notation production; prose meaning or plausibility must not be used to force a choice.

Preserve alternatives such as identifier versus implicit product, function application versus multiplication, generic algebra versus physics-style pattern, and element-symbol word versus chemical token when evidence does not decide.

### 5.3 Parse outcomes and resource bounds

Use generalized parsing that can preserve ambiguity (Earley-style or GLR-style implementation choice remains open). The parser must be deterministic for fixed source observations, grammar/vocabulary/convention versions and configuration.

Bound:
- candidate region length and token count;
- parse depth and nesting;
- parse alternatives/packed forest size;
- time and memory budgets;
- recovery attempts and diagnostic output.

Reaching a bound is an explicit outcome, not a silent truncation or guessed parse. Preserve partial parses, unresolved atoms and the limit that was reached.

Possible recognition dispositions include:
- explicitly identified by source/framework structure;
- structurally recognized by a supported grammar;
- pattern-only;
- partially recognized;
- ambiguous;
- unsupported;
- insufficient evidence;
- resource limit reached.

Exact enum names and transition rules are a model decision for Phase 4.0. Do not promote an uncertain or pattern-only region to recognized solely because it can be rendered.

### 5.4 Candidate boundaries and source preservation

Candidate boundaries come from source atoms, established content-owner boundaries and evidence-backed grammar intervals. Do not parse across hard boundaries such as unrelated paragraphs, table cells, separate exercise steps or distinct columns.

Preserve linear, multi-line and two-dimensional notation as different evidence problems:
- linear notation may be parsed from ordered token candidates;
- multi-line systems/derivations require explicit line/group relationships from SD-09;
- fractions, radicals, matrices, vector arrows and other 2-D constructs are reconstructed by joint grammar–geometry constraints; geometry may seed the candidate and grammar may constrain its components and roles;
- chemical reactions with line-broken species, conditions or annotations require explicit component relationships, not text concatenation.

### 5.5 Mixed-domain examples and limits

The grammar must be able to compose patterns such as:
- `v^2 = u^2 + 2as`;
- `F = mg sin(theta)`;
- `d/dt (m v)`;
- vector relations with gradient/cross-product notation;
- matrix/vector equations and systems;
- `H2O`, `NaCl`, `NH4+`, isotope notation;
- `2H2 + O2 -> 2H2O` with supported phase markers and reaction conditions.

These examples qualify notation structure only. The recognizer does not validate Newton's laws, calculate derivatives, check dimensions, balance a reaction, infer a reaction mechanism or determine chemical properties.

---

## 6. SD-06 — Subscript and superscript reconstruction

### 6.1 Evidence and geometry

Use native TextPage superscript flags where present, while preserving their exact source. Do not infer a native subscript flag where the API does not expose one.

For each candidate line/run:
1. use line direction to establish a local writing-direction basis;
2. project origins and bboxes onto along-line and normal axes;
3. establish local baseline clusters from ordinary-sized neighboring characters;
4. retain raw displacement, character height and any normalized ratios as separately identified derived measurements; do not treat a ratio as a classification threshold;
5. retain original coordinates, coordinate-frame/transform identity and derivation method/version; projected features are derived evidence only.

Text trace may help investigate discrepancies but is not assumed to correspond one-to-one with rawdict characters or to carry the TextPage superscript flag.

### 6.2 Position classification and base attachment

Keep native TextPage superscript flags, measured geometric position, base-attachment candidates and notation role as four independent claims. Preserve raw geometry and use it to generate candidate relations even when a provider uncertainty bound is absent. A precision-sensitive comparison that lacks a defensible bound remains unresolved, but that does not suppress all geometry. Generate candidate base groups from source order, local line/baseline context, explicit grouping and measured spatial relations. Resolve final attachment jointly with grammar role/operand constraints; do not require a previously recognized math region and do not rank by nearest distance alone. Permit multi-character base groups and nested scripts only when exact source membership and joint constraints support them; otherwise retain alternatives.

Do not attach across intervening prose, hard boundaries or unrelated regions. Rotated/vertical text requires direction-aware projection; abstain when direction/baseline is unreliable.

### 6.3 Semantic roles require joint syntax–geometry resolution

SD-06 emits neutral position and attachment candidates only. The joint grammar–geometry solver may assign exponent, index, chemical atom count, ionic charge or isotope roles when both source geometry and a supported production establish the relationship. A footnote, citation marker or ordinal suffix remains an alternative unless the joint evidence distinguishes it.

Image/vector script-like marks remain graphical evidence; no character relationship is fabricated from geometry alone.

---

## 7. SD-07 — Mathematical expression structure

### 7.1 Joint structural method

**Independent geometry evidence:** construct page-wide source-addressed graphs over text atoms, script runs, paths and image components. Nodes retain exact source references, coordinate frames and geometry. Edges record neutral relations such as above/below, overlap, alignment, containment, enclosure, adjacency, possible-base-of and possible separator/operand grouping. Geometry may seed expression/structure candidates before SD-05 has emitted a complete parse. No mathematical role is assigned by this neutral evidence producer alone.

**Joint syntax–geometry resolution:** SD-05 grammar roots/role slots and SD-07 geometric candidates are peers in one bounded solver. Geometry can propose numerator/denominator groups, radicand scope, script/base candidates, matrix rows/cells and vector accents; grammar can constrain which source components fill those roles and where the operand boundaries lie. The solver propagates constraints in both directions, resolves globally within hard source/owner/frame boundaries, and retains packed alternatives when more than one interpretation remains supported. It does not call the specialists recursively; the independent evidence producers remain immutable and the shared solver owns hypothesis exchange.

The resulting joint relation graph/SLT is a derived interpretation artifact, not a second canonical document AST. It retains source membership, grammar roots, geometric candidates, accepted/rejected/unresolved constraints and solver/resource-limit outcomes.

### 7.2 Initial structure detectors

- **Fractions:** require a supported bar/separator plus plausible numerator and denominator clusters; distinguish table rules, underlines and paragraph separators. Resolve nested fractions bottom-up.
- **Radicals:** use extracted radical glyph or supported hook/overbar path; determine radicand scope from evidence and delimiters; abstain on clipped/ambiguous scope.
- **Delimiters/grouping:** pair supported opening/closing glyphs or paths; preserve nested, unmatched and competing alternatives.
- **Matrices/arrays:** require delimiters or strong repeated row/column regularity; preserve supported cells and do not manufacture empty cells from whitespace.
- **Large operators/limits:** keep operator identity separate from upper/lower limit placement and semantic operator role.
- **Vector arrows/accents:** distinguish accent placement above a symbol from directional arrows between terms; retain path evidence when ambiguous.
- **Operator sequencing:** preserve source/writing-direction order and adjacency. Do not perform algebraic precedence resolution or symbolic evaluation in SD-07.

Do not use universal geometric thresholds or tune a general cutoff against the same corpus used for acceptance. Use the declared coordinate frame, local writing basis, raw measured features and versioned local geometric predicates. Relative/normalized measurements and tolerances may be used when independently qualified across positive, negative and ambiguous cases; no single ratio, proximity or score establishes membership. If a comparison is sensitive to unavailable precision or the evidence does not distinguish alternatives, retain the affected relation as unresolved.

### 7.3 Explicit structural limits

Image-only mathematics cannot be recovered from placement metadata. Type 3/unknown glyphs require PD-23/PD-01 investigation. Complex piecewise notation, tensor layouts, chemical structural diagrams, reaction mechanisms and arbitrary nested constructs are not automatically supported. Simple text-backed chemical formula/reaction notation is in scope when SD-05 and required geometry evidence support it.

No symbolic simplification, equivalence checking or mathematical correctness validation is performed.

---

## 8. SD-08 — Inline mathematics and prose interleaving

### 8.1 Logical owner and stable sequence

Use an existing framework mixed-content sequence if it already preserves boundaries and source references. Otherwise, reconstruct only within the smallest established logical owner: paragraph/sentence, table cell, exercise step, worked-problem component or other bounded content unit.

Build an ordered stream from original character hierarchy and established PD-02/03 reading sequence. Keep extraction order and reading order distinct. Map every notation candidate to exact source atoms; a candidate without reliable source mapping cannot be inserted as an inline math node.

### 8.2 Boundary and insertion rules

- Use the joint notation artifact's text intervals and non-contiguous component membership to establish the notation's source atoms.
- If ordinary prose occurs inside an interval without structural explanation, split or mark unresolved rather than swallowing it.
- Keep punctuation separate until syntax/source evidence establishes ownership; sentence-final punctuation normally remains prose.
- Keep quantity and unit sequence intact; do not detach alphabetic units.
- Preserve chemical formula/species as one notation unit only when formula grammar and source evidence bind element symbols, scripts, charges and phase markers.
- Preserve chemical reaction coefficients, species, separators and reaction relation as one region; non-contiguous conditions remain linked components rather than absorbing intervening prose.
- Keep drawings/images as positioned graphic atoms; never convert them to invented Unicode text.
- Emit one notation reference/node at its source position, skip only its consumed atoms in the mixed sequence, and retain all atoms in provenance.
- Preserve unresolved intervals as unresolved mixed-content segments; do not force them into prose or math.

The result is an ordered mixed sequence of text and notation references. It must reuse the canonical mixed-content representation if available rather than introduce a parallel sentence model.

### 8.3 Invariants

Every source atom is represented exactly once in the mixed sequence or explicitly accounted for as a non-text/ignored observation. No source atom is silently dropped or duplicated. Original wording, source order, paragraph ownership, punctuation/whitespace ownership, geometry, expression structure references and uncertainty remain recoverable.

---

## 9. SD-09 — Display notation and equation layout

### 9.1 Placement is independent from recognition

Use framework display regions and PD-18 page/column boundaries first. Build line records with source refs, text, bbox, direction, baseline, font-size statistics, math-candidate coverage and owner/column membership. Keep nearby drawings/images separate.

Seed display candidates using multiple independent signals: joint notation/geometry candidate, paragraph-level spacing, distinct region, centered/aligned placement within its column, vertically arranged structure, same-band label or explicit framework marker. Centering, whitespace or a relation operator alone is insufficient.

Display placement must remain separate from notation recognition. A display candidate may be pattern-only, ambiguous, partially recognized, unsupported or insufficiently evidenced; its placement does not upgrade its parse status. Do not require an equals sign: display notation may be a formula, reaction, inequality, matrix, definition or aligned derivation.

### 9.2 Line grouping and alignment

Start with individual line records. Compare adjacent candidates using:
- normalized vertical gap and local line height;
- page/column/owner membership;
- horizontal overlap/indentation;
- relation/operator/delimiter anchors;
- SD-07 structural continuity;
- operator-at-line-start/end evidence;
- intervening paragraph, heading or owner boundaries.

Join lines only when several independent signals support one multi-line expression. Keep aligned derivation steps as separate equations linked by a derivation sequence. Keep independent equations separate. Preserve alternative groupings when ambiguous.

Alignment anchors may be relation operators, major operators, delimiter edges or stable expression starts. Record anchor source refs and measured alignment; never shift original geometry or assume the left edge is the alignment point.

### 9.3 Labels, continuation and relationships

Equation numbers/labels are separate source text elements. Associate only when same-band geometry, region alignment and document context support the relation. Distinguish labels from operands, constants, footnotes, citations, section numbers and prose references. Do not require sequential numbering.

Within a page/region, distinguish:
- one expression continued across lines;
- a derivation sequence of separate expressions;
- an equation system with explicit grouping evidence;
- independent display expressions;
- explanatory prose, labels, units and annotations.

Cross-page continuation belongs to PD-19. SD-09 may emit a page-local endpoint candidate with exact source refs and unresolved continuation status, but must not join pages.

### 9.4 Preserve instructional context

Keep equations inside their actual owner: paragraph, worked-problem step, table cell, exercise or column. Do not group across unrelated columns, cells, headings, captions or paragraphs because of small vertical gaps. Preserve question, diagram, sign convention, calculation, units and answer as distinct but linked source elements where supported.

---

## 10. V1 model and canonical builder integration

### 10.1 Verified current model baseline

At the inspected branch:
- `models/v1/document.py` defines the V1 envelope, node graph, source addresses, pages, native object inventory and reading-order sequences.
- `DocumentNodeV1.content` imports the existing `ContentBlock` union from `models/document.py`; V1 therefore still reuses legacy content payload classes.
- The legacy `Equation` content payload contains `latex`, optional `mathml`, `label`, `is_block` and free-form `metadata`.
- That payload does not model exact source token identity, lexical alternatives, parse forests, neutral script attachments, fraction/radical/matrix structure, mixed prose interleaving, display line groups/alignment anchors, chemistry formula/reaction components or separate recognition/layout outcomes.
- The current V1 `NativeObjectRecord` has generic `kind` and `payload: dict[str, Any]`; it is not a substitute for typed notation/structure/relationship contracts.

The existing Equation payload is a useful compatibility projection/rendering field, not a sufficient evidence-first canonical model for SD-05–SD-09.

### 10.2 Recommended target contract

Extend the V1 content/evidence contracts without introducing a second canonical document envelope or a parallel sentence tree. Exact class names and field schemas are Phase 4.0 decisions.

**A. Notation region / expression content**
- stable interpretation identity and source-owner identity;
- ordered source token/atom references and candidate lexical identities;
- parse roots/alternatives and typed recognition outcome;
- grammar, vocabulary, convention-profile and parser versions;
- source-backed notation-family pattern labels, explicitly not semantic claims;
- links to positional and candidate-bound structure evidence;
- unsupported/unresolved atoms and reasons;
- optional derived LaTeX/MathML/rendering forms, each with producer/version and provenance.

**B. Joint typed expression structure**
- typed nodes/relations for tokens, operands, operators, groups, relations, function applications, quantities/units, arrays/matrices and supported compound forms;
- fraction numerator/denominator, radical/radicand, delimiter scope, matrix row/column/cell, operator limits and vector accents;
- source references and geometry for each text/path/image component, including non-contiguous membership;
- grammar role slots, geometric candidate edges, constraints between them, accepted/rejected/unresolved alternatives and rule-profile provenance;
- a packed joint forest/SLT that retains the grammar roots and geometric alternatives together;
- no symbolic evaluation or scientific correctness fields.

**C. Script position and attachment**
- native flag evidence, measured position, baseline/reference hypothesis and raw geometry;
- candidate base refs and all supported attachment alternatives;
- joint attachment disposition and grammar-role constraints;
- explicit separation of measured relation, position hypothesis, attachment hypothesis and notation role. Missing provider uncertainty bounds do not suppress raw geometry or candidate generation; precision-dependent comparisons remain unqualified.

**D. Inline mixed content**
- ordered text/notation/graphic segments within the existing logical owner;
- exact source atom membership, punctuation/whitespace ownership and expression references;
- unresolved interval alternatives;
- no duplicate source text payload.

**E. Display layout**
- display candidate and placement outcome separate from notation recognition;
- ordered line refs, owner/column, alignment anchors and geometry;
- equation label source refs and association dispositions;
- continuation, derivation and system relationships;
- page-local endpoint/handoff to PD-19.

**F. Reconciliation and completeness**
- source-atom accounting: assigned once, unresolved, unassigned with reason, or explicitly out of scope;
- every parse/structure/layout relation linked to source evidence and producer/version;
- per-stage success, empty, unavailable, unsupported, failed and resource-limit outcomes;
- source-render fallback availability and certification profile.

### 10.3 Canonical representation choices

Prefer typed, source-addressed relation records over a monolithic LaTeX string or an opaque dictionary. A derived expression tree/graph is permitted as an interpretation artifact if every node/edge references source atoms and the graph preserves alternatives. It must not replace the raw source mould.

The canonical content node may expose a convenient LaTeX/MathML representation for rendering or downstream compatibility, but those strings are derived serializations—not the source of truth. Serialization must not normalize away original glyph identity, token ambiguity, spacing, writing direction, geometric structure or layout.

Reuse the existing V1 node/relationship/mixed-content model where it genuinely fits. Introduce new typed contracts only for distinct notation identity, evidence lifecycle or structural relations that the current model cannot express. Do not force expression-internal components into ordinary document child nodes if they are better represented as a typed expression graph; the document-level notation node remains in the V1 content forest and references that graph.

### 10.4 Physics and chemistry model constraints

- A quantity is a measured value plus a configured unit expression; supported tolerance/uncertainty attaches to the measured value. No dimensional validation or unit conversion is implied.
- Unit symbols come from one finite, versioned, data-only registry with explicit legacy/V1 support profiles; unit-versus-variable alternatives remain.
- Physics-style patterns are explicit syntax-pattern candidates alongside generic algebra. They do not identify physical laws, variable roles or physical meaning.
- A vector/decorated identifier may preserve its notation structure; no physical vector meaning is implied.
- A chemical formula is an ordered, source-addressed composition tree: element symbols, nested parenthesis/bracket groups, atom counts, group multipliers, isotope/charge attachment scope and phase. Aggregate element counts are derived validation data, not a replacement for the tree.
- One neutral, versioned data registry owns the 118 exact element symbols and reaction-arrow candidate glyphs. It is shared by V1 and any retained legacy consumer; V1 does not import the legacy chemistry parser. No chemistry_helper parser/class is introduced.
- A reaction representation preserves ordered species on each side, leading stoichiometric coefficients, participant separators, reaction-arrow identity, phases and source-supported conditions/catalysts. A plus sign is not classified by whitespace; it is composed from complete neighboring species and charge/attachment evidence.
- No chemical bonds, valence, molecular identity, reaction mechanism, balancing or correctness inference is implied.
- Chemical structural drawings remain Phase 3 graphical observations. A formula parser must not synthesize bond connectivity from nearby strokes.
- Graphical equations or image-backed notation remain source graphics with explicit unavailable/partial notation recognition, not blank or fabricated equation strings.

#### Chemistry composition algorithm

1. Preserve each exact source token and any complete case-sensitive element-symbol subspans, including half-open character offsets and original token lineage.
2. Parse formula units in source order. Use a stack for nested groups; reject empty, mismatched and unclosed groups. Attach a multiplier only to the group it follows and only with the required script/position evidence.
3. Attach atom counts, isotope and charge roles to their evidenced base/scope. Keep unpositioned or ambiguous digits/signs unresolved.
4. Attach a leading stoichiometric coefficient and phase marker to the complete species.
5. Compose reaction sides from complete species and explicit participant-separator roles. Compose the reaction only with a configured reaction-arrow candidate and supported species on both sides.
6. Attach conditions/catalysts to the arrow only with SD-07 geometry/ownership evidence. Keep atom/charge balance as a separate optional validation result.

The legacy chemistry_profile.py has nested formula parsing and hydrate support but is not the V1 implementation. V1 grammar currently lacks nested formula-group productions; this is an M2 implementation gap. Hydrate-component and baseline ASCII-charge parity are deferred because they are not required by the current M2-02 family matrix. Do not claim V1 support from legacy parser tests.

### 10.5 Canonical emission rules

1. Emit a recognized notation structure only when grammar and source evidence support it.
2. Preserve pattern-only, partial, ambiguous, unsupported and insufficient-evidence candidates with their exact source atoms and alternatives.
3. Never rewrite source text or replace original characters with normalized symbols in the source mould.
4. Never infer semantics, scientific correctness, physical dimensions or chemical balance.
5. Preserve source owner, inline position, display line order and original geometry.
6. Keep equation labels and prose references separate from expression operands and source hyperlinks.
7. Preserve table-cell and figure ownership; do not hoist cell equations to page level or absorb figure labels into equation content.
8. Reconcile every source atom and graphic component; no silent omission or duplication.
9. Derived LaTeX/MathML must be reproducible, versioned and subordinate to source evidence.
10. Certification names the tested grammar/profile and does not imply full mathematical/scientific coverage.

---

## 11. Proposed Pipeline V1 package boundaries

Proposed package layout, aligned with the Phase 1 `pipeline/v1/pdf/` structure and subject to final package naming:

```text
pipeline/v1/pdf/
  notation/
    contracts.py              # token, candidate, parse, grammar and outcome contracts
    vocabulary.py             # versioned symbol/unit/element vocabularies
    grammar.py                # compositional production registry/profile
    recognize.py              # SD-05 bounded recognition and parse alternatives
    accounting.py             # source atom assignment/unresolved accounting
  scripts/
    contracts.py              # neutral position and base-attachment records
    position.py               # SD-06 baseline and raised/lowered evidence
    attachment.py             # neutral base candidate relations
  expression_geometry/
    contracts.py              # neutral geometry graph and structure relations
    inventory.py              # SD-07 Phase 1 candidate-agnostic evidence
    structures.py             # SD-07 Phase 2 candidate-bound detectors
    conflicts.py               # alternatives and conflict dispositions
  mixed_content/
    contracts.py              # ordered text/notation/graphic segments
    interleave.py             # SD-08 exact source sequence reconstruction
  display_math/
    contracts.py              # display candidates, lines, anchors and labels
    regions.py                # SD-09 inline/display placement
    grouping.py               # line groups, derivations and systems
    alignment.py              # direction-aware alignment anchors
    labels.py                 # equation number/label relationships
  canonical/
    builder.py                # typed V1 notation/content projection
    reconcile.py              # source-to-canonical atom accounting
    certify.py                # capability/profile certification
```

Boundaries:
- `scripts` and `expression_geometry.inventory` are candidate-agnostic.
- `notation.recognize` consumes neutral script and geometry evidence, but not SD-07 Phase 2 structure output.
- `expression_geometry.structures` consumes notation candidates and emits structure relations; it does not feed back into recognition.
- `mixed_content.interleave` consumes established owner sequence and notation candidates; it does not re-segment prose.
- `display_math` consumes page/column layout and notation candidates; it does not parse notation.
- `canonical.builder` is the only producer of V1 canonical notation content.
- Reconciliation/certification own source accounting, not detector-local heuristics.

---

## 12. Implementation sequence and vertical slices

Phase 4 must not begin until Phase 1 source capture is qualified, Phase 2/3 interfaces are stable enough to reference, and the typed V1 notation contract is approved.

### Phase 4.0 — Model and evidence contract

- Define typed token/candidate/parse/structure/script/mixed-content/display records.
- Decide expression graph identity and relationship representation.
- Define grammar/vocabulary/convention profile versioning and deterministic resource limits.
- Define derived LaTeX/MathML serialization provenance and source-render fallback.
- Extend V1 content union/validation; do not create a second canonical envelope.
- Add model round-trip, graph integrity and source atom accounting tests.

**Exit:** model can represent inline/display math, physics notation, chemical formulae/reactions, ambiguity, partial structures and source-backed alternatives without opaque metadata or source-text loss.

### Phase 4.1 — Neutral source-evidence vertical slice (SD-06 + SD-07 Phase 1)

- Qualify character/span/line/direction/font/geometry and drawing capture.
- Implement local baseline/reference hypotheses and neutral script/base candidate relations.
- Implement the page-wide neutral geometry graph for strokes, enclosures, arrows, alignments, above/below relations and candidate operand groups.
- Preserve coordinate frames, raw measurements, source identity and candidate alternatives.
- Validate rotated, vertical, mixed-font, clipped/occluded and negative cases.

**Exit:** all outputs are source-addressed neutral evidence/candidates; no final notation role or expression structure is accepted in this slice.

### Phase 4.2 — Joint notation grammar/geometry vertical slice (SD-05 + SD-07)

- Keep bounded Earley/SPPF as the ordered text-token parser; define parse requests over owner/geometry-proposed ordered text intervals.
- Generate lexical/grammar roots and geometric component/operand-group candidates independently from the same immutable source inventory.
- Implement the shared candidate graph, grammar role slots, source-addressed geometric constraints and deterministic bounded agenda.
- Prove both directions of influence: geometry seeds operand groups and parse intervals; grammar roots constrain geometric membership/scope.
- Preserve packed alternatives, partial/ambiguous outcomes, independent parser/graph/solver limits and exact source accounting.

**Exit:** a stacked fraction and one script case are jointly reconstructed from source-addressed geometry plus grammar roots. A missing evidence class remains explicit; no complete-looking structure is fabricated.

### Phase 4.3 — Structural-family expansion and global-resolution hardening

- Extend the same joint solver to radicals, delimiters, matrices/arrays, operator limits, vector accents, nested structures and configured chemistry/physics notation.
- Define each structure's text roles, geometric component roles, owner/frame prerequisites, exclusions, nesting/reuse rules and incomplete/ambiguous behavior.
- Resolve overlapping candidates globally; preserve packed alternatives when multiple assignments remain consistent.
- Add table-rule, underline, paragraph-rule, diagram-arrow, clipping, occlusion, ordinary-text, multi-line and cross-column negative controls.
- Validate candidate generation, parser interval selection, constraint propagation, final membership and source accounting separately.

**Exit:** accepted structures satisfy both grammar and geometry prerequisites and are globally consistent; unsupported/ambiguous cases remain explicit alternatives or abstentions.

### Phase 4.4 — Inline mixed-content reconstruction (SD-08)

- Reuse framework mixed-content output when adequate.
- Otherwise reconstruct ordered notation/text/graphic segments within existing owners.
- Preserve quantity/unit and chemical species/reaction grouping where supported.
- Enforce exact source atom accounting and punctuation ownership.

**Exit:** mixed sequence preserves source order and every atom exactly once or explicitly accounts for it.

### Phase 4.5 — Display layout and derivation (SD-09)

- Detect display candidates independently of parse status.
- Group lines, reconstruct alignment anchors and associate equation labels.
- Distinguish line continuation, derivation sequence, equation system and independent equations.
- Preserve owner/column boundaries and PD-19 page-end handoff.

**Exit:** placement, grouping, alignment, labels and continuation are separate evidence-backed decisions.

### Phase 4.6 — Canonical integration and corpus qualification

- Emit typed V1 notation content and linked structure/layout records.
- Reconcile all text/graphic atoms and source references.
- Validate canonical serialization/reload and source-linked LaTeX/MathML projection outcomes.
- Treat actual math rendering as optional/profile-scoped; if no renderer is invoked, report rendering unavailable rather than rendered.
- Qualify supported mathematical, physics and chemistry profiles against reviewed PDFs.
- Certify only explicitly tested capability coverage.

**Exit:** V1 is the sole canonical output; notation source coverage is accounted for; projection, actual rendering and source-fallback outcomes are separately reported for the declared profile. Recognition does not depend on renderer success.

---

## 13. Testing and acceptance strategy

### 13.1 Model and provenance tests

- Typed round-trip for inline expression, display equation, multi-line derivation, system, quantity/unit, vector expression, chemical formula and reaction.
- Stable IDs for source atoms, candidate tokens, parse nodes, structural relations and layout groups.
- Parse alternatives survive serialization/reload without reordering.
- Derived LaTeX/MathML cannot replace source references.
- Projection availability/validation is distinct from actual renderer invocation and output.
- Unsupported MathML subtrees fail closed; no placeholders or silently omitted children.
- A text-summary PDF/PNG renderer is not accepted as a math-typesetting renderer.
- Source atoms are assigned exactly once or explicitly marked unresolved/unassigned/out-of-scope.
- Relationship targets resolve; no cyclic dependency or dangling expression/owner references.
- Grammar, vocabulary, convention, parser, detector and source profile versions are recorded.

### 13.2 Recognition and grammar tests

Positive and negative examples must be paired. Include:
- arithmetic, algebra, functions, trig, calculus, limits, sums/products and sequences;
- vector notation, gradient/divergence/curl, dot/cross products;
- matrices, arrays and systems;
- quantities and units in prose and display;
- physics-style patterns where generic algebra and physical notation are intentionally indistinguishable;
- chemical formulae: H2O, NaCl, NH4+, isotope notation and multi-element formulae;
- reactions with coefficients, species separators, arrows, phase markers and supported conditions;
- ambiguous ordinary words matching element symbols (e.g. In, As);
- identifier/product and function/multiplication ambiguity;
- missing operands, malformed formulas, unmatched delimiters and unknown symbols;
- grammar depth, alternative-count, time and memory exhaustion.

Assertions must verify expected alternatives and unresolved states, not just a rendered string.

### 13.3 Script and geometry tests

- native superscript flag preserved without exponent inference;
- geometric subscript without native flag;
- exponent versus footnote/ordinal/citation marker;
- chemical atom-count subscript, ionic charge and isotope-position candidates;
- ambiguous/multiple base candidates and multi-character/nested scripts;
- rotated/vertical/right-to-left writing;
- mixed font sizes/styles and span boundaries;
- fractions versus table rules/underlines;
- radicals versus check marks/clipped bars;
- nested delimiters and unmatched pairs;
- matrices versus prose columns/aligned lists;
- large operator limits versus unrelated raised text;
- vector accent versus implication/directional arrow;
- image-only formula and unknown glyph remain unresolved/source-backed.

### 13.4 Inline and display tests

- prose + inline variable/fraction/radical + prose;
- multiple expressions in one sentence with punctuation and whitespace;
- quantity with unit remains intact;
- chemical species and reaction interleaving;
- a capitalized element-symbol word remains ambiguous in prose;
- graphic symbol between words remains a graphic reference;
- expression candidate overlapping ordinary prose remains unresolved/narrowed;
- framework mixed-content sequence passes through unchanged;
- centered and left-aligned display equations;
- display chemical reaction without equals sign;
- multi-line expression versus aligned derivation versus independent equations;
- equation system with braces and independent labels;
- right-side equation number versus numeric operand/citation/footnote;
- inline expression on a long line; heading/caption containing formula-like text;
- table-cell equation, exercise-step equation and worked-example ownership;
- rotated/vertical layout, multiple columns and page-end handoff to PD-19.

### 13.5 Acceptance gates

| Gate | Required evidence |
|---|---|
| Source fidelity | Exact original character/glyph/geometry references survive; no source rewriting. |
| Token accounting | Every candidate source atom is assigned once or explicitly unresolved/unassigned with reason. |
| Grammar correctness | Expected parse alternatives and negative/ambiguous cases pass under a versioned profile. |
| Script safety | Position, attachment and notation role remain separate; false attachment is measured. |
| Structure fidelity | Accepted structures have source-backed components and geometry; rejected alternatives are retained. |
| Inline sequence | Mixed content preserves owner, source order and exact atom coverage without duplication. |
| Display layout | Placement, grouping, alignment, labels and derivation are independently validated. |
| Domain restraint | No equation solving, dimensional correctness, chemical balancing or semantic inference is emitted as source fact. |
| Bounded execution | Every resource limit has a deterministic explicit outcome. |
| Student-view fidelity | Inline/display rendering is compared to source; unresolved content retains a faithful fallback. |
| Certification honesty | Capability profile and corpus coverage are named; unsupported notation is not hidden by a generic success status. |

Measure precision/recall and false attachment/grouping rates by notation family and detector. Aggregate recognition accuracy alone is insufficient. The independent oracle is the source PDF/render, source observation inventory and adjudicated examples; natural-language descriptions are not automatically golden labels.

---

## 14. Difficult cases and required behavior

| Case | Required behavior |
|---|---|
| Italic letter in prose | Do not automatically create a math token/node. |
| Ambiguous identifier vs implicit product | Preserve lexical/parse alternatives. |
| Capitalized word matching element symbol | Keep ambiguous unless source notation structure supports chemical production. |
| Raised footnote marker | Preserve native/raised typography without exponent or charge claim. |
| Lowered character in chemical formula | Emit neutral position/attachment; SD-05 assigns atom-count role only with formula production evidence. |
| Physics-style expression indistinguishable from algebra | Preserve generic/physics pattern alternatives; do not infer physical meaning. |
| Quantity/unit in sentence | Preserve source-contiguous quantity/unit relationship and exact prose position. |
| Fraction bar resembles table rule | Retain competing structure; Phase 2 table evidence remains authoritative for table ownership. |
| Radical bar clipped/ambiguous | Preserve path and unresolved radicand scope. |
| Matrix resembles prose columns | Require math context and repeated structure/delimiters; otherwise abstain. |
| Chemical reaction conditions detached from arrow | Preserve non-contiguous relation candidate; do not absorb intervening prose. |
| Chemical structural drawing | Preserve Phase 3 graphic evidence; do not invent bonds or formula text. |
| Formula is image-only | Preserve image and explicit notation-recognition unavailability. |
| Multi-line equation vs derivation | Keep alternative groupings unless source structure decides. |
| Equation number resembles operand/citation | Keep separate candidate text; associate only with evidence. |
| Display candidate is unsupported parse | Preserve display placement without upgrading recognition. |
| Equation inside table cell/exercise | Preserve owner; do not hoist to page-level equation. |
| Cross-page equation | Emit local endpoint/handoff; PD-19 owns joining. |
| Parser reaches alternative/depth/time limit | Preserve partial result and explicit resource-limit outcome. |

---

## 15. Risks, alternatives and decisions to close

### Risks

1. **V1 contract gap:** current Equation is a LaTeX/MathML string payload and V1 imports legacy ContentBlock; it cannot preserve the evidence and alternatives required here.
2. **Grammar overreach:** broad symbol/unit/element vocabularies can create false positives in ordinary prose.
3. **Ambiguity explosion:** generalized parsing can consume unbounded time/memory without explicit caps and packed alternatives.
4. **False script attachment:** baseline/font/rotation variation can attach superscripts/subscripts to the wrong base or misclassify footnotes.
5. **Geometry false positives:** table rules, underlines, diagram paths and page decoration can resemble mathematical structures.
6. **Semantic leakage:** developers may turn a notation-family match into a claim about physical meaning, chemical identity or correctness.
7. **Mixed-content loss:** flattening or duplicate emission can detach formulae from prose, units, conditions or worked examples.
8. **Display grouping errors:** aligned derivation steps can be merged into one expression; nearby independent equations can be joined.
9. **Renderer mismatch:** a valid parse may not reproduce original spacing, glyphs, fonts or 2-D layout; LaTeX output alone is not a fidelity guarantee.
10. **Cross-specialist coupling:** feeding SD-07 Phase 2 output back into SD-05 creates a cycle and risks self-confirming recognition.
11. **Unknown glyph/font behavior:** Type 3 or custom fonts may expose insufficient Unicode identity; PD-23/PD-01 evidence may be required.
12. **Corpus bias:** common textbook algebra may pass while chemistry, rotated notation, unusual fonts or complex layouts fail.

### Alternatives considered

| Alternative | Decision | Reason |
|---|---|---|
| Convert every candidate directly to LaTeX | Reject as source of truth | Loses character identity, alternatives, geometry and exact provenance. |
| Use independent math/physics/chemistry recognizers in sequence | Reject | Notation families compose; sequential pipelines create inconsistent tokenization and precedence. |
| Use an LLM to infer missing symbols/meaning | Reject for source reconstruction | Cannot establish source facts; semantic plausibility is not evidence. |
| Treat every raised/lowered character as exponent/subscript | Reject | Footnotes, charges, isotopes, indices and atom counts differ. |
| Infer fractions/matrices from flattened text alone | Reject | Two-dimensional relationships require geometry and component evidence. |
| Use display centering as the sole classifier | Reject | Headings, captions and isolated variables may be centered. |
| Merge all aligned equations into one expression | Reject | Derivation steps remain separate expressions with relationships. |
| Preserve source evidence and emit bounded typed alternatives | Adopt | Keeps source fidelity, uncertainty and deterministic processing visible. |

### Decisions required before implementation

- Generalized parser implementation (Earley-style vs GLR-style) and packed-forest strategy.
- Initial grammar production inventory and explicit identifier/unit/element-symbol convention profiles.
- Precedence/associativity profiles and their versioning.
- Maximum candidate/token/depth/alternative/time/memory limits.
- Neutral SD-06 source/coordinate/baseline and measurement-uncertainty contract, including explicit abstention when no defensible error bound exists; a corpus may expose counterexamples but must not be used to invent a universal cutoff.
- SD-07 neutral geometry and candidate-bound structure contracts, including hard structural predicates, source-frame/precision provenance and explicit unresolved behavior; no proximity-only or corpus-fitted score threshold.
- Typed V1 expression graph vs typed expression records; canonical mixed-content representation.
- Derived LaTeX/MathML generation policy and renderer fidelity requirements.
- Chemistry tokenization boundaries and exact initial scope for formula/reaction notation.
- Whether any future chemical structural diagram interpretation warrants a separate solution design.
- Corpus selection, adjudication process and per-capability acceptance thresholds.
- Integration with Phase 2 table cells, Phase 3 figures/graphics and PD-18/PD-19 ownership boundaries.

---

## 16. Dependencies and phase boundary

**Required:** approved Phase 1 source session/mapper/source mould and character/glyph evidence; V1 canonical model/builder; PD-00–PD-04 source context, character identity, reading order, grouping and geometry; SD-05–SD-09; Phase 2 table/content interfaces; Phase 3 image/vector/figure observation references; PD-20–PD-23 for ambiguity, provenance, completeness and font/glyph characterization.

**Consumed but not owned:** PD-18 page/column layout; PD-19 cross-region/cross-page relationships; PD-23 font/resource/glyph characterization where needed.

Phase 4 implementation must not start until:
1. Phase 1 mapper and source capture profile are qualified for required text/glyph/geometry/drawing evidence;
2. the typed V1 notation/expression/mixed-content/display contract is approved;
3. Phase 2 table-cell and Phase 3 graphic references are stable enough to consume;
4. parser grammar/profile and resource-bound decisions are recorded;
5. representative math, physics and chemistry corpus and adjudication oracle are approved;
6. renderer/fallback and certification expectations are explicit.

This document is a design deliverable only. It does not authorize production code, model changes, tests, migrations, persistence/API changes or runtime configuration.

---

## 17. Repository and solution sources reviewed

**Solution designs**
- `docs/chatgpt/ideas/solutions/sd-05-mathematical-content-recognition.md`
- `docs/chatgpt/ideas/solutions/sd-06-subscript-and-superscript-reconstruction.md`
- `docs/chatgpt/ideas/solutions/sd-07-mathematical-expression-structure.md`
- `docs/chatgpt/ideas/solutions/sd-08-inline-mathematics-and-prose-interleaving.md`
- `docs/chatgpt/ideas/solutions/sd-09-display-mathematics-and-equation-layout.md`

**Pipeline V1 and prior phase designs**
- `docs/chatgpt/designs/canonical-document-assessment/09-pipeline-v1-independent-architecture.md`
- `docs/chatgpt/designs/canonical-document-assessment/10-pipeline-v1-phase-2-table-reconstruction.md`
- `docs/chatgpt/designs/canonical-document-assessment/11-pipeline-v1-phase-3-figure-image-graphic-reconstruction.md`
- `docs/chatgpt/designs/canonical-document-contract-v1.md`

**Repository model/source baseline**
- `src/learning_platform/models/v1/document.py`
- `src/learning_platform/models/document.py`
- `src/learning_platform/pipeline/document/mapper/pdfmapperpmp_to_cd_mapper.py`
- `src/learning_platform/pipeline/document/extraction/models.py`

**Status note:** This deliverable changes design documentation only. It does not create Pipeline V1 production modules, model code, mapper code, tests, migrations, persistence/API contracts or runtime configuration.


#### Physics and quantity recognition algorithm

1. Lexicalize exact unit symbols from the versioned registry while retaining identifier/symbol alternatives. Multi-character symbols such as °C must preserve one-token or contiguous multi-token source spans.
2. Compose UnitExpression from configured unit atoms, products, quotients, juxtaposition and powers. Superscript powers require SD-06/M3 attachment evidence.
3. Compose Quantity from a measured value and UnitExpression. A supported plus-minus tolerance attaches to the measured value; preserve generic arithmetic alternatives.
4. Compose physics-style candidates only through explicit syntax-pattern rules over recognized quantities, vector/tensor notation, configured derivatives/operators and attached uncertainty. Do not treat any relation or calculus-family label as sufficient by itself.
5. Always retain the generic mathematical relation. A physics-style pattern is an additional syntax label, not semantic interpretation.
6. Keep the legacy PhysicsExpressionProfile as descriptive hints; it does not change domain_classification.

No dimensional analysis, unit conversion, law matching, variable-role inference or scientific correctness check is performed.

**Implementation/design synchronization (2026-12-18):** The current V1 code does not yet satisfy this target algorithm: its finite 44-symbol unit vocabulary omits the approved `20 °C` case; the lexicalizer does not compose degree-sign plus `C` into a compound unit candidate; the grammar has no measured-value uncertainty/tolerance production; and physics-style retention is still based on a broad relation/family gate. The detailed source findings, target composition and acceptance tests are maintained in SD-05 §18 and Part 24 §28. The `F=ma` and `v²=u²+2as` physics-pattern expectations remain unresolved against PHY-01; generic algebra remains required and neither pattern is accepted until the matrix/test decision and negative controls are adjudicated.


### 10.6 Calculus composition and bounded parse projection

Represent definite and indefinite integrals compositionally. An IntegralApplication links an IntegralOperator, optional IntegralBounds, IntegralBody and DifferentialAttachment. Lower and upper bounds are separate source-addressed attachments; the integrand is separate from the differential symbol and variable. An indefinite integral has no bounds. Do not evaluate or simplify the expression.

A DifferentialTerm may be a complete notation region when the requested source region is exactly that term. When it is only the suffix of a full integral, it is a partial root/substructure and must not be projected as a competing complete Content result.

The Earley result's complete root reference is the primary public parse root. Other Content roots are partial intervals. Materialize the complete root first; partial roots are preserved separately and use separate projection/limit accounting. A partial span reaching its alternative cap must not set the complete parse's limit status. Apply public AST limits after root selection and structural deduplication.

Structural identity includes node kind, exact interval, ordered source token IDs, child structure, family/profile assignment and meaning-bearing attributes. Production IDs are derivation provenance, not semantic identity. Preserve exact duplicate-production provenance when equivalent structures are merged. Preserve genuinely different convention profiles at the node where each applies.

The Earley/SPPF forest remains authoritative. AST materialization is a bounded projection; a projection limit cannot erase a complete root or its source-token coverage. Do not increase the existing parser, materialization or public-projection limits to compensate for incorrect root selection or duplicate derivations.

# 24 — Pipeline V1 P4 Stage 4_M: Mathematical and Scientific Notation Design

**Status:** M.0 and M.1 closed within their recorded boundaries; Stage 4_M.2 bounded notation recognition is planned in Part 28; later composition, display layout, rendering and certification remain gated  
**Decision date:** 2026-12-14  
**Repository baseline:** `feat/dev_canonical_model_impl_p4`  
**Scope:** P4 Stage 4_M mathematical/scientific notation capability, including standalone expressions, paragraph interleaving, list-item/worked-step content and table-cell content  
**Primary solution contracts:** SD-05 through SD-09  
**Related architecture:** Parts 09, 10, 11, 12, 14–20, 20a, 22 and Canonical Document Contract v1

---

## 1. Executive decision

Mathematical and scientific notation is pulled forward as **P4 Stage 4_M**, immediately after the already sequenced text-flow, list and footnote stages and before **Stage 4_T textbook table certification**.

This is a dependency change, not a cosmetic renumbering. Textbook table fidelity cannot be certified while formulae, scripts, operators, fractions, units, chemical notation and display equations inside table cells are not represented by the same qualified capability used elsewhere in the document.

Stage 4_M must qualify one shared notation capability across four existing owner contexts:

1. **Standalone notation:** an independent inline or display expression with its own source-backed identity and layout.
2. **Paragraphs:** prose and inline/display notation interleaved without rewriting, detaching or reordering either.
3. **Lists:** notation inside list-item content and worked-problem steps, preserving item ownership and step order.
4. **Tables:** notation inside independently established table cells, preserving row/cell ownership and rich cell sequence.

The same notation representation and grammar apply in all four contexts. Context adapters may differ; there must not be four independent math parsers.

**Stage 4_M is a source-reconstruction capability, not a symbolic reasoning engine.** It records what the source presents, the evidence supporting its structure, the alternatives that remain, and the rendering projections that can be derived. It does not solve, simplify, balance, validate or silently correct mathematics or science.

Stage 4_T may continue detector, boundary, topology and non-mathematical table work. It may not claim textbook mixed-content table certification until Stage 4_M has passed all four owner-context gates, including table-cell notation.

This document consolidates the earlier Phase 4 architecture in Part 12, the focused solution designs SD-05–SD-09, the LaTeX vocabulary/solution bank, and the earlier domain-aware scientific-equation proposal. It operationalizes those designs for the current P1–P3/P4 repository state. Where historical documents assume a legacy model or legacy parser, the current V1 repository contracts and the decisions below take precedence.

## 2. Current-state assessment

### 2.1 Verified Pipeline V1 foundation

The current branch provides the following relevant substrate:

- P1 owns the PyMuPDF document/page capture session and sealed archive. The current capture path preserves unsorted RAWDICT text observations, typed text span observations and source addresses, page geometry/coordinate metadata, drawing observations, links, annotations, widgets, text trace and bbox-log evidence when available.
- P2 builds the source observation index from the sealed archive and supports reverse resolution. Stage 4_M must consume these resolved observations; it must not reopen the PDF or create a second extraction pass.
- P3 provides material claims, evidence, alternatives, dependency scope, abstention and review contracts.
- The V1 mapper creates immutable baseline CanonicalDocument A. Specialists collectively build one B through the V1 mould/builder boundary. A is never mutated.
- The P1/P2/P4 table vertical slice can reconstruct table candidates and compose explicitly selected table/row/cell owners into B. It is a fail-closed foundation, not a certified table family: cell-level source adjudication remains incomplete, equation/list cell content is not yet composed as typed content, and cross-cell source splitting is not implemented. Textbook mixed-content certification remains gated.
- Stage 1 TextFlow has a stage-local qualification record. Stage 2 list reconstruction has an initial implementation record, but its authored tests have not yet been executed, its real-PDF adjudication gate remains open, and orchestration integration is not complete. Stage 3 footnote reconstruction is implemented but remains pending stage-local execution and real-PDF positive-case qualification. These stages are the intended owners for paragraph, list-item and footnote boundaries.

The current V1 canonical model is not yet a complete math model. In `src/learning_platform/models/v1/document.py`, `EquationPayload` currently carries optional `latex`, `mathml`, `plain_text`, a display flag and a label. That is useful as a lightweight projection but does not, by itself, represent source token identity, parse alternatives, script attachments, expression-internal geometry, mixed-content atom accounting, display-line groups or independent reconstruction/rendering outcomes.

The canonical element hierarchy already includes paragraph, text segment, equation, list/list item, table/row/cell and graphic-related element kinds. The design should evolve this existing V1 hierarchy and its typed payload/relationship contracts; it must not create a second CanonicalDocument, a parallel sentence tree or a separate document envelope.

### 2.2 Historical GPT design assumptions that require care

The earlier 2026-11-30 scientific-equation proposal describes a legacy path and references legacy modules such as `markers.py`, `math_helper.py`, `math_reconstruction.py`, `emit.py` and the legacy `Equation` content model. It proposes building domain-aware profiles around an existing geometry-aware parser.

That document remains useful for its domain scope, status separation, symbol-registry governance, chemistry/physics constraints, worked-problem representation, security and resource limits. It is **not evidence that those legacy modules are part of the V1 execution path**, and it does not authorize importing the legacy pipeline into V1. The V1 design must independently qualify its contracts against the current capture archive, P2 resolver and CanonicalDocument V1 model.

The 2026-12-07 LaTeX symbol vocabulary and equation reconstruction solution bank is a research vocabulary and solution bank, not a fixed glyph set or a mandate to reproduce LaTeX commands. It correctly separates authoring commands, rendered glyphs/layout and mathematical/scientific roles. V1 observes rendered source evidence; it generally cannot recover the author's original TeX commands or macro definitions.

### 2.3 Strengths and gaps

**Strengths**
- Source evidence, interpretation, verification and canonical projection already have separate architectural boundaries.
- Capture is immutable and archive-backed; P2 identity and P3 evidence contracts are reusable.
- The canonical hierarchy permits Equation elements under paragraphs, list items and table cells. That structural permission is not evidence that all owner adapters or table-cell equation composition are implemented or qualified.
- The focused SD-05–SD-09 designs define acyclic specialist responsibilities and extensive adversarial behavior.
- The existing table implementation provides a concrete target for cell-owner integration rather than requiring math to invent table topology.

**Gaps**
- V1 notation-related modules already provide an archive-backed spatial evidence view, owner attribution and geometric candidate relationships, source-addressed tokenization/lexical alternatives with a limited grammar, and bounded fraction/script decisions. These are foundations, not a registered end-to-end Stage 4_M specialist.
- No typed canonical notation artifact or shared notation composition adapter is qualified; the existing Equation payload is too shallow for source-faithful reconstruction.
- The current grammar and resolver remain narrow; they do not provide the generalized compositional grammar or complete global resolver described by the target design.
- The actual captured source modalities are not uniformly sufficient for every proposed notation capability; capture profile qualification must name what is available and what is missing.
- The selected real-PDF corpus contains useful physics, chemistry, quantities and equation examples, but independent visual/cell-level adjudication is incomplete.
- Rendering parity and source-render fallback behavior are not yet certified.
- Generalized parser selection, grammar coverage, convention profiles and resource limits remain design/prototype decisions.

## 3. Goals, non-goals and capability boundary

### 3.1 Reuse as architectural concepts

The isolated equation-processing prototype was built to investigate the logic and expose failure modes for Stage 4_M. It is a research artifact, not a production subsystem, implementation template or alternate pipeline. Its value is the architectural knowledge and experimental evidence recorded in its code, fixtures, reports and tests.

Carry forward these concepts into the V1 design:

- **Page-wide spatial map:** consider the complete set of already captured observations together, rather than treating provider text blocks or isolated equation boxes as semantic units.
- **Revisable region hypotheses:** use overlapping candidate regions to organize analysis. A region is a hypothesis, not a source owner, hard partition or replacement for page identity or established canonical owner boundaries. Region and column membership remain spatial context, not hard ownership boundaries.
- **Symbol/primitive relationship candidates:** represent possible relationships among existing text, glyph, drawing and image observations, retaining the evidence and source references for each candidate.
- **LOS and non-LOS exploration:** retain line-of-sight, blocked-line-of-sight and other geometric relationships as candidate-generation evidence. Neither visibility nor proximity establishes a mathematical relationship; an obscured relationship must not be discarded solely because LOS is blocked.
- **Global constraint-aware resolution:** evaluate compatible candidate relationships together, including component exclusivity, source order, grammar compatibility, nesting and existing owner boundaries, rather than making independent nearest-neighbour attachments.
- **Symbol Layout Tree (SLT) and bounded alternatives:** represent reconstructed expression structure separately from source observations and the canonical document hierarchy. Preserve competing structures and unresolved components when evidence does not select one.
- **Determinism and explicit limits:** make the same inputs/profile produce reproducible candidates and decisions; report bounded-work/alternative limits explicitly.
- **Adversarial evaluation:** retain positive, negative, ambiguous and incomplete cases, including blocked/misleading LOS and conflicting structural hypotheses, as regression evidence.

These are concepts to preserve and qualify. They do not require production to reproduce the prototype's classes, data structures, algorithms or current behavior.

### 3.2 Adapt before production use

Stage 4_M is a continuation of the existing Pipeline V1 processing flow. It consumes the observations and established ownership produced upstream; it does not perform source capture again, reopen the PDF, independently extract content, or create a parallel source-observation stream.

Before any prototype-derived concept is used in production, adapt it to the following V1 boundaries:

- **Use the existing evidence authority.** Resolve source observations from the sealed P1 archive through P2. A derived spatial map is an index/view over those existing observations; it is not a new capture result or a second source of truth.
- **Preserve upstream identities.** Every candidate node and relationship must refer back to the existing P2-resolvable source observation. For nested content inside a captured facet, retain the exact archive/facet locator and nested position; do not mint replacement source identities or pretend that collection members are independent P1 observations.
- **Consume existing page layout and owner context.** Use the coordinate-based page map and page-level region traversal produced by SD-18 once that output is wired into the upstream producer sequence; the current page-layout baseline is not yet integrated into the complete table-to-TextFlow sequence (see §17.2). Combine it with paragraph, list-item and table-cell boundaries established by their owning Pipeline V1 stages. Stage 4_M must not rediscover, replace or reprocess those structures. Region and column membership are spatial context, not automatic hard ownership boundaries.
- **Keep evidence and interpretation distinct.** Neutral geometry records measured facts; recognition produces lexical/grammar candidates; relationship resolution produces notation structure. A derived candidate or SLT node is an interpretation with provenance, not a newly observed source fact.
- **Use V1 claim and result contracts.** Record material decisions, alternatives, dependencies, evidence, method/version and abstention through P3 and the existing specialist result/accounting boundaries. Do not transplant prototype confidence weights or promote a heuristic ranking to a claim assessment.
- **Project into the existing A/B model.** Preserve immutable CanonicalDocument A and contribute to the single CanonicalDocument B through the established builder and owner contracts. The SLT is an internal notation interpretation artifact, not a second document tree.
- **Respect capture-profile limits.** Use only facets and detail actually present in the archived capture. Missing, unsupported or incomplete evidence remains explicit. If a required capability is genuinely absent, document the evidence gap and obtain a separately approved, versioned P1 extension; P4 must not compensate by reopening or reprocessing the PDF.
- **Requalify algorithms against V1 evidence.** Prototype results and fixtures guide experiments, but each production rule must be versioned and evaluated against source-adjudicated positive, negative and ambiguous cases. Discard or redesign any approach whose assumptions conflict with V1 provenance, owner boundaries, P3 evidence rules or source-accounting requirements.

No prototype module is imported as a production dependency merely because it exists. Reuse is selective and evidence-driven: retain the learning, adapt the interface, and independently qualify the production behavior.

### 3.3 Goals

Stage 4_M must:

- Recognize source-backed mathematical/scientific candidate regions without using a single regex or a language-model guess as proof.
- Preserve original characters, glyph/source references, geometry, font/style facts, direction, SD-18 page-level traversal references, PD-02 text-local sequence and drawing/image references.
- Produce bounded lexical and syntactic alternatives using one compositional grammar.
- Reconstruct supported scripts, fractions, radicals, delimiters, matrices/arrays, operator limits and vector accents only when source evidence supports their component relationships.
- Distinguish inline notation from display placement without conflating placement with recognition.
- Preserve multi-line equations, aligned derivations, equation systems and independent neighboring equations as distinct structures or explicit alternatives.
- Interleave notation with prose, list content and table-cell content inside the already established owner.
- Preserve equations and notation within physics/chemistry worked examples without inventing meaning, missing steps, coefficients, units or signs.
- Emit typed, deterministic, source-addressed intermediate artifacts and canonical projections.
- Account for every declared text/graphic terminal unit exactly once or explicitly record unresolved, unsupported, unavailable, excluded or failed outcomes.
- Retain a faithful source-render/image fallback only when the required raster/crop is present in an approved, versioned P1 archive profile and that capability is qualified. Until then, report fallback as unavailable; do not reopen the PDF to create one.

### 3.4 Explicit non-goals

- Equation solving, symbolic simplification, proof checking, algebraic equivalence or mathematical correctness.
- Dimensional analysis, unit conversion, physical-law validation or inference of what a variable means.
- Chemical balancing, reaction-mechanism inference, molecular property validation or chemistry correctness.
- OCR/vision reconstruction of image-only formulas, scanned equations or unknown glyphs.
- Chemical skeletal/bond-line structure interpretation; these remain Phase 3 graphic content.
- General font engine implementation; targeted font/glyph investigation is owned by the relevant source/glyph capability.
- Cross-page equation continuation, cross-page systems or document-wide equation-reference resolution; PD-19/P5 owns these.
- Rebuilding page/column layout; consume the coordinate-based page map and page-level region traversal established by SD-18.
- Replacing table topology, list hierarchy, paragraph composition or source inventory.
- Generating instructional explanations or transforming source content into a pedagogical solution.

### 3.5 Domain meaning is deliberately constrained

**Mathematics:** recognize configured notation syntax and its source-supported structure. Do not claim theorem validity or evaluate the expression.

**Physics:** recognize explicit syntax-pattern alternatives involving quantities/units, vectors, derivatives, operators, relations and attached uncertainty. Preserve generic algebra. A pattern such as `F=ma` may be both generic algebra and a physics-style pattern only if the exact syntax template and negative controls are approved; its physical meaning is not proven by those characters alone.

**Chemistry:** recognize case-sensitive element-symbol candidates, formula groups, atom-count scripts, charges/isotopes, coefficients, species separators, reaction arrows, phases and supported arrow conditions. Ordinary words that resemble element symbols remain ambiguous without sufficient source structure.

**Scientific graphics:** retain paths, arrows, diagrams and image-backed marks as graphic observations. A nearby formula must not synthesize text or molecular connectivity from strokes.

## 4. Architectural principles and ownership

The governing model is:

1. **Capture facts:** immutable source observations from P1.
2. **Inventory:** P2 stable source identities, reverse resolution and profile-relative coverage.
3. **Claims:** P3 material decisions, alternatives, evidence and abstention.
4. **Neutral evidence:** position, baseline, geometry, drawing and paint facts without mathematical-role labels.
5. **Notation interpretation:** lexical identity, grammar productions, parse alternatives and supported expression structure.
6. **Owner composition:** exact inline sequence inside paragraph/list-item/table-cell owners and separate display layout.
7. **Canonical projection:** typed V1 content/relationships into B.
8. **Reconciliation/certification:** source-atom accounting, lineage, capability profile and corpus evidence.

No stage may silently perform another stage's responsibility because a preferred input is missing. Missing evidence reduces the supported outcome; it does not authorize guessing.

**Governing principle:** Preserve everything. Interpret only what the evidence supports. Never guess. Never silently discard. Never certify what has not been independently verified.

**Prototype exploration guidance (not a contract-level prohibition):** Begin with source-backed structural evidence and explicit relationships. Avoid introducing arbitrary numeric thresholds, proximity scores, confidence scores, weighted rankings or nearest-candidate selection as shortcuts before the corpus demonstrates a need. If an experiment evaluates these approaches, isolate and version it, retain its inputs and outputs, and measure its behavior against independently annotated positive and negative cases. Do not silently promote an experimental result into canonical truth. Preserve measurements as evidence, retain competing interpretations where they remain plausible, and make abstention an available outcome. Resource limits are operational safeguards, not evidence and not permission to discard unprocessed source atoms.

### 4.1 Single source mould and no PDF reopening

P1's sealed archive is the sole source evidence authority. Stage 4_M resolves source observations through P2 and may use deterministic test adapters that construct the same input contract. It must not call PyMuPDF, reopen the source PDF or derive a second source identity stream.

### 4.2 One canonical document A/B boundary

A remains immutable. Stage 4_M emits typed intermediate artifacts and contributes to the one B document. It must not create a second CanonicalDocument or a mutable shadow document tree. Every canonical transformation preserves the established origin/composite identity and complete split/merge ancestry rules in Canonical Document Contract v1.

### 4.3 Evidence production and joint notation inference

Evidence production is acyclic; notation interpretation is not parse-first/geometry-second. The prior sequential flow is superseded.

P1 sealed source observations + P2 source index + PD-00/page context
  -> independent SD-06 neutral script measurements/candidates
  -> independent SD-07 Phase 1 page map, primitives and spatial candidates
  -> parallel SD-05 lexical/grammar hypotheses and SD-07 structural hypotheses
  -> one joint syntax–geometry candidate graph and bounded constraint solver
  -> SD-08 inline interleaving and SD-09 display layout
  -> owner-specific composition and the existing CanonicalDocument B builder
  -> source reconciliation and capability certification.

Rules:
- Geometry may seed a candidate notation region or component group before a complete text parse exists.
- Grammar role slots and operand boundaries constrain geometric membership and scope.
- Geometric candidates constrain lexical/grammar alternatives and may expose parse candidates that a flattened text stream cannot represent.
- The joint solver is bounded, deterministic and source-addressed; it is not a cyclic call chain between specialists.
- SD-08/SD-09 consume the joint notation artifact; they do not independently reconstruct internal expression structure.
- Missing evidence and resource bounds preserve alternatives and explicit partial/unresolved outcomes.

### 4.4 Joint page-map, grammar and symbol-layout graph architecture

Stage 4_M uses one joint syntax–geometry reconstruction engine over the page-wide source-observation map. The engine combines three complementary sources: the page map (what was observed and where), lexical/grammar hypotheses (what text/glyph interpretations and syntactic roles are possible), and the symbol-layout graph (what components may be geometrically related). These are not serial recognition stages. Grammar and geometric structure hypotheses are generated independently where possible, then constrain one another inside one bounded global solver.

#### A. Immutable page evidence and candidate regions

- Build one page-coordinate-space inventory from relevant P1/P2 observations: text characters/spans, glyph/source identities, drawing primitives/path items, image placements, clipping/group/paint evidence where captured, and page/line/column context.
- Preserve original source identities, coordinate frames, transformations, geometry, direction/wmode, style, provider grouping and paint sequence. The map is an index over immutable observations, not a replacement for them.
- Maintain a spatial index for efficient candidate lookup. The index/grid is not a semantic partition and must not define mathematical membership.
- Discover overlapping, revisable region hypotheses from text density, alignment, baseline continuity, drawing geometry, whitespace, enclosure and existing owner context. A region is a hypothesis; it may be seeded by geometry before grammar recognizes text and revised by grammar/structure constraints.
- Permit candidate relationships to cross region-hypothesis and column boundaries when source geometry and the existing owner context support them. Never cross page identity or an established hard content-owner boundary without an explicit upstream relationship contract.

#### B. Independent lexical/grammar and geometry hypotheses

The lexical/grammar side preserves source-addressed text atoms and lexical alternatives; runs bounded Earley over ordered text-token streams/intervals; retains SPPF/root references; and exposes provisional productions, operand boundaries and typed role slots such as numerator, denominator, radicand, script base, operator limit, row/cell, vector accent and reaction condition. Earley remains a linear-token parser, not a general graph parser.

The geometry side creates nodes for text atoms/runs, script observations, drawing primitives/path items, image components and framework-provided math components. It proposes relations such as local writing-order continuation, same-baseline, above/below, overlap, enclosure/containment, candidate base attachment, possible separator/operand grouping, row/column alignment and arrow/accent attachment. Each relation retains exact endpoints, coordinate frame/transform, raw measurements, local basis, intervening/occluding observations, producer/version and evidence status. LOS generates candidates; it is neither necessary nor sufficient for membership.

Geometry may seed a candidate notation region and propose ordered operand-group intervals without a complete text parse. The joint solver asks Earley to parse those text groups, then binds the resulting roots to non-text separators/scripts/paths through graph constraints. Grammar may constrain the extent and roles of a geometry-seeded candidate; parse roots may constrain the geometry. A text parser is not asked to consume a non-contiguous path/image edge as if it were a character token.

#### C. Joint constraint propagation and global resolution

Construct a shared source-addressed candidate graph whose nodes/edges retain lexical, grammatical and geometric hypotheses. The solver runs a deterministic bounded agenda:
1. Seed it with lexical alternatives, grammar roots, neutral primitives and geometric relation candidates.
2. For each grammar production/root, expose required role slots and source-boundary constraints; request geometric candidates and candidate operand groups where the production is spatial.
3. For each geometry-seeded operand group, ask Earley to parse its ordered text-token stream within the declared bounds; bind returned SPPF roots to the geometric candidate through explicit role constraints. For each parse-root boundary, constrain the geometry group and separator/radicand/script scope. Do not label a primitive solely from its shape.
4. Propagate source order, coordinate-frame compatibility, owner scope, operand membership, nesting, component reuse/exclusivity and grammar well-formedness constraints.
5. Recompute only affected candidates when a new constraint arrives. Preserve the derivation/provenance of every change; do not mutate or delete original evidence.
6. Resolve globally. Accept a structure only when its declared syntax and geometric preconditions hold and the remaining supported assignment is unique under the versioned resolution policy. Preserve competing globally consistent assignments as packed alternatives.
7. Stop at a fixed point or explicit agenda/edge/forest/search/time bound. On a bound, return the current graph/forest with incomplete-resolution status and exact unprocessed-work accounting.

This is a bounded fixed-point/constraint process, not recursive calls between SD-05 and SD-07. It must not use a nearest-neighbor choice, LOS, a bounding envelope, font-size similarity or one geometric measurement as the sole acceptance rule. A deterministic objective or calibrated evidence model may order search, but it cannot silently collapse unresolved alternatives.

#### D. Examples of joint structural constraints

- **Fraction:** a horizontal stroke can seed a separator hypothesis; above/below operand groups can be generated from geometry. Grammar must parse compatible numerator and denominator expressions, and their source/geometry membership must satisfy the fraction rule. A minus sign, underline or table rule remains a competing alternative until complete evidence distinguishes it.
- **Radical:** a radical glyph/path seeds a root-sign candidate; geometry proposes radicand scope; grammar determines which expression can fill that scope and where the vinculum ends.
- **Script:** geometry proposes raised/lowered/base attachment candidates; grammar determines whether a base/role combination is an exponent, index, charge, isotope or atom count. A native superscript flag is only one source observation.
- **Matrix/array:** geometry proposes row/column/cell groups; grammar and delimiter candidates constrain the matrix/array interpretation. Do not invent empty cells or infer matrix structure from repeated proximity alone.
- **Vector accent/operator limit:** source glyph/path and relative position generate candidate attachments; grammar supplies admissible operand/operator roles.
- **Chemistry reaction condition:** a condition above/below an arrow may be non-contiguous in source order; geometry proposes the attachment and reaction grammar constrains whether it can be a condition rather than an independent annotation.

#### E. Alternatives, feedback and invariants

- Keep candidate edges, parse roots, joint structures, rejected constraints and unresolved alternatives separately inspectable.
- A component may participate in nested structures only when parent/child membership is supported; competing interpretations may share source observations in separate packed alternatives.
- Region hypotheses may be expanded/revised during the joint solve; source observations are never consumed or rewritten by the hypothesis.
- No joint solver may cross a hard owner boundary. Region/column membership is context, not a substitute for the established owner.
- The output is one notation interpretation artifact referenced by the existing canonical owner. It is not a second document hierarchy or a general semantic graph.
- Rendering, inline interleaving and display grouping consume the resolved artifact; they do not feed structural decisions back into the same solve.

A learned graph parser may be evaluated later against this deterministic baseline on independently annotated held-out cases. It must preserve alternatives, expose evidence/provenance and obey the same resource/owner invariants.

#### F. Parser/graph interface and candidate records

Keep the responsibilities technically honest:

- The bounded Earley/SPPF parser consumes an ordered text-token stream or a source-addressed ordered token interval. It does not parse arbitrary non-contiguous path/image graph edges as though they were character terminals.
- Geometry may create an operand-group candidate consisting of an ordered set/sequence of source text observations. The joint solver submits that candidate as a bounded parse request; the parser returns zero, one or more SPPF roots with exact token/source intervals and complete/partial status.
- The joint solver binds those roots to geometric structures through explicit role slots and constraints. A fraction node references a separator candidate plus numerator/denominator parse roots; a script node references base and script parse roots plus the measured attachment candidate; a matrix references cell parse roots plus row/column relations.
- Parse roots can constrain geometric extents and component ownership. Geometric candidates can seed parse intervals and expose grammar hypotheses that a flattened owner-line parse would not discover. The two directions are tested independently.
- If a geometry candidate has no parseable text group (image-only, unknown glyph, unsupported symbol), retain a geometry-backed partial candidate with unresolved lexical identity; do not manufacture a token or discard the spatial structure.

A minimum candidate/constraint record carries:
- stable ID derived from source references, candidate kind/role, producer and rule/profile version;
- exact source observation IDs and P2 locators, including nested source paths;
- page/owner scope, coordinate frame/transform and local writing basis where applicable;
- source-order interval or ordered source-member list;
- raw geometry and derived measurements with method/version;
- candidate kind, possible roles, and evidence status;
- related parse-root IDs, geometry-edge IDs and grammar role-slot IDs;
- supporting, contradicting and intervening observations;
- accepted/rejected/unresolved/unprocessed disposition and reason;
- deterministic provenance/iteration identity.

A constraint record carries its stable ID, constraint kind, endpoints/role slots, hard-or-soft classification, evidence references, predicate/rule version, disposition and reason. Hard constraints include source identity, page identity, owner boundary, compatible coordinate frame and grammar well-formedness. Geometric relations, local alignment/overlap, LOS/non-LOS and grammar-role compatibility are evaluated by versioned structural predicates; they are not silently promoted to hard constraints without a documented reason.

#### G. Deterministic joint-resolution algorithm and limits

1. Freeze the source inventory and build stable text-order sequences and a spatial index. Never mutate source observations.
2. Generate neutral geometric primitives and candidate relations page-wide within bounded owner/source scopes. Region hypotheses may overlap and are not hard containers.
3. Generate ordinary owner/line parse requests plus geometry-seeded operand-group parse requests. Deduplicate requests by stable source-member sequence, grammar/profile version and parser configuration.
4. Run bounded Earley/SPPF on each ordered token stream; preserve all admitted roots and exact intervals. A parser interval request that reaches a chart/forest bound returns an explicit incomplete result.
5. Convert grammar roots into role slots and structural candidate hypotheses. Join those with geometric candidate components and record every supporting/contradicting constraint.
6. Propagate hard constraints first, then evaluate versioned geometric/syntactic predicates. Recompute only affected candidates when a new constraint is added; keep prior hypotheses and decisions as provenance rather than deleting them.
7. Resolve globally using deterministic constraint propagation followed by bounded branching/search only where necessary. The stable agenda order is based on page, owner, source order and stable candidate IDs, never hash iteration or worker completion order.
8. Accept a structure only when all declared prerequisites hold and the selected interpretation is unique under the versioned policy. Preserve competing globally consistent structures as packed alternatives. A score/objective may order exploration if independently validated, but cannot force an unsupported tie-break.
9. Stop at a fixed point or explicit parser-query, chart, forest, candidate-edge, agenda, branch, iteration, wall-time or memory bound. Report each limit separately with unprocessed-work accounting; never collapse all limits into one generic parser failure.

For a fraction, geometry first proposes a separator and above/below operand groups. Earley parses the ordered text in each group. The graph solver binds the roots to numerator and denominator roles, tests separator extent/visibility/alignment and negative controls, then resolves nested/competing bars globally. A minus sign, underline or table rule remains a competing geometric candidate until the combined evidence distinguishes it.

For a script, SD-06 proposes measured position and candidate bases. The parser supplies base/script roots for the relevant ordered token groups. The joint solver tests grammar role compatibility (exponent/index/charge/isotope/atom count), geometric attachment and owner/source constraints. A native superscript flag is one evidence observation, not a role assignment.

Required ablations: removing geometry must prevent acceptance of a structure that requires spatial evidence while preserving its text parse; removing grammar must leave geometric candidates visible but prevent unsupported semantic roles; disabling geometry-seeded parse requests must demonstrably lose at least one otherwise recoverable candidate. These prove the algorithm is actually joint rather than two sequential systems with decorative links.

### 4.5 Upstream page-layout contract

SD-18 is the upstream producer of the coordinate-based page map and page-level region traversal. Stage 4_M consumes this output as spatial context; it does not require a human-reviewed layout artifact or a trusted review registry.

The complete target page-layout output is intended to contain the page frame and coordinate-space provenance, source-observation references, positioned spatial elements, region/component memberships, overlapping/nested/discontiguous relationships, column and spanning relationships, page-level region traversal, within-region ordering constraints, alternatives/unresolved relations, and source-accounting dispositions. Original P1/P2 observations remain immutable and authoritative. The current implementation baseline covers only the subset and gaps listed in SD-18 §11.

The page map is reconstructed mechanically from the captured P1/P2 observations. Human inspection of original pages/renders is reserved for offline fixture and corpus qualification. Fixture expectations are independently authored test oracles, not production observations, runtime inputs, manual review payloads or source identities.

The current implementation described in SD-18 §11 now provides an initial mechanical baseline: exact P2 locators and region memberships are attached to spatial elements; source-hierarchy region candidates and measured component relationships are retained; direction-aware column candidates and a conservative page-level traversal are derived; and notation candidates carry page-region references, available traversal indexes and column IDs. The manual review contract has been removed. This is not yet the complete SD-18 capability: broader spatial-region discovery, upstream table/figure region integration, full coordinate-transform handling and corpus qualification remain open.

The existing `OrderSequence.region_id` remains an optional, untyped string; it does not by itself define spatial membership, column membership, provenance or traversal. TextFlow/list source sequences remain distinct from SD-18's page-level region traversal and PD-02's text-local sequence. Table `column_index` remains table-local topology and is not a page-column identity.

Notation relationship scope remains bounded by the page and the existing canonical content owner (for example a standalone notation owner, paragraph, list item or table cell). Region/column membership is not an additional hard gate: a valid notation structure may span or cross a region/column hypothesis when the source geometry and owner evidence support it. The page map helps discover and relate observations; it does not define mathematical membership or replace the notation resolver's evidence/grammar constraints.

The current P1 archive preserves the page rectangle, MediaBox, CropBox, rotation and available coordinate-space labels, but does not preserve the complete PDF/MuPDF/page-rotation/derotation transform chain. The page-layout implementation must compare only compatible declared coordinate spaces and must not fabricate missing transforms. Any required capture fact that is absent remains an explicit capability gap and may be addressed only through a separately approved, versioned P1 extension. Stage 4_M must not reopen PDFs, re-extract content or create a parallel evidence stream.

This is an implementation prerequisite, not a claim of SD-18 corpus qualification. The current baseline satisfies only the initial coordinate-map and traversal slice; its remaining coverage and qualification gaps are recorded in SD-18 §11.2. Partial or unresolved traversal is recorded as context and does not block notation candidate generation when page identity and the existing canonical owner boundary have been mechanically validated.

## 5. Specialist responsibilities and processing order

### 5.1 P1/P2 source qualification

Required observations for each declared capability:
- RAWDICT character records with original text, origin/bbox and their parent block/line/span addresses.
- Dict/span/line style, font, size, flags, direction and writing-mode context.
- Exact capture options, clipping/page coordinate context and source ordering.
- Text trace and bbox-log sequence evidence where captured and required.
- Drawing primitives and relevant paint/clip/group context where captured and required.
- Image observations when notation is image-backed; preserve image identity without claiming OCR.
- Existing paragraph/list/table owner source references, page identity, and SD-18 region/column context. Region and column membership are spatial context, not hard ownership boundaries.

The current P1 path has RAWDICT, span, drawing, text-trace and bbox-log evidence, but the Stage 4_M qualification must verify the exact profile/version and facet outcome for each fixture. Text trace is not one-to-one with RAWDICT and must never be joined by array index. Default drawing capture may not expose all extended clipping/group information. The current capture design does not establish a general font-resource inventory or font-program extraction path; use PD-23 targeted font investigation only when a material glyph ambiguity requires it. If a capability depends on evidence not archived, request a narrow, versioned P1 extension before implementation; never reopen the PDF from P4.

### 5.2 SD-06 — neutral script measurements and candidate attachments

For each source-addressed character/run, establish the local writing-direction basis; preserve original coordinates, transforms and provider span grouping; record native TextPage superscript flags separately from measured geometric relations; and retain raw origins/bboxes, local projections, baseline/reference hypotheses and method/version.

Generate candidate script/base-group attachments from source order and geometric relationships even when no notation region has yet been recognized. A missing provider measurement-error bound does not suppress direct coordinate relations or candidate attachments; it makes only precision-dependent threshold/classification unqualified. The joint solver combines this neutral evidence with grammar roles to resolve attachment and notation meaning. SD-06 never independently labels exponent/index/charge/isotope/atom-count semantics.

### 5.3 SD-07 Phase 1 — page-wide neutral spatial map

Build one page-wide map from the complete relevant P1/P2 inventory. Preserve text/path/image source identity, raw geometry, coordinate frames/transforms, direction/wmode, style, provider grouping, paint sequence, clipping/group context and page/owner attribution. Generate overlapping region hypotheses and neutral geometric candidate relations without mathematical-role labels.

Geometry may generate a possible separator, radical-like path, enclosure, arrow-like path, script/base relation, row/column group or above/below operand arrangement before any parser candidate exists. These are hypotheses with raw measurements, endpoints, coordinate provenance, occlusion/intervening evidence and producer/version. LOS and proximity are candidate-generation signals only; retain non-LOS alternatives.

The map and graph are complete evidence views. They do not consume source observations or turn region/column membership into canonical ownership.

### 5.4 SD-05 and SD-07 Phase 2 — joint grammar/geometry reconstruction

SD-05 lexical/grammar hypotheses and SD-07 structural hypotheses are generated independently and resolved together in the Part 24 §4.4 joint solver. The grammar remains bounded Earley over the lexical-token lattice with an SPPF, but spatial productions may consume source-addressed geometric candidate components in addition to text-token edges. The SPPF/joint forest preserves exact text intervals and non-contiguous component references.

For each production, declare text/lexical prerequisites and alternatives; geometric component roles and admissible relations; source/owner and coordinate-frame constraints; component membership, nesting and reuse rules; positive, negative, ambiguous and incomplete outcomes; deterministic work bounds and exact unprocessed accounting.

The solver may use geometry to seed candidate operand groups and request bounded Earley parses even when no complete text parse exists, and may use grammar roots to constrain geometric extent/role. It must not accept a structure from syntax alone when the production requires spatial evidence, or from geometry alone when the production requires a notation grammar role. If one evidence class is unavailable, retain the other as a partial candidate with an explicit reason.

The selected bounded Earley/SPPF parser remains the text grammar engine; this design does not replace it with a second parser. It does require a joint graph/forest interface so non-text components and non-contiguous membership are first-class in the notation result.

### 5.5 Global structural consistency and Symbol Layout Tree

The joint solver applies owner/source, grammar, coordinate, geometric, component-membership, nesting and global consistency constraints. It preserves all globally consistent alternatives when the evidence does not uniquely resolve them. Accepted structures include fractions, radicals, delimiters, matrices/arrays, operator limits, vector accents and configured script/chemistry structures only when their complete role and membership prerequisites are met.

The Symbol Layout Tree (SLT) is the selected structural projection or bounded packed set of alternatives from this joint solve. It retains references to the original candidate graph, grammar roots, geometric components, accepted/rejected/unresolved constraints and rule versions. It is not a separate canonical document tree.

### 5.6 SD-08 — inline interleaving

The interleaving unit is the existing logical owner, not a visual line. Within an owner, walk the established source sequence once:
- emit prose/source atoms unchanged;
- replace only the exact text interval owned by a notation candidate with one reference to the joint notation artifact;
- link non-contiguous graphical/script components through explicit component relationships without pretending they occupy the text interval;
- keep punctuation and whitespace ownership explicit;
- keep units with quantities;
- preserve unresolved candidate intervals and competing boundary alternatives;
- never cross page identity or established hard owner boundaries such as paragraph, list item, table cell, caption or another explicit canonical content owner.

The same interleaving contract is reused for paragraph, list-item and table-cell owners. It is not a new sentence tree or generic recursive content framework.

### 5.7 SD-09 — display layout

Represent display placement as a separate evidence-backed claim. Use established canonical owner membership together with SD-18's explicit page-layout relationships and traversal. Region/column membership supplies spatial context, not an additional hard ownership gate. Preserve spacing, alignment, line arrangement and label positions as observations; do not use centering, whitespace magnitude, numeric alignment tolerances, weighted signals or a score to classify display placement. A display outcome may be accepted only when a versioned rule's declared structural preconditions are satisfied by source evidence. Otherwise retain display placement as unresolved. Centering, whitespace or an equals sign alone is insufficient.

Keep individual line records before grouping. Distinguish:
- one expression continued across lines;
- a derivation sequence of separate expressions;
- an explicitly grouped equation system;
- independent neighboring display expressions;
- explanatory prose, labels, units and annotations.

Equation labels remain separate source elements linked by evidence. Cross-page joining is a P5/PD-19 responsibility; emit local endpoints and unresolved handoffs only.

## 6. Canonical V1 target contract

### 6.1 Design recommendation

Extend the current V1 typed content/evidence contracts with one source-addressed notation interpretation artifact produced by joint syntax–geometry co-analysis. Keep the document-level notation element in the existing canonical hierarchy. Do not encode the entire expression solely as a LaTeX string or an opaque metadata dictionary. The artifact contains grammar roots and geometric candidates/constraints together; it is not a parser result with a later geometry annotation.

The expression graph is an interpretation artifact referenced by the canonical notation element. It is not a second document tree and does not replace source observations. The canonical node may expose convenient plain-text/LaTeX/MathML projections, but each is derived, versioned and subordinate to source evidence.

### 6.2 Required contract concepts

Exact class names and field schemas are Stage 4_M.0 design decisions. The contract must be capable of representing:

**Notation candidate / region**
- stable interpretation ID and owning element/owner reference;
- ordered source atom/token references;
- original extracted text/glyph references;
- lexical alternatives and tokenization boundaries;
- notation-family pattern labels (not semantic claims);
- recognition outcome and diagnostics, derived from packed roots/forest evidence;
- AST projection status (not requested, complete, limited or unavailable), separate from recognition outcome;
- grammar, vocabulary, convention-profile and parser versions;
- unresolved/unsupported atoms and reasons.

**Joint expression graph / packed notation forest**
- typed token, identifier, number, symbol, unary/binary/n-ary operator, relation, group, function application, quantity/unit, array/matrix and supported compound nodes;
- explicit parent/operand/child relations, source-order sequence and non-contiguous component membership;
- source references and measured geometry for each text/path/image component;
- coordinate frame, transform, raw measurement and provenance for every derived geometric relation;
- source-addressed packed grammar roots (exact text boundaries/token coverage and complete/partial disposition) plus geometric candidate nodes/edges;
- grammar role slots, geometry-to-role constraints, accepted/rejected/unresolved constraint decisions and packed joint alternatives;
- deterministic IDs, solver/grammar/geometry-rule versions, resource-limit outcomes and complete transformation lineage.

**Script evidence**
- native typography flag and producer provenance;
- measured position, original geometry, local writing basis and baseline/reference hypotheses;
- source-supported candidate base atom/group references, including alternatives and the geometric/source-order predicates supporting them;
- joint attachment disposition, grammar role constraints, governing rule/version and alternatives;
- explicit distinction between raw measurement, position hypothesis, attachment hypothesis and notation role. A provider uncertainty bound is used when available but is not a universal prerequisite for recording or using direct geometric relations.

**Geometric structure**
- page-map and region-hypothesis references;
- neutral primitive and relation observations;
- LOS and non-LOS candidate edges with occlusion/intervening-observation evidence;
- candidate-bound structure type, component membership, measured geometry and coordinate frame;
- explicit structural predicate/rule and version, including all required preconditions and exclusions;
- accepted, rejected and unresolved alternatives with supporting evidence, including global resolver decisions and version. Record the rationale and corpus evidence behind each acceptance decision.

**Mixed-content sequence**
- ordered text/notation/graphic segments inside the existing paragraph/list-item/cell owner;
- exact source atom membership and punctuation/whitespace ownership;
- unresolved interval alternatives;
- no duplicate source text payload.

**Display layout**
- display candidate/placement outcome separate from recognition outcome;
- ordered line refs, owner/column refs, geometry and alignment anchors;
- label source refs and association disposition;
- continuation/derivation/system relationships;
- page-local handoff reference for PD-19.

**Rendering projection**
- renderer name/version/configuration;
- derived LaTeX and optional MathML;
- render status and diagnostics;
- source comparison result/profile;
- source-render fallback reference/status.
A successful render never upgrades recognition or reconstruction status.

**Reconciliation**
- each declared source atom is represented once or explicitly unresolved/unassigned/excluded with reason;
- every expression/structure/layout relation points to source evidence and producer/version;
- explicit capture, recognition, structure, interleaving, display, render and reconciliation outcomes;
- capability/profile-relative coverage.

### 6.2.1 Minimum joint artifact boundary

The notation artifact must keep the following components addressable separately while linking them by stable IDs:

1. **Source view:** immutable source observation references and owner/page scope.
2. **Lexical view:** token alternatives, exact character/source intervals and ordered parse-request streams.
3. **Grammar view:** Earley/SPPF roots, exact intervals, derivation provenance, role slots and parser-limit status.
4. **Geometry view:** primitive observations, region hypotheses, spatial candidate edges, raw measurements, transforms, local basis and visibility/intervening evidence.
5. **Constraint view:** grammar-to-geometry bindings, hard/soft constraints, supporting/contradicting evidence, decision predicates and solver iteration provenance.
6. **Structure view:** accepted structure nodes and packed competing alternatives with exact component membership and nesting.
7. **Accounting view:** one source-observation disposition per source atom plus separate dispositions for every derived candidate, constraint and bounded work item.
8. **Projection view:** optional LaTeX/MathML/rendering outputs and their independent producer/status.

The graph/forest is one interpretation artifact referenced by the existing canonical notation element. Do not copy all graph nodes into the CanonicalDocument content hierarchy. Do not persist only a selected tree when the evidence supports competing alternatives. A consumer may request a bounded selected projection, but the source-addressed candidate/constraint record remains authoritative for audit and reprocessing.

### 6.3 Do not over-model semantics

The canonical notation model should preserve notation syntax, not introduce semantic physics/chemistry ontology prematurely. For example:
- A vector accent is a notation relation, not proof that the symbol denotes velocity.
- A Quantity is a measured value plus configured UnitExpression; supported tolerance/uncertainty attaches to the measured value. It is a syntax structure, not dimensional validation or unit conversion.
- Physics-style labels are explicit syntax-pattern alternatives alongside generic algebra, not a semantic physics model.
- A formula's element-symbol candidates and subscripts do not establish chemical identity or molecular properties.
- A reaction's participants and arrow are source-backed notation, not a balanced reaction or mechanism.
- A worked example may be represented as an ordered source-backed sequence of prompt, prose, equation/substitution/result steps only where the enclosing source structure establishes those relationships. Do not invent a solution graph from nearby equations.

### 6.4 Canonical ownership by context

| Owner context | Owner authority | Stage 4_M behavior |
|---|---|---|
| Standalone | Existing standalone Equation element/owner, or another explicit upstream canonical owner contract | Emit one or more notation elements/layout records with source identity and independent placement outcome. Page/region geometry is spatial context, not canonical ownership. |
| Paragraph | Stage 1 TextFlow paragraph | Insert notation segments into the paragraph's existing ordered mixed-content sequence; do not create a second paragraph. |
| List item | Stage 2 LIST_ITEM | Insert notation segments within the list item's established content order; preserve marker/item identity and nested-list ownership. |
| Table cell | Stage 4_T accepted cell slot/owner contract | Insert notation within the cell's rich content sequence; never cross rows/cells or hoist a cell formula to page level. |

The same expression graph and notation profile are used in each context. Only the owner adapter and boundary validation differ.

## 7. Stage 4_M delivery plan

### Stage 4_M.0 — Contract and capability inventory

- Inspect the exact current V1 model, source archive, P2 resolver, P3 claim contracts, B builder and serialization boundary.
- Define source atom/token identity without inventing SourceAddress members for collection-only evidence.
- Define typed candidate, parse, script, geometry, mixed-content, display and rendering outcomes.
- Define deterministic IDs, alternative representation, grammar/profile versioning and resource bounds.
- Decide the canonical expression graph/reference model and its serialization.
- Inventory the exact consumer/presentation contract; do not introduce API/persistence changes in this design phase.

**Exit:** approved typed contract and source-to-canonical accounting design; all four owner contexts can be represented without duplicate document trees or opaque metadata.

### Stage 4_M.1 — Source and neutral evidence qualification

- Qualify P1 RAWDICT, span flags, direction/wmode, font/style, drawing, text trace and paint evidence on selected PDFs.
- Complete and qualify the existing SD-06 source-backed script-position evidence. Use prototype findings to decide whether additional geometric rules are warranted; avoid starting with distance/ratio thresholds or candidate scoring.
- Complete and qualify the existing SD-07 Phase 1 neutral geometry inventory and its integration with SD-18. Use prototype experiments to evaluate candidate geometric predicates and record failure modes before selecting an approach.
- Include horizontal, rotated, vertical, mixed-font, multi-column, bidirectional and missing-evidence cases.
- Preserve capture profile and producer versions.

**Exit:** position and geometry are reproducible neutral facts; no exponent, fraction, radical or semantic role is asserted in this slice.

### Stage 4_M.2 — Joint notation grammar/geometry co-analysis

- Extend existing source-addressed tokenization and bounded Earley/SPPF grammar while preserving the selected parser architecture.
- Integrate the page-wide neutral geometry graph as a first-class peer input, not a post-parse annotation. Geometry may seed candidate notation regions; grammar may request and constrain spatial components; both feed the same candidate/constraint agenda.
- Define the shared candidate graph, grammar role slots, non-contiguous component references, packed joint alternatives, deterministic propagation order and independent parser/graph/solver resource bounds.
- Establish the deterministic global-constraint solver and SLT/packed-structure output as part of this vertical slice.
- Add a small end-to-end set proving both directions of influence: geometry changes structural parse selection; grammar constrains geometric membership. Include a case where geometry seeds a candidate before a complete text parse.
- Preserve unknown symbols, ambiguity, partial outcomes, source accounting and exact limit outcomes.

**Exit:** identical source/profile/rule inputs produce deterministic bounded joint hypotheses with exact provenance; neither evidence class is treated as a mere annotation on the other.

### Stage 4_M.3 — Structural-family expansion and global-resolution hardening

- Extend the same joint solver—not a downstream geometry pass—to fractions, radicals, delimiters, arrays/matrices, operator limits, vector accents, scripts and configured chemistry/physics constructs.
- Define each production's text roles, geometric component roles, owner/frame prerequisites, exclusions, nesting/reuse rules and incomplete/ambiguous behavior.
- Resolve overlapping candidates globally; preserve packed alternatives when multiple assignments remain consistent.
- Add table-rule, underline, paragraph-rule, diagram-arrow, clipping, occlusion, ordinary-text, multi-line and cross-column negative controls.
- Validate candidate generation, constraint propagation, final membership and source accounting separately; do not infer success from a rendered expression.

**Exit:** accepted structures satisfy both grammar and geometry prerequisites and are globally consistent; unsupported/ambiguous cases remain explicit alternatives or abstentions.

### Stage 4_M.4 — Paragraph and list composition

- Integrate the same notation representation into Stage 1 paragraph owners and Stage 2 list-item owners.
- Preserve prose/notation/graphic sequence, punctuation, whitespace and source order.
- Keep worked-problem prompt, explanatory prose, equation and result as separate ordered items where the source establishes them.
- Do not reclassify list markers or equations as list items.
- Test wrapped inline expressions, multi-line paragraphs, nested lists and equations within list steps.

**Exit:** standalone, paragraph and list-item notation pass exact source-atom accounting and serialization/reload.

### Stage 4_M.5 — Table-cell composition

- Consume independently accepted Stage 4_T cell-owner boundaries and exact source-to-cell mapping fixtures.
- Reuse the same grammar, expression graph, script/geometry and interleaving implementation.
- Preserve formulae, units, multi-line expressions, chemical species and mixed prose inside cells.
- Prohibit cross-cell/row/table grouping unless a separate explicit relationship with evidence exists.
- Exercise merged cells and discontiguous table components without confusing originating slot identity and visible cell ownership.

**Exit:** notation in cells is source-accounted and round-trips while preserving cell ownership. This exit does not itself certify all table topology or textbook table behavior.

### Stage 4_M.6 — Display layout, rendering and corpus certification

- Qualify SD-09 display placement, line grouping, alignment, labels and local derivation/system relationships.
- Validate bounded LaTeX/MathML projections and their independent status; do not call syntax/XML validation rendering.
- Invoke an actual math renderer only if the approved capability profile requires it; record renderer/version/configuration and output artifact. Otherwise rendering_status is unavailable/not_requested.
- Compare actual rendered output with independently adjudicated source crops only when an approved P1 archive profile supplies them.
- Use source-render fallback for unsupported, image-only, unknown-glyph or structurally unresolved content only when an approved P1 archive profile supplies the required raster/crop; otherwise retain source references and record fallback as unavailable.
- Run archive/reload, B graph validation, P3 evidence checks, reconciliation and deterministic replay.
- Certify a named grammar/profile and capability matrix across standalone, paragraph, list and table-cell contexts.

**Exit:** Stage 4_M certification names exact supported notation families, owners, corpus, projection capabilities, any actually invoked renderer/version and known unsupported limits. If no math renderer is in the approved profile, record it as not requested/unavailable; do not make renderer success a recognition gate. No broad claim of universal math support.

## 8. Stage 4_T table certification dependency

This dependency is intentional and one-way at the certification boundary:

- Stage 4_T detector, boundary, topology, empty/merged-slot, discontiguous-region and non-math content engineering may continue while Stage 4_M is in progress.
- Stage 4_M may qualify table-cell notation against independently adjudicated cell-owner fixtures and the stable cell contract already being built. This does not require Stage 4_T to be fully certified.
- Stage 4_T may not certify textbook mixed-content fidelity until Stage 4_M has passed standalone, paragraph, list-item and table-cell qualification.
- The textbook table acceptance corpus must include math-bearing cells, not just synthetic 2×2 text grids.
- If Stage 4_M fails in one owner context, the affected Stage 4_T textbook capability is blocked or explicitly profile-excluded; it must not be reported as complete by counting non-math cells.

This avoids a circular dependency: table topology supplies cell ownership; math reconstruction supplies notation content within that owner; final textbook table certification depends on both.

## 9. Testing and corpus qualification

### 9.1 Evidence hierarchy

1. Independently adjudicated source PDFs with exact atom/token/owner expectations.
2. Adversarial real PDFs with expected ambiguous/unsupported outcomes.
3. Controlled synthetic PDFs for isolated geometric cases.
4. Deterministic archive fixtures for failure injection, resolver behavior and reload.
5. Renderer comparison fixtures tied to source page/crop and declared renderer version.

Natural-language descriptions are useful review aids but are not golden cell geometry or notation truth. Expected outputs require visual adjudication against the original PDF.

### 9.2 Initial real-PDF corpus

The following repository PDFs are candidate qualification sources because earlier design and table-evidence work identifies relevant mathematical/scientific content. They are **not golden oracles** until the exact pages/regions are visually adjudicated and their source atoms/owner relationships are recorded.

| Fixture | Intended qualification value | Caution |
|---|---|---|
| `e_equations.pdf` | Equation-rich page, prose/equation boundaries and display-layout false-positive controls | The table adversarial review identifies equation/prose content inside a two-column layout panel; do not infer a table. |
| `a2_p09.pdf` | Multiple textbook tables with formula/electrical/scientific content | Four table regions are identified in prior table review; exact cell-level math ownership remains to be adjudicated. |
| `a2_p19.pdf` | Multiple table regions and over-merged native candidates | Do not use native candidate topology as expected cell truth. |
| `bigler_p314.pdf` | Framed-panel and notation/layout negative controls | Prior table review identifies a false-positive framed panel; use it to guard table-rule/fraction-bar confusion where source evidence permits. |
| `chem_p12.pdf` | Chemistry notation and assessment-page controls | The table review treats it as a negative table control; visually select actual chemistry notation regions before asserting math positives. |
| `t_periodic.pdf` | Locally rotated and discontiguous periodic-table/chart content | The source chart is not automatically a table of text-only cells; preserve figure/chart and component ownership. |
| `t_quantities.pdf` | Quantity/unit notation and math-bearing table cells | Useful for unit retention and cell ownership; source descriptions are not exact notation ground truth. |

Use `docs/chatgpt/testdata/README.md` and `source_descriptions.en.md` as discovery aids only. The original PDFs and archived observations remain authoritative. Record source hashes, page/region identifiers, visual adjudication and unresolved cases before creating strict expected-output assertions.

### 9.3 Notation-family coverage

Pair every positive with negative/ambiguous cases. Initial coverage must include:
- arithmetic, algebra, equality/inequality and relation chains;
- identifiers, Greek symbols, named functions and capitalization ambiguity;
- fractions, nested fractions, radicals and delimiter scope;
- subscripts, superscripts, accents, primes and multi-character bases;
- derivatives, integrals, limits, sums/products and multi-line operators;
- vectors, dot/cross products, gradient/divergence/curl patterns;
- matrices, determinants, arrays and systems;
- quantity/unit pairs, powers, uncertainty and significant notation;
- case-sensitive element symbols from one authoritative periodic-table registry; ordered formula sequences; nested groups and multipliers; atom counts; isotope/charge scope; species coefficients; phases; participant separators; reaction-arrow candidates; and geometry-attached conditions;
- unsupported/custom glyphs, image-only formulae, clipped/covered marks and malformed expressions.

### 9.4 Owner-context matrix

| Context | Positive cases | Negative/adversarial cases |
|---|---|---|
| Standalone | inline formula, display equation, matrix, derivation, chemical reaction | centered heading, short variable, caption, image-only equation |
| Paragraph | inline fraction/script/unit, wrapped formula, prose before/after equation | italic variables in prose, punctuation ownership, formula-like words |
| List item | equation within numbered step, nested-list formula, worked example sequence | equation numbers confused with list markers, numbered prose, nested list boundary |
| Table cell | quantity/unit, formula, fraction, chemical species, multi-line cell expression | adjacent cell leakage, table rule as fraction bar, header superscript/footnote, merged-slot confusion |

### 9.5 Geometry and layout adversarial cases

- RAWDICT/text-trace cardinality/order differences; no index joins.
- LOS blocked by intervening symbols/scripts or drawing components; visible LOS to unrelated neighboring content.
- Page-map region hypotheses that overlap, split or merge; candidate edges crossing region hypotheses but respecting hard owner boundaries.
- Global resolver conflicts: competing base attachments, shared path ownership, nested structures, alternative parses and deterministic abstention.
- Exact-coordinate, transformed-coordinate and provider-precision cases; no arbitrary epsilon/tolerance decisions.
- Geometric near-ties, blocked LOS edges, misleading visible LOS edges and overlapping candidate attachments; preserve alternatives rather than forcing a local ranking.
- Relationships crossing overlapping region/column hypotheses versus relationships that must stop at page identity or hard canonical owner boundaries (paragraph, list item, table cell or standalone notation owner).
- Nested fractions/radicals/scripts and multi-character bases requiring globally consistent component ownership.
- Region split/merge feedback after graph resolution identifies omitted components or an over-broad candidate scope.
- Native superscript flag on footnote, ordinal or citation.
- Geometric subscript without native flag.
- Rotated/vertical/right-to-left/bidirectional text.
- Mixed font size/style and baseline groups.
- Fraction bar versus table rule, underline, minus sign or clipped stroke.
- Radical versus check mark or clipped overbar.
- Matrix versus prose columns or table.
- Vector accent versus implication/reaction/diagram arrow.
- Independent nearby equations versus one continued expression.
- Aligned derivation versus equation system.
- Equation label versus operand, footnote, citation or section number.
- Page-end display candidate requiring P5 handoff.
- Image-only/custom glyph notation retained unresolved.

### 9.6 Source-accounting assertions

Tests must assert:
- every declared token/source atom has exactly one terminal disposition;
- no source atom is silently dropped or multiply consumed;
- every split has deterministic child IDs and exact source ranges/lineage;
- every merge retains all parent identities and dispositions;
- unresolved/unsupported/failed/limit-exceeded outcomes retain source refs;
- every parse/structure/layout relation has evidence and producer/version;
- all graph references resolve and no illegal cycles exist;
- identical archive/profile inputs produce deterministic outputs, including page maps, region hypotheses, candidate graphs and resolver decisions;
- A is unchanged and B survives serialization/reload;
- owner boundaries remain intact in all four contexts.

### 9.7 Reference-oracle isolation for the equation-processing PDF/TeX fixture

The checked-in pair `docs/chatgpt/testdata/equation-processing-prototype-v1.pdf` and `equation-processing-prototype-v1.tex` is a controlled reconstruction fixture. The PDF is the **only input** to the PDF-processing pipeline. The TeX file is reference material available only to the test harness/comparator; it is not a pipeline input, configuration source, parser hint, sidecar, prompt or dependency.

The test has two strictly separated paths:

1. **Processing path:** PDF bytes -> normal P1 capture/archive -> P2 source index/resolution -> complete production PDF-to-CanonicalDocument pipeline -> CanonicalDocument B -> extracted reconstructed notation output.
2. **Reference path:** original TeX fixture -> test-harness reference parser/normalizer -> structural LaTeX comparison against the reconstructed notation output.

The comparator evaluates structural equivalence, not byte-for-byte or whitespace-sensitive string equality. It must report unsupported/unscorable source constructs separately from a reconstruction miss; the source reference may not make an otherwise unsupported pipeline result appear successful.

Enforce the isolation invariant: processing output must be identical whether the TeX reference is present or absent from the test harness. No production stage, prototype driver, capture/archive artifact or runtime configuration may read or infer from the reference TeX. A test must prove this by running the PDF-processing path without mounting/providing the TeX file and comparing its output with the normal harness run. The harness may load both artifacts, but only the PDF branch enters processing.

This fixture is a controlled corpus source, not a replacement for independently adjudicated real-PDF pages. Its TeX reference is an oracle for structural comparison only; it does not establish that every visible PDF construct is recoverable from the captured evidence. Preserve unsupported/ambiguous outcomes honestly.

### 9.8 M2-03 semantic-oracle readiness and current disposition

The current 44-case evidence set is not an approved semantic oracle:

- 22 original M0 controlled cases have draft expected results. The owner reports 15 working and 7 with issues; those 15 are not independent semantic approvals.
- 16 additional generated equation cases and 6 imported-LaTeX cases have no approved semantic parses.
- The source-oracle builder intentionally emits parse_status=not_produced, an empty semantic tree, and adjudication=pending_independent_review. Its tests validate source inventory/token identity and capture correspondence, not semantic recognition.
- The F-01 CSV has 44 rows with adjudication fields blank. The 22-case expected_results v1.2 is a draft, not ground truth.
- The AI self-adjudication packet records recommendations for all 44 cases, but its adjudicator is ChatGPT GPT-6; production_acceptance is not granted and no independent human/domain approval is recorded.
- canonical_owner_path is null for all 44 cases. Context labels are generation/expected metadata, not proof of actual canonical ownership.
- The six imported-LaTeX pages lack the expected equation_corpus.pdf. The separate two-page latex.pdf capture test is not a substitute.
- The M2-03 adjudication record and prior independent-review report are historical records. The M2-03 record's reviewed HEAD is not the current branch HEAD; current source/fixture blob hashes match the artifacts listed in that record, but the adjudication itself has not been refreshed at current HEAD.

The seven owner-reported issue cases are: mixed_math_table_layout (failure details absent); fraction_competing_bars (checked-in fixture is a single-bar 35/4 case, not the reported competing-bars adversary); footnote_ambiguous (draft expected result and review packet conflict); chemistry_formula (owner says fixture is wrong but exact visual correction is unspecified); matrix_ambiguous (incorrect matrix enclosure); vector_arrow_ambiguous (arrow is too large/misplaced to be a vector accent); chemistry_charge_script (SO4's 4 must be a subscript). Preserve the original fixtures and expected_results v1.2. Corrected fixtures require a separately versioned revision and owner confirmation.

**M2-03 remains open.** Close it only after independent qualified human adjudication, resolution/versioning of the seven owner issues, current-head P1/P2 correspondence, exact canonical owner paths for claimed contexts, matched production × owner × evidence-profile controls, held-out evaluation and end-to-end tests through the joint solver and canonical serialization/reload. Part 26/27 M0/M1 records remain unchanged: they qualify upstream capture/source evidence, not semantic notation accuracy.

### 9.9 Certification metrics

Report by notation family and owner context:
- structurally recognized coverage;
- precision/false-positive examples;
- ambiguous and partial rates;
- unsupported/unavailable rates;
- script attachment outcomes and unresolved-alternative rate;
- structural-rule acceptance/rejection/abstention rates by rule and evidence profile;
- source-atom reconciliation completeness;
- inline/display grouping fidelity;
- renderer/source comparison and fallback rate;
- resource-limit incidence and execution cost.

Aggregate accuracy alone is insufficient. A capability may be certified only for the explicit profile and corpus it passed.

## 10. Rendering, security and operational constraints

### 10.1 Rendering is a derived projection

LaTeX is a useful notation vocabulary and output format, not the source truth. The original PDF generally does not expose author commands/macros. Preserve the original glyph/text and geometry separately from any normalized LaTeX/MathML serialization.

A non-empty LaTeX/MathML string proves only that a projection was produced. Syntax/allowlist validation and XML well-formedness are not renderer execution. An actual renderer success proves only that the derived string was rendered under the recorded renderer/configuration; it does not prove correct source recognition, mathematical validity or visual fidelity. The current legacy math-reconstruction path does not invoke an actual math renderer: it serializes MathNode to LaTeX, validates syntax/allowlist, and emits a bounded MathML subset. Its rendering_status currently reports rendered from non-empty LaTeX, which is incorrect and must be corrected to separate projection status from actual renderer status. The ReviewerRenderService produces text-summary PDF/PNG artifacts, not mathematical typesetting. The current P1 profile does not establish a page-raster/crop fallback; until a separately approved and versioned extension is qualified, record fallback as unavailable and do not reopen the PDF.

### 10.2 Safe renderer contract

- Treat LaTeX command/environment allowlist checks as non-executing syntax validation, not rendering.
- If an actual renderer is approved, use a bounded, allowlisted command/environment vocabulary and explicit renderer version/configuration.
- Do not execute arbitrary author-provided TeX macros or shell-based TeX compilation in the extraction path.
- Reject unsupported projection commands/subtrees while retaining source content; MathML projection returns unavailable when any required child is unsupported.
- Bound projection input length, nesting, node count and matrix dimensions separately from actual renderer time/memory/output size.
- Treat projection failure and renderer failure as separate outcomes, neither of which invalidates source-backed recognition by itself.
- Do not persist generated output as source evidence.

### 10.3 Projection and renderer status schema / compatibility

Use separate status dimensions in the versioned notation artifact:

| Dimension | Values | What it proves |
|---|---|---|
| Recognition | reconstructed, partial, pattern-only, ambiguous, unsupported, extraction-failure | What source notation was identified |
| Structure | accepted, partial, ambiguous, unresolved, unsupported | Which grammar/geometry component relationships were established |
| LaTeX projection | available, unavailable, invalid, partial | Whether a bounded LaTeX serialization was produced |
| LaTeX syntax validation | valid, invalid, not-run | Whether generated syntax passes the command/environment/braces allowlist |
| MathML projection | available, unavailable, unsupported, partial | Whether the supported MathML subset was produced without dropping required children |
| MathML XML validation | valid, invalid, not-run | Whether the projection is well-formed XML; not semantic MathML conformance |
| Actual renderer | rendered, not-requested, unavailable, failed, invalid-output | Whether a named renderer actually produced a verified output artifact |
| Source fallback | available, unavailable, not-requested | Whether an approved archived source crop/raster is available |

The renderer result must carry renderer ID/version, configuration digest, output media type, output digest/reference and diagnostics. A rendered value without a verified output artifact is invalid. Keep the renderer out of the source-extraction path; any actual renderer is a separately bounded presentation capability.

**Legacy compatibility:** introduce the corrected projection/rendering dimensions under a new evidence schema version. Keep renderer_validation, renderer_version and rendering_status readable as deprecated aliases while consumers migrate. Map the old renderer_validation to LaTeX syntax validation and renderer_version=math-helper-v1 to projection-generator version. Do not map a non-empty LaTeX string to actual rendered success. For old records with no renderer artifact, the corrected renderer status is unavailable/not-requested. No V1 database migration is required if the typed V1 model is still development-only; update producers, consumers and fixtures coherently.

**Required tests:**
- A reconstructed AST with valid LaTeX projection but no actual renderer has projection=available, syntax=valid and renderer=not-requested/unavailable.
- Unsupported source glyph or AST node preserves source/fallback text and reports projection unsupported/unavailable; no placeholder or child omission.
- Unsupported nested MathML child causes the whole required subtree projection to be unavailable.
- Malformed command/environment, disallowed command and invalid braces fail syntax validation without erasing source evidence.
- A renderer success requires an output artifact and matching renderer/configuration/digest; a renderer failure does not downgrade valid recognition/structure.
- Render-pin tests are explicitly projection-string regression tests. ReviewerRenderService PDF/PNG tests are reviewer text-summary rendering tests, not math-renderer tests.
- Resource tests distinguish projection input length from actual renderer time, memory and output-size limits.

### 10.4 Determinism and limits

Version and record token/atom caps, expression depth, node count, alternative count, production expansion, matrix dimensions, projection input size and (only when invoked) renderer time/memory/output budgets. Reaching a projection or renderer bound must produce its own explicit status and preserve all source atoms. Never silently truncate parse alternatives and claim completion.

## 11. Risks, alternatives and trade-offs

| Risk/alternative | Assessment and decision |
|---|---|
| One LaTeX string as canonical truth | Rejected: loses source identity, ambiguity, geometry, owner sequence and alternatives. Keep LaTeX as a derived projection. |
| Independent math/physics/chemistry parsers | Rejected: shared notation composes across domains and independent tokenizers conflict. Use one compositional grammar with versioned profiles. |
| LLM completion of missing symbols | Rejected for source reconstruction: plausibility is not source evidence. Keep unknown/unresolved glyphs. |
| Native superscript flag means exponent | Rejected: typography is not semantic role. Preserve separate position, attachment and notation role. |
| Proximity or LOS means fraction/ownership | Risk: proximity or a visible LOS edge can be mistaken for proof of attachment, fraction membership or ownership; blocked LOS can hide a valid relation. Treat LOS and other geometric relations as candidate edges only, retain occlusion evidence and non-LOS alternatives, and resolve globally under explicit constraints. |
| Local nearest-neighbor reconstruction | Rejected as the global strategy: independent local attachments can conflict on nested structures, multi-character bases and shared drawing components. Use a page-wide map, candidate relationship graph and deterministic global resolver; preserve unresolved graph alternatives. |
| Fixed page grid or hard region partition | Rejected as semantic authority: expressions can cross arbitrary grid/region boundaries and region hypotheses can overlap or change. Use global page coordinates and a spatial index only for lookup; regions remain revisable hypotheses. |
| Immediate learned MathSeer-style graph parser | Deferred: QD-GGA-inspired learned parsing may be a later experiment, but no model or training corpus is selected. First establish a deterministic baseline and compare on independently annotated held-out cases. |
| Centered text means display equation | Rejected: use multiple independent layout signals and keep placement separate from recognition. |
| Build a new sentence/table content tree | Rejected: reuse the existing canonical hierarchy and bounded owner sequence. |
| Finish all tables before math | Rejected for textbook certification: cell notation would remain an unqualified fidelity gap. Continue topology engineering, but gate final textbook certification on Stage 4_M. |
| Require complete table certification before any cell math test | Rejected: creates a circular dependency. Qualify math-in-cell against stable, independently adjudicated cell-owner fixtures. |
| Import legacy math parser wholesale | Rejected: legacy code path is not V1 authority; re-evaluate useful algorithms against V1 source and typed contracts. |

## 12. Migration, compatibility and rollout

Pipeline V1 is in development and has no production V1 persisted outputs requiring compatibility shims. Apply the clean-design rule:
- evolve the current V1 model directly;
- update producers, consumers, tests and fixtures coherently;
- remove superseded development-only shapes rather than adding parallel serializers/adapters;
- do not create database migrations or legacy-pipeline dependencies for this work;
- keep the legacy `pipeline/document/` untouched.

No persistence, API, Book, StudyPlan or downstream learning-intelligence integration is authorized by this design. Those are later decisions after canonical qualification.

## 13. Open decisions before implementation

1. Exact typed contract and expression graph/alternative representation.
2. Generalized parser choice and packed-forest strategy.
3. Initial grammar production inventory and identifier/unit/element-symbol convention profiles.
4. Precedence/associativity conventions and versioning.
5. Source atom/token identity and deterministic derived-ID scheme within the existing lineage contract.
6. Exact P1 profile facets/options required for the selected first corpus.
7. Page-map inventory and region-hypothesis rules; LOS/non-LOS candidate-edge definitions, occlusion handling, coordinate-frame/provider-precision assumptions, global resolver constraints, SLT/alternative representation and source fixtures. Use the prototype to compare candidate approaches; document any thresholding, scoring or learned-parser experiment, its rationale and measured failure modes before deciding whether it belongs in a later implementation.
8. Whether an actual math renderer is in the approved Stage 4_M profile; if yes, its exact version/configuration, safe execution model, output artifact contract and source-comparison oracle. Projection and syntax-validation contracts are defined in §10.
9. Real-PDF corpus and independent adjudication ownership.
10. Capability thresholds and certification evidence by notation family and owner context.

These decisions require prototype evidence and a separate implementation plan. This document does not silently resolve them.

## 14. Prioritized implementation recommendation

The isolated prototype has completed its research purpose: it established and exercised candidate approaches for page-wide spatial evidence, relationship generation, global resolution and SLT representation. Active standalone prototype feature development is paused. Preserve its implementation, fixtures, reports and failure cases as research references; do not extend it as a second product path.

After M.0 is reviewed and accepted and Stage 4_M implementation is separately authorized, work should proceed inside Pipeline V1, using the existing P1/P2 observations and the owners already established by preceding stages. The intended production sequence is:

1. **Establish the V1 contract boundary.** Confirm the exact inputs and outputs for the existing archive/index/resolver, specialist execution, P3 claims, owner contracts, canonical builder and reconciliation. Define how prototype concepts map to those existing interfaces without creating a second evidence or document model.
2. **Implement the Stage 4_M specialist incrementally.** Begin with the smallest source-backed slice over existing archived observations. It must be deterministic, page/owner scoped, provenance-preserving and explicit about unsupported or insufficient evidence.
3. **Qualify neutral evidence and candidate generation.** Use the prototype's positive, negative and ambiguous fixtures to evaluate page-wide spatial indexing, revisable region hypotheses and LOS/non-LOS candidate generation over the observations already captured by P1/P2.
4. **Establish the deterministic global resolver and SLT.** Enforce source-component, grammar, nesting and owner-boundary constraints; retain competing alternatives and abstain when evidence is insufficient. Do not adopt the prototype's heuristic confidence weights as semantic truth.
5. **Integrate the shared notation representation with existing owners.** Qualify standalone notation, then paragraph and list-item composition, and then table-cell composition against independently established owner boundaries. Reuse one grammar and representation across all four contexts.
6. **Complete display layout, rendering and certification.** Compare derived projections with source renderings where an approved archived crop is available; otherwise record source-render fallback as unavailable. Run archive/reload, P3 evidence, source reconciliation and deterministic replay.

No Stage 4_M step performs PDF capture, re-extraction or a second source-inventory pass. A capture extension is considered only when a named capability is demonstrably impossible with the archived evidence and is separately approved/versioned under P1. Stage 4_T textbook mixed-content certification remains gated on successful Stage 4_M qualification across all four owner contexts.

## 15. Reviewed source documents

### Source-character, text, geometry and layout prerequisites
- `docs/chatgpt/ideas/solutions/sd-01-character-extraction-and-identity.md` — character code, CID, glyph ID, Unicode, rendered mark and semantic role are distinct; preserve rawdict and text-trace separately.
- `docs/chatgpt/ideas/solutions/sd-02-text-ordering-and-reading-sequence.md` — preserves raw extraction and paint order, and establishes text-local sequence within the page-level region traversal supplied by SD-18; coordinate sorting is not authoritative.
- `docs/chatgpt/ideas/solutions/sd-03-text-grouping-and-continuity.md` — preserve native grouping, avoid invented spaces/paragraph boundaries, and use layout grouping only as separately identified evidence.
- `docs/chatgpt/ideas/solutions/sd-04-text-geometry-and-baseline-reconstruction.md` — preserve coordinate spaces, origins, bboxes, direction and baseline evidence; geometry alone does not assign semantic roles.
- `docs/chatgpt/ideas/solutions/sd-10-adversarial-evidence-review-20261206.md` — source-PDF evidence limitations, false positives, native candidate caution and rule that descriptions are not golden geometry oracles.

### Focused mathematical/scientific solution designs
- `docs/chatgpt/ideas/solutions/sd-05-mathematical-content-recognition.md` — compositional grammar, lexical alternatives, parse outcomes, bounded execution, candidate boundaries and source-atom accounting.
- `docs/chatgpt/ideas/solutions/sd-06-subscript-and-superscript-reconstruction.md` — local writing-direction basis, native superscript provenance, baseline groups, neutral position and base attachment.
- `docs/chatgpt/ideas/solutions/sd-07-mathematical-expression-structure.md` — two-phase neutral geometry/candidate-bound structure, detector dependencies and drawing/paint limitations.
- `docs/chatgpt/ideas/solutions/sd-08-inline-mathematics-and-prose-interleaving.md` — exact source sequence, logical-owner boundaries, punctuation/whitespace and non-contiguous components.
- `docs/chatgpt/ideas/solutions/sd-09-display-mathematics-and-equation-layout.md` — display placement, line grouping, alignment, labels, derivation/system distinction and P5 handoff.
- `docs/chatgpt/ideas/solutions/latex-symbol-vocabulary-and-equation-reconstruction-solution-bank-20261207.md` — symbol/construct vocabulary, LaTeX ecosystem limitations, solution bank, domain profiles, ambiguity and adversarial corpus.

### Cross-cutting integrity and presentation solutions
- `docs/chatgpt/ideas/solutions/sd-20-structural-ambiguity-and-confidence.md` — claim-level evidence, alternatives, abstention, dependency-aware uncertainty and no universal confidence scalar.
- `docs/chatgpt/ideas/solutions/sd-21-source-fidelity-and-provenance.md` — immutable capture, honest source locators, transformation lineage and traceable canonical bindings.
- `docs/chatgpt/ideas/solutions/sd-22-completeness-and-information-loss.md` — profile-relative capture/projection/certification completeness and identity-based accounting.
- `docs/chatgpt/ideas/solutions/sd-23-font-resource-and-glyph-characterization.md` — font resource/use/glyph/Unicode distinctions, targeted font investigation and source-faithful style preservation.
- `docs/chatgpt/ideas/solutions/SD-24-student-facing-source-faithful-presentation-20261207.md` — structured reading plus source-page fallback, source navigation and safe degradation.

### Earlier GPT designs and architecture
- `docs/chatgpt/designs/scientific-equation-handling-design-20261130.md` — domain-aware physics/chemistry and worked-problem goals, status separation, registry, security and rollout phases; legacy-path assumptions are not adopted as V1 implementation facts.
- `docs/chatgpt/designs/canonical-document-assessment/12-pipeline-v1-phase-4-mathematical-scientific-notation.md` — prior comprehensive Phase 4 architecture and vertical slices; remains the phase-level technical reference.
- `docs/chatgpt/designs/canonical-document-assessment/20-pipeline-v1-p4-specialist-vertical-slices.md` and `20a-pipeline-v1-p4-implementation-plan.md` — P4 family sequencing, owner contracts and acceptance.
- `docs/chatgpt/designs/canonical-document-assessment/10-pipeline-v1-phase-2-table-reconstruction.md` — table topology and cell ownership boundary.
- `docs/chatgpt/designs/canonical-document-assessment/11-pipeline-v1-phase-3-figure-image-graphic-reconstruction.md` — image/vector evidence boundary.
- `docs/chatgpt/designs/canonical-document-assessment/14-pipeline-v1-phase-6-ambiguity-fidelity-and-completeness.md` — ambiguity, provenance and completeness rules.
- `docs/chatgpt/designs/canonical-document-contract-v1.md` — CanonicalDocument A/B, identity, transformation lineage and clean-design rules.

### Current repository contracts inspected
- `src/learning_platform/models/v1/document.py` — current typed element hierarchy and the deliberately shallow EquationPayload baseline.
- P1 capture contracts, PyMuPDF page capture/profile and archive modules.
- P2 source observation index and reverse-resolution contracts.
- P3 claim/evidence/alternative contracts.
- P4 table specialist contracts, reconstruction and composer.
- Stage 1 TextFlow, Stage 2 list and Stage 3 footnote planning/qualification records.

**Status:** This document is design only. No mathematical production code, canonical model changes, tests, persistence/API changes, migrations, runtime configuration or legacy pipeline modifications are made by this document.


## 16. Page-layout ownership amendment — 2026-12-14

The SD-18/PD-18 page-layout contract is the authority for the page-coordinate spatial model and page-level region traversal. Stage 4_M consumes that model; it does not own or gate page layout.

A region or column is not automatically a hard content-owner boundary. Notation candidate relationships may cross those spatial features when supported by geometry and the existing canonical owner context. The hard boundaries remain page identity and the established content owner (paragraph, list item, table cell or standalone notation owner). This avoids turning a spatial map into a semantic partition.

No production stage requires a human visual-review payload or review registry. Human visual inspection is part of offline fixture/corpus qualification only. The fixture oracle is independent expected output, never production evidence.

### 16.1 Page-map consumption contract

The page map is a continuous page-coordinate model, not a fixed row/column tiling. It carries the original P1/P2 observation identities and geometry, then overlays source-backed region and column hypotheses plus measured spatial relationships. A source observation may belong to overlapping or nested regions; no region envelope is a semantic ownership boundary.

Stage 4_M consumes the page map as geometric context and provenance:
- use its page frame and coordinate-space labels when comparing observations;
- retain page-layout region references, available traversal indexes and column IDs on notation relationship candidates;
- use the SD-18 region traversal as page-level structural context, while preserving provider-native sequence and text-local ordering as distinct evidence;
- do not require every notation observation to belong to a region or column before generating candidates;
- retain partial or unresolved page traversal as context; it is not a global notation-resolution blocker when page identity and the existing canonical owner boundary have been mechanically validated;
- do not prohibit a relationship merely because its endpoints lie in different spatial regions or columns;
- continue to enforce the actual page identity and canonical owner boundary (paragraph, list item, table cell or standalone notation owner).

The page map does not decide whether a glyph is a superscript, whether two symbols form a fraction, or whether a nearby figure is semantically associated with an equation. Those remain Stage 4_M interpretation decisions backed by notation-specific evidence. Page layout supplies coordinates, spatial relationships and traversal—not notation semantics.

The current implementation baseline builds this map from the existing text, drawing, image, text-trace and bbox-log spatial inventory. P1/P2 table-attempt evidence exists, and the P4 table vertical slice already emits table-region candidate/component identities, but those identities are not yet integrated into the page map. No V1 figure-region owner currently emits a semantic figure identity. Broader spatial-region discovery also remains incomplete. An absent region reference means that the current map has no such membership evidence; it must not be interpreted as proof that the observation is unrelated to other page content.



## 17. Upstream table/figure ownership inputs to SD-18 — 2026-12-14

The SD-18 ownership review establishes a viable acyclic input path for Stage 4_M. This section records the boundary that Stage 4_M may rely on; it does not authorize Stage 4_M to create table/figure regions or to depend on Stage 4_T certification.

### 17.1 Table owner availability before Stage 4_M

The current V1 table path has three distinct identity layers:

- P1/P2 capture identity: one page-scoped `tables` facet collection, resolved from the sealed archive. The table detector does not create one `SourceAddress` per detected table.
- P4 topology identity: `TableReconstructionSpecialist` derives a candidate ID from the captured attempt ID and table index, and a region-component ID from that candidate. `TableRegionComponent` supplies bounds and coordinate-frame/edge/alignment evidence. These IDs identify topology hypotheses, not source observations or canonical elements.
- Canonical owner identity: after candidate selection, `TableComposer` creates the canonical `TABLE`/`TABLE_ROW`/`TABLE_CELL` hierarchy in B. The table payload retains the candidate, logical-table and region-component references. This is the actual cell-owner boundary needed by the table-cell Stage 4_M adapter.

The P4 table vertical slice verifies its archive/P2/A inputs, reconstructs candidates, composes selected owners into B and emits claims. It does not consume SD-18 or Stage 4_M. Its current integration test executes the table slice before Stage 1 TextFlow and passes the resulting reserved source IDs into TextFlow. Therefore table topology and selected cell ownership can exist before the Stage 4_M run without making table topology depend on notation reconstruction.

### 17.2 Page-layout placement and acyclic order

The intended order for the relevant producers/consumers is:

`P1 capture/archive → P2 source index → baseline A/B → P4 table topology and selected table composition → SD-18 page map → Stage 1 TextFlow → Stage 2 lists → Stage 3 footnotes → Stage 4_M notation → Stage 4_T textbook table certification`.

SD-18 belongs after the table topology producer because it must preserve the table candidate/component references, and before the Stage 1 text-ordering consumer because PD-02 is intended to consume SD-18 page-region traversal. Stage 4_M then consumes both the page map and the already-established paragraph/list/table-cell owner contexts. Stage 4_T certification remains downstream of Stage 4_M.

This is acyclic provided that:
- P4 table topology/composition consumes only P1/P2 capture, baseline mapping and its own table evidence/selection inputs;
- SD-18 consumes the table result through a neutral region-input boundary and never calls back into table reconstruction;
- Stage 4_M consumes the completed page map and existing owner contexts, but does not feed new region identities back into SD-18;
- Stage 4_M does not require Stage 4_T certification output.

The current page-layout builder has not yet been wired to accept the P4 table result. In addition, the current `TextFlowInput` has no page-map/traversal field, so the intended PD-02 consumption of SD-18 traversal is not yet implemented. The reviewed `pipeline/v1` package does not yet provide a central orchestrator for this complete sequence. The order above is the target integration order, not a claim that the full sequence is already implemented.

### 17.3 Figure-owner limitation

P1/P2 image-occurrence, image-resource, drawing and drawing-component observations are available as neutral spatial evidence. The V1 specialist package does not yet provide a figure-region reconstruction/composition producer, so Stage 4_M must not assume that a canonical `FIGURE` owner or semantic figure-composition identity is already available. Preserve the current source-backed image/drawing context. A future V1 figure producer may publish its pre-certification region result through the same neutral upstream-region boundary used for tables.

### 17.4 Required SD-18 adapter behavior

The recommended integration is an owner-neutral upstream-region projection at the table/page-layout composition boundary. For table inputs, preserve the P4 candidate ID, component ID, bounds, coordinate space, local rotation, alignment/edge evidence, selected disposition and provenance back to the exact P2 `tables` facet entry. Keep original P1/P2 source observation IDs distinct from derived table-region references and canonical table/cell IDs.

The adapter must retain unselected topology alternatives as alternatives, not turn every attempt's overlapping detector output into a separate active page region. SD-18 owns spatial integration/traversal; P4 table reconstruction owns candidate selection and canonical cell composition. Whether only selected candidates participate in active traversal, with unselected candidates retained as non-traversal hypotheses, is the remaining design decision. The recommendation is to use selected candidates for active owner-region traversal and preserve all other candidates as explicitly unselected alternatives.

Stage 4_M may use the canonical table-cell owner IDs and the SD-18 references as separate, complementary inputs: canonical cells establish the hard content-owner boundary; SD-18 supplies page-level spatial context. Neither a region envelope nor a column is a semantic cell boundary.

### 17.5 Initial implementation boundary

Approve or revise the following boundary before code changes:

1. Add a neutral upstream-region input contract consumed by SD-18; initially adapt the existing P4 `TablePageResult` output only.
2. Keep selected table candidates as active page-region overlays and retain unselected alternatives without forcing them into page traversal.
3. Defer semantic figure-region references until a V1 figure producer exists; continue to use captured image/drawing observations in the interim.

No Stage 4_M implementation should import table-specific reconstruction/composer internals, depend on Stage 4_T certification, or introduce a second source inventory to obtain these identities.


## 18. Canonical hierarchy invariant and SD-18 overlay implementation — 2026-12-14

Canonical V1 owns structural hierarchy and container identity, including parent/child links and ordered children. SD-18 owns physical-page spatial context. These are complementary models, not competing hierarchies.

The following constraints apply to Stage 4_M and all upstream consumers:

- Preserve canonical element/container identities and original P1/P2 source-observation identities.
- Attach spatial geometry and relationships to those identities without changing canonical parent/child links.
- Allow an element to participate in multiple spatial relationships, including overlapping and nested regions, without assigning it multiple canonical parents.
- Never infer canonical ownership from geometric containment, overlap, intersection or proximity. A graphic inside a paragraph's bounding envelope does not thereby become a paragraph child.
- Use canonical TABLE_CELL ownership for table content boundaries; use SD-18 references for page-level spatial context. Neither model substitutes for the other.

The current SD-18 implementation exposes an owner-neutral canonical-region overlay contract and a table-owned adapter. The adapter preserves the exact P2 facet-collection identity and nested attempt/table index, verifies selected candidate-to-canonical TABLE identity, and checks available component geometry against the canonical table payload. It also publishes existing TABLE_CELL identities and their already-established parent row IDs as spatial overlays. It preserves unselected alternatives without assigning canonical element identities. It does not mutate CanonicalDocument B.

This is an initial integration boundary, not completion of table spatial traversal. Generic traversal and spatial-relationship support for canonical-region overlays remain subsequent work. Figure-region integration remains deferred pending a V1 figure producer.


## 19. M.0 contract amendment — 2026-12-14

This section records the Stage 4_M contract and capability inventory against the V1 source at the M.0 baseline. It supplements §§1–18 and resolves the contract boundaries that can be established from the current repository. It does not claim that the proposed contracts have been implemented, that any notation family is certified, or that the ten research decisions in §13 have all been experimentally resolved.

Where this amendment establishes an architectural invariant, it governs subsequent Stage 4_M implementation. Where it records a proposed typed shape or an experiment still required, that status is explicit. Existing P1/P2/P3 and canonical ownership contracts remain authoritative; this amendment does not authorize a second evidence stream, document hierarchy, capture path or legacy pipeline dependency.

### 19.1 M.0 verified V1 baseline

The inspected baseline is branch `feat/dev_canonical_model_impl_p4`, commit `82802a7f62ae9d00b445769ee51e530d2038ffcc`. The inventory covered the Stage 4_M design, SD-05 through SD-09, V1 capture/archive and source-index contracts, P3 claim/evidence contracts, canonical document and builder contracts, page layout, notation modules, and the existing TextFlow, list and table owner implementations.

The following capabilities exist in V1:

| Boundary | Existing capability | M.0 finding |
|---|---|---|
| P1 capture/archive | Versioned PyMuPDF profile, immutable archive, RAWDICT text, span/character observations, page geometry, drawings, images, and optional text-trace/bbox-log facets | Reuse the archive. Availability is facet/profile dependent. |
| P2 source identity | Source observation index, archive-backed evidence locations and reverse resolution | Reuse parent observation identities and exact nested locators. |
| P3 claims | Typed material claims, evidence/counter-evidence, alternatives, dependencies, assessment and abstention | Reuse for material notation decisions; do not create a notation-specific claim framework. |
| Canonical A/B | Existing typed element hierarchy, immutable A and shared V1 builder boundary | Preserve the existing hierarchy and one B. |
| Page layout | PageLayoutMap, page/region/column context and traversal facilities | Consume SD-18; do not build a second page map. |
| Notation evidence | PageSpatialMap and neutral observation evidence | Reuse and qualify against the actual archive facets. |
| Notation relationships | Owner attribution, scope qualification, script-position and geometric candidate relationships | Reuse as a starting point; current relationship vocabulary is not the complete SD-07 graph. |
| Notation candidates | Source-addressed character/token observations, lexical alternatives and a limited deterministic grammar | Research/implementation foundation, not a generalized notation grammar. |
| Notation resolver | Limited script/fraction structural decisions and consistency checks | Not yet the global constraint-aware resolver required by §4.4. |
| Owner composition | Existing paragraph/TextFlow, list-item and table-cell ownership | These are the owners Stage 4_M must adapt to; no shared notation composition path is yet qualified. |

The current `EquationPayload` in `src/learning_platform/models/v1/document.py` is projection-oriented: optional LaTeX, MathML and plain text, a display flag and a label. It is not a source-faithful expression representation. The existing notation modules do not yet constitute a registered end-to-end Stage 4_M specialist that takes the established owner inputs, produces notation artifacts and composes the result into CanonicalDocument B.

The current tests exercise important notation evidence and relationship behavior, including source/owner constraints and safeguards against promoting a drawing bar to a fraction solely from its appearance. Existing prototype equation tests and legacy `pipeline/document/` tests are not proof of V1 Stage 4_M integration or qualification. No test execution or certification is claimed by this inventory.

### 19.2 Authority and ownership invariants

The following boundaries are contract decisions for all subsequent Stage 4_M work:

1. **P1 is the only capture authority.** Stage 4_M consumes the sealed P1 archive. It does not reopen the PDF, re-extract content, invoke another PDF parser, or create a parallel source-observation stream.
2. **P2 is the source-identity authority.** Every source-backed notation atom resolves through an existing P2 observation and exact archive/facet locator. Nested members of a captured collection are identified by their parent observation plus a typed nested path; they are not promoted to fictitious independent P1 observations.
3. **P3 is the material-decision authority.** Recognition, structural and layout decisions that qualify as material claims use the existing claim/evidence/alternative/dependency/abstention contracts. Not every intermediate geometric measurement needs to become a claim.
4. **Canonical V1 owns document hierarchy and content ownership.** Stage 4_M does not create a second CanonicalDocument, sentence tree, paragraph tree, list tree, table tree or independent owner registry.
5. **SD-18 owns page-coordinate layout and page-level traversal.** Stage 4_M consumes the page map and its available references. Region and column membership are spatial context, not semantic ownership or automatic resolution gates.
6. **Existing canonical owners define hard content scope.** The hard notation scope is the physical page plus the established standalone, paragraph, list-item or table-cell owner. A candidate relationship may cross region/column hypotheses only when it remains within that page and owner scope and its own structural preconditions are supported.
7. **Interpretation remains distinct from observation.** Source atoms and neutral geometry are observations; lexical alternatives, parse candidates, SLT nodes and selected relationships are derived interpretations with producer/version and evidence lineage.
8. **CanonicalDocument A remains immutable.** Stage 4_M contributes to the single B through established builder and reconciliation boundaries.

### 19.3 Typed notation artifact and canonical reference contract

The canonical notation representation is a typed, source-addressed notation artifact referenced by the existing canonical Equation element. LaTeX, MathML and plain text remain derived projections; none is canonical truth.

The artifact is part of the existing CanonicalDocument V1 result envelope. It is not a second document model and it does not replace the canonical element hierarchy. The precise Python class and field names are an implementation detail to be finalized in the schema change, but the following logical contract is required:

| Contract part | Required information |
|---|---|
| Artifact identity | Deterministic artifact ID, schema version and producer/version identifiers |
| Owner binding | Physical page, existing canonical owner ID and standalone/paragraph/list-item/table-cell context |
| Source binding | P1 archive identity, P2 index identity/digest, exact parent observation references and nested source locators |
| Source atoms/tokens | Stable atom/token IDs, original observed value, source order, typed source range and lexical alternatives |
| Parse representation | Typed expression nodes/edges, grammar production/version, alternative roots or packed alternatives, and explicit unresolved components |
| Structural decisions | Candidate and selected relationships, rule identity/version, required evidence, counter-evidence, rejected alternatives and decision outcome |
| Spatial context | Coordinate-frame identity, geometry and references to SD-18/page-map observations; no geometry is silently converted into semantic role |
| Recognition outcome | Explicit outcome from the SD-05 outcome vocabulary, including partial, ambiguous, unsupported, insufficient-evidence and resource-limit states |
| Display layout | Display/inline placement, line membership, alignment and equation-label/relationship candidates, separate from expression syntax |
| Rendering projection | Derived LaTeX/MathML/plain text, renderer/profile/version, projection outcome and diagnostics |
| Reconciliation | Declared terminal source-atom dispositions, unresolved references and accounting result |

The artifact must permit more than one parse or structural alternative. A selected parse root is optional when evidence does not support a unique resolution. An ambiguous or partially recognized artifact remains a valid result and must not be coerced into a successful single-expression output.

Expression structure, display layout and canonical document ownership are distinct:
- the expression graph describes notation-internal structure;
- display layout describes how one or more expressions are arranged on the page;
- canonical parent/child ownership describes where the resulting content belongs in the document.

The SLT/packed-forest representation remains an internal interpretation artifact. It must not become another content hierarchy or mutate canonical parent/child links.

### 19.4 Source identity, ranges and terminal accounting

#### 19.4.1 Source identity

A notation atom must resolve to an existing P2 source observation. For a character nested in RAWDICT, the reference consists of the parent text-span observation, its P2 evidence location and a typed nested path to the exact character entry. Drawing-path and image components follow the same parent-observation-plus-nested-locator principle where those captured facets expose the component.

Do not mint a new P1 SourceAddress for every character, drawing command or nested collection member. Do not use an array index without its parent observation identity, facet identity and locator contract.

#### 19.4.2 Exact text ranges

Mixed-content composition requires a typed half-open source range over a declared source sequence:

`[start, end)`

The range contract must identify:
- the parent P2 source observation and exact nested locator;
- the source sequence to which offsets apply;
- the offset unit and indexing convention;
- the exact observed text represented by the range;
- deterministic lineage to the original observation.

Offsets must not ambiguously mix Python string indexes, Unicode code points, UTF-16 code units, provider character indexes or glyph/CID positions. Where those sequences differ, the mapping between them must be explicit and source-backed. A range must not be inferred from normalized text.

#### 19.4.3 Two complementary accounting levels

The implementation must preserve two distinct accounting ledgers:

1. **Canonical source-observation consumption:** existing P4 reconciliation accounts for the captured source observations consumed by canonical elements. A captured span remains one P2 source observation even when its text is split into multiple canonical children.
2. **Notation terminal-unit disposition:** Stage 4_M accounts for every declared notation-analysis terminal unit exactly once. For text, the terminal unit is the exact captured character/atom sequence selected by the notation evidence profile. For drawings/images, it is the explicitly declared captured component/asset unit; Stage 4_M must not claim finer granularity than P1 actually preserves.

Each declared terminal unit receives exactly one terminal disposition for the Stage 4_M run, such as:
- consumed by a recognized notation token/structure;
- retained as residual text/content outside notation;
- explicitly non-notation for the analyzed capability;
- unsupported or unavailable under the declared evidence profile;
- unresolved/ambiguous;
- excluded by a documented owner/scope rule;
- not processed because a declared resource limit was reached;
- failed, with the failure and source reference retained.

Intermediate states and alternative parse references do not count as additional terminal dispositions. Multiple parse alternatives may reference the same source atom, but they do not multiply its accounting disposition. A selected structural interpretation must not erase rejected alternatives or source atoms.

A run is not reconciled merely because the candidate builder returned tokens. It is reconciled only when every terminal unit in its declared input inventory has one valid terminal disposition, and all references and derived ranges resolve to the archive/index.

### 19.5 Mixed-content owner composition

The same notation artifact, tokenizer and grammar apply in all four owner contexts. Context adapters may supply different owner inputs and insertion positions; they must not implement different parsers.

The composition contract is:
- preserve the existing canonical owner ID and owner hierarchy;
- preserve the original source-span observation identity and P2 locator;
- replace a whole-span text projection with an ordered sequence of exact residual text ranges, notation references and any other already-owned content;
- preserve every original character, whitespace and punctuation mark in source order;
- ensure each source interval has one canonical presentation owner and is not duplicated between a text segment and an equation;
- retain non-contiguous notation components as source-backed components of one notation artifact only when the structural relationship is supported;
- leave unresolved/unsupported portions visible and traceable rather than dropping or silently normalizing them;
- preserve list-item order, table row/cell ownership and existing parent/child relationships.

For example, a source span containing prose before and after an inline expression may compose as residual text range, Equation element, residual text range. This is a composition illustration, not a rule that every candidate must be split or accepted.

The current shared builder provides element creation, parent/child composition, source-consumption marking and validation, but the inspected contract does not provide a complete source-range-aware child replacement/splitting operation. Before owner adapters are implemented, the V1 builder boundary must gain a narrowly scoped, validated operation (or equivalent explicit contract) to replace a whole-span projection with ordered range-backed children. It must validate:
- ranges are within the exact source sequence and do not overlap;
- source order is preserved;
- the ranges plus explicit non-text dispositions account for the declared source units;
- no source interval is represented twice in canonical content;
- parent/child ownership and reading-order invariants remain valid;
- the original P2 observation remains traceable and is consumed according to the existing canonical reconciliation contract.

This operation belongs in the shared canonical builder/owner-composition boundary, not in a paragraph-only, list-only or table-only notation parser.

### 19.6 Grammar, alternatives and resolution contract

One bounded compositional grammar is shared across standalone, paragraph, list-item and table-cell contexts.

The grammar/profile contract must version:
- lexical vocabulary and Unicode/symbol aliases;
- identifier, named-function, unit and chemical-element conventions;
- notation-family productions;
- precedence and associativity conventions;
- parser implementation/version and deterministic resource limits.

Alphabetic runs must not be split into variables, units or element symbols merely because a mathematical or scientific interpretation is possible. Lexical alternatives remain explicit where source evidence and the configured profile permit more than one reading.

The grammar inventory is compositional and may be qualified incrementally. It must cover the notation families named in §5; adding a family does not authorize a separate domain parser. Domain profiles may constrain vocabulary and productions but share the same token, expression and alternative contracts.

The selected parser is bounded Earley over the lexical-token lattice with an SPPF, as recorded in Part 30. The SPPF is the authoritative ambiguity representation. Root references and exact source intervals must be retained independently of any fully expanded AST projection. The AST projection is bounded and derived; it must not determine whether a root exists or whether its source tokens were recognized. Parser selection is closed unless new measured evidence justifies reconsideration.

The resolver is global and constraint-aware. It must preserve candidate and rejected relationships, enforce source-component exclusivity and hard page/owner scope, and accept a structure only when its declared preconditions are supported. Proximity, font size, paint order, alignment or LOS alone never proves semantic structure. Failure to find a grammar match is not proof that content is prose.

### 19.7 Capture profile and evidence capability boundary

The current P1 PyMuPDF profile is the baseline; Stage 4_M must qualify its actual captured facets rather than assume uniform evidence availability.

Known limitations that must remain explicit:
- the complete PDF/MuPDF/page-rotation/derotation transformation chain is not currently captured as a complete transform contract;
- drawings are captured through the current drawing facet, but the archive does not establish all extended clipping/group context;
- text trace and bbox-log evidence are optional facets and may be unavailable;
- OCR is unsupported;
- a page raster/crop fallback is not currently established by the described capture contract;
- nested RAWDICT character entries are not independent P1 source observations.

Coordinate comparisons are permitted only when the coordinate spaces and transformations are declared compatible. Missing transformations must not be fabricated. Missing facets must produce an explicit unavailable/insufficient-evidence outcome for capabilities that require them.

A P1 capture-profile extension is justified only when a named Stage 4_M capability is demonstrably impossible with the existing archived evidence. Such an extension must be narrowly scoped, separately approved, versioned and covered by archive/replay tests. Stage 4_M must never compensate by reopening the source PDF.

### 19.8 Rendering and resource contract

LaTeX, MathML and plain text are derived projections from the typed notation artifact. Rendering success does not establish recognition correctness, source fidelity or mathematical validity.

A renderer contract must define an allowlisted vocabulary, renderer/profile/version, output format, explicit success/failure outcome, diagnostics and bounded execution. It must not execute arbitrary TeX macros, shell commands or source-provided code. Input length, nesting, graph/node count, alternatives, matrix dimensions, expansion work, time and memory must be bounded.

A renderer failure is a projection failure; it does not erase a valid source-backed expression graph. A recognition or parsing resource-limit outcome must retain all unprocessed source references and assign explicit limit-exceeded dispositions. It must not raise an unqualified exception that loses the remaining candidate/source inventory.

The current P1 contract does not establish an archived page-raster/crop fallback. Until that capability is separately qualified, the artifact must report fallback unavailable rather than imply that a faithful source crop can be reconstructed without reopening the PDF.

### 19.9 M.0 decision register

This register clarifies the ten items in §13. “Contract direction established” means the architecture is defined for implementation; it does not mean code or corpus qualification is complete.

| §13 item | M.0 contract direction | Remaining evidence/decision |
|---|---|---|
| 1. Typed contract and expression graph | Typed source-addressed notation artifact referenced by canonical Equation; expression graph, alternatives, display layout and rendering are separate | Final schema names/serialization and validation implementation |
| 2. Generalized parser and packed forest | Parser-neutral grammar/alternative contract; preserve multiple parses | Comparative prototype and algorithm selection |
| 3. Grammar and lexical conventions | One compositional grammar with versioned vocabulary and domain convention profiles | Exact initial production/vocabulary inventory and adjudicated ambiguity cases |
| 4. Precedence and associativity | Explicit versioned convention profile; no hidden parser-order semantics | Final convention table, including ambiguous implicit operations |
| 5. Atom/token identity and derived IDs | Existing P2 parent observation plus exact nested locator; typed ranges and deterministic derived IDs | Final ID encoding and cross-run stability tests |
| 6. P1 capture profile | Existing profile is baseline; capability-specific facet requirements; no reopening | Corpus-backed gap analysis for transform, drawing, trace and raster needs |
| 7. Page map, graph and resolver | Consume SD-18; neutral candidates; global constraint-aware resolution within page/owner | Prototype comparisons, relationship inventory, coordinate/occlusion qualification and failure analysis |
| 8. Renderer and fallback | Derived projection, allowlist, explicit outcomes and bounded execution | Renderer selection, rendering corpus and source-raster fallback capability |
| 9. Real-PDF corpus/adjudication | Existing PDFs are candidate sources, not notation golden oracles; expected output must be independently adjudicated | Named adjudication owner, page/region ledger and reviewed corpus |
| 10. Thresholds and certification | Certify by notation family × owner context × evidence profile; report precision, false positives, ambiguity, abstention, accounting and resource behavior | Numeric thresholds set only after representative adjudicated data exists |

### 19.10 Corpus and qualification contract

The PDFs listed in §9 remain candidate fixtures until their exact pages/regions, source atoms, canonical owners and expected notation outcomes are independently adjudicated. Existing table/list adjudication records and the isolated equation prototype's TeX oracle do not substitute for a notation adjudication ledger.

Each notation golden case must record at least:
- source PDF hash and capture profile/version;
- physical page and reviewed region;
- exact P2 source observation and nested atom locators;
- established canonical owner identity/context;
- expected source text ranges and tokenization;
- expected supported structure and any acceptable alternatives;
- expected unresolved, unsupported or insufficient-evidence outcomes;
- expected display/layout relationships where applicable;
- reviewer/adjudication provenance and ledger version.

Qualification is reported per notation family, owner context and evidence profile. A success in standalone notation does not certify paragraph, list-item or table-cell composition. Positive cases require adversarial negative and ambiguous counterparts. Numeric thresholds are not established by M.0 and must be proposed only after the corpus is representative and independently adjudicated.

### 19.11 Minimal implementation sequence after M.0

Proceed inside Pipeline V1 in the following order:

1. Add typed notation artifact, expression/alternative, source-locator, decision, display-layout, rendering and reconciliation contracts.
2. Add the canonical Equation artifact reference and serialization/reload validation.
3. Define typed source ranges and deterministic atom/token/node/edge identity.
4. Add the validated shared builder/owner operation for exact source-range child replacement/splitting.
5. Define terminal-unit inventories, exactly-one disposition validation and explicit resource-limit outcomes.
6. Compare generalized parser/packed-alternative approaches using controlled and adversarial fixtures; record the result before selecting the implementation.
7. Qualify neutral evidence and candidate generation against existing archived observations and SD-18 context.
8. Implement deterministic global structural resolution and SLT/alternatives.
9. Integrate the same notation representation through standalone, paragraph, list-item and table-cell owner adapters.
10. Qualify display layout, safe rendering, fallback availability, archive/reload, P3 evidence, source reconciliation and deterministic replay.

Do not expand the grammar before the artifact, source accounting and owner-composition contracts are established. Do not begin owner-specific parsers. Do not make persistence, public API, Book/StudyPlan or downstream learning-intelligence changes under this amendment. Keep the legacy `pipeline/document/` untouched.

### 19.12 M.0 exit criteria

M.0 is complete when the following contract and governance items are agreed and recorded:

- [ ] Typed notation artifact and canonical Equation reference contract.
- [ ] Expression graph, parse alternatives and explicit recognition outcomes.
- [ ] Exact P2-backed source atom, nested locator and typed source-range contract.
- [ ] Separate canonical source-observation consumption and notation terminal-unit accounting.
- [ ] Exactly-one terminal disposition validation, including unsupported, unresolved and limit-exceeded outcomes.
- [ ] Shared owner-child replacement/splitting contract and invariants.
- [ ] Versioned grammar/profile and precedence/associativity contract.
- [ ] Parser comparison protocol and acceptance measurements.
- [ ] Capability-specific P1 facet requirements and explicit missing-evidence behavior.
- [ ] Safe renderer/projection contract and honest fallback availability.
- [ ] Notation corpus adjudication owner, ledger format and initial qualification scope.
- [ ] Family × owner context × evidence profile certification metrics and threshold-setting process.
- [ ] Incremental implementation plan and test/validation gates.

**M.0 status:** The V1 architecture and capability baseline have been inventoried and the contract directions above are recorded. M.0 is not declared complete until its open governance/evidence items and the exit criteria are reviewed and accepted. No implementation, test execution or notation-family certification is claimed by this amendment.


---

## 20. M.0 user review decisions and JSON-driven PDF qualification amendment — 2026-12-14

This appendix records the decisions and qualification direction discussed with the project owner on 2026-12-14. It refines the M.0 contract and qualification sections above. Where this appendix explicitly narrows or changes an earlier statement, this appendix is authoritative for the topics it addresses. It does not declare M.0 complete, authorize Stage 4_M implementation, or claim that a PDF generator or notation-family qualification already exists.

### 20.1 Canonical Equation boundary and external contract

The canonical boundary must represent one complete mathematical expression as one complete Equation result. The canonical consumer must not receive a collection of parser fragments as though those fragments were separate canonical equations.

For example, the expression

\[
\frac{x+2}{3}=5
\]

must be represented at the canonical Equation boundary as one complete equation, with a complete LaTeX projection such as the following:

    \frac{x+2}{3}=5

The exact serialization and field names remain subject to the canonical model contract, but the following boundary decisions are established:

- LaTeX, MathML and plain text are derived projections; none is the canonical mathematical truth by itself.
- A canonical Equation represents the complete expression, not implementation-level numerator, denominator, operator or token fragments.
- Source references are part of the external provenance contract. They identify the source observations used by the pipeline; they do not assert that the PDF itself supplied semantic labels such as “exponent”, “numerator” or “operator”.
- The public/external typed notation artifact is constrained by the consumer-facing contract. It must not expose internal parser data structures merely because one algorithm happens to use them.
- Internal notation processing is algorithm-dependent. Expression graphs, parse forests, packed alternatives, SLTs, candidate edges and intermediate nodes may be used internally if useful, but their shapes and algorithms are not prescribed by the external contract and must not leak across that boundary.

The PDF usually supplies observations such as characters, positions, drawing primitives, images and provider metadata. Mathematical roles are interpretations made by the pipeline. Provenance must preserve that distinction.

**Decision status:** Accepted: one complete Equation at the canonical boundary; a typed, source-addressed external artifact; derived output projections; internal representation remains processing/algorithm-dependent.

### 20.2 Source identity, ranges, accounting and owner composition

The following decisions were accepted in the preceding review and remain in force:

1. Source identity is anchored to the existing P2-resolvable observation and its exact nested evidence locator. Do not invent independent P1 identities for nested RAWDICT characters or other collection members.
2. Source ranges are typed, half-open ranges with explicit source sequence, offset unit and indexing convention. Where provider and Unicode indexing differ, the mapping must be explicit.
3. Canonical source-observation consumption and notation-analysis terminal-unit accounting serve different purposes and remain separate.
4. The existing canonical owner remains authoritative. A shared, validated source-range-aware composition operation must support replacing a whole-span projection with ordered text/Equation children without source loss, duplication or overlap.
5. The same notation capability is used for standalone, paragraph, list-item and table-cell contexts. Owner adapters compose results into existing owners; they do not introduce owner-specific notation parsers or parallel document trees.

For example, the source paragraph:

    The force is F = ma, where m is mass.

may be composed as residual text, one complete Equation (F = ma), and residual text. The children must retain exact source ranges and lineage. The equation's source reference must not consume the surrounding prose.

**Decision status:** Accepted source identity, typed source ranges, separate accounting purposes, shared owner composition and one shared notation capability across owner contexts.

### 20.3 Terminal disposition is internal pipeline processing

Terminal disposition is an internal processing/accounting mechanism. It is not a consumer-facing queue, external workflow or requirement for another service or user to act on every item.

The notation-processing stage owns assignment of the terminal outcome for each declared notation-analysis unit. Pipeline validation/reconciliation owns enforcement of the exactly-one-disposition invariant. Diagnostics and qualification reports may expose aggregate or case-level outcomes for engineering analysis.

Possible internal outcomes include consumed/used, unresolved, unsupported, failed and resource-limit-exceeded. The precise enum and schema are implementation details unless a later external contract explicitly requires them.

The invariant exists to prevent silent evidence loss. If a candidate contains an unusual glyph that cannot be interpreted, the pipeline must not silently drop it and emit a deceptively complete equation. Unprocessed source references must remain available when processing stops at a resource bound.

**Decision status:** Accepted as internal processing only. No external consumer action is required or implied.

### 20.4 Parser strategy is deferred

No parser algorithm is selected by M.0. The implementation may compare conventional parsing, generalized parsing, packed alternatives or other suitable approaches after the required behavior is represented in the controlled test suite.

Parser selection must be evidence-driven. Compare at least:

- correct interpretation of supported expressions;
- preservation of ambiguity where multiple interpretations remain plausible;
- deterministic replay;
- source provenance and source accounting;
- nested expressions and owner-context integration;
- bounded work and explicit limit outcomes;
- operational complexity and maintainability.

The fact that a generalized parser or packed forest is mentioned elsewhere in this design does not make either one a mandatory external contract or a pre-approved implementation choice.

**Decision status:** Deferred.

### 20.5 Mathematical precedence and associativity

The notation recognizer must follow standard mathematical conventions, commonly taught using PEMDAS, and the applicable mathematical rules for the notation family. PEMDAS is a mnemonic, not a complete formal grammar or an instruction to give multiplication higher precedence than division.

For ordinary arithmetic, the expected conventions include:

- Parentheses and other grouping constructs determine grouping.
- Exponents are evaluated before multiplication/division and addition/subtraction, subject to the conventional interpretation of unary signs and exponent scope.
- Multiplication and division have equal precedence and are conventionally grouped left to right.
- Addition and subtraction have equal precedence and are conventionally grouped left to right.
- Explicit grouping overrides the default precedence/associativity conventions.

Examples:

\[
2+3\times4 = 2+(3\times4)=14
\]

\[
a-b-c = (a-b)-c
\]

\[
a/b/c = (a/b)/c
\]

The implementation must also test cases for unary minus, exponent scope (for example, \(-x^2\) versus \((-x)^2\)), implicit multiplication, function application, fractions, subscripts, superscripts and notation-family-specific conventions. It must not resolve genuinely ambiguous or insufficiently evidenced notation by arbitrary parser order.

The controlled corpus is the place to make these conventions executable: each case records the intended grouping and the expected complete Equation. A later grammar/profile may encode the rules, but the external canonical contract does not expose parser internals.

**Decision status:** Accepted direction: follow PEMDAS as a teaching mnemonic together with standard mathematical rules. Exact grammar productions and edge-case conventions are to be made explicit through test cases and implementation design.

### 20.6 Global resolution and capture authority

The following were accepted:

- **Global resolution:** Preserve competing interpretations where evidence does not establish one result. Proximity, line of sight, font size, paint order or alignment alone must not prove mathematical structure or semantic ownership.
- **Capture profile:** P1/P2 remain the evidence authority. Stage 4_M consumes archived evidence and must not reopen the PDF to perform an independent extraction. Extend P1 only when a named capability is demonstrated to be impossible with the current archived evidence; any extension must be separately scoped, approved, versioned and qualified.

This acceptance does not claim that every desired evidence facet is currently captured. Missing or incompatible evidence must remain an explicit limitation rather than being fabricated.

**Decision status:** Accepted.

### 20.7 Rendering and source-image fallback: boundaries still to be finalized

The owner challenged the assumption that the pipeline controls the rendering application. The design must distinguish:

1. the projection produced by the pipeline;
2. the renderer/application selected by a consumer;
3. the visual result shown by that application.

The pipeline can define and validate the syntax and serialization of projections it produces. It may use a named, versioned reference renderer in its own qualification tests. It cannot guarantee identical visual output across arbitrary downstream applications, renderer versions, fonts or environments. Rendering success does not establish mathematical reconstruction correctness.

The current P1 capture contract does not establish an archived page-raster/crop fallback. Therefore, no source-image fallback capability may be promised on the basis of the current evidence archive. An image fallback would require a separately approved and qualified capture capability; the notation stage must not reopen the PDF to create one.

The exact projection-validation policy, reference renderer and any future fallback remain open for design discussion. This section is not approval to add a renderer dependency or expand P1.

**Decision status:** Constraint acknowledged; detailed rendering and fallback contract not yet accepted as final.

### 20.8 Qualification strategy: generated PDFs as the primary correctness oracle

The primary Stage 4_M correctness corpus must be generated by the project from declarative test data with known expected results. External PDF corpus acquisition and large-scale manual adjudication are not prerequisites for Stage 4_M qualification.

Real PDFs remain important, but serve a different primary purpose:

- user acceptance testing;
- robustness and usability evaluation;
- discovery of unanticipated PDF producer, font, layout and evidence behaviors;
- identification of new cases to add to the controlled generator suite.

A real PDF can become a correctness case when its expected content is independently established, but that is optional and should not gate the initial qualification strategy. Without an independent expected result, a real PDF can reveal a suspicious output but cannot by itself prove that every canonical Equation is right or wrong.

The qualification corpus therefore has two complementary inputs:

| Input class | Primary purpose | Expected-result authority |
|---|---|---|
| Project-generated controlled and adversarial PDFs | Correctness assertions, regression tests and qualification | Test specification created independently from the pipeline output |
| Real PDFs | User acceptance, robustness, exploratory evaluation and failure discovery | No correctness oracle unless a case is separately annotated |

The generated suite must include both positive cases and adversarial/negative cases. Some adversarial cases should expect an ambiguous, unresolved, unsupported or insufficient-evidence outcome. Correct abstention is a valid expected result; the generator must not define success as always producing LaTeX.

### 20.9 JSON-driven PDF generator: intended capability

Create a reusable PDF test-data generator driven by versioned JSON input. The JSON format must carry the parameters needed to vary document content, notation, layout, typography, PDF construction and evidence quality. It should support individual cases and suites, not only a fixed set of hand-authored fixtures.

The generator is a test-data tool, not part of the production document pipeline and not a notation recognizer.

A case specification should have, at minimum:

- suite schema version, suite/case identifiers and descriptive purpose;
- deterministic seed where randomized variation is used;
- page dimensions, page count, page rotation and relevant page-box settings;
- ordered blocks and their owner/context intent (standalone, paragraph, list item or table cell);
- text, equation and mixed-content instructions;
- per-run/per-glyph typography and placement controls where needed;
- drawing primitives and their geometry, stroke/fill, paint order and relationships to text;
- image placement and image-quality controls;
- columns, tables, cells, headers, footnotes, captions and other layout context;
- clipping, overlap, occlusion, transformation and rotation controls;
- evidence-profile variations and intentionally missing/unsupported evidence cases;
- expected canonical outcome and assertions, kept separate from the PDF supplied to the pipeline.

The exact JSON schema and field names are implementation decisions. The following is an illustrative shape, not a finalized schema:

    {
      "schema_version": "notation-pdf-suite-v1",
      "suite_id": "notation-adversarial-v1",
      "seed": 4217,
      "cases": [
        {
          "case_id": "ALG-001",
          "description": "Basic equation with a superscript",
          "document": {
            "page_size": "letter",
            "pages": [
              {
                "rotation": 0,
                "blocks": [
                  {
                    "type": "equation",
                    "owner": "standalone",
                    "layout": "glyph_positioned",
                    "content": "x² + 3x + 2 = 0",
                    "font": "Times-Roman",
                    "font_size": 14
                  }
                ]
              }
            ]
          },
          "expected": {
            "outcome": "recognized",
            "equation_count": 1,
            "latex": "x^{2} + 3x + 2 = 0"
          }
        },
        {
          "case_id": "AMB-001",
          "description": "Superscript-like footnote marker",
          "document": {
            "page_size": "letter",
            "pages": [
              {
                "blocks": [
                  {
                    "type": "text",
                    "content": "The value of x is 2"
                  },
                  {
                    "type": "text",
                    "content": "1",
                    "font_size": 7,
                    "offset_y": -5
                  }
                ]
              }
            ]
          },
          "expected": {
            "outcome": "ambiguous_or_unresolved"
          }
        }
      ]
    }

The generator must separate PDF-generation instructions from oracle use. It may accept one JSON suite containing both document and expected sections, but it must emit a separate expected-result manifest. The PDF-generation backend must use only the document-generation portion. The pipeline receives only the generated PDF through the normal P1/P2 and Pipeline V1 path. The expected manifest is read only by the test harness after pipeline execution; expected LaTeX, semantic roles, source ranges and test labels must never be supplied to the pipeline as hints.

The generated PDF must not embed the expected result in document metadata, hidden text, sidecar files visible to the pipeline, filenames used as hints, prompts or any other pipeline-readable channel.

### 20.10 Required variation dimensions and adversarial coverage

The generator should make it possible to vary the following dimensions incrementally.

| Dimension | Examples of controlled variation |
|---|---|
| Mathematical notation | Algebra, relations, inequalities, nested fractions, radicals, delimiters, scripts, accents, calculus, vectors, matrices, units, uncertainty, chemistry formulas and reactions |
| Owner context | Standalone expression, inline paragraph, list item/worked step and table cell |
| Typography | Font family, embedded/non-embedded fonts, font size, weight, italic, glyph encoding, spacing, baseline, script offset, mixed fonts and unusual glyphs |
| Geometry | Horizontal/vertical/rotated text, skew, scaling, overlap, clipping, partial visibility and transformed coordinates |
| PDF construction | Text runs, individually positioned glyphs, vector lines/shapes, images, mixed text/drawing content and different paint orders |
| Page layout | Single/multiple columns, tables, nested cells, headers, footers, captions, footnotes, page breaks and equations near page boundaries |
| Source ordering | Text extraction order versus paint order, interleaved drawing/text operations, provider grouping and reordered content streams |
| Evidence quality | Missing optional facets, unsupported glyphs, low-resolution images, image-only notation, absent drawing evidence and incompatible coordinate transformations |
| Adversarial context | Ordinary prose, labels, citations, section numbers, table rules, underlines, diagram arrows and nearby unrelated equations |

The suite must include deliberately confusing cases, including:

- exponent versus footnote, ordinal, citation or section marker;
- fraction bar versus minus sign, underline, table border or paragraph rule;
- radical versus check mark or unrelated drawing;
- vector accent versus implication arrow, reaction arrow or diagram arrow;
- matrix versus ordinary table or aligned prose;
- nearby independent equations versus a true continuation;
- derivation steps versus unrelated vertically aligned equations;
- display equation versus centered ordinary text;
- genuine script attachment versus a nearby unrelated glyph;
- rotated/vertical/bidirectional text and mixed writing directions;
- clipped, covered, malformed, image-only or unsupported notation;
- missing transform, drawing, trace or other required evidence.

Use paired/differential cases wherever practical. A pair should differ in one controlled property while keeping other properties constant—for example, the same glyph positions with a true fraction bar in one PDF and a table rule in the other. This makes false positives and regressions easier to isolate.

Adversarial cases must include expected abstentions. The generator and test harness must not reward forced reconstruction when the source evidence is insufficient.

### 20.11 End-to-end qualification workflow

The intended workflow is:

1. Validate the suite against the versioned JSON schema.
2. Generate PDFs deterministically from the document-generation portion of each case.
3. Emit a separate expected-result manifest for the test harness.
4. Record reproducibility metadata, including generator version, input hash, seed, PDF backend/version, relevant font identity and generated PDF hash.
5. Feed each generated PDF through the normal P1 capture and P2 source-index path.
6. Run the normal Pipeline V1 processing path, including notation recognition and existing canonical owner composition.
7. Validate the canonical Equation boundary, source references, source ranges, owner composition and reload behavior where applicable.
8. Compare actual output with the independent expected manifest.
9. Report results by notation family, owner context, evidence profile, expected outcome and failure category.
10. Preserve failing PDFs, JSON inputs, manifests and run metadata so failures can be reproduced and minimized.

Assertions should cover more than the final LaTeX string:

- complete Equation count and owner placement;
- expected mathematical expression and structural equivalence;
- source observation references and exact source ranges;
- no source loss, duplication or illegal overlap during owner composition;
- correct handling of supported, ambiguous, unresolved, unsupported and resource-limited cases;
- deterministic output for a fixed input, seed and generator/backend version;
- serialization/reload preservation;
- no use of the expected manifest by the pipeline.

Where LaTeX formatting can legitimately differ while representing the same expression, compare normalized mathematical structure using a test-harness reference mechanism rather than relying only on byte-for-byte string equality. The canonical serialization policy remains a separate contract decision.

### 20.12 Generator implementation direction and repository fit

The current repository already contains scripts/generate_equation_corpus.py. Its inspected implementation reads a local source manifest, opens existing PDFs with PyMuPDF, extracts text from the first page and classifies math-like lines. It is an extraction/classification corpus utility; it is not a JSON-driven PDF generator and does not create adversarial PDF layouts.

The inspected pyproject.toml declares PyMuPDF as a project dependency and does not declare ReportLab in the project or development dependency lists. The existing integration test tests/integration/test_pipeline_e2e_book_order.py contains ReportLab-oriented test helper structures. These are repository conventions to consider, not proof that an existing notation PDF generator is available.

Initial implementation recommendation:

- Prefer PyMuPDF as the first PDF-generation backend because it is already a project dependency and is also used by the existing PDF corpus utility.
- Keep the generator behind a small backend boundary so another backend or carefully controlled low-level PDF construction can be added when a specific test case cannot be represented adequately.
- Do not add a required ReportLab dependency solely by assumption. Add a dependency only if a demonstrated generation capability requires it and the project accepts that dependency.
- Keep the JSON schema and test-case model independent of the backend. The same case intent should be renderable by another backend where feasible.
- Keep suite specifications and expected manifests as versioned test data. Generate PDFs and run artifacts into a designated temporary/artifact location; decide separately which curated PDFs, if any, should be committed.
- A proposed script name such as scripts/generate_notation_test_pdfs.py is only a naming suggestion; no such file is asserted to exist.

The generator should be reusable beyond notation. Its document/layout controls should support future tests of text flow, tables, lists, page layout, source accounting and other PDF extraction behavior.

### 20.13 Qualification and reporting model

Controlled generated PDFs are the primary correctness oracle. Real PDFs are used for user acceptance and robustness, and can be promoted into correctness cases only when independent expected results are available.

Qualification reports should distinguish at least:

- notation family;
- canonical owner context;
- evidence/capture profile;
- expected outcome class (recognized, ambiguous, unresolved, unsupported or limit-exceeded);
- false positive and false negative behavior;
- source reconciliation and owner-composition integrity;
- deterministic replay and resource-limit behavior.

The previously proposed family × owner context × evidence profile reporting model remains a useful qualification design direction. Numeric thresholds must be derived from actual controlled-suite results and explicit product acceptance requirements; no thresholds are established by this appendix.

A generated corpus is not automatically representative merely because it is large. It must include diverse construction mechanisms and paired/adversarial controls, and its coverage must be reviewed against the intended notation families and owner contexts. Real-PDF user acceptance testing remains necessary to discover cases that the generator did not anticipate.

### 20.14 Revised M.0 decision summary

| Topic | Recorded position |
|---|---|
| Canonical Equation | Accepted: one complete mathematical expression at the external canonical boundary |
| Typed notation artifact | Accepted externally, with source references; internal representation remains algorithm-dependent |
| Source identity and nested locators | Accepted |
| Typed source ranges | Accepted |
| Separate source-consumption and terminal-unit accounting | Accepted |
| Terminal disposition | Internal processing and pipeline validation only |
| Shared owner composition | Accepted |
| One notation capability across owner contexts | Accepted |
| Parser algorithm | Deferred at M.0; superseded by Part 30, which selects bounded Earley/SPPF. Implementation correctness and qualification remain open. |
| Mathematical precedence/associativity | Follow standard mathematical conventions; use PEMDAS as a mnemonic, not as a simplistic parser implementation |
| Global resolution | Accepted |
| P1/P2 capture authority | Accepted; extensions require a demonstrated evidence gap |
| Rendering application guarantees | Not accepted; pipeline cannot guarantee arbitrary downstream renderer output |
| Source-image fallback | Not established by current capture; remains deferred |
| Primary correctness corpus | Project-generated PDFs with independent expected-result manifests |
| Real PDFs | User acceptance, robustness and discovery; independently annotated cases are optional correctness additions |
| JSON-driven generator | Accepted as the intended test-data capability; implementation design and schema remain to be completed |
| Parser/certification numeric thresholds | Deferred until controlled test evidence and product acceptance criteria exist |

### 20.15 Updated M.0 exit and implementation gates

Before M.0 is closed, the following contract points must be reviewed against this appendix:

- [ ] Confirm the complete-Equation external boundary and keep parser/intermediate structures internal.
- [ ] Confirm the external typed artifact's source-reference responsibility without exposing algorithm-specific internal representation.
- [ ] Confirm source identity, nested locator, typed range and source-accounting invariants.
- [ ] Confirm terminal disposition is internal processing with pipeline-owned validation.
- [ ] Confirm shared owner composition and one notation capability across all owner contexts.
- [ ] Confirm standard mathematical precedence/associativity conventions and the initial edge-case examples.
- [x] M.0 parser deferral is historical; Part 30 records the selected bounded Earley/SPPF architecture. Implementation correctness and qualification remain open.
- [ ] Confirm P1/P2 evidence authority and the capability-gap approval rule.
- [ ] Resolve the rendering projection policy without promising arbitrary downstream application fidelity.
- [ ] Keep source-image fallback unavailable until a separately approved capture capability exists.
- [ ] Approve the generated-PDF correctness-corpus strategy and real-PDF user-acceptance role.
- [ ] Define the JSON suite schema, expected-result manifest boundary and generator/backend responsibilities.
- [ ] Define initial notation-family, owner-context and adversarial coverage for the first generator suite.
- [ ] Define end-to-end assertions, reproducibility metadata and qualification reporting.
- [ ] Set numeric acceptance thresholds only after controlled test results and product requirements are available.

The JSON-driven generator is a planned test-data capability, not an existing implementation. No PDF generator, new test fixture, schema, renderer integration or pipeline code is created by this documentation amendment. No tests or notation-family certification are claimed. M.0 remains open until the outstanding contract and qualification decisions are reviewed and accepted.


---

## 21. M.0 contract decision and qualification status — 2026-12-14

The contract decisions summarized in Part 25 supersede the earlier open checklist where they record an explicit accepted or deferred policy. In particular, the JSON-driven generator is now implemented on this branch; earlier statements that it is merely planned are stale.

**Historical note:** this section records the M.0 baseline before qualification completed. M.0 was subsequently closed after M0_1–M0_5 passed and the generated P1/P2 evidence ledger was reviewed. See [Part 26 — M.0 qualification progress](26-pipeline-v1-p4-stage-4m-m0-qualification-progress.md) for the closure record.

The branch currently contains:
- a 16-case JSON-driven PDF suite and separate expected-results oracle;
- an integration harness that drives every generated case through normal admission, P1 capture, archive reload, P2 indexing, mapper projection and spatial-map construction;
- dynamic resolution of expected evidence selectors to actual P2 identities, archive locations and nested locators (never guessed from generator element IDs);
- an Actions workflow that runs generator, integration, slow real-PDF and notation evidence/relationship tests, and publishes generated-PDF/schema and source-evidence-ledger artifacts;
- a source-level and controlled-runtime comparison of V1 deterministic candidates, SymPy Lark, the custom LaTeX structure parser and the research geometry reconstructor; and
- four-owner canonical composition tests, including actual P2 SourceAddress lineage and source-inventory consumption.

No current test result is implied by the presence of these files. The current branch-head Actions run and the actual evidence-ledger artifact are the execution authorities. Do not declare a notation family recognized, an owner context certified or Stage 4_M complete from the capture-only assertions.


---

## 22. Stage 4_M.1 kickoff — source and neutral evidence qualification

**Kickoff date:** 2026-12-15  
**Baseline branch:** `feat/dev_canonical_model_impl_p4`  
**Baseline commit:** `2e669a4812d472eb3e610e1544f988142615cf22`  
**Status:** Started; repository baseline inspected. M.1 execution and qualification are not yet claimed.

M.0 is closed under Part 26. M.1 now begins the first evidence qualification slice in the delivery plan in §7. This is not a parser-selection, notation-recognition or canonical-composition milestone.

The M.1 exit remains exactly the §7 contract: **position and geometry are reproducible neutral facts; no exponent, fraction, radical or other semantic role is asserted in this slice.**

### 22.1 Verified implementation baseline

The following V1 components already exist and are the implementation starting point:

- `capture/pymupdf/profile.py` defines the versioned `pymupdf-native` capture profile (currently profile version 4), exact Python/PyMuPDF/MuPDF runtime identity, required geometry/text facets, optional drawings/texttrace/bboxlog facets and unsupported OCR.
- `capture/pymupdf/page_capture.py` captures unsorted RAWDICT text, span/line metadata, drawing records, images, text trace and bbox-log evidence when available. It records page rectangle, MediaBox, CropBox, page rotation and the declared text coordinate space.
- `specialists/notation_evidence.py` builds a deterministic, page-scoped `PageSpatialMap` from a sealed archive and reconciled P2 source index. It retains archive/index identity, capture-profile identity, facet coverage, P2 identity, evidence location and nested collection path. RAWDICT characters and drawing components remain nested members of their parent source observations.
- `specialists/notation_relationships.py` records canonical owner attribution, source-scope qualification, local writing-direction projections, script-position measurements, native span flags and bounded geometric relationship candidates.
- `specialists/page_layout.py` builds a deterministic SD-18 page-layout view with spatial elements, region/column hypotheses, traversal, spatial relationships and observation accounting.

These components are foundations, not proof that the M.1 requirements are qualified. In particular, the current relationship vocabulary is not the complete SD-07 neutral graph.

### 22.2 Known evidence and qualification gaps

1. **Page transforms:** the capture stores page boxes, rotation and coordinate-space labels, but not the complete PDF/MuPDF/page-rotation/derotation transform chain. `PageFrameEvidence.transform_chain_status` is explicitly `not_captured`. Cross-frame comparisons must abstain; no transform may be reconstructed from assumptions.
2. **Drawing context:** current capture calls `Page.get_drawings()` without the extended clipping/group hierarchy. The default drawing facet must be qualified as such; do not claim complete clip/group/visibility evidence.
3. **Optional paint evidence:** text trace and bbox-log are optional facets. Their status and cardinality must be recorded per page. Text trace is not one-to-one with RAWDICT and must not be joined by array index.
4. **Script flags:** TextPage superscript flags are span-level evidence. Text-trace flags are a different field and must not be treated as the TextPage superscript bit. There is no general native subscript flag.
5. **Direction and baseline:** current script-position code uses captured line direction and writing mode when available. Missing or inconsistent direction/baseline evidence must remain unresolved rather than being replaced with a horizontal default.
6. **Page layout:** the current SD-18 implementation is an initial coordinate-map/traversal baseline. Broader region discovery, upstream figure/table region integration and non-zero page-rotation/CropBox qualification remain open.
7. **Corpus adjudication:** the selected real PDFs in §9.2 are candidate qualification sources, not golden oracles. Their exact pages/regions and source atoms must be visually adjudicated before strict expected-geometry assertions are added.

### 22.3 M.1 qualification workstreams

| Workstream | Scope | Required evidence |
|---|---|---|
| **M1-A — P1/P2 source-facet qualification** | RAWDICT characters and span/line metadata; font/style; direction/wmode; drawings; images; texttrace; bboxlog; page frame and capture profile | Per-fixture/page facet ledger with observed/absent/partial/failed/unavailable status, profile/runtime versions, exact P2 identity and nested locators |
| **M1-B — SD-06 neutral script-position qualification** | Local writing-direction basis; character origin/bounds; baseline reference; native span flags; raised/lowered position and candidate base attachment | Horizontal, rotated-text, vertical-writing, mixed-font, bidirectional, multi-character-base, footnote/ordinal negative and missing-evidence cases; no semantic role labels |
| **M1-C — SD-07 Phase 1 neutral geometry qualification** | Page-wide inventory; same-frame geometry; neutral relations; LOS and non-LOS candidate generation; occlusion/intervening observations; SD-18 context | Deterministic map/graph replay, complete observation accounting, owner/page scope enforcement, region/column crossing where valid, and adversarial negative cases |
| **M1-D — Capture-profile gap decision and final replay** | Determine whether existing archived evidence is sufficient; request a narrow P1 extension only for a demonstrated missing capability | Explicit gap analysis, versioned profile decision if needed, archive/reload verification, exact producer versions and passing CI evidence |

### 22.4 Candidate source corpus

Use the Part 24 §9.2 corpus as discovery input:

- `e_equations.pdf` — equation/prose boundaries and display-layout controls.
- `chem_p12.pdf` — chemistry notation, after visual selection of the relevant regions.
- `t_quantities.pdf` — quantity/unit notation and superscripted-unit negative controls.
- `bigler_p314.pdf` — framed-panel and table-rule/underline/fraction-bar negative controls.
- `t_periodic.pdf` — locally rotated/discontiguous chart content and graphic ownership controls.
- `a2_p09.pdf` and `a2_p19.pdf` — table-bearing pages for later cell-owner evidence, without treating native table candidates as cell truth.

The PDFs and their original bytes remain authoritative. Source descriptions and previous table adjudications are discovery aids, not automatic M.1 geometry oracles. The qualification harness must compute and record source SHA-256 from the actual fixture bytes; a Git object/blob identifier is not a source-file SHA-256.

Use controlled/generated PDFs for exact rotation, vertical writing, bidirectional and missing-facet cases where a source fixture does not provide a deterministic, independently understood example. Generated expected results must remain separate from the generator input and must not be derived from the observed spatial map.

### 22.5 M.1 invariants and exit criteria

M.1 may close only when all of the following are demonstrated:

- All evidence is consumed from the sealed P1 archive through P2; no PDF reopening or second extraction pass occurs in P4.
- Capture profile, provider API calls, Python/PyMuPDF/MuPDF versions and per-facet outcomes are retained with the evidence record.
- Every derived observation resolves to an existing P2 identity and exact archive evidence location; nested members retain their parent identity plus exact nested path.
- RAWDICT, text trace, bbox-log and drawing streams retain their own identity/cardinality. No undocumented index-based joins are introduced.
- Geometry retains original coordinate values and frame labels. Comparisons occur only in a declared compatible frame; unavailable transformations produce explicit unresolved/unavailable results.
- SD-06 outputs neutral position/attachment facts only. Native superscript flags remain span-level; position, attachment and semantic role remain distinct.
- SD-07 Phase 1 outputs neutral geometry/relationship evidence only. It does not label fractions, radicals, vectors, delimiters, matrices, equations or chemical structures.
- LOS is one candidate signal, not proof or a mandatory relationship. Non-LOS candidates and intervening/occlusion evidence are retained where applicable.
- Page identity and established canonical owner boundaries remain hard scope. Region/column membership is spatial context, not a hard semantic partition.
- The same archived inputs and producer/profile versions reproduce stable identities and measurements; limits or missing inputs produce explicit outcomes rather than silent truncation or guessed values.
- The selected horizontal, rotated, vertical, mixed-font, multi-column, bidirectional and missing-evidence cases have independent expected observations and passing tests.

No mathematical parser is selected or expanded by M.1. No semantic notation-family recognition, display classification, rendering guarantee, owner composition or Stage 4_T certification is implied by its completion.

### 22.6 Implementation order

1. Build the fixture/page/facet inventory and identify which candidate real-PDF regions require visual adjudication.
2. Add focused tests for P1/P2 evidence preservation, capture-profile identity, coordinate-frame compatibility and exact nested locators.
3. Qualify SD-06 position evidence independently from SD-05 recognition, adding rotated/vertical/bidirectional/mixed-font and missing-evidence adversarial cases.
4. Complete the SD-07 Phase 1 neutral map/relationship inventory and exact SD-18 integration; retain LOS and non-LOS alternatives without semantic labels.
5. Evaluate the demonstrated gaps before changing P1. If extended drawings or transform matrices are required, specify the smallest versioned capture-profile extension and archive/replay compatibility tests.
6. Run the focused tests, then the full branch CI; inspect the generated source/facet/geometry evidence artifacts before recording M.1 closure.

See [Part 27 — M.1 source and neutral evidence qualification progress](27-pipeline-v1-p4-stage-4m-m1-source-neutral-evidence-qualification-progress.md) for the execution log and current exit status.


---

## 23. Appendix A — M.1 source and neutral evidence qualification playbook

**Purpose.** This appendix turns the M.1 kickoff assessment into an executable qualification plan. It records what has been learned from the current V1 implementation, what must be proven, the order in which evidence should be gathered, the expected artifacts and tests for M1-A through M1-D, and the decisions that must remain open until the evidence exists.

**Status at authoring:** planning and baseline assessment only. The kickoff inspection is not a qualification run. M.1-A through M.1-D must be updated with commit references, commands, test outcomes and artifact locations as work is executed. No item below should be read as passed merely because its test or deliverable is specified.

### 23.1 Qualification question and boundary

M.1 answers one bounded question:

> Can Pipeline V1 reproduce source-backed position, geometry and neutral spatial relationships from the sealed P1 archive through P2, with exact provenance, explicit capture limitations and deterministic replay?

M.1 does not answer whether an observation is an exponent, subscript, fraction bar, radical, vector accent, delimiter, equation, chemical symbol or other notation role. It does not select or qualify a parser, grammar, notation-family recognizer, display-equation classifier, renderer, owner-composition adapter or Stage 4_T table certification.

The intended evidence chain is:

1. Original fixture bytes and independently selected physical page/region.
2. P1 capture profile, producer/runtime identity, page result and per-facet outcome.
3. Sealed archive and its stable identity.
4. P2 source-observation index/resolver identity and exact source observation.
5. Nested member locator where the evidence is a character, path component or other member inside a captured observation.
6. Neutral page-spatial evidence and its coordinate-frame declaration.
7. SD-06 position measurements and/or SD-07 Phase 1 neutral relationships, each retaining the P2 provenance above.
8. Deterministic replay and explicit accounting of observed, unavailable, unsupported, partial, failed, unresolved and excluded evidence.

P4 must not reopen the original PDF or create a second extraction stream to fill a gap. If a required fact was not captured, M.1 records the gap and M1-D decides whether a narrowly scoped, versioned P1 profile change is justified.

### 23.2 Initial assessment — what the current code gives us

The current implementation is a useful foundation, but it is not yet a qualified neutral-evidence pipeline.

| Area | Verified baseline | Consequence for M.1 |
|---|---|---|
| Capture profile | `pymupdf-native` profile v4 records profile/runtime information, declared API calls and required/optional/unsupported facets | The actual page-level outcomes and API behavior need a reproducible fixture ledger; profile declarations alone do not prove a facet was present on a page |
| Page capture | P1 captures unsorted RAWDICT text, span/line metadata, page boxes and rotation, drawings, images, and optional texttrace/bboxlog | M1-A must establish what is preserved, with what cardinality, and under which exact capture options |
| Coordinate frames | Page rectangle, MediaBox, CropBox, rotation and coordinate-space labels are present; the complete PDF/MuPDF/rotation/derotation transform chain is not | Cross-frame geometry must abstain until compatible-frame evidence or an explicitly captured transform is available |
| Drawing evidence | Current drawing capture uses `Page.get_drawings()` without extended clip/group hierarchy | Do not infer complete clipping, grouping, paint order or visibility from the current drawing facet |
| Optional paint evidence | Texttrace and bboxlog may be unavailable and can vary in cardinality by page | Absence, API unsupported, capture failure and not-requested/not-checked are different outcomes; preserve the distinction |
| Source identity | P2 indexes archive-backed observations; RAWDICT characters and drawing path components are nested members of parent observations | Nested evidence retains the parent P2 identity plus a stable nested path; it must not be promoted to an invented independent P1 source address |
| Texttrace relationship | Texttrace has its own grouping/cardinality and is not a positional mirror of RAWDICT | Array-index joins are invalid; any correspondence must be explicit, evidence-backed and independently tested |
| Script evidence | TextPage superscript flags are span-level; texttrace flags are a different field set; there is no general native subscript flag | Native flags, measured position and candidate attachment remain separate observations |
| Direction/baseline | Existing relationship code can use line direction and writing mode when available | Missing, contradictory or insufficient direction/baseline evidence must remain unresolved; horizontal defaults are not acceptable |
| Page layout | SD-18 supplies an initial spatial map, region/column hypotheses, traversal, relationships and accounting | M.1 should integrate and qualify this view, not build a competing page map; broader region/table/figure and rotation/CropBox behavior remains open |
| Relationship graph | Existing notation relationships provide owner/scope, direction projection, script-position measurements and geometric candidates | This is a foundation, not proof of the complete SD-07 Phase 1 neutral graph |

The principal engineering judgment is to qualify the evidence authority and frame compatibility before tuning geometric heuristics. A sophisticated relationship algorithm cannot repair ambiguous source identity, an unrecorded transform or missing paint evidence.

### 23.3 Execution order and dependency rationale

The work is ordered to reduce rework and prevent downstream tests from asserting facts the capture layer cannot support.

| Order | Work | Depends on | Exit artifact / decision |
|---|---|---|---|
| 0 | Freeze and record the branch baseline; verify the existing tests and current profile contracts used by the work | Current M.1 kickoff | Baseline commit, test inventory and known-warning record |
| 1 | **M1-A:** build the fixture/page/facet/source-identity ledger | P1/P2 capture and archive contracts | Reproducible evidence inventory and named gaps |
| 2 | **M1-B:** qualify SD-06 neutral script-position evidence | M1-A confirms source fields, direction/baseline availability and locator behavior | Independent expected observations and passing focused tests |
| 3 | **M1-C:** qualify SD-07 Phase 1 neutral spatial inventory/relationships and SD-18 integration | M1-A source/frame facts; M1-B direction/projection behavior where shared | Neutral graph/map replay, accounting and adversarial evidence |
| 4 | **M1-D:** decide on capture-profile changes, then run final archive/replay and CI qualification | Findings from M1-A/B/C | Explicit no-change/change decision, profile version if changed, final qualification record |

M1-B and M1-C may have implementation work in parallel only after M1-A has established the source identity and frame contracts they rely on. Their acceptance must not be merged: a passing script-position suite does not establish neutral graph completeness, and a passing geometry graph does not establish correct local writing-direction measurements.

M1-D is a decision gate, not a presumption that P1 must change. The preferred outcome is no profile change when the archived evidence is sufficient. A change is warranted only when a named M.1 requirement cannot be supported from the current sealed archive and the missing fact is appropriate for P1 to capture.

### 23.4 M1-A — P1/P2 source-facet and provenance qualification

**Objective.** Prove that every neutral-evidence input can be traced to the sealed archive and P2 index, and establish exactly which source facets are present, partial, unavailable, unsupported or failed for each selected page.

**Scope.**
- RAWDICT blocks, lines, spans and characters, including original text, source ordering, origin/bbox and available font/style/size/flags/direction/wmode fields.
- Page frame facts: page rectangle, MediaBox, CropBox, rotation and declared coordinate spaces.
- Drawing observations and nested path components, including only those paint/clip/group facts actually captured.
- Image observations and available image metadata/payload references.
- Optional texttrace and bboxlog observations, their independent identity/cardinality and per-page status.
- Capture profile ID/version, declared API calls/options, Python/PyMuPDF/MuPDF versions, P1 page outcome, archive identity and P2 index identity/digest.
- Exact P2 source identity, archive evidence location and nested path for every derived member.

**Execution tasks.**
1. Select physical pages and exact regions from the candidate fixture corpus in §9.2. Record why each page is included; do not choose pages solely from a filename or assumed subject.
2. Compute SHA-256 from the actual fixture bytes and record the fixture path, byte length and physical page number. Do not substitute a Git blob/object ID for the file digest.
3. Capture through the existing P1 pipeline and reload the sealed archive through the normal archive path. Do not add a direct-PDF shortcut to P4 tests.
4. Build a per-page, per-facet ledger. Use explicit statuses that distinguish at least: observed, absent in source/page, partial, unavailable, unsupported, failed and not checked/not requested. Record counts and reason/evidence for non-observed outcomes.
5. Resolve representative top-level and nested observations through P2. Prove that a nested RAWDICT character or drawing path component resolves through its parent observation and exact nested locator.
6. Record source order and raw values before any derived normalization or geometric projection.
7. Verify that texttrace and bboxlog retain their own identities and cardinalities. Add a negative assertion preventing undocumented index-based matching with RAWDICT.
8. Verify archive reload produces the same P2 identity/evidence locations and facet dispositions for the same profile/runtime inputs.

**Recommended fixture strategy.** Use `e_equations.pdf`, `chem_p12.pdf`, `t_quantities.pdf`, `bigler_p314.pdf`, `t_periodic.pdf`, `a2_p09.pdf` and `a2_p19.pdf` as discovery candidates. Add small controlled PDFs for capture conditions that cannot be isolated reliably in the real corpus. Visual adjudication must identify the exact page/region and expected source atoms before a real-PDF case becomes a strict geometry oracle.

**Deliverables.**
- A machine-readable or otherwise deterministic fixture/page/facet manifest.
- A human-readable summary of per-facet status and capture-profile/runtime identity.
- A list of source-identity and coordinate-frame gaps, each linked to an affected fixture/page and downstream requirement.
- Focused archive/reload and P2 nested-locator tests.

**Acceptance criteria.**
- Every included page has a byte-level fixture identity and physical page number.
- Every claimed observation is archive-backed and resolves through P2.
- Nested members retain parent identity plus exact nested path.
- Optional/unsupported/failed/absent states are not collapsed into a single null/empty interpretation.
- Texttrace/bboxlog are not joined to RAWDICT by array position.
- Repeated capture/reload under the same declared profile/runtime produces stable identity and facet accounting.
- The ledger does not claim clip/group visibility, transforms or other details the current API call did not capture.

**Non-goals and stop conditions.** M1-A does not classify notation, infer script roles, decide geometric relationships or change P1 capture. If a test needs a field not present in the archive, record the gap for M1-D instead of reopening the PDF or silently extending the capture path.

### 23.5 M1-B — SD-06 neutral script-position qualification

**Objective.** Prove that measured local position and candidate attachment facts are reproducible under the actual writing direction and coordinate frame, without asserting semantic superscript/subscript roles.

**Evidence dimensions to keep separate.**
1. Native TextPage superscript flag, when present, with its span-level scope.
2. Captured character/span geometry and baseline/origin evidence.
3. Derived projection onto a local writing-direction basis and its normal.
4. Measured raised/lowered positional relation, including method/version and required inputs.
5. Candidate attachment to a source-backed base or base group, including alternatives/abstention.
6. Semantic interpretation (exponent, subscript, footnote, ordinal, unit power, charge, isotope, etc.), explicitly outside M.1.

**Execution tasks.**
1. Establish the source fields and frame preconditions from M1-A. No measurement should proceed as if coordinates were comparable when frame compatibility is unknown. Preserve exact P2 locators and nested source paths for each character/span.
2. For each line/span, derive the local writing-direction basis only from supported captured direction/wmode facts. Preserve raw coordinates, frame/transform identity and derived projections separately.
3. Validate the baseline/reference construction used by the current implementation and record whether the baseline is provider-declared or a derived hypothesis. A largest-font/dominant-origin baseline is not ground truth. Classify geometric position only if a defensible measurement-error bound is available from the source/provider contract; otherwise retain raw displacement and return unresolved position.
4. Test horizontal writing, non-horizontal/rotated text, vertical writing and mixed-font/size lines. Include bidirectional ordering and multi-character base groups.
5. Include negative controls where raised text is a footnote, ordinal, annotation or superscripted unit and where visual proximity does not establish attachment.
6. Include ambiguous/multiple possible bases and missing/contradictory direction or baseline. Confirm that the system preserves geometry and abstains rather than falling back to horizontal assumptions.
7. Compare native span flags and measured position without treating one as a substitute for the other. Do not reinterpret texttrace flags as TextPage superscript flags.
8. Keep expected observations independent of the implementation under test. For controlled PDFs, author the expected line direction, baseline and positions from the generator specification; for real PDFs, visually adjudicate exact source spans first.

**Required test matrix.**

| Case family | Positive/negative evidence to assert | Required failure behavior |
|---|---|---|
| Horizontal baseline | Correct local basis and measured relative position | No semantic role emitted |
| Rotated text | Basis follows captured line direction, not page-horizontal assumption | Abstain if frame/direction cannot be reconciled |
| Vertical writing | Vertical writing mode/direction is respected | Do not force horizontal projection |
| Mixed font/size | Geometry and style remain separate inputs | Do not let font size alone prove attachment |
| Bidirectional text | Source order and local directional progression remain explicit | Do not equate reading order with x-coordinate order |
| Multi-character base | Candidate base group retains all source locators | Do not attach to a single nearest character by default |
| Footnote/ordinal/unit negative | Position/native flag may be present without semantic exponent claim | Do not classify role in M.1 |
| Ambiguous/missing evidence | Alternatives or unresolved state retained | No guessed baseline, direction or attachment |

**Deliverables.**
- Focused SD-06 tests with independent expected observations.
- A compact per-case evidence record showing raw geometry, local basis, baseline/reference, derived measurement, native flag (if any), candidate attachment and abstention reason.
- Deterministic replay assertions tied to the M1-A archive/P2 identities.

**Acceptance criteria.**
- Raw source geometry, exact P2 identities, coordinate frame/transform and derived values are separately retained and reproducible.
- Local direction/wmode is used where available; unsupported or contradictory evidence leads to unresolved status.
- Native span flags, measured geometric position, base attachment and semantic role remain four independent claims.
- Geometric position is classified only with a source/provider-supported measurement-error bound; no universal or corpus-fitted threshold is accepted. Missing uncertainty causes abstention.
- Candidate attachment resolves only under an explicit predicate and to exact P2 identities, including every member of a multi-character base; competing bases remain alternatives.
- Negative controls demonstrate that footnotes, ordinals and raised units are not semantically promoted.
- No semantic script-role labels are emitted by the M.1 output.

### 23.6 M1-C — SD-07 Phase 1 neutral geometry qualification

**Objective.** Prove that the page-wide neutral spatial inventory and relationship candidates are complete within declared capture/work limits, frame-safe, provenance-preserving and compatible with SD-18 layout context.

**Neutral inventory requirements.**
- Include every in-scope P1/P2 text, drawing and image observation available in the selected page archive, with explicit treatment of unavailable/unsupported facets.
- Retain modality, raw content or payload reference, source order/grouping, exact P2 identity, nested path, geometry, coordinate frame, direction/wmode, style and paint facts where actually captured.
- Preserve original source observations. A spatial map is a derived view, not a replacement source of truth.
- Retain page identity and established canonical owner context. Region/column membership is contextual evidence, not a new owner boundary.

**Relationship families to qualify where source inputs support them.**
- Source/provider sequence.
- Adjacency along the local writing direction.
- Above/below and relative position.
- Alignment and shared-edge/edge-proximity candidates.
- Overlap/intersection and enclosure/containment.
- Candidate line-of-sight and non-line-of-sight.
- Intervening observations and occlusion/blocking evidence.
- Cross-region/column spatial relations where page and owner scope permit them.

These are neutral geometric descriptions. They must not encode “fraction bar”, “radical”, “vector”, “superscript”, “matrix”, “equation”, “chemical bond” or another notation interpretation.

**Execution tasks.**
1. Define the inventory completeness boundary from the M1-A facet ledger. “Complete” means complete relative to the archived, declared in-scope facets—not complete relative to everything visually present in the PDF.
2. Verify frame compatibility before every geometric comparison. Preserve original coordinates and frame labels; no implicit transform or guessed normalization.
3. Integrate the existing SD-18 page-layout map and its exact observation accounting. Do not independently rediscover a second region/column/page traversal.
4. Qualify relation generation with controlled arrangements that isolate adjacency, alignment, overlap, containment, occlusion, LOS and non-LOS. Keep the expected geometry independent from the algorithm.
5. Test cases where an intervening observation blocks a candidate LOS and cases where absence of LOS does not eliminate a plausible geometric relation. Record the intervening/occluding evidence.
6. Test across columns/regions while preserving page identity and established owner scope. A region crossing is not automatically an owner crossing or a semantic relationship.
7. Verify every relation endpoint and nested component resolves to P2; no synthesized source identity.
8. Verify deterministic relation identity/order/measurements for the same archive, profile and producer/rule versions.
9. Exercise explicit work/relationship limits. If limits prevent complete enumeration, emit a bounded/partial result with accounting; never present silent truncation as a complete graph.
10. Verify no semantic notation vocabulary leaks into neutral relation types, labels or result claims.

**Deliverables.**
- A neutral inventory/map report with per-facet accounting and source locators.
- A relationship report with relation type, endpoints, frame, raw/derived measurements, method/version, intervening observations and any unresolved/limit status.
- SD-18 integration tests proving reuse of the same page-layout evidence and accounting.
- Adversarial fixtures for LOS/non-LOS, occlusion, cross-column geometry, mixed modalities and missing facets.

**Acceptance criteria.**
- Inventory completeness is stated relative to captured/in-scope facets and all exclusions/limitations are visible.
- Every derived item and relation endpoint is P2-resolvable; nested members retain parent locator plus nested path.
- All geometric comparisons are within compatible declared frames.
- LOS is one candidate signal only; non-LOS and occlusion evidence are retained where applicable.
- Page identity and established owner boundaries are enforced; region/column hypotheses remain contextual.
- SD-18 is consumed rather than duplicated, and accounting reconciles to its declared scope.
- Repeated runs are deterministic; resource limits and incomplete evidence are explicit.
- No notation-family or mathematical-role assertion is present.

### 23.7 M1-D — P1 capture-profile gap decision and final replay

**Objective.** Close the loop between downstream evidence requirements and upstream capture. Decide, using M1-A/B/C results, whether profile v4 is sufficient or whether a narrowly scoped, versioned P1 extension is required; then prove archive compatibility and final reproducibility.

**Decision procedure.**
1. Collect each unresolved M1-A/B/C requirement as a concrete evidence-gap record: affected fixture/page, missing fact, current facet/status, downstream consumer, why the fact is required, and why existing archived evidence cannot support it.
2. Classify the gap:
   - already available but not indexed/resolved correctly (fix P2 or consumer, not P1);
   - available but not preserved in the archive (investigate P1 serialization/profile);
   - not captured by the current API/options (candidate P1 extension);
   - inherently unavailable/unsupported for the source/runtime (retain explicit limitation; do not promise a fix);
   - not actually required for M.1 exit (defer without expanding scope).
3. Prefer no profile change when evidence suffices. Do not add extended drawing capture or transform data merely because it may be useful later; tie every proposed addition to a named M.1 acceptance requirement and a demonstrated failing case.
4. If a P1 change is justified, specify the exact new API call/option/facet, expected payload, cost/limits, failure semantics, compatibility behavior and why the information belongs in the sealed capture archive.
5. Version the capture profile when its declared behavior or archived evidence contract changes. Preserve the ability to identify and read prior profile-v4 archives; do not silently reinterpret old archives as if the new facet had been captured.
6. Add capture-level tests, archive serialization/reload tests, P2 indexing/resolution tests and downstream replay tests for both old and new profile behavior.
7. Re-run M1-A/B/C against the final profile decision and record exact producer/runtime versions, commit SHA, commands, test counts, artifacts and known limitations.
8. Run focused suites first, then the required full CI workflow. Inspect artifacts and warnings; a green workflow does not replace visual/source evidence review.

**Potential gaps to adjudicate, not pre-approved changes.**
- Complete page coordinate transform chain, including rotation/derotation and CropBox/MediaBox relationships.
- Extended drawing clip/group hierarchy and any paint/visibility facts required by a named neutral relation.
- Missing or inconsistently available texttrace/bboxlog evidence.
- Any source field needed for local direction/baseline or SD-18 integration that is genuinely absent from the sealed archive.

**Acceptance criteria.**
- Every proposed capture change is justified by a specific failing M.1 requirement and a source-backed gap record.
- The decision explicitly states “no P1 change” or identifies the exact profile version/change; silence is not a decision.
- Old archives remain identifiable and readable under their original profile contract.
- New archive evidence survives serialization/reload and is indexed/resolvable through P2.
- M1-A/B/C pass against the final profile decision, or remaining unsupported cases are explicitly excluded from the M.1 capability claim with rationale.
- Final replay is deterministic for fixed archive/profile/runtime/producer versions.
- Focused tests and full CI results are recorded against the exact final commit.

### 23.8 Cross-cutting test and evidence discipline

All M.1 workstreams follow these rules:

- **Independent expected observations:** do not derive golden values from the output being tested. Controlled-fixture generator specifications and independent visual adjudication are acceptable sources of expected evidence.
- **Source identity before geometry:** every test should establish P1 archive/P2 identity and locator correctness before asserting a derived measurement or relation.
- **Raw versus derived:** preserve original values; derived projections, normalized measurements and candidate relations carry method/version and never overwrite source facts.
- **Frame compatibility:** no comparison across frames without a captured, declared transform. An unresolved comparison is a valid outcome.
- **Status precision:** distinguish absent, partial, failed, unavailable, unsupported, not requested, unresolved and excluded. Do not encode these as interchangeable empty lists or nulls.
- **No semantic leakage:** neutral evidence contracts and relation names must not encode notation roles.
- **No silent truncation:** every configured limit is visible in output/accounting and tests.
- **Deterministic replay:** compare stable identities, ordering and measurements under fixed input/profile/runtime/producer versions; do not compare only aggregate counts.
- **Backward compatibility:** any P1 profile change is versioned and tested against previously sealed archives.
- **Reviewable artifacts:** retain fixture manifest, per-page facet ledger, expected-observation source, test command/result, commit SHA and artifact location in the progress record.

### 23.9 M.1 closure checklist

M.1 is ready for closure review only when all boxes below have evidence attached in Part 27 or linked qualification artifacts:

- [ ] M1-A fixture/page/facet manifest is reproducible and includes byte SHA-256, physical page, profile/runtime and archive/P2 identities.
- [ ] M1-A top-level and nested source locators resolve exactly after archive reload.
- [ ] M1-A optional/unsupported/failed/absent facet states are distinct and accurately reported.
- [ ] M1-B horizontal, rotated, vertical, mixed-font, bidirectional and multi-character-base cases pass with independent expected observations.
- [ ] M1-B footnote/ordinal/unit negative controls and missing/contradictory direction/baseline cases abstain correctly.
- [ ] M1-B raw geometry, native flags, derived position and candidate attachment remain distinct.
- [ ] M1-C neutral inventory and source accounting reconcile to the declared P1/P2/SD-18 scope.
- [ ] M1-C same-frame relation families, LOS/non-LOS, intervening observations and occlusion cases pass.
- [ ] M1-C page/owner scope and deterministic replay pass; no semantic notation labels are emitted.
- [ ] M1-D records an explicit P1 profile decision and backward-compatibility outcome.
- [ ] Any profile extension passes capture, archive reload, P2 resolution and downstream replay tests; prior archives remain supported.
- [ ] Focused tests and full CI pass on the exact final commit; artifacts and non-blocking warnings are reviewed.
- [ ] Part 27 records the final evidence, limitations, unresolved items and closure decision.

Until these criteria are evidenced, M.1 remains open. Passing M.1 qualifies only source and neutral evidence; all later Stage 4_M recognition, reconstruction, owner composition, rendering and Stage 4_T certification gates remain independent.


---

## 24. Stage 4_M execution status after M.1 closure

M.0 is closed under Parts 25–26. M.1 is closed for its bounded source and neutral-evidence qualification under Part 27. Those closures do not qualify notation recognition accuracy.

The current slice is **Stage 4_M.2 — Bounded Notation Recognition**, whose complete activity plan is Part 28. M.2 reuses the existing V1 notation evidence, relationship, candidate and resolver modules. The bounded Earley/SPPF parser architecture is selected in Part 30 and the public entry point is migrated, but the current focused parser workflow is failing and the grammar/materialization implementation is not closed. The supported-family/evidence matrix and independent recognition oracle remain required qualification gates.

M.1's deferred `0.5` baseline-reference measurement remains explicitly unqualified and is not an M.2 acceptance dependency. The M.1 bounded closure does not qualify that numeric measurement or authorize a geometric raised/lowered classification from it. M.2 must not promote neutral script-position candidates into semantic exponent/subscript/charge/isotope roles on the basis of that deferred measurement. Where a production requires geometric position or attachment and the source-supported uncertainty contract is unavailable, M.2 retains the pattern/partial/ambiguous/insufficient-evidence outcome rather than guessing.

M.2 is limited to a source-addressed recognition artifact and its qualification. Partial-span owner composition, SD-08 prose interleaving, SD-09 display grouping/alignment/labels, rendering/fallback, complete four-owner certification and Stage 4_T textbook mixed-content certification remain separate gates. Part 28 is the current execution plan where it refines the earlier high-level sequence in this design.

**Current disposition:** M.0 closed; M.1 closed; M.2 parser prototype and public-path migration exist, but current focused parser CI is failing and M.2 is not implemented-to-acceptance or qualified. See Parts 28 and 30 for the current issue evidence.


---

## 25. M.2 grammar terminal-role and production-inventory correction — 2026-12-17

### 25.1 Current source finding

At the reviewed branch HEAD, the V1 token projection admits configured reaction-arrow glyphs as both generic `relation` and `reaction_arrow` terminal kinds. The Earley grammar has generic relation productions and a dedicated chemical-reaction production. The same source token can therefore participate in competing generic and chemistry derivations.

The grammar catalogue also contains overlapping production shapes. The existence of separate production IDs does not establish that the rules express distinct syntax or evidence behavior. Conversely, similar-looking rules must not be merged if their profiles, prerequisites or observable structures differ.

### 25.2 Required terminal-role policy

- Preserve the observed glyph, token identity, source interval and provenance independently of candidate grammatical roles.
- Admit only roles licensed by the glyph vocabulary and source evidence.
- A chemical-reaction production requires a reaction-arrow role and source-supported chemical-species composition on both sides.
- Keep mathematical relation/mapping interpretations available where licensed. If both mapping and reaction structures remain supported over the same interval, preserve both.
- Do not create a generic relation derivation solely from the arrow glyph's generic relation terminal when the surrounding structure does not independently license a distinct mathematical relation. If both relation and reaction parses are independently supported, retain both.
- Vector direction/accent interpretation remains dependent on SD-06/SD-07 evidence and is not established by an arrow terminal.
- Missing or incomplete species, ambiguous lexical identity or missing structural evidence must yield an explicit partial/ambiguous/insufficient-evidence result.

### 25.3 Required production inventory

Before further grammar expansion, inventory each production by left/right side, lexical roles, family/profile, evidence prerequisites, owner/source scope, completeness behavior and observable structural effect. Reconcile rules with equivalent syntax and effect. Retain separate rules only for a demonstrated distinction in syntax, profile, evidence or structure. Production IDs are identifiers, not a substitute for structural equivalence.

### 25.4 Required validation boundaries

For each reaction/mapping arrow case, assert:

1. source token and exact interval;
2. lexical-role alternatives;
3. raw SPPF nodes and packed production/child relationships;
4. complete-span root selection;
5. materialized public alternatives and their family/profile metadata;
6. explicit limit or unresolved disposition where a bound or missing prerequisite prevents completion.

Required cases include a conventional reaction, compact and spaced participant separators, reversible arrows, a mathematical mapping, an expression genuinely ambiguous between mapping and reaction, an arrow-like graphic accent, and malformed/incomplete reaction sides. Ordinary relation behavior must remain intact.

### 25.5 Implementation and qualification status

The latest focused run on the current branch is [50166184548](https://github.com/balajit/learning_platform/actions/runs/50166184548): 86 passed and 3 failed. The integral failure reaches the 64-alternative public cap after 3,053 derivation combinations; the Earley chart limit is not reached. The failing result begins with a differential_term_candidate, but its exact root interval is not printed. The parser has a complete root_node_id anchor and root_node_ids containing all complete and partial Content roots; the materializer loops all root_node_ids in ascending span order. The cap is per token-ID span but the limit flag is global, so a partial span can set it and generic full-span alternatives can consume the shared full-span cap before a later calculus-specific root. The final subset filter runs after the cap. stop_after_full_span=True does not remove those partial roots from the forest. The two chemistry failures separately exhaust the 20,000 intermediate materialization budget, with substantial generic relation production work. This is evidence of competing work, not proof that terminal-role overlap alone explains the missing chemistry roots. No grammar correction or qualification is claimed by this design amendment.


---

## 26. M.2 SPPF root preservation and AST projection contract — 2026-12-17

The parser's primary output is the packed forest plus source-addressed root references, not a Cartesian expansion of every derivation into AST trees. A root reference records its packed node ID, exact source start/end boundaries, ordered token coverage, family/profile alternatives and complete/partial status. The complete root is tied to the exact requested input interval; other roots remain partial candidates with their own spans.

The bounded AST representation is a derived view for consumers that need a fully expanded tree. It has its own work and public-output limits. Reaching a projection limit must not erase a root already present in the SPPF or make its tokens appear absent from grammar recognition. The candidate artifact must persist root references and the forest independently of projected ASTs; grammar evidence and source accounting must not be derived solely from materialized alternatives.

Structural deduplication is based on node kind, exact interval, ordered token IDs, child structure, family/profile and meaning-bearing evidence attributes. Production IDs are retained as derivation provenance but do not by themselves make equivalent structures distinct. Distinct profiles, family interpretations, prerequisites or source coverage remain distinct alternatives.

Do not globally remove every candidate whose token-ID set is a strict subset of another. Use exact source intervals and grammar root roles to distinguish nested expression children from independent partial candidates. Apply public AST projection caps only after root-level structural deduplication. Report chart limits, forest limits, root counts, materialization work and projected-output limits independently.

The current implementation violates these boundaries: it expands child-option Cartesian products without intermediate structural deduplication; it ignores the complete result.root_node_id and iterates all result.root_node_ids, including partial Content spans; it applies the per-span public cap before strict-subset filtering and sets one global limit flag when any span reaches the cap; partial spans can contaminate complete-result status, while generic full-span roots can consume the shared cap before a later domain-specific root; it uses production ID in its tree signature while omitting node attributes; it drops explicit forest boundaries in PackedParseNode; and it exposes root IDs only through materialized alternatives. The first alternative in the failing integral result is a differential_term_candidate; its exact root interval is not present in the assertion output. The current focused run [50166184548](https://github.com/balajit/learning_platform/actions/runs/50166184548) remains 3 failed / 86 passed. This is a design correction, not a claim that the implementation is fixed.


---

## 27. Chemistry formula/reaction composition contract — 2026-12-17

### 27.1 Shared vocabulary, not a second parser

V1 chemistry recognition is a compositional extension of the shared SD-05 token lattice and Earley grammar. Do not create chemistry_helper.py or import the legacy chemistry_profile.py parser into V1. The legacy profile remains a consumer of the older document-emission path until its consumer inventory and migration are separately settled.

Use one neutral, versioned data registry for the 118 exact case-sensitive element symbols and configured reaction-arrow candidate glyphs. The registry is data only; it does not parse formulas or decide chemistry meaning. Any retained legacy consumer and V1 use the same data. The current V1 hardcoded reaction-arrow subset differs from the legacy math symbol registry and must be reconciled.

### 27.2 Formula composition model

Represent a formula as an ordered source-addressed composition tree:
- FormulaSequence: ordered formula units.
- ElementUnit: exact element symbol and optional atom-count attachment.
- FormulaGroup: nested parenthesis/bracket sequence and optional group multiplier.
- IsotopeAttachment and ChargeAttachment: exact source glyphs and evidenced base scope.
- ChemicalSpecies: formula, leading stoichiometric coefficient and phase marker.

Aggregated element counts are a derived view for optional validation, not the primary representation. A formula tree does not infer bonds, valence, molecular structure or chemical identity.

### 27.3 Formula and reaction composition

Use a deterministic stack for nested groups. Formula units may be concatenated only across contiguous source intervals or an explicitly qualified chemistry-formatting adjacency; do not bridge ordinary prose whitespace. Empty, mismatched and unclosed groups are unresolved. A multiplier must attach to the exact element/group/component it follows; atom count, group multiplier and leading species coefficient are separate roles. Script roles require SD-06 attachment evidence or an explicitly qualified textual convention.

A leading coefficient belongs to the complete species. Isotope/charge attachments retain exact base scope. Phase markers attach to complete species.

Reaction sides are ordered lists of complete species. A participant separator such as plus is not whitespace-dependent; the same glyph can be mathematical addition or an ionic charge. The grammar composes the participant-separator role only when neighboring species and source structure support it. A reaction requires a configured arrow candidate and complete supported species on both sides. Conditions/catalysts attach to the arrow only with SD-07 geometry/ownership evidence.

### 27.4 Current implementation gap

The V1 grammar currently has element-symbol and sequence candidates, formula concatenation, atom-count, isotope, script-charge, phase, coefficient, reaction-side and reaction-arrow productions. It has no ChemicalFormula productions for nested formula groups or V1 reaction-condition/catalyst attachment production. ReactionSide currently reuses the generic additive terminal for plus separators. Hydrate-component and baseline ASCII-charge parity are deferred because they are not required by the current M2-02 family matrix. The V1 Earley terminal set and the private precedence-parser branch in notation_grammar.py each hardcode different reaction-arrow sets; both differ from the legacy shared registry. The private branch additionally treats unregistered generic arrows such as <-> and => as reaction arrows. Reconcile active callers against one explicit registry; do not promote every generic relation glyph to a chemical arrow. The legacy chemistry_profile.py supports nested groups and hydrates but returns aggregated counts and coarse reaction-level source references; its reaction participant splitter requires whitespace around plus. Those legacy capabilities do not qualify the V1 path.

V1 element segmentation creates subspan lattice edges that share the original token ID and carry lexical_subspan attributes. The packed candidate representation must retain those terminal-edge attributes and exact boundaries; otherwise the individual element-symbol spans are lost when no expanded AST is available.

### 27.5 Required acceptance cases

Include exact-source tests for:
- Co versus CO, NaCl and ordinary-word collisions such as In/As;
- H₂O, Ca(OH)₂ and nested groups;
- NH₄⁺, SO₄²⁻ and isotope notation;
- leading species coefficients versus element atom counts and group multipliers;
- compact and spaced reaction participant separators;
- every configured reaction-arrow glyph, preserving mathematical mapping alternatives;
- phase markers and geometry-attached reaction conditions;
- empty/malformed groups, invalid elements, zero/out-of-range multipliers, incomplete sides and ambiguous charge/separator signs.

Every accepted element/group/count/charge/isotope/species node must retain source token IDs, exact half-open subspans, source order and structural parent. Add independently adjudicated PDF examples; synthetic token tests do not establish production chemistry recognition.


### 27.6 Explicit deferrals

Hydrate-component composition and baseline ASCII charge forms are not part of the current M2-02 CHEM-01 oracle matrix. The legacy chemistry_profile.py supports them, but that is not sufficient reason to expand the V1 grammar before a production V1 consumer or independently adjudicated source example requires parity. Preserve the source tokens and report an unsupported/ambiguous outcome; do not add placeholder productions or model fields now.

Reconsider hydrate components or baseline ASCII charge forms only when an owner-approved parity requirement or an independently adjudicated V1 source example demonstrates the need. If triggered, design the relevant syntax, evidence and tests as a separate scoped change.


---

## 28. Quantity/unit and physics-style pattern contract — 2026-12-17

### 28.1 Verified current implementation

- math_helper.py has 21 MathSymbolSpec unit entries. math_reconstruction.py duplicates the same 21 symbols in _PHYSICS_UNITS.
- notation_candidates.py has a separate 44-symbol _V1_UNIT_SYMBOLS set, versioned as 1.2 in lexical alternative rule IDs.
- The V1 set does not include °C although QTY-01 explicitly includes 20 °C. The lexicalizer admits unit candidates only in its all-letter branch; degree-sign tokens and contiguous split ° + C observations do not become a compound unit candidate.
- notation_earley.py has Quantity := number UnitExpression and UnitExpression productions for unit atoms, products, quotients, powers and juxtaposition. It has no measured-value uncertainty/tolerance production for 1.2 ± 0.1 m.
- Superscript unit powers require SD-06/M3 evidence; explicit caret powers are handled by linear grammar.
- The V1 physics-style production wraps Relation; notation_candidates.py retains it when the parse contains any quantities_units, vector_calculus or calculus family. This is not an explicit pattern catalog and can over-label calculus-only relations.
- Legacy PhysicsExpressionProfile is a set of descriptive hints. Its unit_bearing flag checks a token from _PHYSICS_UNITS after a token containing a digit; uncertainty checks for any plus-minus glyph; equation_group is set to "relation" for any relation node. domain_classification remains unknown_scientific_expression.
- M2-02 PHY-01 lists F=ma as potentially both generic algebra and physics-style syntax. The current V1 test asserts F=ma is generic-only. This is an unresolved acceptance mismatch. The existing focused test also verifies only a quantity-bearing relation as a positive physics-pattern example; it does not qualify the °C, measured-uncertainty, calculus-only-negative or v² template cases.

### 28.2 Unit vocabulary design

Use one neutral, versioned, data-only unit registry with explicit legacy and V1 support profiles. Preserve the 21-symbol legacy set and the current 44-symbol V1 set without silently broadening legacy behavior. Keep the vocabulary finite; do not claim complete SI coverage or add dimensions/conversions. The existing V1 lexical rule ID carries the unit vocabulary version; preserve this versioned evidence and increment it when the admitted set changes.

Add °C as a V1 compound-unit symbol because it is explicitly required by QTY-01. Recognize it as one token or as contiguous degree-sign and C observations, preserving the individual symbol/unit/identifier alternatives and exact source intervals. Do not add °F or other temperature aliases without an admitted source case.

Unit symbols remain candidates. Symbols such as m, s, A and C may be variables or units. Prefix forms are explicit entries in the finite registry; no arbitrary prefix expansion is inferred.

### 28.3 Quantity composition

The existing Quantity := number UnitExpression production handles simple values. Add a measured-value form for supported tolerance/uncertainty:

- MeasuredValue := Number | Number PlusMinus Number
- Quantity := MeasuredValue UnitExpression

The unit attaches to the complete measured value, including its tolerance. Preserve the generic arithmetic interpretation of plus-minus. Do not interpret a free-standing plus-minus glyph as measurement uncertainty. UnitExpression supports configured unit atoms, products, quotients, juxtaposition and powers; superscript powers require SD-06/M3 attachment.

No dimensional analysis, unit conversion, significant-figure correction or physical validation is implied.

### 28.4 Physics-style syntax patterns

Use explicit configured pattern rules rather than a generic Relation wrapper gated by any one descendant family. The initial patterns may include:
- relation with a complete Quantity candidate;
- relation with explicit vector/tensor notation, subject to M3 decoration attachment;
- configured differential/operator relation with the required quantity/vector context;
- relation with a MeasuredValue carrying attached uncertainty;
- approved algebraic templates from PHY-01, if their syntax and false-positive controls are adjudicated.

Always retain the ordinary relation/algebra candidate. A physics-style pattern is an additional label and does not identify a physical law, variable role, force, motion, field or correctness. Match patterns against complete relation operand roles and their declared prerequisites; do not match merely because a descendant carries a broad family label. A calculus-only relation, unrelated plus-minus glyph and prose occurrence are required negative controls.

The F=ma matrix/test acceptance ambiguity remains open: PHY-01 permits both generic algebra and physics-style syntax, while the current test chooses generic-only. Generic algebra is mandatory; no physics-style result for F=ma is accepted until the owner resolves the exact syntax template and matched negative controls. Do not change the test or matrix silently. The same applies to v²=u²+2as, which is listed in the matrix but lacks a focused test. No physical interpretation is inferred.

### 28.5 Legacy physics hints

Keep PhysicsExpressionProfile as legacy descriptive metadata. Its unit_bearing, vector_hint, tensor_hint, uncertainty and equation_group values are observations/hints only. In particular, equation_group="relation" is not a physics classification, and the presence of a plus-minus glyph is not an attached tolerance. These hints must not set domain_classification or select a V1 physics-style candidate.

### 28.6 Required tests

- Registry reconciliation: 21 legacy symbols, 44 current V1 symbols, explicit consumer availability and version identity.
- 20 °C as one token and as contiguous split tokens; retain degree and C alternatives.
- 12 m/s, 5 kg·m/s, 9.8 m/s² and 1.2 ± 0.1 m; script powers remain M3-gated.
- m/s/A/C as variable versus unit alternatives.
- Quantity uncertainty attaches the unit to the complete measured value while preserving generic plus-minus arithmetic.
- Generic calculus relations do not automatically receive a physics-style label.
- Physics-style pattern candidates coexist with generic algebra; every emitted pattern retains the complete generic relation alternative.
- Calculus-only relations, unrelated plus-minus glyphs and prose occurrences are negative controls.
- F=ma and v²=u²+2as are tested for a physics-style alternative only after the matrix/test acceptance is adjudicated; generic algebra remains required in either outcome.
- Prose and non-equation owner contexts do not become physics-style equation candidates.
- Legacy PhysicsExpressionProfile false-positive controls do not alter domain_classification.


---

## 29. Calculus composition and complete-root projection — 2026-12-17

The current calculus grammar has a bounded-integral production whose children are the integral terminal, lower marker, lower-bound Expression, upper marker, upper-bound Expression and DifferentialTerm. DifferentialTerm itself contains Expression plus DifferentialAtom. There are also unbounded-integral, incomplete-large-operator and standalone Content -> DifferentialTerm routes. These routes are not all equivalent: a standalone differential term is valid for its own source region, but it is a partial root when it is only the suffix of a full integral.

The target IntegralApplication has explicit linked components:
- IntegralOperator: exact operator token and identity.
- IntegralBounds: optional lower and upper bound components with source-supported attachment.
- IntegralBody: the integrand expression.
- DifferentialAttachment: differential symbol and variable/variable expression.
- IntegralApplication: parent linking the preceding components.

The body and differential are separate even when adjacent. Definite integrals require the supported lower/upper bounds; indefinite integrals have no bounds. Do not evaluate or simplify integrals. Preserve function-name/identifier and genuine precedence alternatives.

### Complete-root selection defect

The Earley parser is called with stop_after_full_span=True, and EarleyParseResult exposes root_node_id for the complete root plus root_node_ids for all Content roots. The latter includes partial spans and is ordered by start/end, so shorter spans precede the complete root. materialize_sd05_earley_result() loops root_node_ids rather than projecting root_node_id first.

The materializer counts alternatives per token span but sets one global public_alternative_limit flag when any span reaches 64. It applies the strict-subset token-ID filter only after this cap. A partial root can therefore contaminate complete-result limit status, while generic full-span alternatives can consume the shared full-span cap before a later calculus-specific root. The first candidate in the latest integral failure is a differential_term_candidate; its exact root interval is not printed. The public adapter must partition all root_node_ids by exact interval, process every complete root first, and retain partial roots separately with their own status and limit accounting.

### Structural deduplication defect

The current materializer enumerates child Cartesian products without deduplicating intermediate ParseNode options. Its tree signature includes production_id but excludes node attributes. Exact duplicate derivative productions are present in notation_earley.py: identifier.v1/v2 and expanded.v1/v3 have identical left/right sides, node kind, family, profile and attributes. Merge only those proven-equivalent definitions, retain all production IDs as provenance, and preserve genuinely distinct profiles/evidence/structures.

### Required tests

- Full-span integral root is projected first; partial roots cannot set its limit flag.
- Partial roots remain available with exact source intervals and partial status when needed.
- Complete and partial root ordering is deterministic and independent of root_node_ids enumeration order.
- Integral operator, optional bounds, body and differential attachment remain separate source-addressed components.
- Exact duplicate derivative productions merge structurally while preserving production provenance.
- Different function/identifier, precedence and convention interpretations remain when genuinely distinct.
- The public cap is applied after root selection and structural deduplication; no cap increase.
- A standalone differential term remains a complete candidate only when it covers the requested source interval.
- Existing 20,000 materialization and 64 public projection limits remain unchanged.

No integration/evaluation, variable-meaning inference or calculus correctness claim is added.


### 29. Calculus root selection and integral composition

The bounded-integral grammar currently uses a flat production containing the integral operator, lower marker/bound, upper marker/bound and DifferentialTerm. DifferentialTerm itself contains Expression plus DifferentialAtom. The target IntegralApplication must expose separate IntegralOperator, optional IntegralBounds, IntegralBody and DifferentialAttachment components with exact source intervals and evidence. Indefinite integrals omit bounds; definite integrals preserve lower and upper attachments. No integration/evaluation is performed.

The current parser call uses stop_after_full_span=True, but the Earley result still retains partial Content roots in root_node_ids. root_node_id identifies one complete root; root_node_ids contains all complete and partial roots. The materializer currently iterates root_node_ids, whose shorter spans precede the full-span roots, applies a 64-alternative cap per span, and sets one global limit flag if any span reaches the cap. It only removes strict-subset token-ID alternatives after the cap. The latest integral CI failure begins with a differential_term_candidate and reports max_parse_alternatives, not an Earley chart limit; the assertion does not print the candidate's exact root interval.

The public result must partition root_node_ids by exact source interval and project all complete-span roots first; root_node_id is the complete-root anchor, not a reason to discard other complete roots. Partial roots remain separate with explicit coverage/status and separate limit accounting. A partial root cap cannot set the complete parse limit flag. If no complete root exists, partial roots may be projected in descending coverage order with an explicit partial result.

The current tree signature includes production ID and excludes node attributes, and intermediate Cartesian-product options are not deduplicated. Structural identity must include node kind, exact source interval, ordered token IDs, child structure, family/profile assignments and meaning-bearing attributes. Production IDs are provenance and are merged for equivalent structures. The exact duplicate derivative production pairs in notation_earley.py must be consolidated without losing provenance. Preserve genuinely distinct function/identifier and convention alternatives.

The current focused run [50166184548](https://github.com/balajit/learning_platform/actions/runs/50166184548) remains 3 failed / 86 passed. The integral case examines 3,053 materialization combinations, reaches 64 public alternatives and records 588 truncation witnesses; the first returned candidate is a differential-term root, but the assertion does not report its exact interval. The two chemistry failures separately exhaust the 20,000 intermediate-combination budget and require their own forest-to-public trace. No limit increase or parser replacement is authorized by this finding.

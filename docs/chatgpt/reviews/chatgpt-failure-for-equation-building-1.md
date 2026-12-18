# ChatGPT Failure for Equation Building — Remediation Plan

**Review date:** 2026-12-18  
**Repository:** `balajit/learning_platform`  
**Branch:** `feat/dev_canonical_model_impl_p4`  
**Reviewed HEAD:** `68805adeaee0212f1ae1fc244014c126de0bf21a`  
**Disposition:** REMEDIATION PLAN — DESIGN/DOCUMENTATION WORK ONLY; NO EQUATION IMPLEMENTATION CLAIMED

## 1. Purpose and accountability

This review records defects and design inconsistencies found in the mathematical, chemistry and physics equation-building work. It is intended to prevent another cycle in which code is added, tests fail, and the underlying architecture is only reconsidered afterward.

The immediate objective is to correct the existing design and implementation plan before adding new equation functionality. Each item below is a separately reviewable work item. For every item, the execution sequence is:

1. inspect the exact current source, tests, design and prior review evidence;
2. state verified facts separately from hypotheses;
3. update the authoritative solution design and canonical assessment documents;
4. perform an adversarial review of the proposed correction;
5. correct contradictions, missing cases and unsupported claims found by that review;
6. commit that item separately;
7. verify the commit and the documentation diff before moving to the next item.

This document is the consolidated issue inventory and dependency order. It is not evidence that the fixes have been implemented or qualified.

No new equation functionality, new parser, new helper class, or compatibility layer is authorized by this documentation plan. In particular, **do not create a second chemistry helper**. The existing `chemistry_profile.py` is part of the legacy document-emission path; it is not the authoritative chemistry recognizer for Pipeline V1 and must not be copied wholesale into V1.

## 2. Review basis and verified current state

### 2.1 Repository paths

Two materially different equation-processing paths exist:

- The legacy document-emission path uses `math_helper.py` and `math_reconstruction.py`; `emit.py` attaches chemistry metadata afterward by calling `chemistry_profile.py`.
- Pipeline V1 notation recognition uses `notation_grammar.py`, `notation_earley.py`, a lexical-token lattice, an Earley chart and a shared packed parse forest (SPPF), followed by bounded SPPF-to-AST materialization.

Part 24 already states that the legacy modules are not evidence of the V1 execution path and are not an authorization to transplant the legacy parser into V1. This separation must remain explicit while the designs are reconciled. The target must not quietly grow into two competing production equation pipelines.

### 2.2 Exact failed CI evidence

The earlier reviewed HEAD `b1eae7dc3bc61f281e3d74b1445fe55dd3783c5f` had a completed failed push workflow:

- Workflow: **M2 Parser Focused CI**
- Run: [50166184548](https://github.com/balajit/learning_platform/actions/runs/50166184548)
- Job: `154701903985`
- Result: **3 failed, 86 passed, 1 warning**

The three failures are:

1. `test_integral_application_composes_bounds_body_and_differential`
   - Public result reports `max_parse_alternatives=64`.
   - Materialization diagnostics: 151 packed nodes expanded, 3,053 derivation combinations examined, 64 AST alternatives emitted, 588 observed truncation witnesses.
   - High-work contributors include `sd05.calculus.differential_term.v1`, `sd05.expression.juxtaposition.standard.v1`, `sd05.expression.juxtaposition.v1`, `sd05.operator.large.postfix.v1`, and `sd05.expression.subscript_candidate.v1`.

2. `test_chemical_reaction_composes_coefficients_atom_counts_and_phase_markers`
   - Reports `max_materialization_combinations=20000`.
   - Diagnostics: 121 packed nodes expanded, 20,000 combinations examined, 64 AST alternatives emitted, 3,543 truncation witnesses.
   - Production counts include `sd05.relation.binary.v1`: 11,400 combinations; `sd05.content.relation.v1`: 3,595; `sd05.chemistry.reaction_arrow.v1`: 147.
   - The expected phase-marker composition is absent from the public alternatives.

3. `test_reaction_arrow_composes_chemical_species_candidates`
   - Reports `max_materialization_combinations=20000`.
   - Diagnostics: 111 packed nodes expanded, 20,000 combinations examined, 64 AST alternatives emitted, 5,649 truncation witnesses.
   - Production counts include `sd05.relation.binary.v1`: 7,400 combinations; `sd05.content.relation.v1`: 5,611; `sd05.chemistry.reaction_arrow.v1`: 77.
   - The expected reaction-side composition is absent from public alternatives.

These observations establish two different failures. The integral case reaches the public 64-alternative cap. The chemistry cases exhaust the 20,000-combination intermediate materialization budget. They must not be conflated, and neither is fixed by increasing a limit.

The production counts establish that generic relation derivations consume substantial materialization work in the chemistry parses. They do not, by themselves, prove the complete causal chain for every missing chemistry alternative. The correction must compare raw forest, packed alternatives, expanded nodes, root selection, structural filtering, deduplication and public result separately.

**Revalidation at the current branch HEAD:** the eight commits from `64132a96` through `55e65447` changed documentation only; the parser source and tests are unchanged. The last completed focused run on that source-identical code revision is [50195847000](https://github.com/balajit/learning_platform/actions/runs/50195847000), job `154804567539`, with **3 failed, 86 passed, 1 warning**. The same three failures remain: the integral public `max_parse_alternatives=64` case and two chemistry `max_materialization_combinations=20000` cases. Runs `50196055697` and `50196264706` were cancelled as later documentation commits superseded them; a focused workflow for current HEAD, run `50196419980`, was in progress when this review update was prepared; its result is not claimed here.

### 2.3 Source-level facts

The following are directly visible in the reviewed source at this HEAD:

- `notation_grammar.py` classifies supported reaction-arrow tokens as both generic `relation` and `reaction_arrow` terminals.
- `notation_earley.py` has both generic relation productions and a dedicated `ChemicalReaction` production. This creates competing grammar routes for reaction arrows.
- The chemistry production catalogue contains overlapping/repeated shapes for coefficients, phases, derivative ratios, arrays and other families. Their equivalence and necessity have not been reconciled into one production inventory.
- `materialize_sd05_earley_result()` expands child derivation options using Cartesian products, with round-robin advancement and a global 20,000-combination budget. It separately applies a 64-alternative public cap. Its tree signature includes production ID, so production-distinct but structurally equivalent trees are not necessarily collapsed.
- The final maximal-span filter removes strict token-span subsets. It must be checked for preservation of distinct families, profiles and owner-relevant alternatives.
- `chemistry_profile.py` has its own `_ELEMENTS` vocabulary; `notation_grammar.py` has a second `_ELEMENT_SYMBOLS` vocabulary. The legacy math helper also has a shared symbol registry, including reaction-arrow metadata, but that registry is not a periodic-table model.
- The legacy `emit.py` reconstructs a generic equation first and then attaches chemistry metadata. That post-hoc metadata does not guide the generic parse.
- The legacy chemistry reaction parser splits participants using `re.split(r"\\s+\\+\\s+", side)`; plus signs without whitespace on both sides are not recognized as participant separators by that routine.
- The legacy chemistry parser returns formula counts and reaction participants; it does not represent molecular bonding or establish chemical identity beyond the supported formula syntax.
- The legacy physics profile records observed hints (units, vector/tensor notation, uncertainty and relation presence). It is not a physical-meaning or physics-law validator. The V1 positive physics-pattern test covers `v = 12 m/s`; the F=ma assertion is deliberately generic-only pending resolution of the conflicting PHY-01 matrix. No test currently establishes `°C`, measured-value uncertainty attachment, calculus-only rejection or the v² physics-pattern expectation.
- The V1 `physics_style.composition` production currently wraps a `Relation`; a guard requires quantity/unit, vector-calculus or calculus family evidence. This is a configured pattern candidate, not a semantic physics interpretation.
- The legacy renderer has a bounded command allowlist, brace checks, environment pairing checks and MathML XML validation. Its MathML projection is a limited generic-node subset. These legacy checks do not qualify a V1 notation renderer.
- Part 28's semantic notation oracle is not approved. The 44 generated cases have no accepted semantic parse; the F-01 adjudication ledger remains incomplete. The 2026-12-16 owner record explicitly keeps M2-03 open and records several fixture corrections/reconciliations as unresolved.
- The current focused parser tests are not corpus qualification and do not establish all four owner contexts (standalone, paragraph, list/worked step, table cell).

### 2.4 Previously reported findings that must be reconciled, not blindly reopened

The 2026-11-30 reviews recorded EQ-R13 through EQ-R19. Current source/tests indicate that some specific defects have since been corrected:

- Empty formula groups are rejected by the current formula parser.
- Formula multipliers and hydrate-component coefficients reject zero and out-of-range values.
- The legacy production classifier has tests for several no-digit formula/ion forms.
- The legacy LaTeX environment scanner now explicitly rejects malformed `\\begin`/`\\end` command forms.

These changes do not close the broader V1 design or qualification gaps. The historical review records must remain intact; current status should be reconciled in the relevant design/implementation records using exact source and CI evidence. Do not copy historical OPEN statuses forward without checking current code, and do not mark an issue resolved solely because a unit test exists.

## 3. Consolidated issue inventory and dependency order

### EQB-01 — Grammar admits competing generic and domain-specific interpretations

**Priority:** P0  
**Verified:** Reaction arrows are admitted as generic relation and chemistry reaction terminals; both generic relation and chemistry reaction productions can compete. The grammar catalogue contains overlapping productions.  
**Not yet proven:** Which individual duplicate/competing derivations are semantically redundant, and the exact point each required chemistry root is lost.

**Required correction:**
- Define one explicit terminal-role policy for reaction arrows. A token may retain multiple roles only where the source/domain evidence genuinely licenses competing interpretations.
- Prevent generic relation productions from needlessly competing with an established chemistry reaction candidate.
- Inventory every production by left-hand side, terminal sequence, evidence prerequisite, family/profile and intended observable structure.
- Merge or remove duplicate productions only after proving they represent the same behavior; do not remove valid mathematical alternatives.
- Keep generic algebra, physics-pattern and chemistry interpretations distinct when genuinely ambiguous.

**Acceptance:** Each admitted production has a unique, documented behavior and matched positive, negative, ambiguous and incomplete tests. A reaction arrow with a structurally supported chemical reaction is not forced through generic relation expansion merely because the glyph is also a relation symbol. Ordinary mathematical arrows/relations remain supported.

### EQB-02 — SPPF-to-public-result materialization is combinatorial and lossy

**Priority:** P0  
**Verified:** The materializer enumerates Cartesian products of child derivations, uses a global 20,000-combination budget and a separate 64-public-alternative cap, and deduplicates using production-sensitive tree signatures. The latest focused CI fails one public-cap integral case and two intermediate-work chemistry cases.

**Required correction:**
- Specify the public ambiguity contract before changing the algorithm: preserve source-addressed complete/partial root references and the packed forest independently of AST projection; define how omitted projections are represented.
- Make the SPPF the authoritative result. Discover roots and their packed alternatives without eagerly materializing child Cartesian products.
- Define structural equivalence independently of incidental production IDs while preserving genuinely different family, profile, source-span and evidence interpretations; retain production IDs as derivation provenance.
- Preserve exact forest-node boundaries and complete/partial root references. Do not remove candidates globally by strict token-ID set inclusion.
- Apply the public AST projection cap after root-level structural deduplication, not before later root filtering.
- Derive candidate grammar production IDs, family/profile labels, ambiguity, completeness, evidence and source accounting from packed roots/forest coverage, not solely from materialized AST alternatives.
- Keep recognition outcome separate from AST projection outcome. A complete packed root can remain recognized when its optional AST projection is limited; consumers that require an AST must check projection completion.
- Validate packed forest token references against the candidate source token set and validate root/forest coverage separately; do not require every forest token to appear in a materialized AST.
- Preserve distinct Earley per-state/per-node, forest-size, materialization-work and public AST-projection limit names/values.
- Keep chart work, per-state/per-node packed alternatives, forest size, root discovery, AST materialization work and public AST projection size as separately configured budgets with distinct outcomes. The current max_alternatives argument couples the Earley per-state/per-node caps to the public AST cap (the state/node caps are derived as max(32, value) and max(64, value * 2)), and Earley limit names are mapped to max_parse_alternatives; both behaviors must be corrected.
- When a bound prevents complete enumeration, expose an explicit incomplete/limit outcome and account for omitted source/derivation coverage. Do not return a complete-looking result.
- Do not raise 20,000 or 64 as a substitute for removing redundant derivations.

**Acceptance:** The three failing regressions pass for a demonstrated algorithmic reason; raw forest, projected alternatives and omission accounting agree; all limits remain deterministic and independently observable. No required alternative is silently starved by earlier generic derivations.

### EQB-03 — Chemistry lacks one authoritative domain vocabulary and source-sequence composition

**Priority:** P0  
**Verified:** The periodic-table symbol set is duplicated between legacy chemistry parsing and V1 grammar segmentation. The legacy math symbol registry, V1 Earley terminal projection and private precedence-parser branch in notation_grammar.py have different reaction-arrow candidate sets; the private branch includes unregistered <-> and => roles. V1 has element/sequence, atom-count, isotope, script-charge, phase, coefficient, reaction-side and reaction-arrow productions, but no nested ChemicalFormula group productions or geometry-attached reaction conditions/catalysts. Hydrate components and baseline ASCII charge forms are legacy capabilities deliberately deferred from the current M2-02 matrix. ReactionSide reuses the generic additive terminal. V1 element segmentation creates source subspan edges whose terminal attributes are lost by the packed candidate projection. The legacy chemistry parser is a separate string-based post-processor; it supports nested groups/hydrates but returns aggregate counts rather than a source-addressed formula tree, and its reaction participant splitter assumes whitespace around plus signs. It also assigns the reaction-level source-reference tuple to each participant rather than exact participant/component spans.

**Required correction:**
- Do not create `chemistry_helper.py` or another parallel chemistry parser.
- Define one neutral, versioned, data-only registry for the 118 exact element records and configured reaction-arrow candidate glyphs, shared by V1 and any retained legacy consumer. V1 must not import the legacy chemistry/math parser modules to access it.
- Build a source-addressed formula composition tree from element-symbol subspans, nested groups/multipliers, script attachments, isotope/charge scope, species coefficients and phase markers. Preserve exact subspan boundaries and terminal lexical attributes in the packed forest.
- Emit element subspan candidates only for complete case-sensitive registry segmentations; retain the whole-token identifier/prose alternative and exact subspan offsets. Preserve terminal lexical attributes in the packed forest.
- Compose reaction sides from recognized species and source-supported participant-separator roles; do not make whitespace the semantic separator. Reconcile the V1 hardcoded arrow set with the shared candidate registry.
- Preserve source token IDs and exact source intervals for every element, count, group, charge, coefficient, phase, arrow and condition.
- Keep syntactic formula recognition separate from chemical validation. Atom/charge balance is a separate optional validation result; no balancing, correction, bond inference or molecular property inference is in scope.
- Reconcile the legacy `chemistry_profile.py` and legacy emitter separately. Do not import that module into V1 merely to reuse code; either retain it as a clearly legacy consumer or retire it as part of a separately justified path consolidation.

**Acceptance:** Formula and reaction composition is deterministic, case-sensitive, source-addressed and evidence-gated. Nested groups, group multipliers and supported charge/isotope scopes have typed source-backed structure. There is one authoritative periodic-table and reaction-arrow vocabulary for all consumers that remain in scope; the legacy parser is not imported into V1. Compact and spaced participant separators behave according to explicit source-token rules; malformed/incomplete/ambiguous cases remain unresolved. Hydrate components and baseline ASCII charge forms remain deferred until an owner-approved parity requirement or adjudicated V1 source example justifies them.

### EQB-04 — Physics recognition is a pattern label, not a semantic physics model

**Priority:** P1  
**Verified:** Legacy PhysicsExpressionProfile contains observed unit/vector/tensor/uncertainty/relation hints and leaves domain_classification unknown. Its unit-bearing heuristic uses a separate 21-symbol set and a preceding digit; its uncertainty flag detects any plus-minus glyph; equation_group means any relation. V1 has three inconsistent unit vocabularies: the 21-symbol MathSymbolSpec unit entries, the duplicate 21-symbol _PHYSICS_UNITS set, and a separate 44-symbol V1 set (version 1.2). V1 omits °C although QTY-01 includes 20 °C, and the lexicalizer only emits unit candidates from an all-letter token branch. V1 Quantity accepts Number + UnitExpression but has no measured-value uncertainty/tolerance production. Its physics_style production wraps Relation and is retained for any quantities_units/vector_calculus/calculus family, not an explicit pattern catalog. The PHY-01 matrix permits F=ma as generic plus physics-style, while the current test expects generic-only.

**Required correction:**
- Define the exact syntax patterns that qualify as physics-style notation candidates (complete quantities/units, vector/tensor notation, configured derivatives/operators and attached uncertainty); a calculus family alone is insufficient.
- Consolidate the 21-symbol legacy and 44-symbol V1 unit vocabularies into one versioned data registry with explicit consumer profiles; add QTY-01's °C compound unit candidate.
- Add measured-value uncertainty/tolerance composition for 1.2 ± 0.1 m, preserving generic arithmetic alternatives.
- Resolve the PHY-01 F=ma matrix/test acceptance ambiguity and v²=u²+2as pattern expectation before implementation.
- Preserve the ordinary mathematical parse alongside a physics-pattern alternative when both are licensed.
- Do not label a formula as a physics equation solely because it contains a familiar letter or unit-like glyph.
- Do not infer that F means force, m means mass, a means acceleration, or that a relation expresses a physical law without a separately authorized, evidence-backed semantic layer.
- Make unit tokenization case-sensitive and distinguish unit symbols from identifiers and prose.

**Acceptance:** Positive, negative and ambiguous tests establish only the configured syntax pattern; generic algebra alternatives remain available; no physical correctness or variable meaning is asserted.

### EQB-05 — Calculus grammar and bounded root materialization are not coherent or qualified

**Priority:** P0

**Verified current behavior:**
- The public parser call passes stop_after_full_span=True. EarleyParseResult exposes root_node_id for the complete start-symbol root and root_node_ids for all Content roots, including partial spans. The latter are ordered by start/end, so shorter roots precede the complete root.
- materialize_sd05_earley_result() ignores root_node_id and loops over root_node_ids. It applies the 64-alternative cap per token-ID span and sets one global public_alternative_limit flag when any span reaches the cap. The final strict-subset token-ID filter runs afterward.
- CI run 50166184548: 86 passed, 3 failed. The integral case examined 3,053 derivation combinations, emitted 64 AST alternatives and recorded 588 truncation witnesses; no Earley chart limit was reached. The first returned candidate is a differential_term_candidate; the current assertion output does not print its exact root interval. Because all complete roots share the same token-ID span cap, a generic/differential-term full-span root can also consume the cap before a later calculus-specific root. Partial spans can set the global limit flag as well, even if they are later removed by the subset filter. The exact root interval and production that triggered the cap are not currently reported.
- The current grammar has Content -> DifferentialTerm and Content -> CalculusExpression routes. The bounded integral production is flat: operator, lower marker/bound, upper marker/bound and DifferentialTerm. DifferentialTerm contains Expression plus DifferentialAtom; it does not expose separate IntegralBody and DifferentialAttachment nodes.
- The materializer enumerates child Cartesian products without intermediate structural deduplication. Its tree signature includes production_id but omits node attributes. Exact duplicate derivative productions are present: derivative_ratio.identifier.v1/v2 and derivative_ratio.expanded.v1/v3 have identical sides, node kind, family, profile and attributes.
- ParseAlternative.profile_id is selected as the first non-standard profile found in the tree. GrammarResult does not preserve root references independently of AST projection, and PackedParseNode omits explicit start/end boundaries.
- The two chemistry failures in the same run separately reach the 20,000 materialization-combination budget, with substantial generic relation production work. Their missing phase/reaction structures need their own raw-forest trace; do not assume the integral root-selection defect is their only cause.

**Required correction:**
1. Partition root_node_ids by exact source interval. Project all complete-span roots before partial roots; keep root_node_id as the complete-root anchor, not as a reason to discard other full-span roots. Partial roots must have explicit status and separate limit accounting; a partial-span cap cannot set the complete parse's limit flag. Within full-span roots, prevent generic/differential-term alternatives from silently starving the intended calculus-specific root and report the exact root/production that reaches the cap.
2. Apply the public cap after complete/partial root selection, structural deduplication and candidate classification. Do not use a global token-ID subset filter as a substitute for exact root intervals.
3. Preserve complete/partial root references and exact forest-node boundaries independently of AST projection. Recognition evidence must not depend on a non-empty materialized ParseAlternative.
4. Represent an integral as IntegralOperator + optional IntegralBounds + IntegralBody + DifferentialAttachment, with exact source intervals and attachment evidence. A standalone DifferentialTerm is complete only when it covers the requested source region; inside a full integral it is a partial substructure.
5. Deduplicate intermediate structural options before Cartesian expansion. Structural identity includes node kind, exact interval, ordered token IDs, child structure, family/profile assignments and meaning-bearing attributes. Production IDs are provenance and are merged for equivalent structures.
6. Consolidate only the two verified duplicate derivative-production pairs; retain production IDs as provenance. Preserve genuinely distinct function/identifier, precedence and convention alternatives.
7. Preserve convention profiles at the node where they apply. Do not reduce a mixed-profile tree to only the first non-standard profile or cross-product unrelated profile choices.
8. Keep the selected Earley/SPPF architecture and existing 20,000 materialization and 64 public projection limits. Separate chart, forest, materialization and public projection limit outcomes; do not increase limits to mask root-selection or deduplication defects.

**Acceptance:** The complete integral root survives forest, Content-wrapper and public-result checks; partial roots cannot trigger a false complete-result limit; bounds, body and differential are distinct source-addressed components; exact duplicate productions do not multiply structures; genuine convention alternatives remain; and the 20,000/64 bounds remain unchanged. The chemistry failures are separately traced and qualified.
### EQB-06 — Script-position evidence and attachment constraints

**Priority:** P0

**Verified:** V1 preserves native TextPage superscript observations, measured character geometry and provisional script/base relationships. The 0.5 coordinate-unit grouping heuristic remains unqualified. A missing provider uncertainty bound does not invalidate every raw geometric relation; it only leaves comparisons that depend on an unqualified precision/tolerance unresolved.

**Required correction:**
- Preserve native typography flags, measured position, baseline/reference hypotheses, attachment candidates and semantic notation roles as separate claims.
- Generate candidate bases from source order and local geometry even before a notation region is recognized.
- Resolve final attachment and role jointly with SD-05 grammar and SD-07 geometry; do not require SD-05 to finish first, and do not let a native flag or geometry alone assign exponent/index/charge/isotope/atom-count meaning.
- Use source-backed geometry, local writing direction and versioned structural predicates; do not use the unqualified 0.5 heuristic or universal nearest-base/font-ratio cutoffs as acceptance oracles.
- Preserve competing attachments, exact P2 source locators, multi-character base membership and unresolved reasons.

**Acceptance:** Positive, negative, ambiguous and missing-evidence cases prove that grammar constrains geometric attachment and geometry constrains grammar role/boundary selection. Raw geometry remains available when a classification is unresolved. No semantic role is inferred from a native flag or position alone.

### EQB-07 — Notation reconstruction is incorrectly split into parse-first and geometry-after stages

**Priority:** P0

**Verified current implementation:**
- V1 has separate build-page-spatial-map, build-notation-relationship-graph, build-notation-candidate-set and resolve-notation-candidates functions/artifacts.
- The candidate builder creates text-character tokens and owner-line grammar candidates; drawing/image components are not first-class terminals in the current text-token lattice.
- The resolver consumes an already-built candidate set and relationship graph. Its fraction resolver stops when no grammar candidate exists in the owner, so geometry cannot independently seed a notation candidate.
- The fraction resolver uses fixed local overlap/gap constants as acceptance/rejection predicates. These are not a jointly qualified grammar/geometry policy.
- The script resolver retains a provisional 0.5 coordinate-unit grouping heuristic as unqualified and requires qualified position/uncertainty evidence before accepting script structures. This suppresses useful measured geometric relations when a provider uncertainty bound is absent.
- V1 EquationPayload currently carries LaTeX, MathML, plain text, display and label fields. It does not carry the typed source-addressed joint notation graph/packed alternatives.
- The notation composition tests exercise a text-only equation payload and source lineage in owner contexts; they do not establish integrated grammar–geometry reconstruction.
- Legacy math_helper/math_reconstruction and post-hoc chemistry_profile remain separate from V1's Earley/relationship-graph path. Legacy behavior is not V1 implementation evidence and must not be transplanted as a parallel parser.

**Root cause:** the design and implementation boundary treats SD-05 grammar recognition as the gate that creates the expression region, then treats SD-07 geometry as a downstream component-attacher. This is inadequate for two-dimensional notation: a fraction bar, radical path, vector accent, matrix boundary, displaced script or reaction condition may be the evidence that reveals expression structure in the first place. Conversely, geometry alone cannot decide notation roles. The two evidence classes must constrain each other during reconstruction.

**Required correction:**
- Make source-addressed geometry and lexical/grammar hypotheses peer inputs to one bounded joint notation solver.
- Permit geometry to seed candidate notation regions and ordered operand-group parse intervals before a complete text parse exists; let grammar roots and role slots constrain geometric membership and scope.
- Keep bounded Earley/SPPF as the ordered-text parser. Do not force non-contiguous paths/images into a linear token stream or assume Earley is a graph parser. The joint graph solver binds SPPF roots to geometry-backed separator/script/radical/matrix relations.
- Preserve neutral SD-06/SD-07 evidence independently, but move final base attachment and structure-role resolution into the joint solver. A provider uncertainty bound is not required merely to retain/use direct coordinate relations; comparisons sensitive to unqualified precision remain unresolved.
- Use a deterministic bounded agenda/fixed-point solver over an append-only source-addressed candidate graph. Apply hard owner/source/frame/grammar constraints and versioned structural predicates; retain packed alternatives where more than one assignment remains valid.
- Use local normalized geometry/tolerances only as versioned predicates qualified on independent positive, negative and ambiguous cases; no single ratio, proximity or score may establish membership.
- Correct fraction/script algorithms so geometry can seed candidates, parser interval queries can parse candidate operand groups, grammar roles constrain geometric scope, and global resolution handles nested/competing components.
- Keep inline/display layout and canonical owner composition downstream of the joint notation artifact. They may consume it but may not re-parse or independently invent expression structure.
- Specify one typed notation interpretation artifact referenced by the existing canonical Equation/notation element. Preserve grammar roots, geometric candidates, constraints, packed structures, source lineage, resource-limit status and optional rendering projections. Keep legacy/V1 boundaries explicit.

**Acceptance:**
- Geometry can seed a fraction/radical/script/matrix candidate and corresponding operand parse intervals before a complete text parse exists.
- Grammar can constrain component membership and resolve geometric alternatives; both directions are covered by end-to-end tests and ablations.
- Fraction/minus/underline/table-rule and script/exponent/footnote negative controls prove neither evidence class alone forces a semantic role.
- Joint resolution is deterministic, bounded, globally owner-scoped and preserves packed alternatives/partial outcomes.
- Exact source identities, non-contiguous components, coordinate frames, transforms, parse roots, candidate decisions and source accounting survive canonical serialization/reload.
- The same notation artifact is consumed in standalone, paragraph, list-item and table-cell contexts without four parsers.
- The legacy/V1 boundary remains explicit; no claim of V1 integration is based on legacy code or string-only EquationPayload tests.

### EQB-08 — Rendering and unsupported-construct status must not overstate reconstruction

**Priority:** P1  
**Verified:** Legacy LaTeX validation has a command allowlist and environment pairing checks; MathML projection supports only a subset of generic AST node types. Those legacy checks do not qualify V1 rendering.

**Required correction:**
- Keep recognition, structural reconstruction, serialization and renderer validation as separate outcomes.
- Define a versioned, bounded renderer command/environment allowlist for any V1 projection that is actually required.
- Reject malformed commands/environments and unsupported constructs explicitly; do not treat a non-empty LaTeX string or successful typesetting as proof of structural correctness.
- MathML/LaTeX projection must fail closed for unsupported subtrees rather than inserting placeholders or silently dropping children.
- Preserve original source content and report rendering unavailable when faithful projection cannot be produced.
- Do not expand renderer scope beyond the current Stage 4_M acceptance requirement.

**Acceptance:** Positive, negative, malformed and unsupported projection tests assert both output and status; no unsafe command is accepted; no renderer success upgrades recognition or source completeness.

### EQB-09 — Semantic oracle and end-to-end qualification are incomplete

**Priority:** P0  
**Verified:** M2-03 remains open. The 44 generated cases do not contain approved semantic parses; owner adjudication of the original 22 cases records seven reported issues and fifteen working cases, but several expected corrections remain unspecified. Four owner contexts and held-out/matched controls are not qualified. The latest focused parser CI is failing.

**Required correction:**
- Reconcile the source-oracle generator, expected results, owner findings and F-01 CSV without silently resolving contradictory outcomes.
- Correct fixture defects only in a new versioned fixture set; preserve original fixtures and historical expected results.
- Obtain independent semantic adjudication with reviewer, date, rationale, competing interpretations, source references and explicit disposition.
- Build matched positive, negative, ambiguous and malformed/incomplete cases for each admitted production and applicable owner context/evidence profile.
- Keep held-out cases out of rule tuning.
- Qualify source token/glyph correspondence and owner paths.
- Add workflow tests from representative source PDFs through P1/P2 capture, V1 recognition, canonical output, persistence/reload and downstream consumption where those are in the approved stage scope.
- Report precision/recall, accepted correctness, ambiguity, partial/unsupported outcomes and omissions separately. Do not claim general support from unit-test counts.

**Acceptance:** M2-03 is accepted only with an independently adjudicated oracle, matched/held-out matrix, exact source correspondence and all required owner-context evidence. Focused unit CI and generated-source inventories are not substitutes.

## 4. Execution sequence and document ownership

The work is intentionally split into commits so each correction can be reviewed and reverted independently.

| Order | Item | Authoritative solution documents to update | Canonical assessment documents to update |
|---:|---|---|---|
| 1 | EQB-01 grammar role/production inventory | `ideas/solutions/sd-05-mathematical-content-recognition.md`; `ideas/solutions/latex-symbol-vocabulary-and-equation-reconstruction-solution-bank-20261207.md` | Parts 24, 28, 29, 30 |
| 2 | EQB-02 SPPF materialization and public ambiguity contract | SD-05 | Parts 24, 28, 29, 30 |
| 3 | EQB-05 mathematics/calculus grammar coherence | SD-05; SD-07 | Parts 12, 24, 28, 30 |
| 4 | EQB-03 chemistry domain model and formula/reaction composition | SD-05; LaTeX/symbol solution bank | Parts 12, 24, 28, 30 |
| 5 | EQB-04 physics/quantity syntax boundaries | SD-05; LaTeX/symbol solution bank | Parts 12, 24, 28 |
| 6 | EQB-06 script/geometry evidence contract | `ideas/solutions/sd-06-subscript-and-superscript-reconstruction.md`; `ideas/solutions/sd-07-mathematical-expression-structure.md`; SD-05 | Parts 12, 24, 28 |
| 7 | EQB-07 joint syntax–geometry reconstruction and canonical notation artifact | SD-05–SD-09; SD-21; SD-22 | Parts 12, 24, 28, 29, 30 and Canonical Document Contract §§5, 7, 8, 10 |
| 8 | EQB-08 renderer/projection outcomes | SD-05; SD-09; LaTeX/symbol solution bank | Parts 12, 24, 29 |
| 9 | EQB-09 oracle, fixtures and end-to-end qualification | SD-05; SD-20; SD-21; SD-22 | Parts 24, 26, 27, 28, 29, 30 and the M2-03 adjudication record |

Only materially affected documents should be edited. The repository has no docs/chatgpt/ideas/designs directory; the existing solution-design documents are under docs/chatgpt/ideas/solutions, so updates follow that established layout rather than inventing a parallel folder. Historical reviews and adjudication records remain immutable evidence; current design/status documents should link to them and state the present disposition.

## 5. Adversarial review checklist required for every item

Before committing an item, challenge the proposed update against all applicable questions:

1. Does it describe the exact current code path, rather than a historical or legacy path?
2. Does it distinguish observed failure from a root-cause hypothesis?
3. Does it preserve valid mathematical, physics and chemistry alternatives?
4. Does it avoid using domain plausibility as source evidence?
5. Does it define what happens for malformed, incomplete, unsupported and ambiguous inputs?
6. Does it preserve source identity, source intervals, ownership and complete accounting?
7. Does it keep parser, materializer, renderer and canonical integration outcomes distinct?
8. Does it preserve explicit resource limits and report incomplete results honestly?
9. Does it introduce duplicate registries, parsers, APIs, models or compatibility layers?
10. Does it conflict with SD-05–SD-09, Part 24, Part 28, Part 30, the Canonical Document Contract or project scope discipline?
11. Are positive, negative, ambiguous, malformed and end-to-end tests specified at the correct boundaries?
12. Are status claims supported by exact source, test and CI evidence at the reviewed HEAD?

Any finding from this review must be corrected in the same item before its commit. If a decision depends on evidence not yet available, record the unresolved decision and its next evidence-gathering action; do not invent a design answer.

## 6. Scope decisions

### Required now

- Correct the demonstrated grammar and materialization failures.
- Consolidate chemistry domain knowledge and define source-sequence composition.
- Make mathematics, chemistry and physics syntax boundaries explicit.
- Preserve evidence, alternatives, ownership and honest limit outcomes.
- Reconcile legacy and V1 responsibilities.
- Establish the qualification gates required before claiming support.

### Extensibility seam

- Versioned domain vocabularies and grammar profiles where the current supported notation families require them.
- A typed, source-addressed notation result that can be consumed by the four existing Stage 4_M owner contexts.

### Deferred

- Chemical bond-line/skeletal structure recognition, molecular identity/property inference, reaction mechanisms and automatic reaction balancing.
- Physical-law interpretation, variable-meaning inference and equation solving.
- Symbolic algebra, simplification, proof checking and dimensional correctness.
- Learned/ML graph parsing or scoring until a deterministic, independently measured baseline exists.
- New chemistry helper modules or parallel parser implementations.

## 7. Completion rule

This review plan is complete as a plan only after all nine items have been updated, adversarially reviewed, corrected and committed individually. That does not mean the underlying code issues are fixed.

Implementation and feature closure remain blocked until the relevant approved design gates are satisfied, the code is changed in separately authorized implementation work, focused CI is green at the exact final HEAD, and required source/corpus/end-to-end qualification is complete.

## 8. Progress log

| Date | Item | Documentation disposition | Code/CI disposition |
|---|---|---|---|
| 2026-12-17 | EQB-01 — grammar terminal roles and production inventory | Updated SD-05, symbol solution bank and Parts 24, 28, 29 and 30; adversarial corrections committed. | No parser code changed; the three focused CI failures remain. |
| 2026-12-17 | EQB-02 — SPPF materialization and public ambiguity contract | Updated SD-05 and Parts 24, 28, 29 and 30; adversarial corrections committed, including recognition/projection separation and independent limit units. | No materializer code changed; the three focused CI failures remain. |
| 2026-12-17 | EQB-03 — chemistry vocabulary and formula/reaction composition | Updated SD-05, the symbol solution bank and Parts 12, 24, 28 and 30; adversarial corrections committed for arrow-registry disagreement, legacy/V1 boundaries, missing required V1 formula groups, reaction separators and source-subspan provenance; hydrate components and baseline ASCII charge forms were explicitly deferred outside the current M2-02 scope. The stale Part 28 §18.3 sentence that incorrectly put hydrate productions in M2 scope was corrected during EQB-05 review. | No chemistry code changed; P4-M2-10 and P4-M2-12 are reopened by focused CI run 50166184548. |
| 2026-12-17 | EQB-04 — quantity/unit composition and physics-style patterns | Updated SD-05, the symbol solution bank and Parts 12, 24, 28 and 30; recorded the 21/44-symbol unit-vocabulary split, missing °C and measured-value tolerance productions, broad physics-style family gate, and F=ma matrix/test acceptance ambiguity. | No physics/unit code changed. P4-M2-14 through P4-M2-18 are open; the owner decision for F=ma remains outstanding. |
| 2026-12-18 | EQB-04 — adversarial design reconciliation at HEAD `55e65447` | Reconciled exact current test coverage, pending F=ma/v² acceptance, complete-relation pattern matching, calculus-only/prose/plus-minus negative controls, one-token and split-token °C provenance, and latest source-identical CI evidence. Updated SD-05, the solution bank, Parts 12/24/28 and this review; adversarial findings were corrected in the same item. | Documentation-only change. No source/tests changed. Last completed code-equivalent focused CI: 3 failed, 86 passed, 1 warning (run `50195847000`); runs `50196055697` and `50196264706` were cancelled; current-HEAD workflow `50196419980` was in progress. EQB-04 design updates are recorded; implementation and F=ma/v² owner acceptance remain open. |
| 2026-12-18 | EQB-04 — current-HEAD CI reconciliation at `d1b5c091` | Confirmed the latest branch HEAD includes the EQB-04 design reconciliation commit and preserves the preceding EQB-05 calculus/root-selection commits. Updated the reviewed-HEAD pointer. | Latest focused workflow `50196585849` ran on this exact HEAD and completed with failure. The workflow API confirms job failure but does not expose the pytest summary in the retrieved job metadata. The last completed run with an available exact test summary remains source-identical run `50195847000` (3 failed, 86 passed, 1 warning); no code or tests changed in the intervening documentation commits. Do not infer that the latest run's test counts or failure identities are independently confirmed until its test log is inspected. EQB-04 implementation and F=ma/v² owner acceptance remain open. |
| 2026-12-17 | EQB-05 — calculus grammar and bounded root materialization | Updated SD-05, the calculus solution bank, and Parts 12, 24, 28 and 30; verified the complete-root/partial-root selection and cap-scoping defect, missing explicit integral component nodes, duplicate derivative productions and structural-dedup gaps; the exact root span that triggers the cap still needs diagnostics. | No parser code changed. P4-M2-07 remains open; latest completed focused CI run `50195847000` confirms 3 failed / 86 passed. The 20,000 and 64 limits were not increased. |
| 2026-12-18 | EQB-06 — script-position evidence and attachment constraints | Updated SD-05/06/07 and Parts 12/24/28. Final attachment is now jointly resolved from raw geometry, source order and grammar role constraints; the unqualified 0.5 heuristic is not an acceptance oracle but does not suppress other measured geometry. | Documentation-only change; no code/tests changed or M1-B/M1-C qualification claimed. EQB-07 was expanded to correct the broader parse/geometry boundary. |
| 2026-12-18 | EQB-07 — joint syntax–geometry reconstruction and canonical notation artifact | Reworked SD-05–SD-09, SD-21/22, Parts 12/24/28/29/30 and Canonical Document Contract §§5/7/8/10. Verified that the current resolver gates fraction geometry on pre-existing grammar candidates and uses fixed local overlap/gap constants; current EquationPayload remains a string projection. The corrected design specifies geometry-seeded operand-group parse requests, bounded Earley/SPPF over ordered text intervals, a graph-level joint constraint solver, global structural resolution, packed alternatives, candidate/constraint provenance, canonical artifact boundary and source-vs-hypothesis accounting. Part 28's M2 plan and Part 30's parser contract now agree that Earley is not a graph parser; the joint solver binds SPPF roots to geometric components. Adversarial review removed duplicate SD-08 text, reconciled the M2/M3 family matrix and historical EQB-06 wording, aligned phase slices and qualified local geometric predicates without universal thresholds. | Documentation-only; no parser/model/tests changed. Existing V1 implementation remains sequential and does not implement the target. Legacy/V1 remain separate. Commits: `8750d19`, `7a18899`, `fdaa751`, `47d0b5f`, `d4faacf`, `1d0f04b`, `46cb148`, `9b77dd4`, `149ff52`, `56178a4`, `68805ad`. EQB-08/09 remain open. |

**Current overall status: PARTIAL / DESIGN REMEDIATION IN PROGRESS; CODE REMEDIATION NOT STARTED.** EQB-01 through EQB-07 design updates are committed. EQB-04 implementation and the F=ma/v² owner acceptance remain open. EQB-06 raw script geometry remains useful evidence, while the unqualified M1-B 0.5 heuristic cannot authorize a classification. EQB-07's joint syntax–geometry target is now documented, but V1 code integration, typed artifact persistence and end-to-end qualification remain open. EQB-08/09 remain to be reviewed. No code fix or feature qualification is claimed.


### EQB-04 open acceptance decision

The approved PHY-01 matrix permits F=ma to have both generic algebra and a physics-style pattern alternative; the current test chooses generic algebra only. This is an acceptance ambiguity, not a code-tuning problem. The exact syntax template and false-positive controls require an explicit owner decision before changing either acceptance source.

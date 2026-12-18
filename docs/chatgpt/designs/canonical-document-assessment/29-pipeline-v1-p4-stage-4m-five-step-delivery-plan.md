# 29 — Pipeline V1 P4 Stage 4_M: Five-Step Delivery Plan

**Status (reconciled 2026-12-18):** Delivery roadmap; current implementation checkpoint is §19. The public M2 parser path uses bounded Earley/SPPF and the integral completion path indexes relevant waiters. Focused M2 Parser CI run [#1811](https://github.com/balajit/learning_platform/actions/runs/50233339871), against code/test commit `6e8a2a53754acf5485a21bac8f9cfa04e48c045f`, completed successfully with **121 passed** across the seven parser/grammar/chemistry/composition test modules. This supersedes the historical 88-passed/1-failed snapshot for those modules only; it is not M2-03 corpus or full Stage 4_M qualification. The authoritative 2026-12-18 owner record classifies five v1 cases as invalid for their declared test purposes and leaves `mixed_math_table_layout` and `footnote_ambiguous` open. M2-03, current-head source correspondence, six-page imported-LaTeX capture, human adjudication, owner paths, held-out matrix, joint M2/M3 qualification and downstream Steps 4/5 remain open. See §19.  
**Decision date:** 2026-12-16  
**Repository baseline:** feat/dev_canonical_model_impl_p4  
**Scope:** End-to-end delivery and qualification of the complete Stage 4_M mathematical/scientific notation handling capability  
**Governing design:** [Part 24 — Stage 4_M mathematical/scientific notation design](24-pipeline-v1-p4-stage-4m-mathematical-scientific-notation-design.md)  
**Detailed M.2 plan:** [Part 28 — Stage 4_M.2 bounded notation recognition plan](28-pipeline-v1-p4-stage-4m-2-bounded-notation-recognition-plan.md)  
**Primary solution contracts:** SD-05 notation recognition; SD-06 subscript/superscript reconstruction; SD-07 mathematical expression structure; SD-08 inline mathematics and prose interleaving; SD-09 display mathematics and equation layout

---

## 1. Purpose and decision

This document establishes a five-step delivery structure for completing Stage 4_M. It is the roadmap to use when planning, sequencing, reviewing and reporting the work. It does not replace the detailed contracts, work packages, acceptance criteria or decisions in Part 24, Part 28 and SD-05 through SD-09.

The five steps separate responsibilities so that notation recognition, geometric reconstruction, canonical-owner composition and display-layout reconstruction can be developed and qualified against explicit hand-off contracts.

**This is an organizational decomposition, not a scope reduction.** Stage 4_M remains the complete mathematical/scientific notation handling capability required by Part 24 and SD-05–SD-09. M2–M6 remain delivery work-package boundaries; they do not remove notation families from the overall capability.

The intended result is faithful, source-backed representation and handling of mathematical/scientific notation. It is not symbolic algebra, equation solving, correctness validation, OCR/vision, chemical balancing or scientific interpretation.

## 2. Complete capability remains in scope

The five-step plan must preserve the full governing notation remit, including:

- Arithmetic, algebra, relations, identifiers, Greek symbols and named functions.
- Fractions, nested fractions, radicals, grouping and delimiter scope.
- Subscripts, superscripts, multi-character bases, accents and primes.
- Derivatives, integrals, limits, sums/products and multi-line operators.
- Vectors and vector calculus.
- Matrices, determinants, arrays and systems.
- Quantities, units, powers and uncertainty.
- Physics-style notation.
- Chemical formulae and reactions, including counts, charges, isotopes, phases, coefficients, arrows and conditions.
- Sets, logic and configured geometry, engineering and statistics notation.
- Malformed, incomplete, ambiguous, unsupported, unknown-glyph and image-backed cases.

The precise supported productions, evidence prerequisites, conventions and qualification status are controlled by the versioned family/evidence matrix produced under M2. They must not be inferred from the examples in this roadmap or from the capabilities of the current implementation.

All four owner contexts remain in scope:

1. Standalone/equation.
2. Paragraph.
3. List item.
4. Table cell.

The same notation grammar and structural representation are reused across these contexts. Owner-specific composition preserves canonical boundaries; it must not create separate notation languages or parser forks.

## 3. Five-step delivery sequence

| Step | Delivery responsibility | Work-package ownership | Governing contract |
|---|---|---|---|
| 1 | Define and qualify the complete capability | M2-02, M2-03 | Part 24, SD-05–SD-09 |
| 2 | Recognize mathematical and scientific notation | M2 | SD-05 |
| 3 | Reconstruct expression geometry and structure | M3 | SD-06, SD-07 Phase 2 |
| 4 | Compose notation into canonical content owners | M4, M5 | SD-08 and Stage 4_T cell-owner contract |
| 5 | Reconstruct display layout, render and certify | M6 | SD-09 and Part 24 qualification contracts |

The sequence is dependency ordered. Detailed sub-work packages and internal gates remain necessary within each step.

---

## 4. Step 1 — Define and qualify the complete capability

**Responsibility:** Establish what Stage 4_M must handle, what source evidence each construct requires, and how recognition and reconstruction will be independently evaluated.

**Progress (reconciled 2026-12-18; CI run #1824):** Part 28 §§14.8–14.15 defines the family/construct, evidence, convention, owner-context and oracle-requirement blueprint. The 44-case corpus contains 22 original M0 controls, 16 generated equation cases and 6 imported-LaTeX pages. The source-oracle builder emits source/token inventories and P1/P2 correspondence only: semantic parse_status is not_produced and all 44 semantic adjudications remain pending_independent_review. The AI self-adjudication packet contains recommendations, not independent human/domain approval. The F-01 semantic adjudication CSV still has 44 blank adjudication rows; the owner's seven issue findings and 15 reported-working cases are fixture/operational findings, not case-level semantic gold. The 2026-12-18 [owner decision record](../../reviews/eqb-04-eqb-09-owner-decision-proposal-20261218.md) establishes five invalid v1 cases (fraction_competing_bars, chemistry_formula, matrix_ambiguous, vector_arrow_ambiguous, chemistry_charge_script) and two open cases (mixed_math_table_layout, footnote_ambiguous). CI now builds the six-page imported-LaTeX PDF from the exact TeX source and captures page-scope P1/P2 locators. Runs #1824 and #1825 passed: parser-focused 121 passed; M2-03 source-corpus 12 passed. Run #1825 also generated the three visual-only v2 candidate PDFs for review. Current-head M0 source correspondence is exact for 17 cases (52/52 evidence rows); the five owner-invalidated v1 cases remain diagnostic-only. The 22-case equation locator inventory is 12 supported / 10 partial; the six imported pages are page-scope partial, with no source-to-character mapping inferred. All 44 canonical owner paths remain unavailable from the P1 baseline mapper. Step 1 and M2-03 remain open pending v2 fixture qualification, independent human adjudication, owner paths, matched/held-out controls and family × owner-context coverage.

### Activities

1. Build the complete notation-family and construct inventory from Part 24 and SD-05–SD-09.
2. Map each construct to lexical alternatives, grammar productions, convention profiles, structural dependencies and evidence prerequisites.
3. Map each construct across standalone/equation, paragraph, list-item and table-cell owners.
4. Define positive, negative, ambiguous, malformed/incomplete and adversarial cases.
5. Establish independent expected outcomes using controlled PDFs and visually adjudicated real-PDF regions.
6. Identify dependencies on M1-qualified source/neutral evidence, SD-06 script facts, SD-07 geometry evidence and Stage 4_T cell ownership.
7. Define abstention and unsupported behavior wherever evidence is unqualified or unavailable.
8. Define acceptance measures and held-out evaluation cases for each admitted family/construct.

The oracle must test notation recognition and structural handling, not merely successful capture of text or geometry. Expected results must be authored and adjudicated independently of recognizer output.

### Illustrative example

For:

\[
F = ma + \frac{d}{dt}(mv)
\]

the capability matrix must specify more than the presence of letters and operators:

| Component | Required contract |
|---|---|
| \(F\), \(m\), \(a\), \(v\) | Identifier candidates and retained lexical alternatives |
| \(=\), \(+\) | Relation and additive productions |
| \(d/dt\) | Derivative-related production and operand/scope requirements |
| \(mv\) | Configured implicit-multiplication alternatives |
| Fraction bar | Geometric evidence required to establish numerator/denominator membership |
| Parentheses | Delimiter pairing and expression scope |
| Whole expression | Recursive composition, source coverage and terminal disposition |

The oracle also needs counterexamples: prose containing similar character sequences, a drawing rule mistaken for a fraction bar, a footnote mistaken for a script, and incomplete derivative operands.

For a chemical reaction such as:

\[
2H_2 + O_2 \rightarrow 2H_2O
\]

the matrix must address case-sensitive element-symbol alternatives, coefficients, atom-count scripts, species separators and reaction arrows, together with ordinary prose that resembles element symbols.

### End-of-step information and artifacts

- Complete family/construct inventory.
- Versioned support, grammar and convention requirements.
- Evidence prerequisite and dependency matrix.
- Four-owner-context coverage matrix.
- Independent human adjudication ledger and expected-results oracle, with AI recommendations stored separately.
- Versioned fixture corrections preserving original PDFs and expected-results revisions.
- Current-head P1/P2 correspondence and canonical owner-path ledger.
- Positive, negative, ambiguous, malformed and adversarial cases.
- Explicit unsupported, abstention and unqualified-evidence conditions.
- Acceptance criteria and held-out evaluation plan for subsequent steps.

**Exit gate:** The complete scope and qualification basis are approved. Every admitted production has a named evidence contract, case-level independent human semantic disposition and matched/held-out oracle coverage. Owner-reported working and AI self-adjudication do not satisfy this gate. Parser selection is not used to define or shrink product scope.

---

## 5. Step 2 — Generate joint syntax and geometry hypotheses

**Responsibility:** Build the shared source-addressed candidate graph and packed grammar/geometry alternatives from the same immutable P1/P2 observations. Step 2 does not finalize a text-only parse for a later geometry pass.

This is M2. The selected text grammar engine remains bounded Earley over a lexical-token lattice with an SPPF (Part 30). The parser is one participant in the joint reconstruction algorithm, not the entire notation recognizer.

### Activities

**Source and lexical hypotheses**
- Preserve exact source atom/token identity, original text, whitespace, punctuation, source order, observation identity, coordinate frame and split/merge lineage.
- Retain lexical alternatives rather than forcing a token interpretation.
- Version vocabularies, aliases, identifier/unit/chemical-symbol conventions and precedence profiles.
- Preserve non-text drawing/image/glyph observations as first-class graph nodes; never fabricate text tokens from path/image bounds.

**Independent geometry hypotheses**
- Consume the page-wide neutral spatial map and candidate relationship graph.
- Generate source-addressed hypotheses for strokes, separators, enclosures, radical-like paths, arrow-like paths, script/base relations, above/below operand groups, row/column groups and other supported spatial patterns.
- Preserve raw measurements, transforms, intervening/occluding observations and candidate alternatives.
- Geometry may seed a notation region before a complete text parse exists. It does not assign a mathematical role solely from shape or proximity.

**Compositional grammar hypotheses**
- Use the bounded Earley/SPPF engine over the source-token lattice.
- Expose provisional parse roots, grammar role slots, operand boundaries and lexical alternatives.
- Keep Earley parsing over ordered text-token streams. Geometry-proposed operand groups seed bounded parse-interval queries; the joint solver binds their SPPF roots to source-addressed geometric components and non-contiguous structural relations. Do not model arbitrary path/image edges as linear text tokens.
- Keep incomplete roots and unknown symbols visible.

**Joint constraint exchange**
- A grammar production exposes structural role slots (numerator, denominator, radicand, base, limit, cell, accent, reaction condition) and operand/source-boundary constraints.
- A geometric candidate may seed ordered operand-group intervals; the text parser returns SPPF roots for those intervals, and the joint solver binds those roots to geometric components. Parse-root boundaries then constrain component membership and scope.
- Run both through one deterministic bounded candidate/constraint agenda. Keep evidence producers independent; do not implement recursive specialist calls.
- Preserve every parse/geometry alternative until global resolution or an explicit bound. A text parse alone does not establish a two-dimensional structure; geometry alone does not establish a notation role. The parser remains linear; the graph-level joint solver performs non-contiguous structural composition.

### Illustrative example

For a stacked fraction, a horizontal stroke and above/below operand groups can seed a fraction hypothesis before a complete linear parse exists. The grammar must then produce compatible numerator and denominator expressions. Conversely, grammar operand boundaries constrain which text components the geometric relation may claim. If the stroke is also plausibly a table rule or underline, retain those alternatives until owner/source constraints distinguish them.

### End-of-step information and artifacts

- Versioned lexical vocabulary, grammar and convention profiles.
- Source-preserving text-token lattice and non-text component graph.
- Neutral geometric candidates and measurements.
- Earley/SPPF roots and packed lexical/grammar alternatives.
- Shared grammar-to-geometry constraints and candidate provenance.
- Explicit partial/ambiguous/unsupported/resource-limit outcomes.
- Separate source-observation and derived-candidate accounting.

**Exit gate:** identical source/profile/rule inputs produce deterministic bounded joint hypotheses with exact provenance. Step 2 does not claim accepted structure merely because a grammar root exists.

---

## 6. Step 3 — Resolve expression structure globally

**Responsibility:** Resolve the Step 2 grammar and geometry hypotheses into a source-addressed expression structure or a packed set of unresolved alternatives.

This is M3, but it is not a downstream geometry specialist. It is the global-resolution stage of the same joint syntax–geometry algorithm. It consumes the shared candidate graph/constraint agenda and may propagate further constraints to both grammar and geometry candidates until a fixed point or declared bound.

### Activities

**Joint constraint propagation**
- Enforce hard page/source/owner boundaries, coordinate-frame compatibility, grammar well-formedness, source order and supported parent/child membership.
- Evaluate structure-specific prerequisites: fraction separator plus numerator/denominator roles; radical sign plus radicand scope; delimiter identity/pairing; matrix row/column/cell membership; operator and limit attachment; script/base/role compatibility; vector accent attachment.
- Resolve component conflicts globally. Permit nested structures and alternative packed interpretations where supported; do not apply blanket component exclusivity across distinct packed alternatives.
- Use LOS, adjacency, overlap, alignment, relative position, containment and source order as features of explicit structural predicates, not standalone truth rules.
- A deterministic objective/calibrated evidence model may order candidate exploration if independently validated; it must not force a choice when multiple materially distinct interpretations remain supported.

**Global selection and abstention**
- Accept a structure only when all declared syntax and geometric preconditions hold and the remaining assignment is unique under the versioned resolution policy.
- Preserve multiple globally consistent interpretations as packed alternatives.
- When one evidence class is absent, retain the other as partial/pattern-only/insufficient-evidence rather than discarding it or inventing the missing fact.
- On search/forest/iteration/time limits, return the current candidate graph and packed alternatives with incomplete status and exact unprocessed-work accounting.

**Adversarial examples**
- A minus sign, underline, table rule and fraction bar with similar local geometry.
- A valid fraction whose line-of-sight is blocked by an intervening symbol.
- A raised footnote versus exponent, and a lowered chemical count versus ordinary index.
- A radical overbar with competing radicand extents.
- A vector arrow that is either an accent or a relation arrow.
- Two competing matrices/arrays or nested fractions sharing components.
- A displayed expression with image/path components but incomplete text extraction.

### End-of-step information and artifacts

- One source-addressed expression graph/SLT or packed structural alternatives.
- Accepted/rejected/unresolved grammar–geometry constraints and reasons.
- Exact component membership, source references, coordinate provenance and owner scope.
- Global conflict, nesting and alternative-resolution records.
- Separate parser, graph, solver and public-projection limit outcomes.
- Complete source-observation accounting and derived-candidate disposition.

**Exit gate:** every accepted structural relationship satisfies its grammar and geometric prerequisites and is globally consistent. Ambiguous cases remain packed alternatives; incomplete evidence or resource exhaustion is never presented as a complete tree.

## 7. Step 4 — Compose notation into canonical content owners

**Responsibility:** Integrate reconstructed notation into existing canonical owners without losing prose, punctuation, whitespace, source order, graphic references or owner boundaries.

This step combines the shared SD-08 interleaving model for M4 and M5. The work remains separately qualified: paragraph/list composition (M4) and table-cell composition (M5). This is not a second parser or a second canonical document tree.

### Activities

**M4 — Paragraph and list-item composition**

- Establish stable source sequence inside each existing owner.
- Identify exact notation source intervals and replace only those intervals in the mixed-content sequence.
- Preserve surrounding prose, punctuation, whitespace, source order and graphic references.
- Handle wrapped expressions and multi-line paragraph/list content.
- Preserve worked-problem sequence: prompt, explanation, expression, calculation and result.
- Preserve list markers, nesting and list-item ownership.

**M5 — Table-cell composition**

After Stage 4_T supplies independently accepted cell-owner boundaries:

- Reuse the same grammar and notation structures within each cell.
- Preserve mixed prose, formulae, quantities, units and multi-line expressions.
- Handle merged/discontiguous cell components only within the accepted cell contract.
- Prevent cross-cell, cross-row and cross-table leakage.

M5 does not certify all table topology. It consumes the Stage 4_T cell-owner contract and qualifies notation composition within those owners.

### Illustrative example: paragraph

Source:

> The velocity is given by \(v = \frac{dx}{dt}\), where x represents displacement.

The composed paragraph should preserve the ordered sequence:

    Paragraph
    ├── Text: "The velocity is given by "
    ├── MathematicalNotation
    │   └── Relation
    │       ├── Identifier: v
    │       └── Fraction
    │           ├── Numerator: dx
    │           └── Denominator: dt
    └── Text: ", where x represents displacement."

The entire paragraph must not become an equation, and punctuation/prose must not be dropped or moved into another owner.

### Illustrative example: table cell

A cell containing:

    Average velocity
    v = Δx / Δt
    m/s

must preserve explanatory text, notation and unit content as an ordered mixed-content sequence with the original line and source references. Nearby content from another cell must not be consumed because it is spatially close.

### End-of-step information and artifacts

- Mixed-content sequences for paragraph owners.
- Mixed-content sequences for list-item owners.
- Mixed-content sequences for table-cell owners.
- Exact interval replacement and source lineage.
- Preserved prose, punctuation, whitespace, graphics and units.
- Owner-isolation and source-accounting results.
- Serialization/reload evidence for composed canonical structures.

**Exit gate:** Each applicable owner preserves exact mixed-content order, provenance and boundaries. M4 and M5 are reported separately; table-cell certification is blocked until the Stage 4_T owner contract is accepted.

---

## 8. Step 5 — Reconstruct display layout, render and certify

**Responsibility:** Preserve mathematical/scientific presentation across display regions and lines, derive approved renderings, and qualify the complete Stage 4_M capability against the declared corpus/profile.

This is M6, governed by SD-09 and Part 24's rendering and certification contracts.

### Activities

**Display placement and grouping**

- Distinguish inline notation from display notation.
- Identify display regions without requiring an equals sign.
- Group lines belonging to one expression.
- Distinguish expression continuation, derivation, equation system and independent neighboring expressions.
- Preserve alignment anchors and source line identities.
- Associate labels and equation numbers only when source evidence supports the association.
- Retain unresolved display candidates when evidence is insufficient.

Alignment and proximity may corroborate a relationship but cannot alone establish derivation or system membership.

**Rendering and source fallback**

- Derive the approved student-facing serialization/projection (for example, LaTeX/MathML where specified), with projection status distinct from recognition/structure status.
- Invoke a math typesetting renderer only if required by the approved capability profile; a LaTeX string or syntax validator is not a rendered artifact.
- Compare actual rendered output with source rendering/evidence only when an approved source crop and named renderer are available.
- Preserve unsupported glyphs and image-backed notation.
- Use source-render fallback only where the approved archive profile contains the required source raster/crop.
- Do not let successful serialization or rendering upgrade an ambiguous or unsupported recognition/geometry result.
- If no math renderer is in scope, report rendering as unavailable/not requested; the display-layout and notation-recognition outcomes remain independently valid.

**Full qualification**

Run the declared controlled and adjudicated real-PDF corpus, including positive, negative, ambiguous, malformed and adversarial cases across all applicable owner contexts. Validate archive/reload, canonical B graph, P3 evidence and source reconciliation, deterministic replay, projection/resource bounds and, only where a renderer is approved, renderer comparison and fallback behavior.

Report by family/construct and owner context. An aggregate score alone is insufficient.

### Illustrative example

For the display:

\[
\begin{aligned}
v &= \frac{dx}{dt} \\
a &= \frac{dv}{dt} \\
  &= \frac{d^2x}{dt^2}
\end{aligned}
\]

the output must retain display-region identity, ordered source line identities, each equation/expression candidate, alignment anchors, the evidence-backed continuation/derivation relationship and any equation-label association. Alignment must not cause all lines to be merged into one expression. A right-margin equation number remains a separate source element unless the association is supported.

### End-of-step information and artifacts

- Display-region and line-grouping artifacts.
- Alignment and label-association evidence.
- Continuation, derivation, system, independent-expression and unresolved relationship records.
- Derived renderings and source comparisons.
- Source-render fallback decisions and limitations.
- Full archive/reload and source-reconciliation results.
- Deterministic replay and resource-bound evidence.
- Versioned Stage 4_M capability profile and corpus certification report.

**Exit gate:** Display layout and rendering are qualified within the declared profile; all required accounting, reconciliation and corpus gates pass. The final claim is explicitly limited to the named profile, evidence and corpus.

---

## 9. Cross-cutting invariants across all five steps

These are not a final hardening phase. They apply continuously:

1. **Source identity and provenance:** Every derived token, candidate, structure, composition and rendering remains traceable to the existing P1/P2 evidence and exact nested locator.
2. **Single evidence authority:** Reuse the existing capture archive and P2 source-observation index; do not reopen the PDF or create a second capture stream.
3. **Versioning:** Version lexical vocabularies, conventions, grammar productions, parser behavior, resolver rules and output contracts as applicable.
4. **Ambiguity and abstention:** Preserve alternatives and explicit unsupported, partial, ambiguous and insufficient-evidence outcomes.
5. **Complete accounting:** Account for every declared source atom and terminal analysis unit, including unprocessed units after resource limits.
6. **Determinism and bounded work:** Identical source/profile/rule inputs produce replayable results within explicit resource limits.
7. **Owner boundaries:** Do not invent or change paragraph, list, equation or table-cell ownership as a side effect of notation recognition.
8. **No semantic overclaim:** Do not claim mathematical correctness, equation solving, dimensional validity, chemical balancing or physical interpretation.
9. **One canonical hierarchy:** Intermediate tokens, parse nodes and SLT structures do not leak as separate canonical equations or create a parallel document tree.
10. **Rendering is downstream evidence:** Rendering success does not upgrade recognition, structural confidence or source completeness.

## 10. Dependency and hand-off model

- **M1 foundation → Steps 2 and 3:** Existing source and neutral evidence are consumed as-is, but raw geometry remains useful candidate evidence even where the M1-B 0.5 heuristic is unqualified. That value cannot authorize a classification; it does not invalidate all other source-backed geometric relationships.
- **Step 1 → Step 2:** The full support/evidence/oracle matrix constrains grammar and parser evaluation.
- **Steps 2 and 3 are one joint algorithm:** Step 2 generates grammar and geometric hypotheses in parallel; Step 3 resolves the shared graph and propagates constraints back into both hypothesis sets. The step boundary is an implementation/acceptance boundary, not a one-way inference dependency.
- **Step 3 → Step 4:** Accepted or explicitly unresolved expression structures are composed within existing owners.
- **Stage 4_T → M5 within Step 4:** Accepted table-cell owner boundaries are a prerequisite for table-cell composition qualification.
- **Step 4 → Step 5:** Owner-composed notation is available for display/layout handling and final canonical qualification.
- **Step 5 → Stage 4_M completion:** Certification records the exact capability profile, corpus, known limitations and evidence.

The five steps are sequential at their major delivery/acceptance boundaries, not a claim that grammar must finish before geometry begins. Steps 2 and 3 jointly implement one notation reconstruction algorithm. Work may be parallelized inside the joint stage only where contracts and evidence dependencies are stable; parallelism must not bypass an unresolved gate.

## 11. Completion gates at a glance

| Step | Required demonstration |
|---|---|
| 1 — Capability and oracles | Every required family/construct is inventoried, evidence-contracted and covered by an independent oracle plan. |
| 2 — Recognition | The admitted compositional grammar produces deterministic, bounded parse candidates and preserves alternatives. |
| 3 — Geometry and structure | Accepted structures have source-supported component membership and globally consistent resolution. |
| 4 — Owner composition | Paragraph, list and cell owners preserve exact mixed-content order, provenance and boundaries. |
| 5 — Display, rendering and certification | Display layout/rendering are qualified and the named capability profile passes corpus and reconciliation gates. |

A step is not complete because code exists or a happy-path example passes. Completion requires its artifacts, validation evidence, explicit limitations and exit gate to be recorded.

## 12. Execution discipline and immediate next action

1. Treat the M2-02 scope/evidence blueprint in Part 28 §§14.8–14.15 as complete. Continue M2-03 independent-oracle review, held-out cases and matched adversarial controls; the existing 44-case adjudication packet is not equivalent to independent/held-out qualification.
2. The parser decision is no longer pending: use the selected bounded Earley/SPPF architecture in Part 30. Do not reopen parser selection without new measured evidence that justifies doing so.
3. Close the current integral regression by restoring the intended `Content -> CalculusExpression` wrapper while retaining the full-span calculus derivation and the existing 20,000-step bound. Part 30 §12.7 defines separate assertions for SPPF grammar reachability, Content composition and public materialization.
4. After the correction, run all three focused parser modules: `test_notation_grammar.py`, `test_notation_earley.py` and `test_notation_composition_contract.py`. A passing single integral test is not evidence that the generalized parser is stable.
5. Treat the SPPF and source-addressed root references as the authoritative recognition result. Preserve exact root intervals, token coverage and complete/partial status independently of fully expanded ASTs. Materialized AST alternatives are a bounded derived view; their absence must not be mistaken for absence of a grammar root. Review structural deduplication, root filtering and projection limits separately.
6. Reconcile Part 30's issue tracker against exact test, commit and CI evidence before reporting the parser implementation gate.
7. Do not accept a structure from a grammar root or geometric candidate alone. Require joint structural predicates and global consistency. Do not introduce new owner boundaries during Step 4; consume the established canonical hierarchy and Stage 4_T cell-owner contract. Do not certify Stage 4_M from isolated synthetic examples or aggregate metrics alone.

The existing M1 work remains the evidence foundation; it is not reopened by this roadmap. Any insufficiently qualified prerequisite remains an explicit dependency with abstention behavior. M3 script acceptance remains blocked on the unqualified M1-B measurement.

**Immediate next action:** fix the integral Content-composition regression, run the three focused parser modules, and review forest/public-result materialization. Then continue the separate M2 oracle, held-out, owner-context, P1/P2 provenance, P3/V1 integration and SD-06/SD-07 qualification gates. Do not mark Step 2, Step 3 or Stage 4_M complete until each respective exit gate and current-HEAD evidence passes.

---

## 13. Document authority and change control

This document is a delivery roadmap. If a detailed technical requirement, schema, evidence rule or acceptance criterion is needed, consult the governing Part 24, Part 28 and SD-05–SD-09 documents. This roadmap must not silently override them.

Changes to the five-step responsibility boundaries or Stage 4_M scope require an explicit design decision and corresponding updates to the governing documents. Changes to individual productions, evidence prerequisites, parser/resolver behavior or owner contracts belong in their detailed design/work-package records and must preserve this roadmap's overall responsibility split.

The examples in this document are explanatory illustrations, not independently adjudicated oracle cases or claims of implemented support.


## 14. M2–M3 adjudication status — 2026-12-16

The project owner authorized AI self-adjudication for this phase. The 44-case semantic adjudication packet and JSON ledger are now committed under `docs/chatgpt/validation/`. The adjudicator resolved source-intent expectations where the controlled fixture or TeX source was explicit, used project-owner findings for the original 22 cases, and retained fixture conflicts or missing visual evidence as unresolved rather than guessing.

**Step 2 / M2 disposition:** not complete. The existing V1 candidate builder preserves source tokens and lexical alternatives and detects a narrow line-oriented grammar, but it does not emit recursive parse trees/packed alternatives, execute the full convention profile, or enforce complete token coverage before marking a candidate recognized. The packet identifies a concrete partial-token promotion defect.

**Step 3 / M3 disposition:** not complete. The existing relationship graph and resolver are reusable foundations. Accepted structure kinds remain limited to fractions and script attachments; script measurements remain unqualified, fraction handling is restricted to a narrow single-bar/single-token case, and radicals, delimiters, matrices, vector accents and large-operator structures are not implemented as accepted structures. The stacked-fraction M2-to-M3 hand-off is not yet viable for the standalone controlled case.

The uploaded M1-A source-atom working summary identifies a different repository HEAD (`48cd657cd5ecd50aa61e28be2667e3cad7207e0f`) from this feature branch's reviewed HEAD (`4d56be5354794c76cf7801206e6c2a361519063a`). It is retained as supplemental material and is not treated as branch-bound M2/M3 qualification evidence.

The AI adjudication packet is complete as a decision artifact. It does not grant production acceptance or close Step 2/Step 3. Their remaining implementation and validation work is bounded and enumerated in the packet.


## 15. Owner-authorized M2/M3 corrective implementation — 2026-12-17

The owner directed implementation of M2 complete-token coverage and the M2–M3 stacked-fraction hand-off. The implementation is recorded in Part 28 §17 and committed on `feat/dev_canonical_model_impl_p4`. This is bounded remediation work, not a change to the five-step responsibility boundaries and not an M2/M3 exit-gate waiver.

The current patch preserves partial M2 grammar evidence without calling it recognized, exposes neutral lexical operand candidates, and lets M3 combine independently sourced operands with bar geometry. Competing bars for the same operand pair remain ambiguous. The focused tests were updated but have not yet been executed; no current-HEAD end-to-end or CI pass is claimed. Step 2 and Step 3 remain open.


## 16. Owner-authorized M2 grammar expansion — 2026-12-17

**Historical implementation snapshot:** the parser and CI status in this section describe the precedence-profile implementation before the generalized Earley migration. They are superseded by §17 and Part 30 §12.7; the recorded scope and remaining non-parser qualification gaps remain relevant.

The owner directed a broader implementation pass against SD-05–SD-09 rather than further isolated defect fixes. The bounded precedence-profile parser and shared packed parse DAG, lexical alternatives, source ranges, partial-region accounting, convention profiles, expanded family productions, exactly-one candidate terminal ledger and P3 claim/evidence builder are recorded in Part 28 §18. The implementation is not yet a full generalized Earley/GLR parser. Tests were authored for the grammar and inline-prose subregion behavior but have not been executed in this session; repository CI validation remains pending.

This advances Step 2 implementation, but does not complete it. The parser is not yet a generalized packed-forest implementation; multiple family productions, P3/terminal accounting, owner-context qualification, oracle/held-out coverage and V1 integration remain open. Step 3 still owns candidate-bound graphical structure; SD-08 and SD-09 remain later owner-composition and display-layout work. No completion claim is made for Step 2 or Step 3.

The terminal ledger currently covers every emitted owner-line candidate exactly once. It is not yet a page/facet ledger for unavailable capture or scope exclusions, and the P3 claim builder is a callable specialist artifact rather than an integrated Stage 4_M invocation.


## Parser architecture correction (2026-12-17)

M2's previous Pratt-profile implementation is a prototype, not the generalized parser required by SD-05 §5. The selected target is bounded Earley over lexical alternatives with an SPPF; the design and trade-offs are recorded in [Part 30](30-pipeline-v1-p4-stage-4m-m2-generalized-parser-design.md). The architecture decision is complete. The public `parse_notation_tokens()` entry point has since been migrated to the Earley path. The current integral regression is not evidence that parser selection or entry-point migration remains pending: the full-span calculus derivation exists in the forest, but the expected `Content` wrapper relationship is missing. See Part 30 §12.7. Lark remains a development-only comparison tool; production must enforce chart-work, ambiguity and source-accounting bounds.


## 17. Current delivery and implementation checkpoint — 2026-12-17

**Authority structure**

- **Part 24 and SD-05–SD-09:** governing product scope, domain contracts, evidence requirements and ownership.
- **Part 29 (this document):** five-step delivery roadmap, responsibility boundaries, sequencing and completion gates.
- **Part 28:** M2 work packages, evidence matrix, implementation status and qualification gates.
- **Part 30:** authoritative M2 parser architecture, correctness invariants, implementation and regression tracker.

**Implementation baseline:** branch `feat/dev_canonical_model_impl_p4`, parent commit `52dc8049fcb5bc2e75e6072c2fd7f87aedb74ac7`. The implementation commit following that baseline indexes Earley waiters by expected nonterminal, retains deterministic scheduling and leaves the 20,000-step bound unchanged. The previous focused CI [run `50156490687`](https://github.com/balajit/learning_platform/actions/runs/50156490687) had 82 passed and 1 integral-composition failure; validation of the correction is pending.

**Step 2 / M2:** bounded Earley over a lexical-token lattice with SPPF is the selected parser architecture, and the public `parse_notation_tokens()` path is migrated. The previous integral failure showed the full-span calculus derivation but omitted the Content wrapper; because the failure diagnostic did not report the parser limit fields, it did not prove the wrapper production was unreachable. The implementation now indexes relevant waiters to avoid spending the work budget scanning unrelated chart states. Regression assertions separately verify no limit hit, full-span grammar recognition, the `Content -> CalculusExpression` forest edge and public materialization; see Part 30 §12.8. Parser implementation remains open pending CI.

**Remaining Stage 4_M gates:** M2 independent-oracle review, held-out cases, four owner-context coverage, exact P1/P2 provenance reconciliation, page/facet terminal accounting, P3 stage orchestration and V1 integration/reload remain open. Step 3 remains separately responsible for candidate-bound graphical structures and global resolution, subject to SD-06/SD-07 evidence qualification. Step 4 remains owner composition under the established paragraph/list/table-cell contracts. Step 5 remains display layout, rendering and corpus certification under SD-09.

**Next execution sequence:** run all three focused parser modules against the indexed-waiter change; confirm no work-limit hit and verify forest recognition, Content composition and public materialization separately; reconcile the Part 30 issue tracker against exact CI evidence; then continue the independent-oracle, held-out, owner-context and V1 integration gates. Do not treat focused parser CI as corpus qualification.

**Disposition: PARTIAL.** Step 2, Step 3 and Stage 4_M remain open. No broader completion claim is made.

### 17.1 Parser-work observability checkpoint — 2026-12-17

The M2 Earley implementation now reports aggregate and per-production work counters, while the AST materializer reports separate projection counters. The counters distinguish chart prediction/scanning/completion and SPPF construction from packed-node expansion, derivation enumeration and public AST output/truncation. Existing parser `steps`, work limits, the 64-alternative cap and grammar behavior are unchanged.

The counters are immutable diagnostic output and do not alter the serialized parse-alternative contract. `alternatives_truncated` records observed omitted witnesses rather than claiming to count all derivations hidden beyond a cap. Focused regression tests were added for exact small-grammar counts, duplicate accounting and materialization truncation. CI validation is pending; M2 and Stage 4_M remain partial and unqualified.

### 17.2 Diagnostics CI result and next evidence

Focused CI run [50161343664](https://github.com/balajit/learning_platform/actions/runs/50161343664) reported **86 passed, 1 failed**. The integral-composition regression remains and reports `max_parse_alternatives=64` at 2,197 parser steps; the diagnostics commit has not fixed that defect. The next focused run will print the aggregate parser/materializer counters and the production entries responsible for high work or observed truncation, allowing the limit source to be classified without increasing a bound.

The counter follow-up also ensures `new_state_paths` counts only accepted paths and verifies diagnostics survive a `max_steps` exit. M2 and Stage 4_M remain partial and unqualified.

### 17.3 Materialization-cap evidence

Focused CI run [50161692951](https://github.com/balajit/learning_platform/actions/runs/50161692951) reported **87 passed, 1 failed**. The integral regression remains at `max_parse_alternatives=64` after 2,197 parser steps. Its materialization diagnostics report 151 packed nodes expanded, 1,517 derivation combinations examined, 64 AST alternatives emitted and 8 observed truncation witnesses. This confirms that AST materialization encountered its configured cap; the raw Earley limit source is now retained separately to check whether the parser also reached an independent bound.

The public cap remains unchanged. The counters and raw limit provenance are diagnostic only; M2 and Stage 4_M remain partial and unqualified.

### 17.4 Confirmed limit source

Focused CI run [50162046084](https://github.com/balajit/learning_platform/actions/runs/50162046084) reports **88 passed, 1 failed**. The integral regression is not an Earley engine resource-limit failure: its raw `earley_limit_name` and `earley_limit_value` are both `None`, even though the compatibility-facing result reports `max_parse_alternatives=64` at 2,197 parser steps.

The prior diagnostic run [50161692951](https://github.com/balajit/learning_platform/actions/runs/50161692951) measured 151 packed nodes expanded, 1,517 derivation combinations examined, 64 AST alternatives emitted and 8 truncation witnesses. The remaining failure is therefore in SPPF-to-AST materialization. The next engineering decision must use per-production truncation evidence and the public completeness contract; do not raise the cap without that analysis. M2 and Stage 4_M remain partial and unqualified.


### 17.5 Separate materialization work from the public alternative cap

The integral failure is not an Earley chart limit. The current materializer applies the public `max_alternatives=64` value while expanding every intermediate packed-forest node, before complete root candidates are filtered and deduplicated. This can truncate an intermediate expression and incorrectly report the public `max_parse_alternatives` limit.

The corrective implementation preserves the public 64-alternative cap and adds an independent global bound of 20,000 intermediate derivation combinations. Intermediate expansion remains round-robin across packed productions. If the global work bound is reached with an omitted derivation, the result reports `max_materialization_combinations`; a public `max_parse_alternatives` result is reserved for truncation of completed public alternatives.

The integral regression requires more than 64 intermediate combinations without a limit result. The explicit one-public-alternative regression verifies that the public cap remains effective and independent of intermediate expansion.

**Validation:** focused CI run [50165690088](https://github.com/balajit/learning_platform/actions/runs/50165690088) reported 86 passed, 3 failed. The global intermediate-combination approach still causes a public integral cap result and two chemistry regressions. It is not accepted as the final fix. Per-production diagnostic output is being added before the next algorithm change. M2 and Stage 4_M remain partial and unqualified.

### 17.6 First separated-budget CI result

Focused CI run [50165690088](https://github.com/balajit/learning_platform/actions/runs/50165690088) reported **86 passed, 3 failed**: the integral test still reaches the public 64-alternative cap, and the chemistry phase-marker and full reaction-span tests lose their expected public alternatives. The global 20,000-combination materialization budget is not accepted as a completed fix. The next diagnostic run adds concise per-production materialization summaries to those three failures before selecting a narrower intermediate-expansion policy. No qualification status is upgraded.

### 17.7 Grammar terminal roles and production inventory — 2026-12-17

The M2 grammar work must distinguish observed source glyphs from candidate terminal roles. A reaction arrow may also be a mathematical mapping/relation glyph, but the grammar must not unconditionally create redundant generic relation derivations when a complete chemical-reaction composition is supported. Retain a generic relation alternative only when its own syntax and surrounding structure independently license that interpretation; preserve both when both parses are supported. A vector arrow/accent remains dependent on positional/geometry evidence.

Before expanding grammar coverage, inventory each production by its left/right structure, lexical roles, family/profile, evidence prerequisites, source/owner scope, completeness behavior and observable output. Reconcile equivalent productions; production IDs alone do not justify separate alternatives. Do not merge distinct conventions or evidence-gated interpretations.

The latest run [50166184548](https://github.com/balajit/learning_platform/actions/runs/50166184548) reports **86 passed, 3 failed**. The integral public-alternative cap and two chemistry intermediate-materialization failures remain open. Production-level counts identify substantial generic relation work in the chemistry cases, but the first stage at which each expected chemistry derivation is lost still requires a raw-forest-to-public-result trace. Step 2 remains incomplete; no support or qualification status is upgraded.


### 17.8 SPPF-first result and materialization correction — 2026-12-17

The parser must preserve completed and partial root references directly from the Earley result, with exact source boundaries and token coverage. The packed forest remains authoritative. Fully expanded AST trees are optional, bounded projections for consumers that need them; they must not be the only representation of recognized roots.

The current implementation enumerates Cartesian products of child derivations, includes production IDs in structural signatures, applies the public alternative cap before final root-span filtering, and removes strict token-ID subsets globally. The projected forest record also loses explicit source boundaries. These behaviors can spend work on derivations that are later discarded and can hide roots/partial candidates from the public candidate contract.

The corrected design uses SPPF-first root indexing, packed/structural deduplication, exact interval-based root selection and on-demand AST projection. Production IDs remain provenance; structural equivalence includes node kind, source interval, ordered token IDs, child structure, family/profile and evidence attributes. The candidate artifact must retain root references and forest coverage independently of AST projection, with distinct chart, forest, materialization and public-projection outcomes.

The latest focused run [50166184548](https://github.com/balajit/learning_platform/actions/runs/50166184548) remains **3 failed, 86 passed**. The integral public cap and two chemistry materialization failures are open. Step 2 remains incomplete and unqualified.


The Step 2 result contract separates recognition from projection. A complete packed root with exact source coverage remains a recognition result even when a fully expanded AST is not requested or its projection limit is reached. The candidate artifact must preserve root references, forest nodes and forest-only token coverage; it must not require a non-empty AST tuple to represent a recognized grammar root. Parser/forest and AST-projection limits retain distinct names and values.

## 18. EQB-07 architecture correction — 2026-12-18

This section supersedes the historical Step 2 → Step 3 one-way inference language in earlier delivery snapshots. Steps 2 and 3 are separate implementation/acceptance slices of one joint notation reconstruction algorithm, not separate inference systems. Grammar and geometry hypotheses are generated in parallel and exchange constraints through a shared bounded solver. Geometry may seed a candidate before a complete text parse; grammar may constrain component membership and role assignment. The authoritative current design is Part 24 §4.4 and the revised Steps 2/3 above. Earlier sections describing Step 3 as a candidate-bound downstream geometry pass are historical implementation snapshots, not the target architecture.

The unqualified M1-B 0.5 coordinate-unit heuristic remains unqualified and must not be used as an acceptance oracle. Its lack of qualification does not invalidate all direct source-coordinate relations or prevent geometry from generating candidate attachments. Use raw geometry, valid coordinate transforms, local writing direction and source ordering; abstain only on comparisons that actually depend on an unqualified precision/tolerance.

This architecture correction is design-only. It does not claim the existing V1 parser/resolver or EquationPayload implements joint reconstruction. Code integration, typed artifact persistence, owner composition and end-to-end tests remain open gates.

## 19. Current P0 delivery status — 2026-12-18

**Current branch:** `feat/dev_canonical_model_impl_p4`; HEAD `81815fbcc1a4a20c6d94a33eab4a24a1468b5ee7`.

### P0-1 — Delivery-status reconciliation
- The bounded Earley/SPPF parser is the selected architecture and the public `parse_notation_tokens()` path is migrated.
- Focused CI run [#1811](https://github.com/balajit/learning_platform/actions/runs/50233339871) succeeded on code/test commit `6e8a2a53754acf5485a21bac8f9cfa04e48c045f`; the job log confirms 121 passed across the seven parser, grammar, chemistry and composition test modules.
- This supersedes historical parser-failure statements in §§17.2–17.8 for those tested modules. Those subsections remain historical diagnostic records. The focused job did not execute the 44-case source-oracle/P1/P2 integration, imported-LaTeX capture, joint solver corpus qualification or full Stage 4_M E2E.
- EQB-09 semantic adjudication remains open under the 2026-12-18 owner decision record. Five v1 fixtures are invalid for their declared test purpose; two cases remain unresolved. Do not label fixture rejection as recognizer correctness.
- Steps 1–3 remain open/partial for the independent evidence and joint syntax–geometry gates. Steps 4 and 5 remain downstream and unqualified. The overall Stage 4_M disposition remains **PARTIAL**.

### P0-2 — M2-03 independent qualification

The controlling owner decisions and case-by-case status are in [EQB-04 / EQB-09 Owner Decision Record](../../reviews/eqb-04-eqb-09-owner-decision-proposal-20261218.md). The M2-03 gate is not waived.

| Workstream | Current verified state | Remaining work |
|---|---|---|
| Seven original M0 findings | Owner decisions recorded; five v1 oracles invalid; `mixed_math_table_layout` and `footnote_ambiguous` remain open | Localize mixed-layout failure; obtain precise footnote disposition; create approved v2 corrections with new hashes |
| Chemistry fixture | v1 not accepted; chemistry is a separate domain representation | Obtain exact visual/source correction for `chemistry_formula`; correct sulfate subscript and charge geometry in v2 |
| Six imported-LaTeX cases | CI builds the six-page PDF from the exact TeX source; P1/P2 page-scope capture and locator inventory passed; source-to-character mapping is not inferred | Preserve the PDF/build manifest, qualify the page-scope locators and decide whether finer source-to-glyph correspondence is required |
| Human adjudication | F-01 CSV has 44 rows with blank adjudication fields; AI recommendations are non-authoritative | Review all 44 rendered cases; record evidence, alternatives, limitations, reviewer/date and disposition; independently review disputed cases |
| Source correspondence | Run #1822 generated current-head M0 and equation ledgers; M0 evidence-ledger uniqueness assertion failed at 79 rows / 75 observation IDs; equation suite 12 supported / 10 partial | Inspect and preserve duplicate-selector rows; complete baseline/archive/index comparison; resolve partial/unsupported locators and exact nested paths |
| Canonical owner paths | `canonical_owner_path` is null for all 44 cases | Resolve actual canonical owner type/path and owner-boundary evidence; labels alone are insufficient |
| Matched and held-out coverage | No approved family × production × owner-context × evidence-profile matrix | Add positive/negative/ambiguous/malformed controls and hold out by source document/template |
| Joint E2E | Focused parser unit CI is green; corpus and joint solver path not qualified | Run PDF → P1/P2 → source mapping → lexical/grammar → geometry-seeded parse → joint solver → canonical notation → owner composition → serialize/reload |

**Execution order (current):** preserve v1 and its hashes (done); retain the reproducible CI build/capture of the six imported-LaTeX pages (done at page scope); keep strict current-head source correspondence for the 17 qualified M0 cases (done) and exclude the five owner-invalidated v1 cases until v2; generate the three visual-only v2 candidates (done; visual review pending); obtain exact visual specifications for chemistry_formula and matrix_ambiguous; resolve the intended disposition for footnote_ambiguous and record mixed_math_table_layout as capture/layout smoke with its known P1/P2 gaps; complete independent human adjudication for all 44 cases; qualify canonical owner paths; finalize matched/held-out matrix and add independent held-out source documents; then run joint end-to-end qualification. No recognizer behavior should be tuned against the held-out partition.

**Exit condition:** P0-2 closes only when every admitted case has an independently supported expected disposition, exact current-head source correspondence, an actual canonical owner path for its claimed context, matched and held-out controls, and passing joint end-to-end evidence. Focused parser CI alone is insufficient.
## 20. P0-2 current-head execution findings — 2026-12-18 (updated after run #1825)

Run [#1822](https://github.com/balajit/learning_platform/actions/runs/50236411196) established deterministic CI generation of the six-page imported-LaTeX PDF from the exact committed TeX source. The PDF, 44 generated case PDFs and source locator inventories were uploaded; the imported-LaTeX P1/P2 locator test passed at page scope. No character-level TeX-to-PDF correspondence is inferred.

Run [#1823](https://github.com/balajit/learning_platform/actions/runs/50237868919) preserved the raw 79-row M0 evidence ledger. The four repeated observation references are all in chemistry_formula: distinct selectors match the same three P2 text spans. They are not duplicate P2 source identities. The 17 cases outside the five owner-invalidated v1 fixtures match the expected source-evidence and archive/index identity baselines exactly (52 rows / 52 unique observations).

Run [#1824](https://github.com/balajit/learning_platform/actions/runs/50239433929) passed the parser-focused job (121 passed) and M2-03 source-corpus job (12 passed). It introduced the strict qualification scope: all 22 M0 records remain in the diagnostic ledger, while the five owner-invalidated v1 cases are excluded from strict acceptance until corrected v2 evidence exists. The machine-readable qualification summary is in [artifact 17201895673](https://github.com/balajit/learning_platform/actions/runs/50239433929/artifacts/17201895673).

Run [#1825](https://github.com/balajit/learning_platform/actions/runs/50240340562) passed the same two jobs and generated the three v2 candidate PDFs. The candidate PDFs and current-head source ledgers are in [artifact 17202051370](https://github.com/balajit/learning_platform/actions/runs/50240340562/artifacts/17202051370). The v2 PDFs are visual-only: no v2 P1/P2 source binding or semantic expected outcomes were produced.

The current M0 P1/P2 inventory is 15 supported, 6 partial and 1 unresolved. Strict expected-source correspondence is exact for 17 cases (15 owner-reported working cases plus the two owner-open cases); the five invalid v1 cases are diagnostic-only. The invalid v1 source counts are: fraction_competing_bars 3/5 expected, chemistry_formula 7 unique observations / 11 selector rows versus 1 expected, matrix_ambiguous 4/2 expected, vector_arrow_ambiguous 5/5, and chemistry_charge_script 4/4. The exact details are in the qualification summary.

The 22-case equation locator inventory is 12 supported / 10 partial. The six imported TeX pages are page-scope partial; four generated-equation cases have partial/ambiguous/unsupported bindings. All 44 semantic adjudications remain pending, and all 44 canonical owner paths remain unavailable from the P1 baseline mapper. The F-01 semantic adjudication CSV still has 44 blank adjudication rows: the seven owner issue findings and 15 owner-reported working cases are not case-level semantic gold.

**P0-2 remains OPEN.** The provisional source-group split is recorded in [the held-out matrix note](../../reviews/m2-03-held-out-matrix-candidate-20261218.md) and [44-row CSV](../../reviews/m2-03-held-out-matrix-candidate-20261218.csv): 22 M0 development candidates, 16 generated-equation validation candidates, and the six-page imported TeX document as one held-out candidate. It is not yet a family×production×owner-context qualification matrix. Three v2 fixture candidates are generated for visual review; chemistry_formula and matrix_ambiguous still need exact visual specifications. footnote_ambiguous still needs its intended interpretation recorded; mixed_math_table_layout remains capture/layout smoke with localized P1/P2 gaps. Remaining work is v2 source-binding qualification, independent human adjudication of all 44 cases, canonical owner-path qualification, matched controls and additional independent held-out source documents.

## 21. V2 candidate fixture status

The separate [M0 v2 candidate suite](../../testdata/m2-03-v2-candidate/controlled_suite_v2_candidate.json) is generated by CI in run #1825 into the source-correlation artifact for visual review; the three PDFs are available in artifact 17202051370. It contains only three proposed corrections: competing fraction bars, a small three-line vector accent above v, and individually source-addressable charge glyphs for Fe3+ + SO4^2-. It does not replace v1, supply approved expected outcomes, or enter strict source qualification. The chemistry-formula and matrix-enclosure corrections remain blocked on precise owner visual specifications. The two open cases remain open as described in the owner decision record.


## 22. P0-2 execution update — current-head run #1840 (2026-12-18)

**Branch HEAD tested:** `1906bc17ea6af862eb14014b6df4a69eb0371c2c`.  
**CI:** [run #1840](https://github.com/balajit/learning_platform/actions/runs/50313823063).  
**Disposition:** parser-focused job passed; M2-03 source-corpus/P1/P2 job failed **1 test (13 passed, 1 failed)**. The generated artifacts are retained in [artifact 17235505372](https://github.com/balajit/learning_platform/actions/runs/50313823063/artifacts/17235505372).

### What this run establishes

- The CI LaTeX toolchain installed successfully and the six-page imported-equation corpus was generated.
- The v1, imported-equation and v2 candidate PDFs were generated deterministically.
- The algebra v2 PDF has SHA-256 `a16b865453ef3538a8835258bab64eeada2c8bba968d65f77660a52205234890`; its source-derived geometry assertion passed.
- Three corrected v2 cases bind completely to P1/P2: `fraction_competing_bars` (4/4 observed), `vector_arrow_ambiguous` (5/5), and `chemistry_charge_script` (4/4).
- The algebra v2 case is only partial: two source elements are observed and two are ambiguous. Both superscript source elements have generator text `2`; multiple P2 spans have the same complete text. The binder reports ambiguity for `v_power` and `u_power`. The failure is in exact source-element-to-observation correspondence, not in PDF rendering or the superscript geometry assertion.
- The failing assertion is the v2 candidate test's all-cases-supported expectation. Do not suppress the ambiguity, select a matching span by order alone, or upgrade the case to supported.

### Updated remaining-work ledger

| Priority | Work remaining | Required evidence / exit condition |
|---|---|---|
| P0-2a | Resolve repeated-glyph source binding for algebra v2 | Inspect source-element and P2 geometry/address contract; implement deterministic disambiguation only where supported; preserve unresolved ambiguity otherwise; test repeated identical glyphs and rerun v2 P1/P2 test. |
| P0-2b | Qualify mixed-layout source correspondence | Resolve exact provider primitive/bounds/frame for overlap-box, circle and connector; define image positional binding; resolve intentional-overflow complete-string mismatch. Keep the fixture as capture/layout smoke; do not request another visual review. |
| P0-2c | Qualify chemistry formula source correspondence | Address repeated selector matches for script digits and unbound inline text; require exact P1/P2 source identity, not duplicate selector rows. Chemistry semantic adjudication remains separate. |
| P0-2d | Resolve footnote structural ambiguity | Preserve raised marker and prose; do not infer attachment to the numeral in the equation. Record a supported attachment only if source/owner evidence distinguishes it; otherwise keep unresolved. No additional visual review. |
| P0-2e | Complete independent semantic dispositions | The 44-case source oracle still has no independent semantic gold. AI recommendations and the owner's fixture/operational findings do not substitute for case-level expected outcomes. Record alternatives, evidence, limitations and disposition for every admitted case. |
| P0-2f | Establish canonical owner paths | Replace unavailable/null owner paths with actual canonical owner type/path and boundary evidence for every claimed context; labels alone are insufficient. |
| P0-2g | Complete matched/held-out qualification | Build family × production × owner-context × evidence-profile matrix; add positive, negative, ambiguous and malformed controls; hold out by independent source document/template. |
| P0-2h | Run joint reconstruction and downstream E2E | Qualify PDF → P1/P2 → source mapping → lexical/grammar + geometry hypotheses → bounded joint solver → canonical notation → owner composition → serialize/reload. Steps 4/5 remain downstream and unqualified. |

### Execution order

1. Fix and test the repeated-glyph source-binding defect without weakening ambiguity handling.
2. Re-run current-head source correspondence and update the machine-readable qualification summary from the new artifact.
3. Close remaining P1/P2 correspondence gaps for mixed-layout and chemistry-formula cases; preserve partial/unresolved states where evidence is insufficient.
4. Complete independent semantic dispositions and actual canonical owner paths.
5. Freeze the matched/held-out matrix and add independent held-out documents/templates.
6. Run joint M2/M3 and owner-composition end-to-end qualification; then proceed to downstream M4/M5 and M6 gates.

The fixture visual audit is closed as recorded in [the visual audit record](../../reviews/m2-03-fixture-visual-audit-20261218.md). Do not reopen visual review or ask the owner to repeat it. **P0-2 remains OPEN; Stage 4_M remains PARTIAL.**

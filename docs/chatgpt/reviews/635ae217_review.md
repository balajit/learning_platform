Root-Cause Report — Three Remaining P4-M2 Parser Failures
Repository: balajit/learning_platform
Branch: feat/dev_canonical_model_impl_p4
HEAD and origin: 635ae21733cb4739daa93d9bb7af47cd5fe70847
CI: Run 50113221311, workflow “M2 Parser Focused CI,” failed on the same HEAD. Its focused command reported 80 passed, 3 failed, 1 warning.
Changes made: None. This was a read-only investigation; no source, tests, tracker, or other files were modified.
Executive findings
Failure	Root cause	Confidence
P4-M2-07 integral application	The expected derivation exists in the grammar but the public Earley parse exhausts its 20,000-step budget before completing it. Overlapping calculus-as-primary, integral, and incomplete-body paths create excessive derivations.	High for the work-limit failure; medium for the dominant grammar contributor
P4-M2-11 atom-count evidence	The parser emits an unpositioned formula-composition candidate with the required SD06 prerequisite. The test expects the wrong production ID (formula_composition.v1 instead of formula_composition.unpositioned.v1).	High
P4-M2-12 reaction composition	The grammar has no candidate production for a terminal unpositioned atom-count digit. Therefore H2 and O2 cannot become complete ChemicalFormula candidates; no complete ReactionSide reaches the reaction-arrow production.	High
These are not one shared materialization defect. P4-M2-07 is a bounded-work/grammar-ambiguity issue; P4-M2-11 is a test-contract mismatch; P4-M2-12 is a grammar completeness gap. The latest CI run confirms the three reported failures. The previous tracker’s broader diagnosis should be narrowed accordingly.
1. Repository and CI evidence
I verified the branch and origin ref at 635ae21733cb4739daa93d9bb7af47cd5fe70847. The current test run is:
uv run pytest \
  tests/unit/pipeline/v1/specialists/test_notation_grammar.py \
  tests/unit/pipeline/v1/specialists/test_notation_earley.py \
  tests/unit/pipeline/v1/specialists/test_notation_composition_contract.py \
  -q --durations=15
CI reports 3 failed, 80 passed, 1 warning in 6.16s. The exact failing assertions are:
- tests/unit/pipeline/v1/specialists/test_notation_grammar.py:731: no public production ID starts with sd05.calculus.integral_application.
- tests/unit/pipeline/v1/specialists/test_notation_grammar.py:856: no public production ID equals/includes sd05.chemistry.formula_composition.v1.
- tests/unit/pipeline/v1/specialists/test_notation_grammar.py:870: no public production ID includes sd05.chemistry.reaction_arrow.v1.
I reproduced the three failures locally with the same test node IDs: 3 failed, 1 warning. An adjacent reaction test, test_chemical_reaction_composes_coefficients_atom_counts_and_phase_markers, passed locally (1 passed, 1 warning). A local diagnostic of the P4-M2-11 input showed the candidate and prerequisite described below.
2. P4-M2-07 — Integral application
Observed failure
The test supplies ∫ _ 0 ^ 1 sin ( x ^ 2 ) dx and asserts at test_notation_grammar.py:731 that a public alternative contains a production beginning sd05.calculus.integral_application.
CI’s raw forest diagnostic contains incomplete-body and partial-span productions, but no complete integral-application production in the result. The public parser returns limit_exceeded=True, limit_name="max_production_steps", steps=20001, and leaves dx unconsumed.
Parsing trace
The intended production is present:
- notation_earley.py:39: Content -> @integral @lower_marker Expression @upper_marker Expression DifferentialTerm
- notation_earley.py:108: equivalent application under CalculusExpression
- notation_earley.py:152: DifferentialTerm -> Expression DifferentialAtom
- notation_earley.py:151: DifferentialAtom -> @differential
The test input can form lower bound 0, upper bound 1, body sin(x²), and dx. This is not a missing production.
A read-only low-level parser diagnostic using the exact test lexical alternatives found:
- At the configured 20,000-step budget, single-start and all-start runs both hit the limit at 20,001 and do not produce the full-span Content root.
- At a diagnostic 40,000-step budget, both runs complete at 23,059 steps and the raw forest contains sd05.calculus.integral_application.content.v1.
- Public materialization at that diagnostic budget exposes integral alternatives but then reports max_parse_alternatives at the configured 64-alternative cap.
The single-start result matches the all-start result, so the tracker’s multi-start scheduling hypothesis is not supported as the cause for this fixture.
Root cause
The public lexical lattice creates multiple alternatives per token: for example, ∫ is both an integral and large-operator candidate, ^ has power/upper-bound interpretations, number candidates include number/coefficient/isotope interpretations, and dx has differential/identifier interpretations. The grammar then combines overlapping paths through:
- Primary -> CalculusExpression (notation_earley.py:83)
- direct and CalculusExpression integral-application productions (:39, :108)
- CalculusExpression -> ... incomplete_body (:110)
- generic integral/large-operator primary and application paths (:142–144, :177, :181–182)
These paths preserve useful ambiguity, but on this public token lattice they create enough overlapping derivations to exhaust the configured work budget before the complete root is reached. The materializer is a secondary constraint, as shown by the 40,000-step diagnostic; it is not the first point where the expected derivation disappears.
A controlled in-memory ablation removing Primary -> CalculusExpression reduced this fixture to 19,910 steps and produced the expected full-span root under 20,000. This is diagnostic evidence that the wrapper path contributes materially; removing it globally would risk losing legitimate nested calculus expressions and is not the recommended fix by itself.
Why previous fixes did not resolve it
P4-M2-13 removed a zero-width differential cycle, and the direct Earley test test_earley_integral_context_accepts_composed_function_differential_body passes. That test starts at CalculusExpression with one lexical kind per token; it does not exercise the public adapter’s broader lexical alternatives and Content start. The public test still exceeds the work limit. The earlier multi-start scheduling correction also does not address this input: a single start still reaches the same limit.
Minimal proposed correction
Factor or constrain the overlapping integral paths so the same complete application is not redundantly explored through direct Content, CalculusExpression-as-Primary, and incomplete-body routes. Keep explicit incomplete-integral outcomes, nested calculus composition, SD06/SD07 prerequisites, and the 20,000-step/64-alternative limits. Do not simply remove calculus-as-primary support or raise limits.
Regression tests and risks
Keep test_integral_application_composes_bounds_body_and_differential and test_earley_integral_context_accepts_composed_function_differential_body. Strengthen the public-path assertion to require a complete full-token-span result, no unconsumed tokens, no limit exceeded, and the operator-limit prerequisite; retain separate incomplete-body and nested-calculus cases.
Risk: Over-aggressive pruning or removal of Primary -> CalculusExpression could break legitimate nested integrals, differentials, or calculus expressions inside functions.
Confidence: High that max_production_steps is the immediate failure; medium that the noted overlapping paths are the complete optimization target. Per-production chart profiling is still warranted before selecting a specific grammar edit.
3. P4-M2-11 — Unpositioned formula digits
Observed failure
The test supplies H, unpositioned number 2, O. Its first assertion at test_notation_grammar.py:856 expects sd05.chemistry.formula_composition.v1. That assertion fails; the subsequent prerequisite assertion is not reached.
Parsing trace
Current grammar has distinct productions:
- notation_earley.py:101: sd05.chemistry.formula_composition.v1 composes ChemicalFormula @chemical_element_adjacent.
- notation_earley.py:150: sd05.chemistry.formula_composition.unpositioned.v1 composes ChemicalFormula @number ChemicalFormula and carries structural_prerequisite=sd06.chemical_atom_count_attachment.
The local public result contains a chemical_formula_composition_candidate with production ID sd05.chemistry.formula_composition.unpositioned.v1 and the SD06 prerequisite. The test’s digit has no script-position evidence IDs and its measurement status is unavailable.
Root cause
The failure is an assertion/production-ID mismatch, not lost composition or lost evidence annotation. The unpositioned case is deliberately represented by the more specific .unpositioned.v1 production, not the generic adjacent-element production expected by the test. The candidate remains explicitly evidence-gated; the parser does not produce a verified atom-count attachment from adjacency alone.
Why previous fixes did not resolve it
The production catalogue and test contract are out of sync. The candidate’s prerequisite survives public materialization, but the test stops at its first assertion because it checks the obsolete/generic production ID.
Minimal proposed correction
Update the test to assert sd05.chemistry.formula_composition.unpositioned.v1 and verify the candidate carries sd06.chemical_atom_count_attachment. Add an explicit negative assertion that, without SD06 evidence, no accepted chemical_atom_count_candidate or semantically resolved atom-count role is emitted. Keep the current invariant; do not make the generic production appear merely to satisfy the stale assertion.
Regression tests and risks
Preserve the existing evidence-gated tests, add a paired input with explicit SD06 atom-count evidence, and assert the distinct outcomes with and without evidence.
Risk: Treating the candidate as accepted chemistry rather than a gated syntax hypothesis would violate the required invariant.
Confidence: High.
4. P4-M2-12 — Reaction-side composition
Observed failure
The test supplies 2 H 2 + O 2 -> 2 H 2 O as unpositioned number tokens and asserts at test_notation_grammar.py:870 that a public alternative contains sd05.chemistry.reaction_arrow.v1. It does not.
Parsing trace
The arrow is lexically present: _sd05_terminal_kinds() maps -> to both reaction_arrow and generic relation (notation_grammar.py:130–139, 180–181). The grammar includes:
- ReactionSide -> ChemicalFormula (notation_earley.py:103)
- ReactionSide -> ReactionSide @additive ChemicalFormula (:104)
- ChemicalReaction -> ReactionSide @reaction_arrow ReactionSide (:105)
The raw forest contains no ChemicalReaction node and no ReactionSide spanning the complete reactant side. It does contain a generic full-span Relation over the arrow. The formula forest contains element/coefficient candidates and a right-side H2O candidate with the SD06 prerequisite, but no complete H2 or O2 formula candidate ending at the plus/arrow boundaries.
Root cause
The existing unpositioned-number production only permits a number between chemical formula candidates:
ChemicalFormula -> ChemicalFormula @number ChemicalFormula (notation_earley.py:150).
That represents an interior count in a string such as H2O as a gated candidate, but it cannot represent terminal suffixes H2 or O2. As a result, ChemicalFormula candidates for those reactants are missing, so ReactionSide and then ChemicalReaction never complete. The failure occurs in grammar composition before materialization; it is not an arrow-tokenization defect.
This is distinct from the passing P4-M2-10 test, which supplies script_character_candidate subscripts. That test does not cover unpositioned numeric suffixes.
Why previous fixes did not resolve it
The reaction production and arrow classification exist, and positioned script-count cases pass. The current unpositioned rule covers only an interior number with a following formula symbol; it does not cover a terminal atom-count candidate on the reactant/product side.
Minimal proposed correction
Add a distinct terminal unpositioned atom-count candidate path for ChemicalFormula @number, carrying sd06.chemical_atom_count_attachment as an explicit unresolved prerequisite. This would let species and reaction-side candidates compose across the arrow while keeping the digit’s atom-count interpretation unaccepted until evidence is supplied. Do not remove the gate, infer chemistry correctness, or balance the reaction.
Regression tests and risks
Keep P4-M2-10’s positioned-script reaction case. Add paired cases for H2/O2 with absent and present SD06 evidence; assert that the absent-evidence reaction alternative remains explicitly gated, covers all source tokens, and does not claim an accepted count or chemically valid reaction. Assert the reaction arrow and both side candidates survive public materialization.
Risk: A general ChemicalFormula @number rule could confuse stoichiometric coefficients, isotope prefixes, and atom counts. Keep those as separate lexical/grammar alternatives and require evidence for the atom-count role.
Confidence: High for the missing terminal-count composition path; the exact candidate/result contract with unresolved SD06 evidence needs owner/design confirmation.
Cross-cutting findings
The three failures are not one materializer defect:
- P4-M2-07: a complete grammar derivation exists, but public parsing exceeds the chart-work budget before producing it; at higher diagnostic work it reaches the root and then hits the alternative cap.
- P4-M2-11: raw and public outputs already contain the intended evidence-gated unpositioned candidate; the test asserts the wrong production ID.
- P4-M2-12: the raw forest lacks the terminal-count species and reaction-side nodes, so materialization cannot expose a reaction alternative.
The SPPF/materialization layer remains a cross-cutting risk: materialize_sd05_earley_result() expands bounded Cartesian combinations and performs strict token-subset filtering (notation_grammar.py:552–675, 685–799). But current evidence does not make it the primary cause of P4-M2-11 or P4-M2-12, and P4-M2-07’s expected production appears in both raw and public results when the work budget is diagnostically raised.
Design tracker discrepancy and recommended updates
The tracker in docs/chatgpt/designs/canonical-document-assessment/30-pipeline-v1-p4-stage-4m-m2-generalized-parser-design.md is stale relative to run 50113221311:
1. §12.6 still reports run 50110827964 as the latest result (5 failed, 77 passed). Update the evidence snapshot to run 50113221311 (3 failed, 80 passed) and HEAD 635ae21733cb4739daa93d9bb7af47cd5fe70847.
2. §12.1 marks P4-M2-05 and P4-M2-10 open. Their focused tests were collected, passed in the same CI run, and appear in the run’s passed-test timing output. Update those rows to resolved with run evidence if the tracker’s issue scope is the named public-path regression; do not broaden that resolution beyond those tests.
3. Keep P4-M2-07 open, but replace the multi-start-scheduling hypothesis in §12.6/line 492 for this fixture: one start and all starts both exhaust at 20,000; the full root appears at 23,059 diagnostic steps. Record the grammar-overlap/work-budget finding and the measured ablation as investigation evidence, not as a fix.
4. Keep P4-M2-11 open until the test assertion is corrected and CI passes. Revise its hypothesis from “annotation lost before materialization” to the stale production-ID assertion; retain the explicit SD06 gate.
5. Keep P4-M2-12 open and refine its hypothesis to the absent terminal unpositioned-count candidate that prevents full ChemicalFormula/ReactionSide spans. The arrow lexical edge and reaction production are present.
6. Do not mark any of these three remaining failures resolved until the corrected public-path regressions pass in CI with the 20,000-step and 64-alternative limits unchanged.
No tracker or source changes were made in this investigation.
Recommended implementation order
1. P4-M2-11 test-contract correction: smallest and lowest risk. Assert the current versioned unpositioned production and its gate; strengthen the invariant assertion. This does not claim parser behavior is semantically qualified.
2. P4-M2-12 terminal count candidate: add the narrow, evidence-gated terminal suffix candidate and test its propagation through formula, reaction side, and reaction arrow.
3. P4-M2-07 ambiguity reduction: use the measured chart/production evidence to factor overlapping integral paths and constrain incomplete-body reuse while retaining nested calculus alternatives. Do not simply remove calculus-as-primary globally.
This order isolates the test mismatch, then fixes the bounded chemistry grammar seam, then addresses the calculus derivation explosion and its broader regression risk.
Validation plan
For each change, separately and then together:
- Run the three focused parser modules: test_notation_grammar.py, test_notation_earley.py, and test_notation_composition_contract.py.
- For P4-M2-11, assert the candidate production is sd05.chemistry.formula_composition.unpositioned.v1, its SD06 prerequisite survives in the public alternative, and no accepted atom-count role appears without evidence.
- For P4-M2-12, assert full token coverage and both reactant/product ReactionSide candidates across the arrow; test no evidence (gated/unresolved) and explicit SD06 evidence (permitted candidate), without balancing or validation.
- For P4-M2-07, assert the complete integral production, lower/upper bounds, function body, and differential survive into public alternatives; assert no limit_exceeded, no unconsumed tokens, and chart steps remain ≤20,000. Retain the direct Earley calculus test, incomplete-body case, function/differential alternatives, and nested calculus cases.
- Assert raw SPPF alternatives and public materialized alternatives at the relevant boundary. Do not only test the presence of a grammar production.
- Run the exact M2 Parser Focused CI workflow. Update tracker status only from the associated passing CI evidence.
Final status
The requested investigation is complete; implementation is not authorized by this task and no source, tests, or tracker were changed. The latest verified evidence is 80 passed, 3 failed at 635ae21733cb4739daa93d9bb7af47cd5fe70847. P4-M2-07 and P4-M2-12 are confirmed parser grammar/work-budget defects; P4-M2-11 is currently a test-contract mismatch with the evidence-gated candidate present. Await approval before implementation.

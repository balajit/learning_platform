# Implementation Requirements — Scientific Equation Handling

**Target branch:** `feat/math-equation-handling`  
**Status:** REQUIREMENTS BASELINE — implementation not yet authorized.  
**Related review:** `docs/chatgpt/reviews/equation-handling-adversarial-review-20261130.md`  
**Related design:** `docs/chatgpt/designs/scientific-equation-handling-design-20261130.md`

## 1. Agent mission

Perform a source-first implementation design and gap closure for equation handling across mathematics, physics, chemistry, and solved problems. Treat the current `math_helper.py` / `math_reconstruction.py` subsystem as an existing foundation. Do not replace it or broaden scope without evidence.

First produce an implementation inventory and detailed phased plan. Do not modify production code until the owner approves a specific phase.

## 2. Mandatory repository preflight

- Confirm branch is `feat/math-equation-handling`; record exact HEAD, base commit, clean/dirty state, and ancestry.
- The branch was observed at `25afaaf08c7d7101c750af591b6b045ae55ba023`, identical to the Gate F documentation closure at review time. Recheck; do not assume it remains unchanged.
- Read `AGENTS.md`, architecture docs, existing math/table designs, review, and ledger.
- Trace the complete production path from native capture through canonical persistence, serialization/API, UI, and enrichment.
- Inventory all consumers of `Equation`, `latex`, `mathml`, `math_reconstruction`, and equation metadata.
- No branch reset, rebase, force push, destructive operation, or unrelated cleanup.

## 3. Required audit matrix

For each finding, provide exact file/function, current behavior, evidence, severity, proposed change, tests, compatibility impact, and residual risk.

### A. Admission and routing
- Inventory every display/inline/table/mixed equation classifier.
- Ensure supported forward, reverse, reversible/equilibrium, and specialized reaction arrows are consistently recognized across display admission, token splitting, parser, and renderer.
- Ensure formula values such as H2O, NaCl, Ca(OH)2 are not automatically promoted to display equations.
- Ensure reaction expressions such as `2H₂ + O₂ → 2H₂O` and `N₂ + 3H₂ ⇌ 2NH₃` are routed as equations when layout/context supports it.
- Ensure prose containing inline equations is preserved as ordered mixed runs.

### B. Symbol and token model
- Build one authoritative versioned symbol registry used by all pipeline consumers.
- Support multi-codepoint arrows, combining marks, Greek letters, Unicode subscripts/superscripts, vector notation, units, charge signs, phase labels, and reaction conditions as explicit capability entries.
- Preserve original text, normalized value, bbox, baseline/script role, font, provenance, transformation IDs, and source refs.
- Distinguish coefficient, formula subscript, isotope/charge superscript, arithmetic operator, reaction separator, relation, unit, and punctuation when evidence supports it.
- Unknown or ambiguous symbols must be preserved and diagnosed; never silently dropped or guessed.

### C. Mathematics and physics
- Inventory parser support for fractions, scripts, roots, vectors, bars, matrices, systems, cases, multiline alignment, integrals, sums, products, limits, derivatives, partial derivatives, gradients, tensors, units, uncertainty, and equation numbering.
- Identify constructs currently rendered as generic atoms or unsupported.
- Add tests for precedence, associativity, nested expressions, missing glyphs, malformed scripts, and source order.
- Separate dimensional/physical validation from extraction and reconstruction.

### D. Chemistry
- Define grammar for element symbols (case-sensitive), nested groups, multipliers, stoichiometric coefficients, isotope notation, ionic charge, polyatomic ions, phases, hydrates/adducts, reaction arrows, catalysts/conditions, and participant sides.
- Do not confuse coefficient with subscript or ionic charge with arithmetic addition.
- Support forward and reversible reactions plus explicitly supported reaction-arrow variants.
- Add optional atom-count and charge-balance validation as separate versioned results.
- Never auto-balance, infer coefficients, or rewrite the source equation.
- Define mixed prose/reaction and table-cell reaction ownership.

### E. Solved problems
- Define ordered source-backed problem steps linking prompt, prose, equations, substitutions, intermediate results, final answer, variables, and units.
- Preserve missing/ambiguous links as unresolved.
- Do not autonomously solve, correct, or infer unstated steps.
- Validate ordering, source lineage, and archive/reload. Mathematical correctness checks must be separate and explicitly scoped.

### F. Canonical model and downstream contract
- Trace `Equation` through Pydantic models, DB persistence, serializers, API schemas, search/indexing, UI, and enrichers.
- Keep current LaTeX consumers compatible during additive introduction of typed expression structures.
- Define schema/registry versioning, deterministic serialization, and migration/rollback strategy.
- Ensure enrichment adds annotations/links and does not mutate source expression.
- Determine MathML generation/validation requirements; do not claim MathML support merely because a field exists.

### G. Rendering, accessibility, and security
- Validate LaTeX output with the actual supported renderer and an allowlisted command set.
- Define MathML parity and accessibility requirements.
- Bound input bytes, tokens, tree depth, node count, matrix dimensions, nesting, and render work.
- Prevent untrusted TeX macro execution and pathological payloads.
- Preserve raw/source text whenever rendering is unavailable or invalid.

### H. Completeness and provenance
- Every source token must have exactly one accounted disposition: represented, duplicate with evidence, decoration/marker with evidence, unsupported, or unresolved.
- Every expression node must retain source refs and geometry where observed.
- A nonempty LaTeX string is not proof of reconstruction success.
- Archive/reload must preserve the exact status, source refs, token ownership, transformation IDs, schema version, and derived renderer versions.
- Do not make OCR a prerequisite for native PDF completion; any raster/OCR equation support is a separately gated downstream capability.

## 4. Required test corpus

Create source-licensed or synthetic fixtures with explicit expected outputs and provenance. At minimum:

**Mathematics:** arithmetic precedence, algebra, fractions, radicals, exponents, subscripts, inequalities, systems, matrices, piecewise cases, calculus, vectors, multiline derivations, inline prose math.

**Physics:** kinematics, Newtonian mechanics, energy/momentum, circuits, waves, optics, thermodynamics, electromagnetism, units, dimensional expressions, vector notation, uncertainty, scientific notation.

**Chemistry:** molecular formulas; nested/polyatomic groups; ionic formulas/charges; isotopes; phases; hydrates; forward reactions; reversible/equilibrium reactions; catalysts/conditions over arrows; coefficients versus subscripts; balancing and charge validation; reactions in tables and mixed prose.

**Solved problems:** fully worked, partially worked, missing steps, multiple valid paths, unit conversions, substitutions, final answers, reordered/clipped lines, ambiguous equation-to-prose associations.

**Adversarial PDF cases:** split spans, ligatures, symbol fonts, PUA/C0 mappings, low-resolution raster equations, clipped glyphs, rotated text, overlapping ink, duplicate text layers, malformed fonts, table boundaries, multi-column reading order.

## 5. Test levels and acceptance

- Unit tests for symbol registry, tokenizer, grammar, domain interpretation, accounting, status precedence, serialization, and validators.
- Production-path tests from capture/segment/detect/resolve/verify/emit.
- Canonical persistence and archive/reload round trips.
- API/schema compatibility and UI consumer tests.
- Failure injection for unsupported symbols, missing operands, invalid geometry, renderer rejection, depth/node/token limits, and partial capture.
- Golden visual/render tests must use independently verified source truth; existing render pins are behavior locks, not ground truth.
- No test may pass solely because a nonempty LaTeX string was emitted.
- Report test populations and commands precisely; do not invent results or claim unexecuted qualification.

## 6. Required deliverables before implementation authorization

1. Source call-graph and consumer inventory.
2. Finding-to-code-to-test traceability matrix.
3. Versioned domain-neutral schema proposal.
4. Symbol registry proposal and support matrix.
5. Chemistry grammar and worked-problem graph proposal.
6. Phased implementation plan with dependencies and explicit non-goals.
7. Test/fixture matrix and baseline commands.
8. Compatibility, persistence, migration, rollback, security, and resource plan.
9. Updated design/review/requirements documents under `docs/chatgpt/`.
10. Recommendation ledger and ideas ledger entries with statuses clearly marked PLANNED until implemented and verified.

## 6.1 M0 completion record

M0 inventory and planning artifacts:

- `docs/chatgpt/reviews/equation-handling-m0-source-inventory-20261130.md`
- `docs/chatgpt/implementation/scientific-equation-handling-implementation-plan-20261130.md`

M0 confirmed the native call graph, canonical/downstream consumers, EQ-001–EQ-007 source dispositions, domain-neutral contract requirements, chemistry/physics/solved-problem proposals, and test/fixture gaps. No production implementation or test execution was performed. M1 remains separately unauthorized.

## 7. Prohibited shortcuts

- No regex-only chemical parser.
- No generic LaTeX string as the sole canonical representation.
- No silent unknown-glyph deletion or fallback-as-success.
- No auto-balancing, auto-solving, source correction, fabricated units, or invented intermediate steps.
- No cross-cell/row/table equation merging to force a parse.
- No OCR dependency added to native PDF completion.
- No production edits or test runs before the owner authorizes a bounded implementation phase.

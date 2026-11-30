# Equation Handling — Adversarial Code Review

**Date:** 2026-11-30  
**Repository:** `balajit/learning_platform`  
**Review branch:** `feat/math-equation-handling`  
**Reviewed HEAD:** `25afaaf08c7d7101c750af591b6b045ae55ba023`  
**Scope:** Native PDF extraction, equation detection/reconstruction, canonical emission, and downstream equation association.  
**Disposition:** SUBSTANTIVE FOUNDATION; NOT READY TO CLAIM GENERAL SCIENTIFIC-EQUATION SUPPORT.

## 1. Executive assessment

The repository already contains a nontrivial generic mathematical reconstruction implementation. It is not starting from zero. The pipeline has geometry-aware tokenization, a shared symbol registry, a precedence tree, fractions/scripts/radicals/matrices/systems/bounded operators, deterministic serialization, source references, token ownership, explicit unresolved statuses, and end-to-end physics/worked-problem fixtures.

However, the existing implementation is primarily a **generic mathematical typesetting parser**. It is not yet a domain-aware equation system for mathematics, physics, chemistry, and solved problems. In particular, chemical reaction notation is not modeled as a distinct semantic domain; reaction-arrow coverage and equation admission are incomplete; chemical balancing and charge conservation are not represented; and worked-problem correctness is not verified.

The review branch currently points to the Gate F closure commit. No equation-feature implementation commits are present at the reviewed HEAD.

## 2. Evidence-backed findings

### EQ-001 — Chemical reaction arrows are not comprehensively recognized at the display-equation boundary
**Severity:** HIGH  
**Affected files:** `src/learning_platform/pipeline/document/markers.py`; `src/learning_platform/pipeline/document/math_helper.py`

`DISPLAY_REL_OPS` contains `= ≠ ≤ ≥ → < > ≈ ∝ ≡`. It does not contain common chemical reaction relations such as `⇌`, `↔`, `⇄`, `⟶`, or `⇋`. `has_equation_mark()` and `is_display_math_line()` use this set to identify relation-bearing display math. The math tokenizer's relation split set is also narrower than the scientific arrow vocabulary.

**Impact:** Reversible/equilibrium reactions and reactions represented with other arrow glyphs can remain prose/text or be fragmented rather than emitted as equations. This is a routing defect before parsing, not merely a renderer limitation.

**Required:** Define a shared, explicit relation/symbol registry consumed by display admission, token splitting, token classification, parsing, and rendering. Add fixtures for each supported reaction-arrow family. Unknown arrows must produce an explicit unsupported/unresolved outcome, never silent omission.

### EQ-002 — Chemical formula semantics are not represented
**Severity:** HIGH  
**Affected files:** `src/learning_platform/pipeline/document/math_helper.py`; `src/learning_platform/pipeline/document/models.py`; `src/learning_platform/models/document.py`; `src/learning_platform/pipeline/document/emit.py`

The token model classifies alphanumeric text as generic operands. The parser interprets superscripts/subscripts as generic script nodes and plus/minus as arithmetic operators. The canonical `Equation` model stores LaTeX, optional MathML, label, block flag, and untyped metadata; there is no typed chemical formula/reaction representation for element symbols, stoichiometric coefficients, ionic charges, phase labels, reaction conditions, or conservation quantities.

The table-cell path explicitly documents chemical formulas as text in `emit.py` (the cell classifier's non-equation branch). This may be correct for isolated formula values, but it does not provide a coherent policy for reaction equations embedded in tables or worksheets.

**Impact:** A visually plausible LaTeX string can conceal semantic ambiguity: e.g. coefficient versus subscript, ionic charge versus arithmetic sign, phase label versus variable, or catalyst/condition over the arrow. Generic rendering is not proof of chemically correct interpretation.

**Required:** Add a typed chemical-domain layer (formula, element/count, charge, phase, coefficient, reaction arrow, conditions/catalyst, participant side) while preserving the source-faithful generic expression and provenance. Do not infer chemical semantics solely from glyph appearance.

### EQ-003 — Unsupported scientific constructs are detected by a narrow hard-coded glyph list
**Severity:** HIGH  
**Affected file:** `src/learning_platform/pipeline/document/math_reconstruction.py`

`_UNSUPPORTED_GLYPHS` currently contains only `∬`, `∭`, `∮`, and `∐`. Other unimplemented symbols or constructs can enter the generic parser as ordinary atoms or be rendered through fallback escaping without a domain-specific support verdict.

**Impact:** Unsupported scientific notation can appear successfully reconstructed when only a textual projection was produced. This weakens the meaning of `reconstructed` and makes support boundaries difficult to audit.

**Required:** Use registry-driven capability declarations and explicit unsupported-construct diagnostics. Distinguish “recognized and structurally reconstructed”, “preserved but unresolved”, “unsupported”, and “extraction failure”. Add a renderer validation stage and preserve original text when a safe projection is unavailable.

### EQ-004 — Worked-problem tests verify preservation and routing, not solution correctness
**Severity:** HIGH  
**Affected files:** `tests/unit/test_fixture_prose_math.py`; `tests/unit/test_fixture_equations.py`

The worked-problem fixture asserts paragraph/equation counts and the presence of explanatory phrases such as “net force” and “25 kg”. The derivation fixture asserts that prose and display equations survive. These are valuable extraction/routing tests, but they do not verify step-to-step relationships, variable substitution, units, dimensional consistency, final-answer association, or whether a displayed result follows from preceding steps.

**Impact:** The system can preserve a sequence of equations while losing a step, misordering steps, detaching an answer, or corrupting units and still pass current tests.

**Required:** Add a separate solved-problem structure with ordered steps, source-linked equation/prose segments, variable/value/unit bindings when explicitly observed, and explicit unresolved relationships. Validation must be opt-in and rule-bounded; never silently “solve” or correct source content.

### EQ-005 — Canonical equation output is LaTeX-first; MathML is optional and currently not demonstrated by these paths
**Severity:** MEDIUM  
**Affected files:** `src/learning_platform/models/document.py`; `src/learning_platform/pipeline/document/emit.py`

The canonical `Equation` model supports `mathml`, but the inspected emission path constructs equation content with LaTeX and `is_block`; the reviewed tests assert LaTeX and metadata. The reviewed evidence does not establish populated, validated MathML or renderer-independent semantic output.

**Impact:** Accessibility, semantic interchange, downstream search, and non-KaTeX clients may depend on a presentation string rather than a stable expression representation.

**Required:** Treat the structured expression/domain representation as canonical; LaTeX and MathML are derived serializations with independent validation. Do not make MathML mandatory until support and parity are qualified.

### EQ-006 — Chemical formulas in tables and mixed text/equation cells need an explicit ownership contract
**Severity:** MEDIUM  
**Affected file:** `src/learning_platform/pipeline/document/emit.py`

The table-cell path distinguishes equation cells from text cells and explicitly states that chemical formulas remain text. There is no demonstrated contract for a cell containing prose plus a reaction, a formula with a separate condition, or a multi-line reaction split across rows/cells.

**Impact:** Reaction content may be preserved as plain text without structural equation semantics, or incorrectly promoted as a whole-cell equation. Ownership and table topology must not be weakened to solve this.

**Required:** Preserve table cell topology and source ownership. Support mixed cell runs (prose, formula, reaction, conditions) with per-run types and explicit relationship links. Keep isolated chemical identifiers/formula values as text unless context establishes an equation/reaction.

### EQ-007 — No domain-specific scientific correctness checks are present in the reviewed equation contract
**Severity:** MEDIUM  
**Affected files:** `math_helper.py`, `math_reconstruction.py`, `models/document.py`

The generic parser validates tree shape and token accounting, not mathematical equivalence, dimensional consistency, chemical atom/charge balance, or physics-law semantics.

**Impact:** Structural reconstruction success may be mistaken for scientific correctness.

**Required:** Keep extraction/reconstruction correctness separate from optional domain validation. A balanced chemical reaction check, dimensional check, or algebraic equivalence check must be a separately named, versioned validation result with its own evidence and confidence. Never rewrite source equations to make them balance.

## 3. Existing strengths to preserve

- Geometry-aware native tokenization and script/fraction ownership.
- Deterministic MathNode serialization and structural validation.
- Source references and transformation IDs on math tokens/nodes.
- Explicit reconstruction statuses and diagnostics.
- Math recursion-depth limit propagation.
- Table ownership fences that prevent cross-row/cross-table equation merges.
- Prose/display-math separation and native source lineage.
- OCR remains outside native PDF completion; do not introduce an OCR dependency as part of this work without separate authorization.

## 4. Qualification gaps

The inspected fixtures include physics equation pages, stacked equation tables, and worked-problem prose. They do not establish coverage for:
- chemical formula versus reaction discrimination;
- ionic charges, polyatomic ions, isotope notation, hydrate/adduct notation;
- reversible/equilibrium and specialized reaction arrows;
- reaction conditions/catalysts above or below arrows;
- atom and charge conservation validation;
- physics vector/tensor/calculus/units/uncertainty notation beyond current pinned examples;
- algebraic derivation step identity and ordering;
- inline math mixed with prose at span/run granularity;
- malformed, clipped, raster-only, or font-private scientific glyphs with explicit outcomes;
- accessibility/MathML parity;
- archive/reload and downstream enrichment preservation of the typed math contract.

## 5. Review conclusion

Do not label the current subsystem “complete equation handling”. Describe it as a geometry-aware generic mathematical reconstruction foundation with partial physics/worked-problem fixture coverage. The next work should first define domain-neutral source/structure contracts, then add mathematics, physics, chemistry, and solved-problem profiles as bounded extensions.

No production code was changed by this review. Findings and requirements are design inputs, not claims that the new branch has implemented them.

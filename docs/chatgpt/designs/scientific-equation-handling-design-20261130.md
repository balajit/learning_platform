# Design — Domain-Aware Scientific Equation and Worked-Problem Handling

**Date:** 2026-11-30  
**Branch:** `feat/math-equation-handling`  
**Status:** PROPOSED — design only; no implementation authorization implied.

## 1. Goals

Build on the existing geometry-aware math reconstruction subsystem to preserve and represent:
1. mathematical expressions, equations, derivations, and systems;
2. physics formulas, vectors, units, constants, uncertainty, and multi-line derivations;
3. chemical formulas and reaction equations, including coefficients, subscripts, ionic charges, phases, arrows, catalysts, and conditions;
4. solved problems as ordered source-backed prose/equation steps.

The objective is faithful extraction and canonical representation—not an autonomous solver and not silent correction of source material.

## 2. Non-goals

- Do not solve arbitrary student problems.
- Do not balance or rewrite chemical reactions during extraction.
- Do not infer missing coefficients, units, symbols, or steps.
- Do not equate successful LaTeX rendering with scientific correctness.
- Do not require OCR for native PDF completion. Raster/OCR equation recognition is a separately gated future capability.
- Do not weaken table topology, source ownership, completeness, archive, or provenance contracts.

## 3. Current architecture and insertion points

Current path (simplified):
`PyMuPDF capture → segment → detect → resolve → verify → emit → structure/canonical document → enrichment`.

Relevant existing components:
- `markers.py`: math evidence and display-equation admission.
- `math_helper.py`: tokenization, symbol registry, geometry-aware assembly, MathNode parser and LaTeX renderer.
- `math_reconstruction.py`: result status, deterministic serialization, token ownership, structural validation.
- `models.py`: Span/Line provenance, script roles, display-math and reconstruction cache.
- `emit.py`: equation and mixed paragraph/table-cell emission.
- `models/document.py`: canonical `Equation` content currently exposes LaTeX, optional MathML, label, block flag, and metadata.
- `equation_association.py`: label/nearby-description annotation.

Do not replace the current parser wholesale. Introduce a domain-neutral expression contract and bounded domain profiles around the existing tree. Avoid a second competing source of truth.

## 4. Proposed logical model

### 4.1 Source-backed expression
Every equation/formula/reaction object must retain:
- stable object ID;
- document/page/source references and source bounding box;
- original extracted text and ordered source tokens;
- token ownership and disposition accounting;
- transformation IDs and mapping status;
- structured expression tree;
- reconstruction status, diagnostics, unsupported constructs;
- renderer outputs (LaTeX; optional MathML) with renderer/version metadata;
- domain classification and classification evidence/confidence.

### 4.2 Domain classification
Use explicit values such as:
- `mathematics`
- `physics`
- `chemistry`
- `unknown_scientific_expression`

Classification is a routing hint, not a semantic verdict. Unknown or ambiguous expressions remain valid source-backed generic math or unresolved content. Domain inference must be reversible and auditable. Grammar acceptance alone is not semantic adjudication: a string such as `CO` may be a valid element sequence or an identifier, and an arrow may denote a mathematical mapping rather than a chemical reaction. Chemistry classification therefore requires independent lexical/domain evidence (for example, explicit charge/phase/isotope notation, a multi-element subscript pattern, or a multi-letter element symbol in a compound); an arrow alone and uppercase one-letter element sequences remain ambiguous. Preserve the generic expression and leave domain classification unknown when that evidence is absent. Native PDF glyph spacing may be normalized inside the bounded formula parser only where coefficient, element, subscript, phase, charge, or group boundaries remain unambiguous; the original source spelling is retained, and whitespace between adjacent element symbols is not silently collapsed.

### 4.3 Chemistry profile
A chemical formula should represent:
- element symbol (case-sensitive; e.g. Co is not CO);
- atom count/subscript;
- nested groups and multipliers;
- isotope/mass/atomic-number notation where supported;
- ionic charge and charge magnitude;
- hydrate/adduct separators;
- phase/state labels (s, l, g, aq).

A reaction should represent:
- ordered reactant and product participants;
- explicit stoichiometric coefficients (distinguished from formula subscripts);
- reaction relation: forward, reversible/equilibrium, resonance/other supported arrow;
- conditions/catalyst/temperature/pressure/light above or below the arrow;
- participant phase and charge;
- source order, geometry, and references.

The parser must preserve ambiguity. For example, a superscript plus may be an ionic charge, while a baseline plus is a participant separator. Geometry and chemistry context may support classification but cannot invent lost glyph evidence.

### 4.4 Physics profile
Preserve:
- scalar/vector/tensor distinctions only when source typography or explicit notation supports them;
- SI and common derived units as unit-bearing expressions, not ordinary variables;
- superscripts/subscripts, Greek symbols, vector arrows/bars, dot/cross products;
- differential/integral/summation/limit constructs;
- uncertainty and significant notation;
- equation numbers and aligned derivation rows.

Dimensional analysis is a separate validator, never part of extraction success.

### 4.5 Solved-problem profile
Represent an ordered `ProblemSolution` with source-backed steps:
- prompt/context segment;
- explanatory prose;
- equation/formula step;
- substitution step when explicitly shown;
- intermediate result;
- final answer;
- units and variable bindings when explicitly observed;
- relationships between steps with evidence and confidence.

A missing or ambiguous step link is unresolved, not guessed. The model must support partial solutions and incomplete worksheets.

## 5. Processing architecture

1. **Capture:** preserve native text, font, bbox, baseline, words, vector bars, source refs, transformations, and extraction limitations.
2. **Math evidence:** retain current evidence-only line signals; extend symbol/arrow registry consistently across segmentation, admission, tokenization, parser, and renderer.
3. **Ownership/routing:** decide prose, inline math, display math, table formula, reaction, or mixed content without violating table/column boundaries.
4. **Tokenization:** emit typed lexical tokens while retaining original glyph/text and geometry. No token is silently discarded.
5. **Generic reconstruction:** use the existing precedence/geometry parser for supported mathematical structure.
6. **Domain interpretation:** apply chemistry/physics/problem profiles as additive interpretations over the generic source-backed tree.
7. **Validation:** perform structural validation, token conservation, and optional domain validation as separate outcomes.
8. **Emission:** canonical nodes contain structured expression plus derived renderings; mixed prose/equation runs remain ordered.
9. **Archive/reload:** preserve exact typed payload, source references, statuses, transformations, and renderer versions.
10. **Enrichment:** association links labels/descriptions/problem steps but must not mutate source equations.

## 6. Symbol registry contract

Create one authoritative registry entry per symbol/compound operator:
- Unicode sequence and normalized aliases;
- lexical category and domain applicability;
- parser role, precedence, associativity;
- display-equation admission behavior;
- LaTeX mapping and optional MathML mapping;
- whether geometry/script placement is required;
- support status and unsupported diagnostic;
- version.

All consumers must use the same registry. Avoid independent symbol sets in `markers.py`, tokenizer regexes, parser, and renderer. Multi-codepoint sequences and combining marks must be supported explicitly. Unknown symbols remain in source text and produce a non-success diagnostic when they affect structural interpretation.

## 7. Status model

Keep extraction, reconstruction, rendering, and domain validation separate:
- capture: captured / partial / failed;
- reconstruction: reconstructed / reconstructed_with_warnings / partially_reconstructed / preserved_unresolved / unresolved / unsupported / extraction_failure;
- rendering: rendered / invalid_output / unavailable;
- domain validation: not_run / valid / invalid / indeterminate / unsupported.

Rendering status describes the LaTeX projection outcome only: `rendered` means a non-empty validated projection is available; `invalid_output` means a projection was attempted but rejected (for example, invalid syntax or an output-resource limit); and `unavailable` means no projection was produced. Rendering is orthogonal to reconstruction: a valid projection does not certify reconstruction completeness, and an invalid or unavailable projection does not erase a valid expression tree or downgrade its reconstruction status. A chemically unbalanced source reaction may still be faithfully reconstructed; validation reports imbalance separately and never repairs it.

## 8. Table and mixed-content ownership

- Table cell and row topology remain authoritative.
- Isolated formula values may remain text/formula values; reaction equations are typed only when relation evidence supports them.
- Mixed cell content uses ordered runs with source refs and independent dispositions.
- Never merge across table rows, cells, separate tables, or unrelated blocks to complete a reaction.
- Multi-cell reactions require explicit source-backed relation links and must remain unresolved if ownership is ambiguous.

## 9. Compatibility and migration

- Preserve existing `Equation.latex`, `mathml`, `label`, and `is_block` consumers.
- Add typed structured metadata/model fields additively first; inventory serializers, DB persistence, API schemas, UI consumers, search, and enrichment before changing contracts.
- Version the structured expression schema and symbol registry.
- Do not silently reinterpret existing equation records.
- Define deterministic serialization and round-trip tests before persistence changes.

## 10. Security and resource limits

- Bound token count, expression depth, node count, nesting, and renderer input size.
- Avoid untrusted arbitrary TeX macro execution; sanitize/allowlist renderer commands.
- No shell-based TeX compilation in the extraction path.
- Record resource-limit outcomes explicitly.
- Prevent pathological nested groups, huge matrices, and malicious LaTeX payloads.
- Keep PyMuPDF/native extraction resource policies unchanged unless separately approved.

## 11. Rollout phases

- **M0 — Contract inventory:** source call graph, canonical persistence/API/UI consumers, current fixture inventory, observed symbol inventory.
- **M1 — Domain-neutral contract:** typed expression/token/symbol registry, status separation, serialization, provenance.
- **M2 — Math/physics hardening:** operator coverage, units, vector/calculus notation, multiline derivations, renderer parity.
- **M3 — Chemistry:** formula grammar, reaction grammar, arrow families, charge/phase/condition semantics, table/mixed content.
- **M4 — Solved problems:** ordered step graph, prose/equation linking, variable/unit bindings, partial-work handling.
- **M5 — Qualification:** real PDFs, adversarial glyphs, font encodings, table cases, archive/reload, API/UI compatibility, resource and failure injection.

Each phase requires a separate design review and owner authorization before production implementation.

## 11.1 M0 repository reconciliation

M0 source inventory was performed against `feat/math-equation-handling` at `ba91ef40f483a61f281749b73921ba1e19091e6d`, with merge base `25afaaf08c7d7101c750af591b6b045fb48`. The current branch contains documentation-only equation work and no equation production implementation commits. The actual native call graph, consumer inventory, EQ-001–EQ-007 traceability, and current test gaps are recorded in `docs/chatgpt/reviews/equation-handling-m0-source-inventory-20261130.md`.

M0 confirms that `MathToken`, `MathNode`, `MathReconstructionResult`, source references, token dispositions, and deterministic LaTeX rendering are an existing generic foundation. Chemistry, domain-aware physics, solved-problem structure, MathML parity, and scientific correctness validation remain unimplemented design scope.

## 12. Acceptance principles

- Source ink is conserved or explicitly accounted for as unsupported/unresolved/duplicate/decoration with evidence.
- Formula/reaction classification never depends on a single regex alone.
- No silent token loss, fabricated symbol, coefficient, unit, or step.
- Every structured node retains source references and geometry.
- LaTeX/MathML outputs are deterministic and validated independently.
- Domain validation is separate from reconstruction.
- Worked-problem step order and source relationships survive archive/reload.
- OCR remains downstream and separately gated.

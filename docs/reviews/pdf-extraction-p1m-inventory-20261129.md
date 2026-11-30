# P1-M Mathematical Structure Inventory — 2026-11-29

## Status

**INVENTORY COMPLETE — bounded structural and parser-integration slices implemented; phase gate remains open.**

## Current authoritative model

`src/learning_platform/pipeline/document/math_helper.py` currently provides:

- `MathToken` with role/state, source references, transformation IDs, geometry authority, script/fraction ownership, and token indexes.
- `MathNode` with ordered children, token indexes, source references, bbox, inference, and deterministic JSON/LaTeX projection.
- Parser/render node kinds: `atom`, `frac`, `sup`, `sub`, `group`, `sqrt`, `rel`, `add`, `mul`, `vec`, `bar`, `cancel`, `matrix`, and `det`.
- Matrix/determinant nodes now carry explicit rectangular row/column children, validate structure, serialize rows deterministically, and render through `matrix`/`vmatrix` environments.
- Integral/sum/product/limit nodes now carry explicit body and bound children, validate required structure, serialize deterministically, and render bounded operators.
- Cases/system nodes now carry explicit left/right pair relationships, validate pair presence and child structure, serialize deterministically, and render through `cases`/`aligned` environments.
- Multiline nodes now carry aligned left/right pairs and optional equation numbers, validate pair structure, serialize numbering, and render deterministic `aligned`/`\tag{...}` projections.
- Existing fraction/script/radical/vector/bar/cancel/relation nodes now expose minimum-child structural validation before rendering.
- Reconstruction annotation now traverses matrix rows, operator bodies/bounds, cases/system pairs, and multiline pairs so token ownership, source references, and bboxes survive the new structural containers.
- The parser now recognizes explicit bracket/comma/semicolon matrix literals, reuses the existing cell parser, and accounts for separator-token ownership.
- The explicit matrix literal is verified through the existing emitter reconstruction path, including cached structural metadata and exhaustive token accounting.
- Bounded `∫`, `∑`, `∏`, and explicit `lim` literals with body/bound evidence now reconstruct through the shared parser and preserve unsupported outcomes for advanced glyphs.
- Bounded operators are verified through standalone, inline, and table-cell equation emission, including cached reconstruction metadata.
- Nested bounded-operator bodies are verified with explicit matrix structure, preserving parent/child token ownership and exhaustive accounting.
- Explicit cases literals now preserve condition-to-expression pairs and delimiter/separator ownership.
- Observed multi-row math tokens now reconstruct as multiline aligned relation pairs, retaining relation ownership and deterministic alignment projection.
- Nested source-backed math tests verify parent and child bboxes plus source-reference lineage.
- Reconstruction now validates parsed node structure before declaring a successful result; malformed structures become explicit preserved-unresolved outcomes with diagnostics.
- A central `MathSymbolSpec` registry for current relation/operator/delimiter semantics.
- `MathReconstructionResult` outcomes in `math_reconstruction.py`, including reconstructed, warning, partial, unresolved, unsupported, and extraction-failure states.

## Required structure gap

The requirements in `docs/review_112826.md` require explicit structure for:

- Symbols, numbers, variables, operators, relations, groups.
- Scripts, fractions, radicals, vectors.
- Matrices and determinants.
- Integrals, summations, products, and limits.
- Piecewise functions, cases, systems of equations.
- Multiline equations, alignment relationships, and equation numbering.

Cases, systems, multiline alignment, and equation numbering now have structural model slices; explicit cases and grid-row multiline recognition are covered, while system-specific recognition and broader alignment semantics remain pending.

## Required implementation order

1. Extend the immutable structural node vocabulary and child constraints without changing the existing node meanings.
2. Add deterministic parser outcomes for unsupported or partially observed structures before adding broad recognition heuristics.
3. Preserve token indexes, source references, bboxes, transformations, and inference diagnostics through nested children.
4. Add projections for deterministic LaTeX while keeping the expression tree authoritative.
5. Integrate the same reconstruction result into standalone equation, inline math, and table-cell emission paths.

## Existing evidence and tests

Current focused math tests cover atoms, operators, relations, groups, scripts, fractions, radicals, vectors, overbars, cancellation, deterministic serialization, unsupported outcomes, emitter reuse of one cached reconstruction, explicit rectangular matrix/determinant structure, bounded integral/sum/product/limit structure, bounded integral/sum/product/limit parser recognition, nested operator bodies, standalone/inline/table-cell emitter integration, explicit cases pairs, multiline/numbered equations, required-child validation, and source-backed structural geometry.

Required next fixtures are the 25 cases listed in `docs/review_112826.md` §D6, with structural child/ownership assertions rather than only rendered-LaTeX assertions.

## Gate

P1-M broad parser recognition and deeper nested-structure qualification remain **open**. The structural model, provenance, explicit matrix/cases/system parsers, bounded-operator parser, grid-row multiline parser, nested operator-body handling, standalone/inline/table-cell emitter integration, synthetic and native source-backed geometry, and malformed-node outcome slices are focused-tested: 111 combined P1/table/math tests pass with seven environment warnings. Ruff passes for the touched math/topology/completeness/verification files; the large emitter module retains pre-existing unrelated lint findings. No P1 readiness claim follows from these slices. P0 remains `NOT READY`.

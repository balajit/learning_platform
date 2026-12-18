# EQB-01–05 Implementation Record

**Branch:** `feat/dev_canonical_model_impl_p4`  
**Validated commit:** `a77530346782bba9a03504d97edd6f7dbc99181e`  
**Status:** Focused implementation complete; focused regression suite passing.

## Scope and implementation

### EQB-01 — Grammar production identity and parser path

- Consolidated structurally duplicate productions instead of retaining duplicate rules with different IDs.
- Preserved retired production IDs as provenance aliases on the canonical production.
- Kept the bounded Earley/SPPF parser as the single active notation grammar path; removed the competing private Pratt-parser path.
- Added a grammar regression asserting structural production uniqueness and alias preservation.

### EQB-02 — SPPF-first materialization and source accounting

- Made packed-forest roots authoritative for grammar recognition, production IDs, families, and structural prerequisites. AST projection is no longer required to recognize a complete grammar candidate.
- Exposed complete and partial root references separately, with exact source-lattice intervals.
- Preserved partial-root alternatives and removed global strict-token-subset pruning.
- Added disjoint source-token accounting for complete-root coverage, partial-root coverage, forest-only coverage, and tokens with no forest coverage.
- Included source intervals, ordered token IDs, child structure, family/profile attributes, and meaning-bearing attributes in structural identity; merged production provenance for equivalent structures.
- Preserved all applicable convention profiles. A tree with multiple non-standard profiles reports `profile_id="mixed"` and retains the complete `profile_ids` set.
- Kept complete-root and partial-root projection limits separate. A partial projection cap does not mark a complete parse as resource-limited.

### EQB-03 — Chemistry composition and shared symbol vocabulary

- Added a data-only, versioned scientific-symbol registry shared by legacy and V1 consumers.
- Centralized the periodic-table symbols and reaction-arrow vocabulary.
- Consolidated unit vocabularies into explicit profiles: 21 legacy units and 45 V1 units, including compound `°C`.
- Added compositional nested formula-group and group-multiplier productions, retaining their structural evidence prerequisite.
- Kept reaction participant separators distinct from arithmetic addition and used chemistry-specific reaction productions rather than treating a reaction arrow as an ordinary mathematical relation.
- Kept formulae, charges, isotopes, coefficients, and phase markers in chemistry-specific grammar families. Hydrate expansion and broader ASCII-charge parity remain deferred.

### EQB-04 — Physics syntax patterns and unit recognition

- Added exact, optional, source-bounded physics syntax patterns for `F=ma` and `v²=u²+2as`.
- Preserved the generic mathematical relation alongside a physics-pattern alternative.
- The `F=ma` pattern retains `ma` as one observed identifier; it does not infer multiplication or variable roles.
- The `v²` pattern requires qualified script-position evidence for both superscripts and retains `as` as one identifier.
- Quantity-bearing relation patterns require quantity/unit or vector-calculus evidence; a calculus family by itself is insufficient.
- Added measured-value uncertainty with unit attachment while retaining the generic plus-minus interpretation.

**Explicit remaining gate:** the current source script-position evidence producer still reports script placement as unqualified. Consequently, the `v²` pattern is implemented but will remain suppressed in the production candidate path until an upstream source stage can provide qualified attachment evidence. No geometry thresholds or physical semantics were invented to bypass that gate.

### EQB-05 — Calculus integral composition

- Represented integrals through explicit `IntegralOperator`, optional `IntegralBounds`, `IntegralBody`, and `DifferentialAttachment` components.
- Added the indefinite-integral form without fabricating bounds.
- Kept standalone `DifferentialTerm` recognition distinct from the differential attachment inside an integral.
- Retained exact source intervals for the operator, bounds, body, and differential attachment.

## Compatibility and versioning

- Grammar: `sd05-compositional-1.18`
- Convention profiles: `sd05-conventions-1.13`
- Parser: `bounded-earley-sppf-1.5`
- Candidate rules: `1.10`
- Token rules: `1.6`
- Unit registry: `1.3`

New candidate fields have defaults, preserving deserialization of older candidate payloads. The legacy unit profile remains explicit and unchanged; no database migration or source-fixture rewrite was made.

## Validation

Focused workflow: [M2 Parser Focused CI run 1680](https://github.com/balajit/learning_platform/actions/runs/50209762828)

**Result:** 114 passed, 0 failed, 1 warning, in 4.91 seconds. The warning is the existing FastMCP import fallback in the MCP server package; it did not affect these tests.

The workflow covers notation grammar, Earley/SPPF behavior, composition contracts, candidate contracts, the shared symbol registry, and the chemistry profile.

## Not closed by this implementation

- This work does not close M2-03 or qualify the separate 44-case corpus.
- The two previously open M0 oracle cases remain open pending their specified source/fixture adjudication.
- The `v²` positive production-path case remains gated on qualified upstream script attachment evidence.

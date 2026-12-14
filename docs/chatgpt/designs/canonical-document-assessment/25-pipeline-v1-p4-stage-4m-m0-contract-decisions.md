# 25 — Pipeline V1 P4 Stage 4_M.0 Contract Decisions

**Status:** Contract decisions recorded; M0_1–M0_5 qualification workstream remains open  
**Decision date:** 2026-12-14  
**Branch:** `feat/dev_canonical_model_impl_p4`

Part 25 records the M.0 contract sub-scope. It does not close the five qualification work items in Part 26.


**Status:** Contract decisions recorded; M0_1–M0_5 qualification workstream remains open  
**Decision date:** 2026-12-14  
**Branch:** `feat/dev_canonical_model_impl_p4`

## Purpose and boundary

M.0 defines the external notation contract, source-evidence responsibilities, composition/accounting invariants, capture capability boundary, parser decision process and qualification strategy. It does not implement a complete notation recognizer or certify any notation family. The five qualification work items are tracked separately in [Part 26](26-pipeline-v1-p4-stage-4m-m0-qualification-progress.md).

## Accepted contract

### Canonical Equation

- One `ElementType.EQUATION` represents one complete expression, inline or display. Numerator/denominator fragments, operators, script fragments, parser tokens and candidate edges are not separate canonical equations.
- The Equation is composed under the already-established owner: standalone root, paragraph, list item/worked-step content or table cell. No parallel document/paragraph/list/table model is introduced.
- The existing `EquationPayload` projections (`latex`, `mathml`, `plain_text`, `display`, `label`) are derived values, not source truth.
- A typed external notation artifact is attached/referenced by the Equation payload in the existing CanonicalDocument envelope. It exposes schema/version, deterministic artifact identity, outcome, source references, projection values/status, display/layout outcome and bounded diagnostics. It does not expose parser-specific AST/SLT/packed-forest classes, scoring internals or candidate graphs.
- Parser/intermediate structures remain internal and algorithm-dependent.

An ambiguous complete expression may be represented by one complete Equation with an ambiguous outcome and no disputed normalized projection. Incomplete or insufficiently evidenced source must not be fabricated into a unique Equation; preserve the original source-backed content and unresolved disposition.

### P2 source identity, nested locators and typed ranges

The authority chain is:

`P1 sealed CaptureArchive → P2 SourceObservationIndex/resolver → P3 claim/evidence where needed → P4 specialist → CanonicalDocument B`.

A notation reference carries archive identity, source-index digest, exact P2 observation ID, facet identity, a typed nested locator relative to the P2 evidence location, source-sequence identity where relevant, and an optional half-open range `[start,end)`.

A nested locator is not a new P1 SourceAddress. A collection index is meaningful only as a typed path segment under a named parent observation/facet. A text range declares its sequence, offset unit and indexing convention; the baseline is Unicode code points in the exact captured string. Provider glyph/CID/UTF-16 indexes or normalized text require an explicit reversible mapping to the captured sequence.

Derived IDs are deterministic over immutable archive/index identity, page, owner path, source observations, nested locator/range and producer/rule version. Replay of identical inputs and versions must reproduce the same IDs. IDs are not promised stable across changed archives or rules.

### Separate accounting ledgers

Keep distinct:
1. canonical source-observation consumption: each captured P2 observation is reconciled once into the canonical projection; and
2. notation terminal-unit disposition: each declared analysis terminal unit receives exactly one final internal outcome.

Terminal outcomes are `consumed`, `retained_non_notation`, `unresolved`, `unsupported`, `unavailable`, `excluded_by_scope`, `limit_exceeded` or `failed`. Alternatives and intermediate candidates are not terminal dispositions. Splitting one captured span does not multiply the P2 observation. Reconciliation validates exactly one terminal outcome; a limit-exceeded result retains references to unprocessed units. These outcomes are internal pipeline accounting, not user-facing tasks.

### Shared owner composition

One shared builder boundary performs source-range-aware replacement/composition. It accepts the existing owner, original P2 observation reference and ordered child segments (exact residual text ranges, complete Equation references or explicitly supported existing content). It validates range bounds, source sequence, non-overlap, order, exact accounting, punctuation/whitespace retention, single ownership, page identity, owner boundary and no-mutation-on-failure before changing the document. All four owner contexts use the same notation artifact/grammar/accounting; context adapters provide only owner and insertion position.

### Grammar and parser policy

Use one versioned compositional grammar across all owner contexts. Version vocabulary/aliases, identifier/unit/chemical-symbol conventions, notation productions, precedence/associativity, parser implementation and resource limits independently.

The accepted arithmetic convention is standard precedence/associativity: grouping first; exponentiation before multiplication/division; multiplication and division at equal precedence and conventionally left-to-right; addition and subtraction at equal precedence and conventionally left-to-right; explicit grouping overrides defaults. PEMDAS is a mnemonic, not a parser algorithm. Unary signs, exponent scope, implicit multiplication, function application and domain constructs require explicit cases. Arbitrary prose is not split into symbols/units without evidence.

**No production parser is selected in M.0.** Compare the deterministic V1 baseline with ambiguity-preserving/generalized alternatives on the same controlled corpus. Required dimensions include correctness by family, ambiguity/abstention, source provenance, exact accounting, nested expressions, deterministic replay, bounded work, limit behavior and maintenance complexity.

### P1/P2 capability boundary

Stage 4_M consumes the sealed P1 archive through P2 only; it does not reopen the PDF or run a second extraction pass. Current capabilities include RAWDICT text/span/character observations, geometry and available font/style metadata, drawing components, profile-dependent text-trace/bbox-log facets, image occurrences and page geometry/crop/rotation. The full PDF/MuPDF transform chain, general font-program extraction and page raster/crop fallback are not established.

A P1 extension requires a named evidence gap, consumer/data shape, profile/version change, storage/performance impact and replay tests, approved by P1 owners. Missing evidence remains unavailable/insufficient; no transform or source-image fallback is invented.

### Projection/rendering boundary

The pipeline owns typed artifact correctness and projection syntax, not identical output in arbitrary downstream renderers. A named versioned reference renderer may be used in bounded qualification tests. Arbitrary TeX macros or executable source are not run. Projection failure does not erase a valid source-backed artifact. Source-image fallback remains unavailable until a separate P1 capture capability is approved and qualified.

## Generator and independent oracle

The generator is implemented at `scripts/generate_notation_test_pdfs.py` (version 1.0.0; JSON suite schema 1.0). It supports multi-case/multi-page PDFs, text/textboxes/positioned glyphs, lines, rectangles, circles, polylines, images, rotation/crop, affine morph, font selection, opacity, deterministic metadata, SHA-256 manifests, safe suite-relative assets and rollback-safe publication. It uses the existing PyMuPDF dependency.

`controlled_suite.json` contains one mixed-layout capture smoke case plus 15 adversarial cases. `expected_results.json` is independent and is never passed to the generator or pipeline. It records family, owner context, expected outcome, paired-control identity and evidence selectors. Current P1/P2 tests validate capture/evidence preservation, not mathematical recognition.

The project owner is the acceptance authority for the expected-results oracle. The oracle must be authored/reviewed independently of pipeline output. Generated PDFs are primary controlled correctness inputs. Real PDFs are robustness/user-acceptance and discovery inputs unless independently adjudicated.

## Qualification metrics and implementation gates

Report by notation family × owner context × evidence profile × expected outcome: precision/recall, false-positive/negative categories, ambiguity/abstention correctness, source-reference resolution, terminal accounting, owner sequence integrity, deterministic replay, serialization/reload, projection validity and limit behavior. M.0 sets no numeric thresholds; thresholds follow representative corpus results and explicit product requirements.

Post-M.0 implementation order: qualify P1/P2 evidence; finalize internal token/alternative/graph artifacts; compare bounded recognition strategies; implement global resolution/abstention; implement shared source-range-aware composition; qualify standalone/paragraph/list-item composition; integrate table-cell ownership; qualify display/projection/accounting/reload; then publish capability-specific results. Textbook table certification remains blocked until all four owner contexts qualify.

## M.0 qualification status

Contract decisions are recorded. The qualification workstream remains open until the five work items in Part 26 have passing current-head execution evidence and the generated source-evidence ledger has been reviewed. This document does not claim a complete Stage 4_M recognizer, passing tests, owner-context certification or notation-family accuracy.


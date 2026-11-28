# Table and Equation Reconstruction Qualification

## Interim qualification status

This is the current gated qualification record for the remediation requested by
`docs/review_112826_v2.md`. It is not a release approval. The overall result is
`NOT READY` because mandatory source-fidelity, full-regression, and visual gates
remain open.

## Revision and environment

- Branch: `feat/pdf-extraction-integrity-reconstruction`
- Latest implementation revision before this report: `5df26e4`
- Python execution: `uv run --frozen`, CPython 3.13 environment
- Source corpus: read-only PDFs under `~/Downloads/Adhu`
- Supplied 18-page comparison source: `AP_Physics_1_Review2.pdf`
- Supplied source SHA-256: `a5499f0552217eba31e9182d59173cde0215895374d536bf65cee3ec6e053102`

## Test evidence

### Focused remediation contracts

Latest focused qualification selection:

```text
90 passed, 6 warnings
```

This selection covered topology, completeness, extraction, table typing,
synthetic table E2E, table ledger, math helper, and verification contracts.

### Full configured suite

```text
27 failed, 1619 passed, 15 skipped, 12 deselected, 14 warnings
```

Duration: approximately 207 seconds.

The previous checkpoint was `36 failed, 1610 passed` in the same remediation
line. No test assertion or render pin was changed to obtain the improvement.

### Static and syntax checks

- `compileall`: passed.
- `git diff --check`: passed.
- Full Ruff and strict mypy: not yet a clean gate; repository debt and changed
  math/verification typing findings remain separately documented.

## Implemented evidence contracts

- Current baseline and production call graph documented.
- Public topology lifecycle stage used by the resolver.
- Deterministic native-table candidate reconciliation with unresolved ties.
- Independent text/alignment candidate evaluation when ruled candidates exist.
- Physical/logical topology disposition accounting.
- Source-to-canonical header and rowspan projection coverage.
- `Span.provenance` and transformation propagation into math tokens.
- Native-word versus inferred-span geometry authority.
- Shared mathematical symbol registry for token classification and rendering.
- Canonical completeness accounting for topology positions, physical cells,
  equation tokens, and non-success math outcomes.
- Inferred-grid header-remapping conservation.

## Gate status

| Gate | Result | Evidence / blocker |
| --- | --- | --- |
| G0 — Baseline | Pass with blockers | Baseline report and parent comparison exist. |
| G1 — Lifecycle | Partial pass | Named stage is shared; explicit eligible-table runner assertions remain. |
| G2 — Table topology | Partial pass | Generated dispositions pass; native merge authority remains limited. |
| G3 — Detection | Partial pass | Independent candidate strategies run; frame/lattice defects remain. |
| G4 — Table emission | Partial pass | Header/rowspan and inferred-grid mappings pass; arbitrary row filtering remains. |
| G5 — Math provenance | Partial pass | Span-based provenance tests pass; parser-generated capture coverage remains. |
| G6 — Math semantics | Partial pass | Registry and fail-closed unsupported behavior pass; advanced grammar remains. |
| G7 — Completeness | Partial pass | Layout topology and cached math results are ledgered; full source comparison remains. |
| G8 — End-to-end fidelity | Blocked | 18-page semantic discrepancies remain; visual canonical comparison is unavailable. |
| G9 — Regression | Failed | 27 full-suite failures remain, with cluster-level classifications in the ledger. |
| G10 — Release readiness | Blocked | Mandatory prior gates are incomplete. |

## Source-fidelity results

The existing 18-page production comparison produced output for all 18 pages and
reported 17 semantic discrepancies. Visual comparison remains blocked because
an independently rendered canonical artifact has not been produced. The
comparison therefore cannot support a visual-fidelity pass.

Available source PDFs include the supplied 18-page review, a 627-page physics
notes corpus, and a two-page equation-table source. They are being used as
read-only evidence; no source-specific production behavior is permitted.

## Remaining blockers

1. Frame-fence and lattice subdivision failures can still lose or mis-own table
   structure.
2. Source-sensitive A1/A2/table transcription mismatches remain unresolved.
3. Figure, image-flow, caption, and page-zone ownership remains incomplete.
4. Table verification still reports phantom/misclassified regions.
5. Table-cell math admission and conservation failures remain.
6. Render pins remain behavior-drift evidence and have not been independently
   reconciled to source output.
7. Visual source-to-canonical comparison is blocked.
8. Full static qualification and controlled performance/memory evidence remain
   incomplete.

## Readiness decision

**NOT READY**

The implementation must not be described as source-faithful or release-ready
until the remaining failures are individually classified, source comparisons
are reconciled, visual qualification is either passed or explicitly unblocked,
and all mandatory gates have evidence.
